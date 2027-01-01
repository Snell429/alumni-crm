"""Initialisation explicite de la base configuree, sans compte par defaut."""
from app.db.init_db import init_db
from app.db.session import engine


if __name__ == '__main__':
    try:
        init_db(engine)
        print('Schema PostgreSQL initialise ; aucune donnee locale copiee.')
    finally:
        engine.dispose()
