from datetime import datetime
from pydantic import BaseModel, Field

class ReadingIn(BaseModel):
    sensor_id: int = Field(..., ge=1)
    value: float
    ts: datetime | None = None

class ReadingOut(BaseModel):
    reading_id: int

class LatestReading(BaseModel):
    sensor_id: int
    type: str
    unit: str
    value: float | None
    ts: datetime | None