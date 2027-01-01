import pytest
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import Session

from app import security
from app.bootstrap import bootstrap_accounts
from app.models import AuditLog, Base, Officer


@pytest.fixture
def bootstrap_engine(tmp_path):
    database_engine = create_engine(f"sqlite:///{tmp_path / 'bootstrap.db'}")
    Base.metadata.create_all(database_engine)
    yield database_engine
    database_engine.dispose()


def test_bootstrap_creates_demo_accounts_once_without_overwriting(bootstrap_engine):
    initial_values = {
        "BOOTSTRAP_OFFICER_ID": "DEMO0001",
        "BOOTSTRAP_OFFICER_PASSWORD": "Demo-Officer-Secret-1",
        "BOOTSTRAP_ADMIN_ID": "ADMIN001",
        "BOOTSTRAP_ADMIN_PASSWORD": "Demo-Admin-Secret-1",
    }
    bootstrap_accounts(bootstrap_engine, initial_values)
    bootstrap_accounts(
        bootstrap_engine,
        {
            **initial_values,
            "BOOTSTRAP_OFFICER_PASSWORD": "Changed-Officer-Secret-2",
            "BOOTSTRAP_OFFICER_NAME": "Changed name",
            "BOOTSTRAP_ADMIN_PASSWORD": "Changed-Admin-Secret-2",
        },
    )

    with Session(bootstrap_engine) as session:
        officer = session.get(Officer, "DEMO0001")
        admin = session.get(Officer, "ADMIN001")
        assert officer is not None and admin is not None
        assert officer.name == "Demo Officer"
        assert officer.role == "field_officer"
        assert officer.must_change_password
        assert security.pwd.verify("Demo-Officer-Secret-1", officer.password_hash)
        assert admin.role == "zonal_admin"
        assert security.pwd.verify("Demo-Admin-Secret-1", admin.password_hash)
        assert session.scalar(select(func.count(AuditLog.id))) == 2


def test_bootstrap_does_not_create_second_administrator(bootstrap_engine):
    with Session(bootstrap_engine) as session:
        session.add(
            Officer(
                officer_id="EXIST001",
                name="Existing Admin",
                role="zonal_admin",
                zone="Existing",
                password_hash=security.pwd.hash("Existing-Admin-Secret-1"),
            )
        )
        session.commit()

    bootstrap_accounts(
        bootstrap_engine,
        {
            "BOOTSTRAP_OFFICER_ID": "DEMO0001",
            "BOOTSTRAP_OFFICER_PASSWORD": "Demo-Officer-Secret-1",
            "BOOTSTRAP_ADMIN_ID": "ADMIN001",
            "BOOTSTRAP_ADMIN_PASSWORD": "Demo-Admin-Secret-1",
        },
    )

    with Session(bootstrap_engine) as session:
        assert session.get(Officer, "DEMO0001") is not None
        assert session.get(Officer, "ADMIN001") is None
        assert session.scalar(
            select(func.count(Officer.officer_id)).where(Officer.role == "zonal_admin")
        ) == 1


@pytest.mark.parametrize(
    ("values", "message"),
    [
        ({"BOOTSTRAP_OFFICER_ID": "BAD-ID", "BOOTSTRAP_OFFICER_PASSWORD": "Long-Enough-Password"}, "exactly 8"),
        ({"BOOTSTRAP_OFFICER_ID": "DEMO0001"}, "must be set together"),
        (
            {
                "BOOTSTRAP_OFFICER_ID": "DEMO0001",
                "BOOTSTRAP_OFFICER_PASSWORD": "Long-Enough-Password",
                "BOOTSTRAP_ADMIN_ID": "DEMO0001",
                "BOOTSTRAP_ADMIN_PASSWORD": "Another-Long-Password",
            },
            "must differ",
        ),
    ],
)
def test_bootstrap_rejects_invalid_configuration(bootstrap_engine, values, message):
    with pytest.raises(ValueError, match=message):
        bootstrap_accounts(bootstrap_engine, values)
