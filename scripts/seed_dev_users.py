"""Create or verify local development RBAC user accounts (ADMIN, FIELD_WORKER, CITIZEN).

Intended strictly for local development and prototype evaluation.
Change passwords or disable accounts before any public deployment.
"""

import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1] / "backend"
sys.path.insert(0, str(BACKEND_DIR))

from sqlalchemy import select  # noqa: E402

from app.core.security import UserRole, hash_password  # noqa: E402
from app.db.session import SessionLocal  # noqa: E402
from app.models.user import User  # noqa: E402

DEV_ACCOUNTS = [
    ("admin@floodlens.local", "PCMC Command Admin (Dev)", "FloodLensAdmin!2026", UserRole.ADMIN.value),
    ("inspector@floodlens.local", "Wakad Field Inspector (Dev)", "FloodLensField!2026", UserRole.FIELD_WORKER.value),
    ("citizen@floodlens.local", "Wakad Citizen User (Dev)", "FloodLensCitizen!2026", UserRole.CITIZEN.value),
]


def main() -> None:
    with SessionLocal() as db:
        for email, full_name, password, role in DEV_ACCOUNTS:
            existing = db.scalar(select(User).where(User.email == email))
            if existing is None:
                user = User(
                    email=email,
                    full_name=full_name,
                    password_hash=hash_password(password),
                    role=role,
                    is_active=True,
                )
                db.add(user)
                print(f"Created {role}: {email}")
            else:
                print(f"Exists  {existing.role}: {email}")
        db.commit()


if __name__ == "__main__":
    main()
