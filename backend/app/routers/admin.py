
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.role import Role
from app.models.user import User
from app.routers.auth import require_role


router = APIRouter(
    prefix="/api/admin",
    tags=["Admin User Management"],
    dependencies=[Depends(require_role("Admin"))],
)


class ChangeRoleRequest(BaseModel):
    role: str = Field(min_length=1, max_length=50)


def get_user_or_404(user_id: int, db: Session) -> User:
    user = db.query(User).filter(User.id == user_id).first()

    if user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found.",
        )

    return user


def serialize_user(user: User) -> dict:
    return {
        "user_id": user.id,
        "name": user.name,
        "email": user.email,
        "phone": user.phone,
        "organization_name": user.organization_name,
        "role": user.role.name,
        "is_active": user.is_active,
        "created_at": user.created_at,
    }


@router.get("/users")
def list_users(db: Session = Depends(get_db)):
    users = db.query(User).order_by(User.id.desc()).all()
    return [serialize_user(user) for user in users]


@router.patch("/users/{user_id}/role")
def change_user_role(
    user_id: int,
    payload: ChangeRoleRequest,
    db: Session = Depends(get_db),
):
    user = get_user_or_404(user_id, db)
    requested_role_name = payload.role.strip()

    role = (
        db.query(Role)
        .filter(Role.name.ilike(requested_role_name))
        .first()
    )

    if role is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid role. Choose one of the existing roles.",
        )

    user.role_id = role.id
    db.commit()
    db.refresh(user)

    return {
        "message": "User role updated successfully.",
        "user": serialize_user(user),
    }


@router.patch("/users/{user_id}/status")
def change_user_status(
    user_id: int,
    is_active: bool,
    db: Session = Depends(get_db),
):
    user = get_user_or_404(user_id, db)

    user.is_active = is_active
    db.commit()
    db.refresh(user)

    return {
        "message": (
            "User activated successfully."
            if is_active
            else "User deactivated successfully."
        ),
        "user": serialize_user(user),
    }
