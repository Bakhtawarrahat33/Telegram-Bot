from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import Optional
from ...database.queries import get_active_channels, toggle_channel_active
from ...database.client import supabase

router = APIRouter()


class ChannelCreate(BaseModel):
    name: str
    telegram_chat_id: str
    category_id: Optional[int] = None
    is_active: bool = True


class ChannelUpdate(BaseModel):
    name: Optional[str] = None
    telegram_chat_id: Optional[str] = None
    category_id: Optional[int] = None
    is_active: Optional[bool] = None


@router.get("/")
def list_channels():
    try:
        resp = supabase.table("channels").select("*, categories!left(name)").execute()
        return resp.data
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/")
def create_channel(body: ChannelCreate):
    try:
        resp = supabase.table("channels").insert(body.dict()).execute()
        return resp.data[0]
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.put("/{channel_id}")
def update_channel(channel_id: int, body: ChannelUpdate):
    try:
        update_data = {k: v for k, v in body.dict().items() if v is not None}
        if not update_data:
            raise HTTPException(status_code=400, detail="No fields to update")
        resp = supabase.table("channels").update(update_data).eq("id", channel_id).execute()
        if not resp.data:
            raise HTTPException(status_code=404, detail="Channel not found")
        return resp.data[0]
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.delete("/{channel_id}")
def delete_channel(channel_id: int):
    try:
        resp = supabase.table("channels").delete().eq("id", channel_id).execute()
        if not resp.data:
            raise HTTPException(status_code=404, detail="Channel not found")
        return {"success": True}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))
