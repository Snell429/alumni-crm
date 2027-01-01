"""Creation interactive du premier administrateur, sans identifiant par defaut."""

from getpass import getpass

from pydantic import ValidationError
from sqlalchemy import func, select

from app.core.security import hash_password
from app.db.init_db import init_db
from app.db.session import SessionLocal, engine
from app.models import Utilisateur
from app.schemas.user import UserCreate


def main():
    email = input('Email administrateur : ').strip()
    name = input('Nom affiche : ').strip()
    password = getpass('Mot de passe (12 caracteres minimum) : ')
    if password != getpass('Confirmez le mot de passe : '):
        raise SystemExit('Les mots de passe different ; aucun compte cree.')
    try:
        payload = UserCreate(email=email, nom_affichage=name, password=password, role='administrateur')
    except ValidationError:
        raise SystemExit('Email, nom ou mot de passe invalide ; aucun compte cree.') from None
    init_db(engine)
    with SessionLocal() as db:
        if db.scalar(select(Utilisateur).where(func.lower(Utilisateur.email) == email.lower())):
            raise SystemExit('Cet email existe deja ; compte conserve sans modification.')
        db.add(Utilisateur(email=str(payload.email), nom_affichage=payload.nom_affichage,
                           mot_de_passe_hash=hash_password(password), role='administrateur', actif=True))
        db.commit()
    print('Administrateur cree. Connectez-vous sur /docs avec Authorize.')


if __name__ == '__main__':
    try:
        main()
    finally:
        engine.dispose()
