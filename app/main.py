from contextlib import asynccontextmanager
import asyncpg
from fastapi import FastAPI, Request, status
from fastapi.responses import HTMLResponse, JSONResponse, Response
from fastapi.templating import Jinja2Templates
import logging

from app.db import init_pool, close_pool

from app.api import router as readings_router
from app.patients_api import router as patients_router
from app.nurses_api import router as nurses_router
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
app.include_router(patients_router)
app.include_router(nurses_router)


@app.get("/", response_class=HTMLResponse)
async def index_page(request: Request):
    return templates.TemplateResponse(request=request, name="index.html")


@app.get("/dashboard/{patient_id}", response_class=HTMLResponse)
async def dashboard_page(request: Request, patient_id: int):
    return templates.TemplateResponse(
        request=request,
        name="dashboard.html",
        context={"patient_id": patient_id}
    )


@app.get("/favicon.ico", include_in_schema=False)
async def favicon():
    return Response(status_code=204)