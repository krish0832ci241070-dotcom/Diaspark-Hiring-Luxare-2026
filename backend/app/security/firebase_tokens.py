import json
from typing import Any

from fastapi import HTTPException, status
from google.auth.exceptions import GoogleAuthError
from google.auth.transport.requests import Request
from google.oauth2 import id_token

from app.core.config import get_settings


def _google_identity_email(claims: dict[str, Any]) -> str | None:
    firebase_claims = claims.get("firebase")
    if (
        not isinstance(firebase_claims, dict)
        or firebase_claims.get("sign_in_provider") != "google.com"
    ):
        return None

    identities = firebase_claims.get("identities")
    if not isinstance(identities, dict):
        return None

    identity_emails = identities.get("email")
    if not isinstance(identity_emails, list):
        return None

    emails = {
        email.strip().casefold(): email.strip()
        for email in identity_emails
        if isinstance(email, str) and email.strip()
    }
    if len(emails) != 1:
        return None

    return next(iter(emails.values()))


def _google_access_token_email(
    access_token: str,
    claims: dict[str, Any],
) -> str:
    firebase_claims = claims.get("firebase")
    identities = (
        firebase_claims.get("identities")
        if isinstance(firebase_claims, dict)
        else None
    )
    google_ids = identities.get("google.com") if isinstance(identities, dict) else None
    if not isinstance(google_ids, list) or not any(
        isinstance(google_id, str) and google_id for google_id in google_ids
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Firebase token does not identify a linked Google account",
        )

    try:
        response = Request()(
            "https://openidconnect.googleapis.com/v1/userinfo",
            method="GET",
            headers={"Authorization": f"Bearer {access_token}"},
            timeout=10,
        )
    except GoogleAuthError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Google account verification is temporarily unavailable",
        ) from exc

    if response.status in (401, 403):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Google sign-in expired; please try again",
        )
    if response.status != 200:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Google account verification is temporarily unavailable",
        )

    try:
        result = json.loads(response.data)
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Google account verification returned an invalid response",
        ) from exc

    if not isinstance(result, dict):
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Google account verification returned an invalid response",
        )

    if result.get("sub") not in google_ids:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Google account does not match the verified Firebase user",
        )

    email = result.get("email")
    if not isinstance(email, str) or not email.strip():
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Google account did not provide an email address",
        )
    if result.get("email_verified") is not True:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="The Google account email is not verified",
        )

    return email.strip()


def verify_firebase_id_token(
    token: str,
    google_access_token: str | None = None,
) -> dict[str, Any]:
    try:
        claims = id_token.verify_firebase_token(
            token,
            Request(),
            audience=get_settings().FIREBASE_PROJECT_ID,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired Firebase ID token",
        ) from exc
    except GoogleAuthError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Firebase token verification is temporarily unavailable",
        ) from exc

    email = claims.get("email")
    if not isinstance(email, str) or not email.strip():
        email = _google_identity_email(claims)
        if email:
            claims = {**claims, "email": email}
        elif (
            google_access_token
            and isinstance(claims.get("firebase"), dict)
            and claims["firebase"].get("sign_in_provider") == "google.com"
        ):
            email = _google_access_token_email(google_access_token, claims)
            claims = {**claims, "email": email, "email_verified": True}
        else:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail=(
                    "Firebase ID token does not contain an email. "
                    "Retry Google sign-in and grant the requested email permission."
                ),
            )

    return claims
