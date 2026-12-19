"""Authentication, RBAC user management, and audit log API endpoints."""

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.core.security import (
    UserRole,
    create_access_token,
    get_current_user,
    hash_password,
    require_roles,
    verify_password,
)
from app.db.session import get_db
from app.models.audit_log import AuditLog
from app.models.user import User
from app.schemas.auth import (
    AuditLogOut,
    TokenResponse,
    UserLogin,
    UserOut,
    UserRegister,
    UserRoleUpdate,
)
from app.services.audit_service import record_audit_log

router = APIRouter(tags=["Authentication & Admin"])


@router.post("/auth/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
def register_citizen(payload: UserRegister, db: Session = Depends(get_db)) -> TokenResponse:
    """Register a new CITIZEN account with Argon2id password hashing."""
    normalized_email = payload.email.strip().lower()
    existing = db.scalar(select(User).where(User.email == normalized_email))
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        )

    user = User(
        email=normalized_email,
        full_name=payload.full_name.strip(),
        password_hash=hash_password(payload.password),
        role=UserRole.CITIZEN.value,
        is_active=True,
    )
    db.add(user)
    db.flush()

    record_audit_log(
        db,
        action="USER_REGISTER",
        entity_type="user",
        entity_id=str(user.id),
        actor=user,
        details={"role": user.role},
    )
    db.commit()
    db.refresh(user)

    token = create_access_token(user)
    return TokenResponse(access_token=token, user=UserOut.model_validate(user))


@router.post("/auth/login", response_model=TokenResponse)
def login(payload: UserLogin, db: Session = Depends(get_db)) -> TokenResponse:
    """Authenticate with email and password and receive a JWT bearer token."""
    normalized_email = payload.email.strip().lower()
    user = db.scalar(select(User).where(User.email == normalized_email))
    if user is None or not verify_password(payload.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User account is disabled.",
        )

    token = create_access_token(user)
    return TokenResponse(access_token=token, user=UserOut.model_validate(user))


@router.get("/auth/me", response_model=UserOut)
def get_me(current_user: User = Depends(get_current_user)) -> UserOut:
    """Return the currently authenticated user profile."""
    return UserOut.model_validate(current_user)


@router.get("/auth/users", response_model=list[UserOut])
def list_users(
    _admin: User = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> list[UserOut]:
    """List all registered users (ADMIN only)."""
    rows = db.scalars(select(User).order_by(desc(User.created_at))).all()
    return [UserOut.model_validate(u) for u in rows]


@router.get("/auth/workers", response_model=list[UserOut])
def list_field_workers(
    _actor: User = Depends(require_roles(UserRole.ADMIN, UserRole.FIELD_WORKER)),
    db: Session = Depends(get_db),
) -> list[UserOut]:
    """List active FIELD_WORKER and ADMIN accounts for inspection assignment."""
    rows = db.scalars(
        select(User)
        .where(User.role.in_([UserRole.FIELD_WORKER.value, UserRole.ADMIN.value]), User.is_active.is_(True))
        .order_by(User.full_name)
    ).all()
    return [UserOut.model_validate(u) for u in rows]


@router.patch("/auth/users/{user_id}/role", response_model=UserOut)
def update_user_role(
    user_id: UUID,
    payload: UserRoleUpdate,
    admin: User = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> UserOut:
    """Update a user's RBAC role or active flag (ADMIN only)."""
    target = db.get(User, user_id)
    if target is None:
        raise HTTPException(status_code=404, detail="User not found")

    prev_role = target.role
    target.role = payload.role.value
    if payload.is_active is not None:
        target.is_active = payload.is_active

    record_audit_log(
        db,
        action="USER_ROLE_UPDATE",
        entity_type="user",
        entity_id=str(target.id),
        actor=admin,
        details={
            "previous_role": prev_role,
            "new_role": target.role,
            "is_active": target.is_active,
        },
    )
    db.commit()
    db.refresh(target)
    return UserOut.model_validate(target)


@router.get("/audit-logs", response_model=list[AuditLogOut])
def list_audit_logs(
    limit: int = Query(default=100, ge=1, le=500),
    _admin: User = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> list[AuditLogOut]:
    """Review recent system audit logs (ADMIN only)."""
    rows = db.scalars(select(AuditLog).order_by(desc(AuditLog.created_at)).limit(limit)).all()
    return [AuditLogOut.model_validate(row) for row in rows]
