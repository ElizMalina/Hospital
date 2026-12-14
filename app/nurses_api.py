from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from app.db import pool

router = APIRouter(prefix="/api/nurses", tags=["nurses"])


class NurseIn(BaseModel):
    full_name: str = Field(..., min_length=1, max_length=200)

class NurseOut(BaseModel):
    id: int
    full_name: str
    telegram_chat_id: int | None

class NurseRegisterIn(BaseModel):
    telegram_chat_id: int


@router.get("")
async def list_nurses():
    p = pool()
    rows = await p.fetch("""
        SELECT id, full_name, telegram_chat_id
        FROM nurses
        ORDER BY id
    """)
    return [dict(r) for r in rows]


@router.post("", response_model=NurseOut, status_code=201)
async def create_nurse(n: NurseIn):
    p = pool()
    async with p.acquire() as conn:
        exists = await conn.fetchval(
            "SELECT 1 FROM nurses WHERE full_name = $1", n.full_name
        )
        if exists:
            raise HTTPException(400, f"Медсестра {n.full_name} уже существует")
        nurse_id = await conn.fetchval(
            "INSERT INTO nurses (full_name) VALUES ($1) RETURNING id",
            n.full_name
        )
    return {"id": nurse_id, "full_name": n.full_name, "telegram_chat_id": None}


@router.post("/{nurse_id}/register")
async def register_nurse(nurse_id: int, payload: NurseRegisterIn):
    p = pool()
    async with p.acquire() as conn:
        row = await conn.fetchrow(
            "UPDATE nurses SET telegram_chat_id = $1 WHERE id = $2 "
            "RETURNING id, full_name, telegram_chat_id",
            payload.telegram_chat_id, nurse_id
        )
        if not row:
            raise HTTPException(404, "Медсестра не найдена")
    return dict(row)


@router.delete("/{nurse_id}", status_code=204)
async def delete_nurse(nurse_id: int):
    p = pool()
    async with p.acquire() as conn:
        row = await conn.fetchval(
            "DELETE FROM nurses WHERE id = $1 RETURNING id", nurse_id
        )
        if not row:
            raise HTTPException(404, f"Медсестра id={nurse_id} не найдена")
    return None