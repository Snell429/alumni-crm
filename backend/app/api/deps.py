from collections.abc import Generator
from typing import Annotated

import jwt
from fastapi import Depends, HTTPException, Request
from fastapi.security import OAuth2PasswordBearer

from sqlalchemy.orm import Session

from app.db.session import SessionLocal
from app.core.security import read_token
from app.models.user import Utilisateur


def get_db() -> Generator[Session, None, None]:
    with SessionLocal() as session:
        yield session


Db = Annotated[Session, Depends(get_db)]
oauth2 = OAuth2PasswordBearer(tokenUrl='/api/v1/auth/token')


def get_current_user(db: Db, token: Annotated[str, Depends(oauth2)], request: Request) -> Utilisateur:
    try:
        user_id, password_setup = read_token(token)
    except (jwt.InvalidTokenError, ValueError, TypeError):
        raise HTTPException(401, 'Session invalide ou expiree', headers={'WWW-Authenticate': 'Bearer'}) from None
    user = db.get(Utilisateur, user_id)
    if user is None or not user.actif:
        raise HTTPException(401, 'Compte indisponible', headers={'WWW-Authenticate': 'Bearer'})
    if password_setup and not user.changement_password_requis:
        raise HTTPException(401, 'Mot de passe defini : reconnectez-vous', headers={'WWW-Authenticate': 'Bearer'})
    if user.changement_password_requis and request.url.path.rstrip('/') not in ('/api/v1/auth/me', '/api/v1/auth/change-password'):
        raise HTTPException(403, 'Choisissez un nouveau mot de passe avant d acceder a votre espace')
    return user


CurrentUser = Annotated[Utilisateur, Depends(get_current_user)]
STAFF = {'administrateur', 'gestionnaire'}
READERS = STAFF | {'lecteur'}


def require_roles(user, roles):
    if user.role not in roles:
        raise HTTPException(403, 'Action non autorisee pour votre role')


def require_student(user, student_id):
    if user.role not in READERS and user.id_etudiant != student_id:
        raise HTTPException(403, 'Acces limite a votre propre profil')
