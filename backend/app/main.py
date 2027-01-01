from contextlib import asynccontextmanager
from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError, SQLAlchemyError
from sqlalchemy.orm import Session

from app.api.deps import get_db
from app.api.v1.router import router
from app.core.security import signing_key
from app.core.config import get_settings
from app.db.init_db import init_db
from app.db.session import engine
from starlette.concurrency import run_in_threadpool


@asynccontextmanager
async def lifespan(app: FastAPI):
    signing_key()
    try:
        if get_settings().auto_create_tables:
            await run_in_threadpool(init_db, engine)
    except SQLAlchemyError:
        engine.dispose()
        raise RuntimeError(
            "Creation des tables impossible : verifiez PostgreSQL, la base, "
            "les droits de creation et backend/.env."
        ) from None
    try:
        yield
    finally:
        engine.dispose()


app = FastAPI(title="Alumni CRM API", lifespan=lifespan)
app.include_router(router)


@app.exception_handler(DBAPIError)
async def database_error(request, error):
    return JSONResponse(status_code=503, content={'detail': 'Base de donnees indisponible'})


app.add_middleware(
    CORSMiddleware,
    allow_origins=get_settings().allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/health/db")
def database_health(db: Annotated[Session, Depends(get_db)]) -> dict[str, str]:
    try:
        db.execute(text("SELECT 1"))
    except SQLAlchemyError:
        raise HTTPException(
            status_code=503,
            detail="Connexion PostgreSQL indisponible. Verifiez la base et backend/.env.",
        ) from None
    return {"status": "ok", "database": "postgresql"}
