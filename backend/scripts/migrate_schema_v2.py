r"""Remplace le schema initial UNIQUEMENT si toutes ses tables sont vides.

Depuis backend : .\.venv\Scripts\python.exe -m scripts.migrate_schema_v2
Toute erreur annule la transaction, y compris les suppressions de tables.
"""

from sqlalchemy import MetaData, inspect, text

from app import models  # noqa: F401
from app.db.base import Base
from app.db.init_db import install_diploma_trigger
from app.db.upgrade_frontend import upgrade_campaigns
from app.db.upgrade_lifecycle import upgrade_lifecycle
from app.db.session import engine

OLD_TABLES = {
    "etudiant", "alumni", "utilisateur", "formation", "promotion", "parcours",
    "effectuer", "diplome", "certification", "obtenir_un_diplome",
    "obtenir_une_certification", "entreprise", "experience",
}


def migrate(connection):
    connection.execute(text("SELECT pg_advisory_xact_lock(734102861)"))
    inspector = inspect(connection)
    tables = set(inspector.get_table_names())
    if "etudiant" in tables:
        columns = {c["name"] for c in inspector.get_columns("etudiant")}
        if "matricule" not in columns:
            if not OLD_TABLES.issubset(tables):
                raise RuntimeError("Schema initial incomplet : migration manuelle requise.")
            preparer = connection.dialect.identifier_preparer
            replaced_tables = (OLD_TABLES | set(Base.metadata.tables)) & tables
            names = ", ".join(preparer.quote(t) for t in sorted(replaced_tables))
            connection.exec_driver_sql("LOCK TABLE " + names + " IN ACCESS EXCLUSIVE MODE")
            for name in sorted(replaced_tables):
                if connection.exec_driver_sql("SELECT EXISTS (SELECT 1 FROM " + preparer.quote(name) + ")").scalar():
                    raise RuntimeError("Migration annulee : la table " + name + " contient des donnees. Aucune table supprimee.")
            old_metadata = MetaData()
            old_metadata.reflect(bind=connection, only=sorted(replaced_tables))
            old_metadata.drop_all(
                bind=connection,
                tables=[old_metadata.tables[name] for name in sorted(replaced_tables)],
            )
    Base.metadata.create_all(bind=connection)
    upgrade_campaigns(connection)
    upgrade_lifecycle(connection)
    install_diploma_trigger(connection)


if __name__ == "__main__":
    try:
        with engine.begin() as connection:
            migrate(connection)
        print("Schema v2 applique : 15 tables, index, contraintes et declencheur.")
    finally:
        engine.dispose()
