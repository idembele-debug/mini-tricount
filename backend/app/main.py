import logging
from fastapi import Depends, FastAPI, Request
from fastapi.exception_handlers import (
    http_exception_handler,
    request_validation_exception_handler,
)
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import inspect, text
from sqlalchemy.orm import Session
from starlette.exceptions import HTTPException as StarletteHTTPException
from app.core.config import settings
from app.core.database import Base, engine, get_db
import app.models.models
from app.api.routes import auth, expenses, groups

logger = logging.getLogger("mini_tricount")

def _ensure_currency_column() -> None:
    # create_all ne migre pas une table déjà créée avant l'ajout de currency.
    inspector = inspect(engine)
    if not inspector.has_table("groups"):
        return
    columns = {column["name"] for column in inspector.get_columns("groups")}
    if "currency" in columns:
        return
    with engine.begin() as connection:
        connection.execute(
            text("ALTER TABLE groups ADD COLUMN currency VARCHAR(10) NOT NULL DEFAULT 'MAD'")
        )


def _ensure_legacy_paid_by_nullable() -> None:
    # Older PostgreSQL databases still have the removed `paid_by` column as NOT NULL.
    inspector = inspect(engine)
    if not inspector.has_table("expenses"):
        return
    columns = {column["name"]: column for column in inspector.get_columns("expenses")}
    paid_by = columns.get("paid_by")
    if paid_by is None or paid_by.get("nullable", True):
        return
    if engine.dialect.name == "postgresql":
        with engine.begin() as connection:
            connection.execute(text("ALTER TABLE expenses ALTER COLUMN paid_by DROP NOT NULL"))


def _ensure_profile_columns() -> None:
    inspector = inspect(engine)
    if not inspector.has_table("users"):
        return
    columns = {column["name"] for column in inspector.get_columns("users")}
    with engine.begin() as connection:
        if "avatar_data" not in columns:
            connection.execute(text("ALTER TABLE users ADD COLUMN avatar_data TEXT"))
        if "profile_color" not in columns:
            connection.execute(text("ALTER TABLE users ADD COLUMN profile_color VARCHAR(7)"))


Base.metadata.create_all(bind=engine)
_ensure_currency_column()
_ensure_legacy_paid_by_nullable()
_ensure_profile_columns()

is_prod = settings.ENVIRONMENT == "production"

app = FastAPI(
    title="Mini-Tricount API",
    docs_url=None if is_prod else "/docs",
    redoc_url=None if is_prod else "/redoc",
    openapi_url=None if is_prod else "/openapi.json",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    # PATCH is used by /auth/me; omitting it makes browser preflight return 400.
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
    allow_headers=["Authorization", "Content-Type"],
)

app.include_router(auth.router)
app.include_router(groups.router)
app.include_router(expenses.router)


@app.middleware("http")
async def security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["Cache-Control"] = "no-store"
    return response


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    if isinstance(exc, StarletteHTTPException):
        return await http_exception_handler(request, exc)
    if isinstance(exc, RequestValidationError):
        return await request_validation_exception_handler(request, exc)
    logger.exception("Erreur non gérée sur %s", request.url.path)
    return JSONResponse(
        status_code=500,
        content={"detail": "Une erreur interne est survenue."},
    )


@app.get("/health")
def health_check(db: Session = Depends(get_db)):
    db.execute(text("SELECT 1"))
    return {"status": "ok"}
