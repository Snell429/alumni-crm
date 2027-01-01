"""Creation des tables manquantes, sans suppression des tables existantes."""

from pathlib import Path

from sqlalchemy import inspect, text
from sqlalchemy.engine import Engine

from app import models  # noqa: F401 - enregistre tous les modeles
from app.db.base import Base
from app.db.upgrade_frontend import upgrade_campaigns
from app.db.upgrade_lifecycle import upgrade_lifecycle
from app.db.upgrade_invitations import upgrade_invitations


def init_db(engine: Engine) -> None:
    with engine.begin() as connection:
        # Serialise la creation si plusieurs processus FastAPI demarrent ensemble.
        if connection.dialect.name == "postgresql":
            connection.execute(text("SELECT pg_advisory_xact_lock(734102861)"))
        inspector = inspect(connection)
        if inspector.has_table("etudiant"):
            if "matricule" not in {c["name"] for c in inspector.get_columns("etudiant")}:
                raise RuntimeError(
                    "Ancien schema detecte. Executez python -m scripts.migrate_schema_v2 "
                    "depuis backend avant de redemarrer FastAPI."
                )
        Base.metadata.create_all(bind=connection, checkfirst=True)
        if connection.dialect.name == "postgresql":
            upgrade_campaigns(connection)
            upgrade_lifecycle(connection)
            upgrade_invitations(connection)
            install_diploma_trigger(connection)


def install_diploma_trigger(connection) -> None:
    sql = Path(__file__).with_name("schema_v2.sql").read_text(encoding="utf-8")
    function_sql = sql[sql.index("CREATE FUNCTION verifier_diplome()") : sql.index("CREATE TRIGGER trg_verifier_diplome")]
    connection.execute(text(function_sql.replace("CREATE FUNCTION", "CREATE OR REPLACE FUNCTION", 1)))
    exists = connection.execute(text(
        "SELECT 1 FROM pg_trigger WHERE tgrelid = 'obtention_diplome'::regclass "
        "AND tgname = 'trg_verifier_diplome' AND NOT tgisinternal"
    )).scalar()
    if not exists:
        connection.exec_driver_sql(sql[sql.index("CREATE TRIGGER trg_verifier_diplome"):])
