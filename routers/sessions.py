import uuid
from fastapi import APIRouter, Depends, UploadFile, File, Form, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from typing import Optional

from database import get_db
from models.session import Session
from models.item import Item
from models.material import Material
from storage.oss import get_oss_client

router = APIRouter(prefix="/api/sessions", tags=["sessions"])


@router.get("")
async def list_sessions(db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(Session).order_by(Session.created_at.desc()).limit(50)
    )
    sessions = result.scalars().all()
    return [
        {
            "id": s.id,
            "theme": s.theme,
            "total_price": s.total_price,
            "created_at": str(s.created_at),
        }
        for s in sessions
    ]


@router.get("/{session_id}")
async def get_session(session_id: int, db: AsyncSession = Depends(get_db)):
    s = await db.get(Session, session_id)
    if not s:
        raise HTTPException(status_code=404, detail="Session not found")

    items_result = await db.execute(
        select(Item).where(Item.session_id == session_id)
    )
    items = items_result.scalars().all()

    return {
        "id": s.id,
        "theme": s.theme,
        "style": s.style,
        "budget": s.budget,
        "season": s.season,
        "body_type": s.body_type,
        "total_price": s.total_price,
        "color_palette": s.color_palette,
        "styling_note": s.styling_note,
        "created_at": str(s.created_at),
        "items": [
            {
                "id": it.id,
                "category": it.category,
                "title": it.title,
                "price": float(it.price) if it.price is not None else None,
                "image_url": it.image_url,
                "affiliate_url": it.affiliate_url,
                "reason": it.reason,
            }
            for it in items
        ],
    }


@router.post("/{session_id}/materials")
async def upload_material(
    session_id: int,
    file: UploadFile = File(...),
    type: str = Form(...),
    tool: str = Form(...),
    prompt_id: Optional[int] = Form(None),
    db: AsyncSession = Depends(get_db),
):
    # Verify session exists
    session = await db.get(Session, session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")

    data = await file.read()
    ext = file.filename.rsplit(".", 1)[-1] if file.filename and "." in file.filename else "bin"
    object_key = f"materials/{session_id}/{uuid.uuid4()}.{ext}"

    oss = get_oss_client()
    try:
        oss_url = oss.upload_file(data, object_key, file.content_type or "application/octet-stream")
    except RuntimeError as e:
        raise HTTPException(status_code=502, detail=str(e))

    material = Material(
        session_id=session_id,
        prompt_id=prompt_id,
        type=type,
        tool=tool,
        oss_url=oss_url,
    )
    db.add(material)
    await db.commit()
    await db.refresh(material)

    return {"id": material.id, "oss_url": oss_url}
