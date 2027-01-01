"""Create optional first-boot demo accounts without changing existing users."""
import os
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Literal

from sqlalchemy import select
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from . import audit, security
from .db import engine
from .models import Officer


@dataclass(frozen=True)
class BootstrapAccount:
    officer_id: str
    password: str
    name: str
    zone: str
    role: Literal["field_officer", "zonal_admin"]


def _account_from_environment(
    values: Mapping[str, str],
    prefix: str,
    role: Literal["field_officer", "zonal_admin"],
    default_name: str,
) -> BootstrapAccount | None:
    officer_id = values.get(f"{prefix}_ID") or None
    password = values.get(f"{prefix}_PASSWORD") or None
    if officer_id is None and password is None:
        return None
    if officer_id is None or password is None:
        raise ValueError(f"{prefix}_ID and {prefix}_PASSWORD must be set together")

    security.validate_officer_id(officer_id)
    security.validate_password(password, officer_id)
    name = values.get(f"{prefix}_NAME", default_name).strip()
    zone = values.get(f"{prefix}_ZONE", "Demo").strip()
    if not name or len(name) > 100 or not zone or len(zone) > 80:
        raise ValueError(f"{prefix}_NAME or {prefix}_ZONE is invalid")
    return BootstrapAccount(officer_id, password, name, zone, role)


def bootstrap_accounts(
    database_engine: Engine = engine,
    values: Mapping[str, str] | None = None,
) -> None:
    env = os.environ if values is None else values
    officer = _account_from_environment(
        env, "BOOTSTRAP_OFFICER", "field_officer", "Demo Officer",
    )
    admin = _account_from_environment(
        env, "BOOTSTRAP_ADMIN", "zonal_admin", "Demo Administrator",
    )
    if officer is None and admin is None:
        return
    if officer is not None and admin is not None and officer.officer_id == admin.officer_id:
        raise ValueError("Bootstrap officer and administrator IDs must differ")

    with Session(database_engine) as session:
        for account in (officer, admin):
            if account is None or session.get(Officer, account.officer_id) is not None:
                continue
            if account.role == "zonal_admin" and session.scalar(
                select(Officer.officer_id).where(Officer.role == "zonal_admin").limit(1)
            ) is not None:
                continue
            session.add(
                Officer(
                    officer_id=account.officer_id,
                    name=account.name,
                    role=account.role,
                    zone=account.zone,
                    password_hash=security.pwd.hash(account.password),
                    must_change_password=True,
                )
            )
            audit.record_audit(
                session,
                who=account.officer_id,
                action="account.bootstrap",
                object_id=account.officer_id,
                ip="127.0.0.1",
            )
        session.commit()


if __name__ == "__main__":
    bootstrap_accounts()
