"""Admin-only user management (account administration, not auth flows)."""
from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import RequireAdmin
from app.core.database import get_db
from app.core.exceptions import ConflictError, NotFoundError
from app.core.responses import paginated
from app.core.security import hash_password
from app.models.enums import UserRole
from app.repositories import UserRepository
from app.schemas.user import UserCreate, UserRead, UserUpdate
from app.utils.pagination import Pagination, parse_pagination

router = APIRouter(prefix="/users", tags=["users"], dependencies=[Depends(RequireAdmin)])


@router.get("")
async def list_users(
    pagination: Pagination = Depends(parse_pagination),
    session: AsyncSession = Depends(get_db),
) -> dict:
    items, total = await UserRepository(session).list(
        offset=pagination.offset, limit=pagination.page_size
    )
    data = [UserRead.model_validate(u).model_dump(mode="json") for u in items]
    return paginated(
        data, page=pagination.page, page_size=pagination.page_size, total_items=total
    )


@router.post("", status_code=201)
async def create_user(
    payload: UserCreate, session: AsyncSession = Depends(get_db)
) -> dict:
    """Admin creates an account (can assign any role); password is hashed."""
    repo = UserRepository(session)
    if await repo.get_by_email(payload.email):
        raise ConflictError("An account with this email already exists")
    user = await repo.create(
        email=payload.email.lower().strip(),
        password_hash=hash_password(payload.password),
        full_name=payload.full_name.strip(),
        role=payload.role,
    )
    await repo.commit()
    return {"success": True, "data": UserRead.model_validate(user).model_dump(mode="json")}


@router.patch("/{user_id}")
async def update_user(
    user_id: int, payload: UserUpdate, session: AsyncSession = Depends(get_db)
) -> dict:
    repo = UserRepository(session)
    user = await repo.get(user_id)
    if user is None:
        raise NotFoundError(f"User {user_id} not found")
    updates = payload.model_dump(exclude_unset=True)
    if updates.get("role") is not None and updates["role"] != UserRole.ADMIN:
        _, admin_count = await repo.list(filters={"role": UserRole.ADMIN}, limit=1)
        if user.role == UserRole.ADMIN and admin_count <= 1:
            raise ConflictError("Cannot demote the last remaining admin")
    user = await repo.update(user, **updates)
    await repo.commit()
    return {"success": True, "data": UserRead.model_validate(user).model_dump(mode="json")}
