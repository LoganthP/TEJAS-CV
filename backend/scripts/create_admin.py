"""Create an admin account (or reset an existing account's password and make it admin) from the
command line: the recovery path when nobody can log in. Needs access to the server's disk.

    python scripts/create_admin.py --username cmdr.admin
"""
from __future__ import annotations

import argparse
import getpass

from _common import init


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--username", required=True)
    ap.add_argument("--display-name", default="")
    ap.add_argument("--existing-only", action="store_true",
                    help="Fail if the user does not already exist (never create a duplicate admin)")
    a = ap.parse_args()
    init()
    from sqlalchemy.engine import make_url
    from app.auth.security import USERNAME_RE, hash_password, password_problem, verify_password
    from app.config import settings
    from app.core.actor import acting_as
    from app.core.ledger import append_block
    from app.database import AuthSession, SessionLocal, User, engine
    parsed = make_url(settings.db_url)
    target = f"{engine.dialect.name} ({parsed.host or 'local file'}/{parsed.database or ''})"
    print(f"[i] Target database: {target}")
    if engine.dialect.name == "postgresql" and not settings.platform_private_key:
        print("[x] TEJAS_PLATFORM_PRIVATE_KEY is required when writing to PostgreSQL.")
        print("    Running without it would sign the ADMIN_CLI audit block with a new local key")
        print("    and break production audit ledger verification.")
        return 1
    if not USERNAME_RE.match(a.username):
        print("[x] username: 3-32 characters, letters, digits, dot, dash or underscore")
        return 1
    with SessionLocal() as s:
        existing = s.query(User).filter(User.username.ilike(a.username)).first()
        if a.existing_only and existing is None:
            print(f"[x] Account '{a.username}' does not exist in {target}. Aborting (--existing-only).")
            return 1
        if existing:
            print(f"[i] Found existing account: username={existing.username}, role={existing.role}, "
                  f"status={existing.status}, disabled={existing.disabled}, "
                  f"failed_logins={existing.failed_logins}, locked_until={existing.locked_until}")
    pw = getpass.getpass("New password: ")
    if pw != getpass.getpass("Repeat password: "):
        print("[x] passwords differ")
        return 1
    problem = password_problem(pw, a.username)
    if problem:
        print(f"[x] {problem}")
        return 1
    with SessionLocal() as s:
        u = s.query(User).filter(User.username.ilike(a.username)).first()
        if u:
            u.password_hash = hash_password(pw)
            u.role = "admin"
            u.status = "active"
            u.disabled = False
            u.failed_logins = 0
            u.locked_until = None
            revoked_count = s.query(AuthSession).filter_by(user_id=u.id, revoked=False).update({"revoked": True})
            action = "reset to admin"
        else:
            u = User(username=a.username, display_name=a.display_name or a.username, role="admin", status="active",
                     password_hash=hash_password(pw), created_by="cli")
            s.add(u)
            revoked_count = 0
            action = "created"
        s.commit()
        s.refresh(u)
        if not verify_password(pw, u.password_hash):
            print("[x] Post-commit password verification failed.")
            return 1
        with acting_as("local:cli"):
            append_block(s, "ADMIN_CLI", u.id, {
                "user_id": u.id,
                "username": u.username,
                "action": action,
                "revoked_sessions": revoked_count,
            })
    print(f"[+] Admin '{u.username}' {action} (revoked {revoked_count} prior session(s)).")
    print("[+] Password hash verified and ADMIN_CLI audit block recorded. Log in at the web UI.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
