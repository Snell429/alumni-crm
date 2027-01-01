from datetime import date, datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Response
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import func, select
from sqlalchemy.exc import DBAPIError

from app.api.deps import CurrentUser, Db
from app.api.helpers import commit
from app.core.security import DUMMY_HASH, create_token, hash_password, verify_password
from app.models.student import Etudiant
from app.models import Consentement, Formation, Inscription, Promotion
from app.api.helpers import get_record
from app.models.user import Utilisateur
from app.schemas.user import PasswordChange, Register, Token, UserRead
from app.services.matricule_service import generate_matricule
from app.schemas.user import InvitationAccept
from app.services.invitation_service import invitation_digest

router = APIRouter(prefix='/auth', tags=['Authentification'])


@router.get('/catalog')
def registration_catalog(db: Db):
    # Seuls les referentiels utiles a l'inscription sont publics.
    return {
        'formations': [{'id_formation': f.id_formation, 'nom': f.nom, 'niveau': f.niveau, 'specialite': f.specialite}
                       for f in db.scalars(select(Formation).order_by(Formation.nom).limit(5000))],
        'promotions': [{'id_promotion': p.id_promotion, 'annee': p.annee}
                       for p in db.scalars(select(Promotion).order_by(Promotion.annee.desc()).limit(5000))],
    }


@router.post('/token', response_model=Token)
def login(db: Db, response: Response, form: OAuth2PasswordRequestForm = Depends()):
    user = db.scalar(select(Utilisateur).where(func.lower(Utilisateur.email) == form.username.strip().lower()))
    valid = verify_password(form.password, user.mot_de_passe_hash if user else DUMMY_HASH)
    if not valid or user is None or not user.actif:
        raise HTTPException(401, 'Email ou mot de passe incorrect', headers={'WWW-Authenticate': 'Bearer'})
    response.headers['Cache-Control'] = 'no-store'
    return Token(access_token=create_token(user.id_utilisateur, user.changement_password_requis))


@router.post('/register', response_model=UserRead, status_code=201)
def register(payload: Register, db: Db):
    if payload.profil.statut != 'inscrit':
        raise HTTPException(422, 'Une inscription initiale doit avoir le statut inscrit')
    if payload.id_formation:
        get_record(db, Formation, payload.id_formation)
        get_record(db, Promotion, payload.id_promotion)
    # Un compte public ne peut jamais choisir son role ni rattacher un profil existant.
    student_data = payload.profil.model_dump()
    student_data['date_inscription'] = date.today()
    student_data['matricule'] = generate_matricule(db, student_data['date_inscription'])
    student = Etudiant(**student_data)
    db.add(student)
    try:
        db.flush()
    except DBAPIError as error:
        db.rollback()
        if getattr(error.orig, 'sqlstate', None) == '23505':
            raise HTTPException(409, 'Matricule ou email deja utilise') from None
        raise HTTPException(503, 'Base de donnees indisponible') from None
    user = Utilisateur(
        id_etudiant=student.id_etudiant,
        nom_affichage=f'{student.prenom} {student.nom}'[:160], email=student.email,
        mot_de_passe_hash=hash_password(payload.password.get_secret_value()), role='alumni', actif=True,
    )
    db.add(user)
    if payload.id_formation:
        db.add(Inscription(id_etudiant=student.id_etudiant, id_formation=payload.id_formation,
                          id_promotion=payload.id_promotion, date_debut=student.date_inscription, statut='en_cours'))
    for accepted, purpose in ((payload.enquete, 'enquete_insertion'), (payload.newsletter, 'newsletter'), (payload.charte_lue, 'lecture_charte')):
        if accepted:
            db.add(Consentement(id_etudiant=student.id_etudiant, finalite=purpose, date_accord=date.today()))
    commit(db)
    db.refresh(user)
    return user


@router.get('/me', response_model=UserRead)
def me(user: CurrentUser):
    return user


@router.post('/change-password', status_code=204)
def change_password(payload: PasswordChange, db: Db, user: CurrentUser):
    if not verify_password(payload.ancien_password.get_secret_value(), user.mot_de_passe_hash):
        raise HTTPException(400, 'Ancien mot de passe incorrect')
    if verify_password(payload.nouveau_password.get_secret_value(), user.mot_de_passe_hash):
        raise HTTPException(422, 'Choisissez un mot de passe different du mot de passe actuel')
    user.mot_de_passe_hash = hash_password(payload.nouveau_password.get_secret_value())
    user.changement_password_requis = False
    user.invitation_hash = None
    user.invitation_expiration = None
    user.invitation_erreur = False
    commit(db)


@router.post('/accept-invitation', status_code=204)
def accept_invitation(payload: InvitationAccept, db: Db, response: Response):
    response.headers['Cache-Control'] = 'no-store'
    account = db.scalar(select(Utilisateur).where(
        Utilisateur.invitation_hash == invitation_digest(payload.token.get_secret_value())
    ).with_for_update())
    if (not account or not account.actif or account.role != 'alumni' or not account.changement_password_requis
            or not account.invitation_expiration or account.invitation_expiration <= datetime.now(timezone.utc)):
        raise HTTPException(400, 'Lien invalide, expire ou deja utilise. Demandez une nouvelle invitation a votre etablissement')
    if verify_password(payload.nouveau_password.get_secret_value(), account.mot_de_passe_hash):
        raise HTTPException(422, 'Choisissez un nouveau mot de passe personnel')
    account.mot_de_passe_hash = hash_password(payload.nouveau_password.get_secret_value())
    account.changement_password_requis = False
    account.invitation_hash = None
    account.invitation_expiration = None
    account.invitation_erreur = False
    commit(db)
