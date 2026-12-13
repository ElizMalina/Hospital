from fastapi import APIRouter, HTTPException
from app.db import pool
from app.schemas import ReadingIn, ReadingOut, LatestReading
from app.rules import evaluate_reading
import asyncpg

router = APIRouter(prefix="/api", tags=["readings"])

@router.post("/readings", response_model=ReadingOut, status_code=201)
async def add_reading(r: ReadingIn):
    p = pool()
    # Используем транзакцию
    async with p.acquire() as conn:
        async with conn.transaction():
            exists = await conn.fetchval("SELECT 1 FROM sensors WHERE id = $1", r.sensor_id)
            if not exists:
                raise HTTPException(404, f"sensor_id={r.sensor_id} not found")

            # Вставляем чтение
            if r.ts is not None:
                reading_id = await conn.fetchval(
                    "INSERT INTO readings (sensor_id, ts, value) VALUES ($1, $2, $3) RETURNING id",
                    r.sensor_id, r.ts, r.value,
                )
                if not reading_id:
                    raise HTTPException(400, f"sensor_id={r.sensor_id} can not insert")
            
            else:
                reading_id = await conn.fetchval(
                    "INSERT INTO readings (sensor_id, value) VALUES ($1, $2) RETURNING id",
                    r.sensor_id, r.value,
                )
                if not reading_id:
                    raise HTTPException(400, f"sensor_id={r.sensor_id} can not insert")
            
            # Передаем управление движку правил
            await evaluate_reading(conn, r.sensor_id, r.value, reading_id)

    return {"reading_id": reading_id}


@router.get("/patients/{patient_id}/latest", response_model=list[LatestReading])
async def latest(patient_id: int):
    p = pool()
    try:
        rows = await p.fetch("""
            SELECT DISTINCT ON (s.id)
                s.id         AS sensor_id,
                s.type       AS type,
                s.unit       AS unit,
                r.value      AS value,
                r.ts         AS ts
            FROM sensors s
            LEFT JOIN readings r ON r.sensor_id = s.id
            WHERE s.patient_id = $1
            ORDER BY s.id, r.ts DESC
        """, patient_id)
    except asyncpg.exceptions.UndefinedTableError:
        raise HTTPException(
            status_code=500, 
            detail="Таблица sensors или readings не существует. Выполните schema.sql."
        )
    if not rows:
        raise HTTPException(404, f"patient_id={patient_id} not found or has no sensors")
    return [dict(r) for r in rows]


@router.get("/health")
async def health():
    p = pool()
    ok = await p.fetchval("SELECT 1")
    return {"status": "ok" if ok == 1 else "degraded"}