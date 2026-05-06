from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, status

from app.api.deps import (
    enforce_data_deletes_allowed,
    get_current_user,
    require_admin,
    require_admin_or_project_manager,
)
from app.core.config import settings
from app.core.security import create_access_token, get_password_hash, verify_password
from app.db.mongodb import get_database
from app.schemas.auth import (
    ChangePasswordByCredentialRequest,
    LoginRequest,
    RegisterRequest,
    ResetPasswordRequest,
    TokenResponse,
    UpdateUserNameRequest,
)
from app.schemas.common import UserRole
from app.schemas.user import UserPublic
from app.services.audit_log import record_audit_log

router = APIRouter(prefix="/auth", tags=["auth"])

_USER_LIST_LIMIT = 5000


def _user_public_from_doc(user: dict) -> UserPublic:
    """Build UserPublic from Mongo user doc; tolerate bad role values."""
    raw_role = user.get("role", UserRole.USER)
    try:
        role = UserRole(raw_role) if not isinstance(raw_role, UserRole) else raw_role
    except ValueError:
        role = UserRole.USER
    return UserPublic(
        id=user["_id"],
        username=str(user.get("username", "")),
        full_name=str(user.get("full_name") or user.get("username") or ""),
        role=role,
        total_score=float(user.get("total_score") or 0),
    )


@router.post("/login", response_model=TokenResponse)
async def login(payload: LoginRequest) -> TokenResponse:
    db = get_database()
    user_doc = await db.users.find_one({"username": payload.username})
    if not user_doc or not verify_password(payload.password, user_doc["hashed_password"]):
        await record_audit_log(
            None,
            "auth.login.failed",
            f"Login failed for username={payload.username}",
            resource_type="auth",
            resource_id=payload.username,
        )
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid username or password")

    effective_role = user_doc["role"]
    if effective_role != UserRole.ADMIN:
        managed_project = await db.projects.find_one(
            {"$or": [{"manager_id": user_doc["_id"]}, {"manager_ids": user_doc["_id"]}]}
        )
        if managed_project:
            effective_role = UserRole.PROJECT_MANAGER
            if user_doc["role"] != UserRole.PROJECT_MANAGER:
                await db.users.update_one(
                    {"_id": user_doc["_id"]}, {"$set": {"role": UserRole.PROJECT_MANAGER}}
                )
                user_doc["role"] = UserRole.PROJECT_MANAGER

    access_token = create_access_token(
        subject=user_doc["_id"],
        expires_delta=timedelta(minutes=settings.jwt_expire_minutes),
    )
    actor = UserPublic(
        id=user_doc["_id"],
        username=user_doc["username"],
        full_name=user_doc["full_name"],
        role=effective_role,
        total_score=user_doc.get("total_score", 0),
    )
    await record_audit_log(
        actor,
        "auth.login",
        f"User logged in role={effective_role}",
        resource_type="auth",
        resource_id=actor.id,
    )
    return TokenResponse(
        access_token=access_token,
        user=actor,
    )


@router.post("/register", response_model=UserPublic)
async def register(payload: RegisterRequest) -> UserPublic:
    db = get_database()
    exists = await db.users.find_one({"username": payload.username})
    if exists:
        raise HTTPException(status_code=400, detail="Username already exists")

    now = datetime.now(timezone.utc)
    user_doc = {
        "_id": f"u_{int(now.timestamp() * 1000)}",
        "username": payload.username,
        "full_name": (payload.full_name or payload.username).strip(),
        "role": UserRole.USER,
        "hashed_password": get_password_hash(payload.password),
        "total_score": 0,
    }
    await db.users.insert_one(user_doc)
    created = _user_public_from_doc(user_doc)
    await record_audit_log(
        created,
        "auth.register",
        f"User registered username={created.username}",
        resource_type="user",
        resource_id=created.id,
    )
    return created


@router.get("/users", response_model=list[UserPublic])
async def list_users(_: UserPublic = Depends(require_admin_or_project_manager)) -> list[UserPublic]:
    db = get_database()
    users = await db.users.find({}).sort("username", 1).to_list(length=_USER_LIST_LIMIT)
    return [_user_public_from_doc(u) for u in users]


@router.get("/admin/registry-users", response_model=list[UserPublic])
async def list_all_registered_users_for_admin(_: UserPublic = Depends(require_admin)) -> list[UserPublic]:
    """Every registered account (any role), for admin pickers such as project manager."""
    db = get_database()
    docs = await db.users.find({}).sort("full_name", 1).to_list(length=_USER_LIST_LIMIT)
    return [_user_public_from_doc(u) for u in docs]


