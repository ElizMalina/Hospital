from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates 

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

app = FastAPI(title="Hospital Monitor", lifespan=lifespan)

templates = Jinja2Templates(directory="app/templates")

app.include_router(readings_router)
app.include_router(alerts_router)
app.include_router(stats_router)

@app.get("/", response_class=HTMLResponse)
async def dashboard_page(request: Request):
    return templates.TemplateResponse(request=request, name="dashboard.html")