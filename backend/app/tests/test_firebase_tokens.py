import json
from types import SimpleNamespace

import pytest
from fastapi import HTTPException

from app.security import firebase_tokens


def _verified_google_claims():
    return {
        "sub": "firebase-user-id",
        "firebase": {
            "sign_in_provider": "google.com",
            "identities": {"google.com": ["google-user-id"]},
        },
    }


def _google_userinfo_response(sub="google-user-id"):
    return SimpleNamespace(
        status=200,
        data=json.dumps(
            {
                "sub": sub,
                "email": "candidate@example.com",
                "email_verified": True,
            }
        ).encode("utf-8"),
    )


def test_firebase_verifier_uses_signed_google_identity_email(monkeypatch):
    claims = {
        "firebase": {
            "sign_in_provider": "google.com",
            "identities": {"email": ["Candidate@Example.com"]},
        }
    }
    monkeypatch.setattr(
        firebase_tokens.id_token,
        "verify_firebase_token",
        lambda *_args, **_kwargs: claims,
    )

    verified_claims = firebase_tokens.verify_firebase_id_token("firebase-token")

    assert verified_claims["email"] == "Candidate@Example.com"


def test_firebase_verifier_uses_matching_google_access_token(monkeypatch):
    monkeypatch.setattr(
        firebase_tokens.id_token,
        "verify_firebase_token",
        lambda *_args, **_kwargs: _verified_google_claims(),
    )

    def fake_request():
        def send(url, method, headers, timeout):
            assert url == "https://openidconnect.googleapis.com/v1/userinfo"
            assert method == "GET"
            assert headers == {"Authorization": "Bearer google-access-token"}
            assert timeout == 10
            return _google_userinfo_response()

        return send

    monkeypatch.setattr(firebase_tokens, "Request", fake_request)

    verified_claims = firebase_tokens.verify_firebase_id_token(
        "firebase-token",
        "google-access-token",
    )

    assert verified_claims["email"] == "candidate@example.com"
    assert verified_claims["email_verified"] is True


def test_firebase_verifier_rejects_access_token_for_another_google_user(monkeypatch):
    monkeypatch.setattr(
        firebase_tokens.id_token,
        "verify_firebase_token",
        lambda *_args, **_kwargs: _verified_google_claims(),
    )
    monkeypatch.setattr(
        firebase_tokens,
        "Request",
        lambda: lambda *_args, **_kwargs: _google_userinfo_response("other-google-id"),
    )

    with pytest.raises(HTTPException) as exc_info:
        firebase_tokens.verify_firebase_id_token(
            "firebase-token",
            "google-access-token",
        )

    assert exc_info.value.status_code == 401
    assert exc_info.value.detail == "Google account does not match the verified Firebase user"


def test_firebase_verifier_rejects_missing_email_without_google_access_token(monkeypatch):
    monkeypatch.setattr(
        firebase_tokens.id_token,
        "verify_firebase_token",
        lambda *_args, **_kwargs: _verified_google_claims(),
    )

    with pytest.raises(HTTPException) as exc_info:
        firebase_tokens.verify_firebase_id_token("firebase-token")

    assert exc_info.value.status_code == 401
    assert "Retry Google sign-in" in exc_info.value.detail


def test_firebase_verifier_rejects_invalid_signature(monkeypatch):
    def reject_token(*_args, **_kwargs):
        raise ValueError("Invalid signature")

    monkeypatch.setattr(
        firebase_tokens.id_token,
        "verify_firebase_token",
        reject_token,
    )

    with pytest.raises(HTTPException) as exc_info:
        firebase_tokens.verify_firebase_id_token("untrusted-token")

    assert exc_info.value.status_code == 401
    assert exc_info.value.detail == "Invalid or expired Firebase ID token"
