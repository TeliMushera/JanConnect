
from fastapi import APIRouter, Body, Depends, HTTPException, Request, status
from fastapi.responses import Response
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.role import Role
from app.models.user import User
from app.schemas.auth import RegisterRequest
from app.services.login_limit import enforce_login_rate_limit
from app.core.security import (
    hash_password,
    verify_password,
    create_access_token,
    decode_access_token,
)


router = APIRouter(prefix="/auth", tags=["Authentication"])


DEFAULT_ROLES = [
    ("Admin", "Platform administrator"),
    ("Campaign Manager", "Manages awareness campaigns"),
    ("Communication Team", "Creates and communicates public messages"),
]
PUBLIC_REGISTRATION_ROLES = {"campaign manager", "communication team"}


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


        requested_role_name = str(payload.role).strip()
        if requested_role_name.lower() not in PUBLIC_REGISTRATION_ROLES:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="This role cannot be assigned through public registration.",
            )

        requested_role = (
            db.query(Role)
            .filter(Role.name.ilike(requested_role_name))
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



bearer_scheme = HTTPBearer(auto_error=False)


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    if credentials is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    payload = decode_access_token(credentials.credentials)

    try:
        user_id = int(payload["sub"])
    except (KeyError, TypeError, ValueError) as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication token.",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc

    user = db.query(User).filter(User.id == user_id).first()

    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User no longer exists.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    token_version = payload.get("ver", 0)
    if not isinstance(token_version, int) or token_version != user.token_version:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="This authentication token has been revoked.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Your account is inactive.",
        )

    return user



def require_role(*allowed_roles: str):
    def role_checker(
        current_user: User = Depends(get_current_user),
    ) -> User:
        user_role = current_user.role.name.strip().lower()
        permitted_roles = {
            role.strip().lower() for role in allowed_roles
        }

        if user_role not in permitted_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You do not have permission to access this resource.",
            )

        return current_user

    return role_checker


@router.post("/login")
def login_user(
    request: Request,
    email: str = Body(..., embed=True),
    password: str = Body(..., embed=True),
    db: Session = Depends(get_db),
):
    client_id = request.client.host if request.client else "unknown"
    enforce_login_rate_limit(client_id)
    normalized_email = email.strip().lower()

    user = db.query(User).filter(User.email == normalized_email).first()

    if user is None or not verify_password(password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email address or password.",
        )

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Your account is inactive.",
        )

    access_token = create_access_token(user.id, user.token_version)

    return {
        "access_token": access_token,
        "token_type": "bearer",
        "user": {
            "user_id": user.id,
            "name": user.name,
            "email": user.email,
            "role": user.role.name,
        },
    }


@router.get("/me")
def get_my_profile(
    current_user: User = Depends(get_current_user),
):
    return {
        "user_id": current_user.id,
        "name": current_user.name,
        "email": current_user.email,
        "phone": current_user.phone,
        "organization_name": current_user.organization_name,
        "role": current_user.role.name,
        "is_active": current_user.is_active,
    }


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout_user(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    current_user.token_version += 1
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
