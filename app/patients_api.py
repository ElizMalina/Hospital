from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from app.db import pool

router = APIRouter(prefix="/api/patients", tags=["patients"])


class SensorIn(BaseModel):
    type: str
    unit: str

class ThresholdIn(BaseModel):
    sensor_type: str
    min_value: float | None = None
    max_value: float | None = None
    level: str = "critical"
    duration_sec: int = 0

class PatientIn(BaseModel):
    code: str = Field(..., min_length=1, max_length=20)
    last_name: str | None = None
    first_name: str | None = None
    middle_name: str | None = None
    age: int | None = Field(None, ge=0, le=130)
    bed: str | None = None
    notes: str | None = None
    nurse_id: int | None = None
    sensors: list[SensorIn] = []
    thresholds: list[ThresholdIn] = []

class PatientOut(BaseModel):
    id: int
    code: str
    bed: str | None


@router.get("")
async def list_patients():
    p = pool()
    rows = await p.fetch("""
        SELECT p.id, p.code, p.last_name, p.first_name, p.age, p.bed,
               p.nurse_id, n.full_name AS nurse_name
        FROM patients p
        LEFT JOIN nurses n ON n.id = p.nurse_id
        ORDER BY p.id
    """)
    return [dict(r) for r in rows]


@router.get("/{patient_id}/sensors")
async def get_patient_sensors(patient_id: int):
    p = pool()
    rows = await p.fetch("""
        SELECT id, type, unit
        FROM sensors
        WHERE patient_id = $1 AND status = 'active'
        ORDER BY id
    """, patient_id)
    return [dict(r) for r in rows]


@router.post("", response_model=PatientOut, status_code=201)
async def create_patient(p: PatientIn):
    p_pool = pool()
    async with p_pool.acquire() as conn:
        async with conn.transaction():
            exists = await conn.fetchval(
                "SELECT 1 FROM patients WHERE code = $1", p.code
            )
            if exists:
                raise HTTPException(400, f"Пациент с кодом {p.code} уже существует")

            patient_id = await conn.fetchval("""
                INSERT INTO patients
                    (code, last_name, first_name, middle_name, age, bed, notes, nurse_id)
                VALUES ($1, $2, $3, $4, $5, $6, $7, $8)
                RETURNING id
            """, p.code, p.last_name, p.first_name, p.middle_name,
                 p.age, p.bed, p.notes, p.nurse_id)

            for s in p.sensors:
                await conn.execute("""
                    INSERT INTO sensors (patient_id, type, unit)
                    VALUES ($1, $2, $3)
                """, patient_id, s.type, s.unit)

            for t in p.thresholds:
                sensor_id = await conn.fetchval(
                    "SELECT id FROM sensors WHERE patient_id = $1 AND type = $2",
                    patient_id, t.sensor_type
                )
                if not sensor_id:
                    raise HTTPException(
                        400,
                        f"Датчик типа {t.sensor_type} не найден у пациента"
                    )
                await conn.execute("""
                    INSERT INTO thresholds
                        (sensor_id, min_value, max_value, level, duration_sec)
                    VALUES ($1, $2, $3, $4, $5)
                """, sensor_id, t.min_value, t.max_value, t.level, t.duration_sec)

            return {"id": patient_id, "code": p.code, "bed": p.bed}


@router.delete("/{patient_id}", status_code=204)
async def delete_patient(patient_id: int):
    p = pool()
    async with p.acquire() as conn:
        row = await conn.fetchval(
            "DELETE FROM patients WHERE id = $1 RETURNING id", patient_id
        )
        if not row:
            raise HTTPException(404, f"Пациент с id={patient_id} не найден")
    return None