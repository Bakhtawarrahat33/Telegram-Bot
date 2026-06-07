from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import Optional
from ...database.queries import get_all_categories_with_keywords
from ...database.client import supabase

router = APIRouter()


class CategoryCreate(BaseModel):
    name: str
    is_active: bool = True


class CategoryUpdate(BaseModel):
    name: Optional[str] = None
    is_active: Optional[bool] = None


@router.get("/")
def list_categories():
    return get_all_categories_with_keywords()


@router.post("/")
def create_category(body: CategoryCreate):
    try:
        resp = supabase.table("categories").insert(body.dict()).execute()
        return resp.data[0]
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.put("/{category_id}")
def update_category(category_id: int, body: CategoryUpdate):
    try:
        update_data = {k: v for k, v in body.dict().items() if v is not None}
        if not update_data:
            raise HTTPException(status_code=400, detail="No fields to update")
        resp = supabase.table("categories").update(update_data).eq("id", category_id).execute()
        if not resp.data:
            raise HTTPException(status_code=404, detail="Category not found")
        return resp.data[0]
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.delete("/{category_id}")
def delete_category(category_id: int):
    try:
        resp = supabase.table("categories").delete().eq("id", category_id).execute()
        if not resp.data:
            raise HTTPException(status_code=404, detail="Category not found")
        return {"success": True}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))
