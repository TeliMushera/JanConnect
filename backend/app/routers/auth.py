
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.role import Role
from app.models.user import User
from app.schemas.auth import RegisterRequest
from app.core.security import hash_password


router = APIRouter(prefix="/auth", tags=["Authentication"])


DEFAULT_ROLES = [
    ("Admin", "Platform administrator"),
    ("Campaign Manager", "Manages awareness campaigns"),
    ("Communication Team", "Creates and communicates public messages"),
]


def seed_default_roles(db: Session) -> None:
    """Create the default roles if they do not already exist."""
    for role_name, description in DEFAULT_ROLES:
        existing_role = (
            db.query(Role)
            .filter(Role.name == role_name)
            .first()
        )

        if existing_role is None:
            db.add(Role(name=role_name, description=description))

    db.commit()


@router.post("/register", status_code=status.HTTP_201_CREATED)
def register_user(
    payload: RegisterRequest,
    db: Session = Depends(get_db),
):
    try:
        # Ensure the three default roles exist.
        seed_default_roles(db)

        # Prevent duplicate email registrations.
        normalized_email = str(payload.email).strip().lower()

        existing_user = (
            db.query(User)
            .filter(User.email == normalized_email)
            .first()
        )

        if existing_user:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Email already exists.",
            )

        # Only allow the predefined roles.
        requested_role = (
            db.query(Role)
            .filter(Role.name == payload.role)
            .first()
        )

        if requested_role is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid role selected.",
            )

        # Hash the password before storing it.
        user = User(
            name=payload.name,
            email=normalized_email,
            phone=payload.phone,
            organization_name=payload.organization_name,
            password_hash=hash_password(payload.password),
            role_id=requested_role.id,
        )

        db.add(user)
        db.commit()
        db.refresh(user)

        return {
            "message": "Registration successful.",
            "user_id": user.id,
            "name": user.name,
            "email": user.email,
            "role": requested_role.name,
        }

    except HTTPException:
        db.rollback()
        raise

    except Exception:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Registration failed due to a server error.",
        )



from fastapi.security import OAuth2PasswordBearer
from fastapi import Body
from app.core.security import verify_password

@router.post("/login")
def login_user(
    email: str = Body(...),
    password: str = Body(...),
    db: Session = Depends(get_db),
):
    normalized_email = email.strip().lower()

    user = db.query(User).filter(User.email == normalized_email).first()

    if user is None or not verify_password(password, user.password_hash):
        raise HTTPException(
            status_code=401,
            detail="Invalid email address or password.",
        )

    if not user.is_active:
        raise HTTPException(
            status_code=403,
            detail="Your account is inactive.",
        )

    return {
        "message": "Login successful.",
        "user_id": user.id,
        "name": user.name,
        "email": user.email,
        "role": user.role.name,
    }
