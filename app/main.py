from contextlib import asynccontextmanager
import asyncpg
from fastapi import FastAPI, Request, status
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.templating import Jinja2Templates 
import logging

from app.config import settings
from app.db import init_pool, close_pool

from app.api import router as readings_router
from app.alerts_api import router as alerts_router
from app.stats_api import router as stats_router

@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_pool()
    yield
    await close_pool()

logger = logging.getLogger("uvicorn.error")
app = FastAPI(title="Hospital Monitor", lifespan=lifespan)

templates = Jinja2Templates(directory="app/templates")

# Глобальный обработчик ошибок БД
@app.exception_handler(asyncpg.exceptions.PostgresError)
async def postgres_exception_handler(request: Request, exc: asyncpg.exceptions.PostgresError):
    logger.error(f"Ошибка БД при запросе {request.url.path}: {exc}")
    
    return JSONResponse(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        content={"detail": "Ошибка базы данных. Администратор уже уведомлен."}
    )

app.include_router(readings_router)
app.include_router(alerts_router)
app.include_router(stats_router)

@app.get("/", response_class=HTMLResponse)
async def dashboard_page(request: Request):
    return templates.TemplateResponse(request=request, name="dashboard.html")