import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.database.bootstrap_admin import create_initial_super_admin
from app.database.seed import ensure_rbac_configuration
from app.database.session import Base
from app.models.auth import Permission, Role, RolePermission, User
from app.models.examination import Examination
from app.security.password import verify_password


def test_bootstrap_creates_roles_and_only_the_initial_admin():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(bind=engine)
    test_session = sessionmaker(bind=engine)
    db = test_session()
    try:
        admin = create_initial_super_admin(
            db,
            full_name="Initial Admin",
            email="Admin@Example.com",
            password="long-secure-password",
        )

        assert admin.email == "admin@example.com"
        assert verify_password("long-secure-password", admin.password_hash)
        assert db.query(User).count() == 1
        assert db.query(Role).count() == 5
        assert db.query(Permission).count() > 0
        assert db.query(RolePermission).count() > 0
        assert db.query(Examination).count() == 0
    finally:
        db.close()
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_bootstrap_refuses_to_add_another_admin():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(bind=engine)
    test_session = sessionmaker(bind=engine)
    db = test_session()
    try:
        create_initial_super_admin(
            db,
            full_name="Initial Admin",
            email="admin@example.com",
            password="long-secure-password",
        )

        with pytest.raises(ValueError, match="users table is empty"):
            create_initial_super_admin(
                db,
                full_name="Second Admin",
                email="second@example.com",
                password="another-secure-password",
            )
        assert db.query(User).count() == 1
    finally:
        db.close()
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_rbac_configuration_is_idempotent_and_does_not_create_demo_users():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(bind=engine)
    test_session = sessionmaker(bind=engine)
    db = test_session()
    try:
        ensure_rbac_configuration(db)
        db.commit()
        ensure_rbac_configuration(db)
        db.commit()

        assert db.query(Role).count() == 5
        assert db.query(Permission).count() > 0
        assert db.query(RolePermission).count() > 0
        assert db.query(User).count() == 0
    finally:
        db.close()
        Base.metadata.drop_all(bind=engine)
        engine.dispose()
