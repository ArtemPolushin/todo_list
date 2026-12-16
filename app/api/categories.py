from fastapi import APIRouter, HTTPException, Response, status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from app.api.deps import CurrentUserDep, DbDep
from app.models.category import Category
from app.schemas.category import CategoryCreate, CategoryRead, CategoryUpdate

router = APIRouter(prefix="/categories", tags=["Categories"])


@router.post("", response_model=CategoryRead, status_code=status.HTTP_201_CREATED)
async def create_category(
    payload: CategoryCreate, current_user: CurrentUserDep, db: DbDep
) -> Category:
    """Create a new category for the current user."""
    name = payload.name.strip()
    result = await db.execute(
        select(Category).where(
            Category.user_id == current_user.id, func.lower(Category.name) == name.lower()
        )
    )
    if result.scalar_one_or_none():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="Category with this name already exists"
        )

    category = Category(name=name, user_id=current_user.id)
    db.add(category)
    await db.commit()
    await db.refresh(category)
    return category


@router.get("", response_model=list[CategoryRead])
async def list_categories(current_user: CurrentUserDep, db: DbDep) -> list[Category]:
    """List all categories of the current user."""
    result = await db.execute(
        select(Category).where(Category.user_id == current_user.id).order_by(Category.name.asc())
    )
    return list(result.scalars().all())


@router.get("/{category_id}", response_model=CategoryRead)
async def get_category(category_id: int, current_user: CurrentUserDep, db: DbDep) -> Category:
    """Get a single category by ID."""
    result = await db.execute(
        select(Category).where(Category.id == category_id, Category.user_id == current_user.id)
    )
    category = result.scalar_one_or_none()
    if not category:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Category not found")
    return category


@router.put("/{category_id}", response_model=CategoryRead)
async def update_category(
    category_id: int,
    payload: CategoryUpdate,
    current_user: CurrentUserDep,
    db: DbDep,
) -> Category:
    """Update a category name."""
    result = await db.execute(
        select(Category).where(Category.id == category_id, Category.user_id == current_user.id)
    )
    category = result.scalar_one_or_none()
    if not category:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Category not found")

    name = payload.name.strip()
    dup = await db.execute(
        select(Category).where(
            Category.user_id == current_user.id,
            func.lower(Category.name) == name.lower(),
            Category.id != category_id,
        )
    )
    if dup.scalar_one_or_none():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="Category with this name already exists"
        )

    category.name = name
    db.add(category)
    try:
        await db.commit()
    except IntegrityError:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="Category with this name already exists"
        )
    await db.refresh(category)
    return category


@router.delete("/{category_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_category(category_id: int, current_user: CurrentUserDep, db: DbDep) -> Response:
    """Delete a category. Tasks in it will have category_id set to NULL."""
    result = await db.execute(
        select(Category).where(Category.id == category_id, Category.user_id == current_user.id)
    )
    category = result.scalar_one_or_none()
    if not category:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Category not found")

    await db.delete(category)
    await db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