@router.delete("/users/{user_id}")
async def delete_user(user_id: str, current_user: UserPublic = Depends(require_admin)) -> dict:
    enforce_data_deletes_allowed()
    if user_id == current_user.id:
        raise HTTPException(status_code=400, detail="Cannot delete current admin account")
    db = get_database()
    target = await db.users.find_one({"_id": user_id})
    if not target:
        raise HTTPException(status_code=404, detail="User not found")
    await db.tasks.delete_many({"owner_id": user_id})
    result = await db.users.delete_one({"_id": user_id})
    if result.deleted_count == 0:
        raise HTTPException(status_code=404, detail="User not found")
    await record_audit_log(
        current_user,
        "user.delete",
        f"Deleted user user_id={user_id}",
        resource_type="user",
        resource_id=user_id,
    )
    return {"message": "User deleted"}


@router.put("/users/{user_id}/password")
async def reset_user_password(
    user_id: str, payload: ResetPasswordRequest, admin: UserPublic = Depends(require_admin)
) -> dict:
    db = get_database()
    result = await db.users.update_one(
        {"_id": user_id}, {"$set": {"hashed_password": get_password_hash(payload.password)}}
    )
    if result.matched_count == 0:
        raise HTTPException(status_code=404, detail="User not found")
    await record_audit_log(
        admin,
        "user.password.reset",
        f"Admin reset password for user_id={user_id}",
        resource_type="user",
        resource_id=user_id,
    )
    return {"message": "Password updated"}


@router.put("/users/{user_id}/name")
async def update_user_name(
    user_id: str, payload: UpdateUserNameRequest, admin: UserPublic = Depends(require_admin)
) -> dict:
    db = get_database()
    user_doc = await db.users.find_one({"_id": user_id})
    if not user_doc:
        raise HTTPException(status_code=404, detail="User not found")
    new_name = payload.full_name.strip()
    old_name = str(user_doc.get("full_name") or user_doc.get("username") or "")
    await db.users.update_one(
        {"_id": user_id}, {"$set": {"full_name": new_name}}
    )
    # Keep denormalized display fields in sync for other pages.
    await db.tasks.update_many({"owner_id": user_id}, {"$set": {"owner_name": new_name}})
    await db.projects.update_many(
        {"manager_id": user_id},
        {"$set": {"manager_name": new_name}},
    )
    if old_name != new_name:
        await db.projects.update_many(
            {"manager_ids": user_id},
            {"$set": {"manager_names.$[name]": new_name}},
            array_filters=[{"name": old_name}],
        )
    if old_name != new_name:
        await db.projects.update_many(
            {"member_ids": user_id},
            {"$set": {"member_names.$[name]": new_name}},
            array_filters=[{"name": old_name}],
        )
        await db.audit_logs.update_many(
            {"actor_id": user_id},
            {"$set": {"actor_full_name": new_name}},
        )
    await record_audit_log(
        admin,
        "user.name.update",
        f"Admin updated full_name for user_id={user_id} old={old_name} new={new_name}",
        resource_type="user",
        resource_id=user_id,
    )
    return {"message": "Name updated"}


@router.put("/me/password")
async def update_my_password(
    payload: ResetPasswordRequest, user: UserPublic = Depends(get_current_user)
) -> dict:
    db = get_database()
    await db.users.update_one(
        {"_id": user.id}, {"$set": {"hashed_password": get_password_hash(payload.password)}}
    )
    await record_audit_log(
        user,
        "auth.password.update",
        "Updated own password",
        resource_type="user",
        resource_id=user.id,
    )
    return {"message": "Password updated"}


@router.put("/password/by-credential")
async def update_password_by_credential(payload: ChangePasswordByCredentialRequest) -> dict:
    db = get_database()
    user_doc = await db.users.find_one({"username": payload.username})
    if not user_doc:
        raise HTTPException(status_code=404, detail="User not found")
    if not verify_password(payload.old_password, user_doc["hashed_password"]):
        await record_audit_log(
            None,
            "auth.password.update.failed",
            f"Password update failed for username={payload.username}",
            resource_type="user",
            resource_id=payload.username,
        )
        raise HTTPException(status_code=400, detail="Old password is incorrect")
    await db.users.update_one(
        {"_id": user_doc["_id"]}, {"$set": {"hashed_password": get_password_hash(payload.new_password)}}
    )
    actor = _user_public_from_doc(user_doc)
    await record_audit_log(
        actor,
        "auth.password.update",
        "Updated password by credential",
        resource_type="user",
        resource_id=actor.id,
    )
    return {"message": "Password updated"}
