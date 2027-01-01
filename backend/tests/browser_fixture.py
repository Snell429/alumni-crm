"""Serveur de verification UI sur 8001 ; toutes les donnees sont annulees a l'arret.

Commande : python -m tests.browser_fixture
Compte de test isole : browser@example.com / Browser-Test-Only-12345
Ne pas utiliser ce serveur comme environnement applicatif.
"""

from threading import Lock
from uuid import uuid4

from sqlalchemy import text
from sqlalchemy.orm import Session
import uvicorn

from app.api.deps import get_db
from app.core.security import hash_password
from app.db.base import Base
from app.db.init_db import install_diploma_trigger
from app.db.session import engine
from app.main import app


def main():
    connection = engine.connect()
    transaction = connection.begin()
    lock = Lock()
    try:
        schema = 'test_browser_' + uuid4().hex
        connection.exec_driver_sql('CREATE SCHEMA "' + schema + '"')
        connection.exec_driver_sql('SET LOCAL search_path TO "' + schema + '"')
        Base.metadata.create_all(connection)
        install_diploma_trigger(connection)
        connection.execute(text("INSERT INTO utilisateur (nom_affichage,email,mot_de_passe_hash,role) VALUES ('Test navigateur','browser@example.com',:password,'administrateur')"),
                           {'password': hash_password('Browser-Test-Only-12345')})
        connection.exec_driver_sql("INSERT INTO formation (nom,niveau) VALUES ('Informatique test','Master')")
        connection.exec_driver_sql("INSERT INTO promotion (annee) VALUES (2026)")
        connection.exec_driver_sql("INSERT INTO diplome (id_formation,intitule) SELECT id_formation,'Master test' FROM formation")
        connection.exec_driver_sql("INSERT INTO entreprise (nom,secteur) VALUES ('Entreprise test','Informatique')")

        def db_override():
            with lock:
                with Session(bind=connection, join_transaction_mode='create_savepoint', expire_on_commit=False) as session:
                    yield session

        app.dependency_overrides[get_db] = db_override
        uvicorn.run(app, host='127.0.0.1', port=8001)
    finally:
        app.dependency_overrides.clear()
        transaction.rollback()
        connection.close()
        engine.dispose()


if __name__ == '__main__':
    main()
