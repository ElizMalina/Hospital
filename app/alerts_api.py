from fastapi import APIRouter, HTTPException
from app.db import pool

router = APIRouter(prefix="/api/alerts", tags=["alerts"])

@router.get("")
async def list_alerts(status: str = "new"):
    """Список алертов по статусу (new, acknowledged, resolved)"""
    if status not in ("new", "acknowledged", "resolved", "all"):
        raise HTTPException(400, "Invalid status")
    
    p = pool()
    where = "" if status == "all" else "WHERE a.status = $1"
    args = [] if status == "all" else [status]
    
    rows = await p.fetch(f"""
        SELECT a.id, a.patient_id, a.sensor_id, s.type, a.level, a.message,
               a.status, a.created_at, a.acknowledged_at, a.resolved_at
        FROM alerts a
        JOIN sensors s ON s.id = a.sensor_id
        {where}
        ORDER BY a.created_at DESC
        LIMIT 50
    """, *args)
    return [dict(r) for r in rows]

@router.post("/{alert_id}/ack")
async def acknowledge_alert(alert_id: int):
    print(f"[API] Получен запрос ACK для алерта ID={alert_id}")
    """Медсестра нажала 'Принять'"""
    p = pool()
    async with p.acquire() as conn:
        async with conn.transaction():
            row = await conn.fetchrow(
                """UPDATE alerts 
                   SET status = 'acknowledged', acknowledged_at = now() 
                   WHERE id = $1 AND status = 'new' 
                   RETURNING id""", 
                alert_id
            )
            if not row:
                print(f"[API] Алерт ID={alert_id} не найден или уже не 'new'")
                raise HTTPException(404, "Alert not found or already handled")
            
            # Пишем в аудит
            await conn.execute(
                "INSERT INTO audit_log (action, entity, entity_id) VALUES ('ack', 'alert', $1)",
                alert_id
            )
    return {"ok": True, "status": "acknowledged"}

@router.post("/{alert_id}/resolve")
async def resolve_alert(alert_id: int):
    """Врач осмотрел пациента и закрыл тревогу"""
    p = pool()
    async with p.acquire() as conn:
        async with conn.transaction():
            row = await conn.fetchrow(
                """UPDATE alerts 
                   SET status = 'resolved', resolved_at = now() 
                   WHERE id = $1 AND status IN ('new', 'acknowledged') 
                   RETURNING id""", 
                alert_id
            )
            if not row:
                raise HTTPException(404, "Alert not found or already resolved")
            
            await conn.execute(
                "INSERT INTO audit_log (action, entity, entity_id) VALUES ('resolve', 'alert', $1)",
                alert_id
            )
    return {"ok": True, "status": "resolved"}