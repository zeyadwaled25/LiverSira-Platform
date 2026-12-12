"""Provision a SYSTEM_ADMIN account out of band (baseline §1.3: never publicly registrable).

    LIVERSIRA_DATABASE_URL=... python -m liversira_api.identity.provision_admin --email admin@example.com \\
        --name "Platform admin"

The password is read from ``LIVERSIRA_ADMIN_PASSWORD`` or asked for; it is never printed. An existing
account with that e-mail is promoted (its sessions end); otherwise a new one is created. Each run is
written to the audit trail.
"""

import argparse
import getpass
import os
import sys

from sqlalchemy import func, select

from liversira_api import audit
from liversira_api.db import Database
from liversira_api.models import User
from liversira_api.policies import ACTIVE, SYSTEM_ADMIN
from liversira_api.schemas import RegisterRequest
from liversira_api.security import hash_password


def provision(db, email: str, name: str, password: str) -> tuple[User, bool]:
    """Create or promote the admin. Returns (user, created)."""
    RegisterRequest(email=email, full_name=name, password=password)  # the same rules as sign-up
    email = email.lower()
    user = db.scalar(select(User).where(func.lower(User.email) == email))
    created = user is None
    if created:
        user = User(email=email, full_name=name, password_hash=hash_password(password), primary_role=SYSTEM_ADMIN,
                    account_status=ACTIVE, token_version=0)
        db.add(user)
        db.flush()
    else:
        before = user.primary_role
        user.primary_role, user.account_status = SYSTEM_ADMIN, ACTIVE
        user.password_hash = hash_password(password)
        user.token_version += 1
    audit.record(db, "admin.provision", actor=None, target_type="user", target_id=user.id,
                 details={"created": created, "previous_role": None if created else before, "via": "cli"})
    db.commit()
    return user, created


def ensure_admin(database_url: str, email: str, name: str, password: str) -> str:
    """At start-up (Space secrets LIVERSIRA_BOOTSTRAP_ADMIN_EMAIL and _PASSWORD): create the admin once.

    Unlike ``provision`` it never changes an existing account: an admin that already exists keeps the
    password it has now (changing the secret later does nothing), and an existing doctor or patient
    account with that e-mail is not promoted. Returns what happened, for the log (never the password).
    """
    database = Database(database_url)
    with database.sessions() as db:
        user = db.scalar(select(User).where(func.lower(User.email) == email.lower()))
        if user is not None:
            return ("admin exists" if user.primary_role == SYSTEM_ADMIN
                    else f"not created: {email} is already a {user.primary_role} account")
        try:
            user, _ = provision(db, email, name, password)
        except ValueError as exc:
            return f"not created: {exc}"
    return f"created SYSTEM_ADMIN account {user.id} ({user.email})"


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--email", required=True)
    parser.add_argument("--name", default="System administrator")
    args = parser.parse_args(argv)
    password = os.environ.get("LIVERSIRA_ADMIN_PASSWORD") or getpass.getpass(f"Password for {args.email}: ")
    database = Database(os.environ.get("LIVERSIRA_DATABASE_URL", "sqlite:///./liversira.db"))
    with database.sessions() as db:
        try:
            user, created = provision(db, args.email, args.name, password)
        except ValueError as exc:
            sys.exit(f"Not provisioned: {exc}")
    print(f"{'Created' if created else 'Promoted'} SYSTEM_ADMIN account {user.id} ({user.email})")


if __name__ == "__main__":
    main()
