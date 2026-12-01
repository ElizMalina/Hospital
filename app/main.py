from contextlib import asynccontextmanager
from fastapi import FastAPI
from app.config import settings
from app.db import init_pool, close_pool
from app.api import router

@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_pool()
    yield
    await close_pool()

app = FastAPI(title="Hospital Monitor", lifespan=lifespan)
app.include_router(router)

@app.get("/")
async def root():
    return {"service": "hospital-monitor", "docs": "/docs"}