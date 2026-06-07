from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import Optional
from ...database.queries import get_active_sources, get_all_sources, toggle_source_active
from ...database.client import supabase

router = APIRouter()


class SourceCreate(BaseModel):
    name: str
    url: str
    is_active: bool = True


class SourceUpdate(BaseModel):
    name: Optional[str] = None
    url: Optional[str] = None
    is_active: Optional[bool] = None


@router.get("/")
def list_sources():
    return get_all_sources()


@router.post("/")
def create_source(body: SourceCreate):
    try:
        resp = supabase.table("sources").insert(body.dict()).execute()
        return resp.data[0]
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.put("/{source_id}")
def update_source(source_id: int, body: SourceUpdate):
    try:
        update_data = {k: v for k, v in body.dict().items() if v is not None}
        if not update_data:
            raise HTTPException(status_code=400, detail="No fields to update")
        resp = supabase.table("sources").update(update_data).eq("id", source_id).execute()
        if not resp.data:
            raise HTTPException(status_code=404, detail="Source not found")
        return resp.data[0]
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.delete("/{source_id}")
def delete_source(source_id: int):
    try:
        resp = supabase.table("sources").delete().eq("id", source_id).execute()
        if not resp.data:
            raise HTTPException(status_code=404, detail="Source not found")
        return {"success": True}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))
