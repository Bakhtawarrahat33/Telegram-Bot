from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import Optional
from ...database.client import supabase

router = APIRouter()


class KeywordCreate(BaseModel):
    word: str
    category_id: int


class KeywordUpdate(BaseModel):
    word: Optional[str] = None
    category_id: Optional[int] = None


@router.get("/")
def list_keywords():
    try:
        resp = supabase.table("keywords").select("*, categories!inner(name)").execute()
        return resp.data
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/")
def create_keyword(body: KeywordCreate):
    try:
        resp = supabase.table("keywords").insert(body.dict()).execute()
        return resp.data[0]
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.put("/{keyword_id}")
def update_keyword(keyword_id: int, body: KeywordUpdate):
    try:
        update_data = {k: v for k, v in body.dict().items() if v is not None}
        if not update_data:
            raise HTTPException(status_code=400, detail="No fields to update")
        resp = supabase.table("keywords").update(update_data).eq("id", keyword_id).execute()
        if not resp.data:
            raise HTTPException(status_code=404, detail="Keyword not found")
        return resp.data[0]
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.delete("/{keyword_id}")
def delete_keyword(keyword_id: int):
    try:
        resp = supabase.table("keywords").delete().eq("id", keyword_id).execute()
        if not resp.data:
            raise HTTPException(status_code=404, detail="Keyword not found")
        return {"success": True}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))
