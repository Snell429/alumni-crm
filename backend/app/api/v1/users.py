from fastapi import APIRouter, HTTPException, Query, Response, BackgroundTasks
from sqlalchemy import select
from sqlalchemy.exc import DBAPIError

from app.api.deps import CurrentUser, Db, require_roles
from app.api.helpers import commit, get_record
from app.core.security import hash_password
from app.models.user import Utilisateur
from app.schemas.user import UserCreate, UserRead, UserUpdate
from app.models import Etudiant
from app.services.student_account_service import ensure_student_account
from app.services.invitation_service import queue_invitations, smtp_ready

router = APIRouter(prefix='/users', tags=['Administration des comptes'])


@router.post('/provision-students')
def provision_students(db: Db, user: CurrentUser, response: Response, background: BackgroundTasks):
    require_roles(user, {'administrateur'})
    credentials = []
    try:
        # Serialize les demandes concurrentes et conserve tous les acces existants.
        students = db.scalars(select(Etudiant).order_by(Etudiant.id_etudiant).with_for_update()).all()
        for student in students:
            access = ensure_student_account(db, student)
            if access:
                credentials.append(access)
        commit(db)
    except ValueError as error:
        db.rollback()
        raise HTTPException(409, str(error)) from None
    except DBAPIError:
        db.rollback()
        raise HTTPException(409, 'Conflit de compte ; aucun acces cree, rechargez puis reessayez') from None
    response.headers['Cache-Control'] = 'no-store'
    return {'acces_crees': credentials, 'crees': len(credentials), 'invitation': queue_invitations(background, credentials)}


@router.get('/invitation-status')
def invitation_status(user: CurrentUser):
    require_roles(user, {'administrateur'})
    return {'smtp_configure': smtp_ready()}


@router.post('/{user_id}/invite', status_code=202)
def resend_invitation(user_id: int, db: Db, user: CurrentUser, background: BackgroundTasks):
    require_roles(user, {'administrateur'})
    account = get_record(db, Utilisateur, user_id)
    if not smtp_ready():
        raise HTTPException(503, 'Configurez et activez le serveur SMTP dans backend/.env puis redemarrez FastAPI')
    if account.role != 'alumni' or not account.actif or not account.changement_password_requis:
        raise HTTPException(409, 'Seul un compte personnel actif en attente de son premier mot de passe peut etre invite')
    return {'invitation': queue_invitations(background, [{'id_etudiant': account.id_etudiant}])}


@router.get('', response_model=list[UserRead])
def list_users(db: Db, user: CurrentUser, skip: int = Query(0, ge=0), limit: int = Query(50, ge=1, le=200)):
    require_roles(user, {'administrateur'})
    return db.scalars(select(Utilisateur).order_by(Utilisateur.id_utilisateur).offset(skip).limit(limit)).all()


@router.post('', response_model=UserRead, status_code=201)
def create_user(payload: UserCreate, db: Db, user: CurrentUser, background: BackgroundTasks):
    require_roles(user, {'administrateur'})
    data = payload.model_dump(exclude={'password'})
    record = Utilisateur(**data, mot_de_passe_hash=hash_password(payload.password.get_secret_value()),
                         changement_password_requis=payload.role == 'alumni')
    db.add(record)
    commit(db)
    db.refresh(record)
    if record.role == 'alumni' and record.actif:
        queue_invitations(background, [{'id_etudiant': record.id_etudiant}])
    return record


def protect_last_admin(db, target, role, active):
    if target.role == 'administrateur' and target.actif and (role != 'administrateur' or not active):
        admins = db.scalars(select(Utilisateur).where(Utilisateur.role == 'administrateur', Utilisateur.actif.is_(True)).with_for_update()).all()
        if len(admins) <= 1:
            raise HTTPException(409, 'Le dernier administrateur actif doit etre conserve')


@router.patch('/{user_id}', response_model=UserRead)
def update_user(user_id: int, payload: UserUpdate, db: Db, user: CurrentUser):
    require_roles(user, {'administrateur'})
    record = get_record(db, Utilisateur, user_id)
    changes = payload.model_dump(exclude_unset=True)
    if any(v is None for v in changes.values()):
        raise HTTPException(422, 'Ces champs ne peuvent pas etre nuls')
    role, active = changes.get('role', record.role), changes.get('actif', record.actif)
    if role == 'alumni' and record.id_etudiant is None:
        raise HTTPException(422, 'Ce compte ne possede pas de profil etudiant')
    protect_last_admin(db, record, role, active)
    if ('email' in changes and changes['email'] != record.email) or not active or role != record.role:
        record.invitation_hash = None
        record.invitation_expiration = None
        record.invitation_envoyee = None
    for key, value in changes.items():
        setattr(record, key, value)
    commit(db)
    db.refresh(record)
    return record


@router.delete('/{user_id}', status_code=204)
def delete_user(user_id: int, db: Db, user: CurrentUser):
    require_roles(user, {'administrateur'})
    record = get_record(db, Utilisateur, user_id)
    protect_last_admin(db, record, '', False)
    db.delete(record)
    commit(db)
