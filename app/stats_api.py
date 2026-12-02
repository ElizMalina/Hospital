from fastapi import APIRouter, HTTPException
from app.db import pool

router = APIRouter(prefix="/api/stats", tags=["stats"])

@router.get("/hourly")
async def get_hourly_stats(sensor_type: str = "heart_rate_ecg"):
    """Средние значения по часам за 24 часа."""
    p = pool()
    rows = await p.fetch("""
        SELECT date_trunc('hour', r.ts) AS hour_bucket,
               round(avg(r.value)::numeric, 1) AS avg_value,
               min(r.value) AS min_value,
               max(r.value) AS max_value,
               count(r.id) AS readings_count
        FROM readings r
        JOIN sensors s ON s.id = r.sensor_id
        WHERE s.type = $1 AND r.ts > now() - interval '24 hours'
        GROUP BY hour_bucket
        ORDER BY hour_bucket DESC
    """, sensor_type)
    return [dict(r) for r in rows]

@router.get("/alerts/reaction")
async def get_reaction_stats():
    """Метрики реакции на алерты."""
    p = pool()
    row = await p.fetchrow("""
        SELECT
            count(*) AS total_alerts,
            count(*) FILTER (WHERE status = 'new') AS still_new,
            count(*) FILTER (WHERE status IN ('acknowledged', 'resolved')) AS handled,
            round(avg(extract(epoch from (acknowledged_at - created_at)))::numeric, 1) AS avg_ack_seconds
        FROM alerts
        WHERE created_at > now() - interval '7 days'
    """)
    return dict(row) if row else {}

@router.get("/compare-hr")
async def compare_hr_sources():
    """Сравнение PPG и ЭКГ по минутам."""
    p = pool()
    rows = await p.fetch("""
        WITH hr_ppg AS (
            SELECT date_trunc('minute', ts) AS m, avg(value) AS val_ppg
            FROM readings WHERE sensor_id = 1 GROUP BY m
        ),
        hr_ecg AS (
            SELECT date_trunc('minute', ts) AS m, avg(value) AS val_ecg
            FROM readings WHERE sensor_id = 3 GROUP BY m
        )
        SELECT p.m AS minute,
               round(p.val_ppg::numeric, 1) AS ppg_bpm,
               round(e.val_ecg::numeric, 1) AS ecg_bpm,
               round(abs(p.val_ppg - e.val_ecg)::numeric, 1) AS diff
        FROM hr_ppg p
        JOIN hr_ecg e ON p.m = e.m
        WHERE p.m > now() - interval '2 hours'
        ORDER BY p.m ASC
    """)
    return [dict(r) for r in rows]