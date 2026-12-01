## Backend

    python -m venv .venv
    .venv\Scripts\activate         # Windows
    source .venv/bin/activate      # Linux

    pip install -r requirements.txt
    cp .env.example .env

    uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

Swagger: http://localhost:8000/docs
Health:  http://localhost:8000/api/health