import secrets

from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import Session

from app.bootstrap import bootstrap_accounts
from app.models import AuditLog, Base, Officer


def test_bootstrap_is_idempotent_and_does_not_log_passwords(tmp_path, capsys):
    database_engine = create_engine(
        f"sqlite:///{tmp_path / 'bootstrap.db'}",
        connect_args={"check_same_thread": False},
    )
    Base.metadata.create_all(database_engine)
    officer_password = secrets.token_urlsafe(24)
    admin_password = secrets.token_urlsafe(24)
    values = {
        "BOOTSTRAP_OFFICER_ID": "DEMO0001",
        "BOOTSTRAP_OFFICER_PASSWORD": officer_password,
        "BOOTSTRAP_ADMIN_ID": "ADMIN001",
        "BOOTSTRAP_ADMIN_PASSWORD": admin_password,
    }

    try:
        bootstrap_accounts(database_engine, values)
        bootstrap_accounts(database_engine, values)

        with Session(database_engine) as session:
            assert session.scalar(select(func.count()).select_from(Officer)) == 2
            assert session.scalar(select(func.count()).select_from(AuditLog)) == 2
            officer = session.get(Officer, "DEMO0001")
            admin = session.get(Officer, "ADMIN001")
            assert officer is not None and officer.must_change_password is True
            assert admin is not None and admin.must_change_password is True
        output = capsys.readouterr()
        assert officer_password not in output.out + output.err
        assert admin_password not in output.out + output.err
    finally:
        database_engine.dispose()
