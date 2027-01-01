"""Initialise une base distante depuis un fichier prive, sans toucher a .env."""
import argparse
import os
from pathlib import Path

from dotenv import dotenv_values
from sqlalchemy.engine import make_url


def main():
    parser = argparse.ArgumentParser(description='Initialiser une base PostgreSQL distante')
    parser.add_argument('--env-file', default='.env.vercel.local')
    parser.add_argument('--catalog', action='store_true', help='Ajouter le catalogue 2016-2029 et les formations')
    parser.add_argument('--admin', action='store_true', help='Creer un administrateur avec saisie interactive')
    args = parser.parse_args()
    path = Path(args.env_file)
    if not path.is_file():
        raise SystemExit('Fichier prive absent : copiez vercel.env.example dans .env.vercel.local et completez-le.')
    values = dotenv_values(path)
    try:
        url = make_url(values.get('DATABASE_URL') or '')
        if url.drivername not in ('postgres', 'postgresql', 'postgresql+psycopg') or not url.host or not url.database:
            raise ValueError()
        if url.host.lower() in ('localhost', '::1') or url.host.startswith('127.'):
            raise ValueError()
    except Exception:
        raise SystemExit('Une DATABASE_URL PostgreSQL distante valide est requise ; aucun secret affiche.') from None
    # Ces variables ne sont modifiees que pour ce processus Python.
    os.environ.update({key: value for key, value in values.items() if value is not None})
    from app.db.init_db import init_db
    from app.db.session import engine, SessionLocal
    try:
        init_db(engine)
        print('Schema distant initialise. La base locale et son fichier .env sont conserves.')
        if args.catalog:
            from app.services.academic_catalog_service import populate_catalog
            with SessionLocal() as db:
                result = populate_catalog(db, 2029, 13)
                db.commit()
                print(f'Catalogue distant : {result["formations_ajoutees"]} formations ajoutees.')
        if args.admin:
            from scripts.seed import main as create_admin
            create_admin()
    finally:
        engine.dispose()


if __name__ == '__main__':
    main()
