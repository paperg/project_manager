from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from jose import JWTError, jwt
from starlette.requests import Request

from app.core.config import settings
from app.db.mongodb import get_database
from app.schemas.common import UserRole
from app.schemas.user import UserPublic

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login")


async def get_current_user(token: str = Depends(oauth2_scheme)) -> UserPublic:
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = jwt.decode(
            token, settings.jwt_secret_key, algorithms=[settings.jwt_algorithm]
        )
        user_id: str | None = payload.get("sub")
        if user_id is None:
            raise credentials_exception
    except JWTError as exc:
        raise credentials_exception from exc

    db = get_database()
    user_doc = await db.users.find_one({"_id": user_id})
    if not user_doc:
        raise credentials_exception
    raw_role = user_doc["role"]
    try:
        role = UserRole(raw_role) if not isinstance(raw_role, UserRole) else raw_role
    except ValueError:
        role = UserRole.USER
    # DB role may lag behind project assignment; treat project managers like login() does.
    if role == UserRole.USER and await db.projects.find_one(
        {"$or": [{"manager_id": user_doc["_id"]}, {"manager_ids": user_doc["_id"]}]}
    ):
        role = UserRole.PROJECT_MANAGER
    return UserPublic(
        id=user_doc["_id"],
        username=user_doc["username"],
        full_name=user_doc["full_name"],
        role=role,
        total_score=user_doc.get("total_score", 0),
    )


async def try_user_from_request(request: Request) -> UserPublic | None:
    """Resolve current user from Bearer token without raising (for HTTP audit middleware)."""
    auth = request.headers.get("Authorization") or ""
    if not auth.startswith("Bearer "):
        return None
    token = auth[7:].strip()
    if not token:
        return None
    try:
        payload = jwt.decode(token, settings.jwt_secret_key, algorithms=[settings.jwt_algorithm])
        user_id: str | None = payload.get("sub")
        if user_id is None:
            return None
    except JWTError:
        return None

    db = get_database()
    user_doc = await db.users.find_one({"_id": user_id})
    if not user_doc:
        return None
    raw_role = user_doc["role"]
    try:
        role = UserRole(raw_role) if not isinstance(raw_role, UserRole) else raw_role
    except ValueError:
        role = UserRole.USER
    if role == UserRole.USER and await db.projects.find_one(
        {"$or": [{"manager_id": user_doc["_id"]}, {"manager_ids": user_doc["_id"]}]}
    ):
        role = UserRole.PROJECT_MANAGER
    return UserPublic(
        id=user_doc["_id"],
        username=user_doc["username"],
        full_name=user_doc["full_name"],
        role=role,
        total_score=user_doc.get("total_score", 0),
    )


def require_admin(user: UserPublic = Depends(get_current_user)) -> UserPublic:
    if user.role != UserRole.ADMIN:
        raise HTTPException(status_code=403, detail="Admin permission required")
    return user


def require_project_manager_only(user: UserPublic = Depends(get_current_user)) -> UserPublic:
    if user.role != UserRole.PROJECT_MANAGER:
        raise HTTPException(status_code=403, detail="Project manager only")
    return user


async def require_admin_or_project_manager(user: UserPublic = Depends(get_current_user)) -> UserPublic:
    if user.role in [UserRole.ADMIN, UserRole.PROJECT_MANAGER]:
        return user

    # Backward-compatible permission check: users who are configured as a
    # project manager in project data should also have manager-level access.
    db = get_database()
    managed_project = await db.projects.find_one(
        {"$or": [{"manager_id": user.id}, {"manager_ids": user.id}]}
    )
    if managed_project:
        return user

    raise HTTPException(status_code=403, detail="Admin or project manager permission required")


def enforce_data_deletes_allowed() -> None:
    """Block destructive deletes when disabled (e.g. production policy)."""
    if not settings.allow_data_deletes:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Deleting records is disabled in this environment. Only create and update are allowed.",
        )
