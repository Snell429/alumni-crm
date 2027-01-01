from datetime import date

from fastapi import APIRouter, HTTPException, Query, Response, BackgroundTasks
from sqlalchemy import func, select
from sqlalchemy.exc import DBAPIError

from app.api.deps import CurrentUser, Db, READERS, STAFF, require_roles, require_student
from app.api.helpers import as_dict, commit, get_record, validated_update
from app.api.resources import Page
from app.models import (Alumni, Consentement, Etudiant, Experience, Inscription,
                        ObtentionCertification, ObtentionDiplome, Utilisateur)
from app.schemas.common import patch_schema
from app.schemas.student import AlumniCreate, AlumniRead, Graduation, StudentCreate, StudentRead
from app.models import Diplome
from app.services.alumni_service import promote
from app.services.student_queries import students_query
from app.services.matricule_service import generate_matricule
from app.services.student_account_service import ensure_student_account
from app.schemas.student import StudentEnrollmentCreate, StudentCreated
from app.models import Formation, Promotion
from app.services.invitation_service import queue_invitations

router = APIRouter(prefix='/students', tags=['Etudiants et alumni'])
alumni_router = APIRouter(prefix='/alumni', tags=['Profils alumni'])
StudentPatch = patch_schema(StudentCreate)
AlumniPatch = patch_schema(AlumniCreate)


@alumni_router.get('', response_model=Page[AlumniRead])
def list_alumni(db: Db, user: CurrentUser, skip: int = Query(0, ge=0), limit: int = Query(50, ge=1, le=200)):
    stmt = select(Alumni)
    if user.role not in READERS:
        stmt = stmt.where(Alumni.id_etudiant == user.id_etudiant)
    total = db.scalar(select(func.count()).select_from(stmt.subquery()))
    return {'items': db.scalars(stmt.order_by(Alumni.id_etudiant).offset(skip).limit(limit)).all(), 'total': total, 'skip': skip, 'limit': limit}


@router.post('/{student_id}/graduate', response_model=StudentRead)
def graduate(student_id: int, payload: Graduation, db: Db, user: CurrentUser):
    require_roles(user, STAFF)
    student = db.scalar(select(Etudiant).where(Etudiant.id_etudiant == student_id).with_for_update())
    if student is None:
        raise HTTPException(404, 'Etudiant introuvable')
    inscription = get_record(db, Inscription, payload.id_inscription)
    diploma = get_record(db, Diplome, payload.id_diplome)
    if inscription.id_etudiant != student_id or inscription.id_formation != diploma.id_formation:
        raise HTTPException(422, 'Le diplome doit correspondre a la formation de cette inscription')
    if inscription.statut != 'en_cours' or not inscription.date_debut <= payload.date_obtention <= date.today():
        raise HTTPException(422, 'Inscription ou date de diplome invalide')
    if db.get(Alumni, student_id):
        raise HTTPException(409, 'Ce profil est deja alumni')
    award = db.get(ObtentionDiplome, (student_id, payload.id_diplome))
    if award and award.date_obtention != payload.date_obtention:
        raise HTTPException(409, 'Une obtention existe deja avec une autre date')
    if award is None:
        db.add(ObtentionDiplome(id_etudiant=student_id, id_diplome=payload.id_diplome,
                               date_obtention=payload.date_obtention, mention=payload.mention))
    inscription.date_fin, inscription.statut = payload.date_obtention, 'terminee'
    student.statut = 'alumni' if payload.passage_alumni else 'diplome'
    if payload.passage_alumni:
        db.add(Alumni(id_etudiant=student_id, date_passage_alumni=payload.date_obtention))
    commit(db)
    db.refresh(student)
    return student


@router.get('', response_model=Page[StudentRead])
def list_students(db: Db, user: CurrentUser, q: str | None = Query(None, max_length=150),
                  id_promotion: int | None = Query(None, gt=0), secteur: str | None = None,
                  id_entreprise: int | None = Query(None, gt=0), statut: str | None = None,
                  alumni_only: bool = False, skip: int = Query(0, ge=0), limit: int = Query(50, ge=1, le=200)):
    stmt = students_query(q, id_promotion, secteur, id_entreprise, statut, alumni_only)
    if user.role not in READERS:
        stmt = stmt.where(Etudiant.id_etudiant == user.id_etudiant)
    total = db.scalar(select(func.count()).select_from(stmt.subquery()))
    return {'items': db.scalars(stmt.order_by(Etudiant.id_etudiant).offset(skip).limit(limit)).all(), 'total': total, 'skip': skip, 'limit': limit}


@router.post('', response_model=StudentCreated, status_code=201)
def create_student(payload: StudentEnrollmentCreate, db: Db, user: CurrentUser, response: Response, background: BackgroundTasks):
    require_roles(user, STAFF)
    if payload.statut not in ('inscrit', 'abandon'):
        raise HTTPException(422, 'Enregistrez le parcours et le diplome via la validation ou un import complet')
    if payload.id_formation:
        get_record(db, Formation, payload.id_formation)
        get_record(db, Promotion, payload.id_promotion)
    data = payload.model_dump(exclude={'id_formation', 'id_promotion'})
    data['matricule'] = generate_matricule(db, payload.date_inscription)
    record = Etudiant(**data)
    db.add(record)
    try:
        db.flush()
        credentials = ensure_student_account(db, record)
        if payload.id_formation:
            db.add(Inscription(id_etudiant=record.id_etudiant, id_formation=payload.id_formation,
                               id_promotion=payload.id_promotion, date_debut=record.date_inscription,
                               statut='abandonnee' if record.statut == 'abandon' else 'en_cours'))
    except ValueError as error:
        db.rollback()
        raise HTTPException(409, str(error)) from None
    except DBAPIError as error:
        db.rollback()
        if getattr(error.orig, 'sqlstate', None) == '23505':
            raise HTTPException(409, 'Email ou matricule deja utilise') from None
        raise HTTPException(503, 'Creation du profil et de son compte impossible') from None
    except Exception:
        db.rollback()
        raise
    commit(db)
    db.refresh(record)
    response.headers['Cache-Control'] = 'no-store'
    return {**as_dict(record), 'compte': credentials,
            'invitation': queue_invitations(background, [credentials] if credentials else [])}


@router.get('/{student_id}', response_model=StudentRead)
def read_student(student_id: int, db: Db, user: CurrentUser):
    require_student(user, student_id)
    return get_record(db, Etudiant, student_id)


@router.get('/{student_id}/profile')
def full_profile(student_id: int, db: Db, user: CurrentUser):
    require_student(user, student_id)
    record = get_record(db, Etudiant, student_id)
    result = {'etudiant': as_dict(record), 'alumni': None}
    alumni = db.get(Alumni, student_id)
    if alumni:
        result['alumni'] = as_dict(alumni)
    for label, model in [('inscriptions', Inscription), ('diplomes', ObtentionDiplome),
                          ('certifications', ObtentionCertification), ('experiences', Experience), ('consentements', Consentement)]:
        result[label] = [as_dict(item) for item in db.scalars(select(model).where(model.id_etudiant == student_id))]
    return result


@router.patch('/{student_id}', response_model=StudentRead)
def update_student(student_id: int, payload: StudentPatch, db: Db, user: CurrentUser):
    require_student(user, student_id)
    if user.role not in STAFF:
        require_roles(user, {'alumni'})
        if payload.model_fields_set & {'matricule', 'statut', 'date_inscription'}:
            raise HTTPException(403, 'Ces champs sont reserves a la scolarite')
    record = get_record(db, Etudiant, student_id)
    if 'matricule' in payload.model_fields_set:
        raise HTTPException(422, 'Le matricule est attribue automatiquement et ne se modifie pas dans ce formulaire')
    alumni = db.get(Alumni, student_id)
    if alumni and payload.statut not in (None, 'alumni'):
        raise HTTPException(422, 'Un profil alumni doit conserver le statut alumni')
    if not alumni and payload.statut == 'alumni':
        raise HTTPException(422, 'Utilisez l action de passage alumni apres enregistrement du diplome')
    if payload.statut == 'diplome' and not db.scalar(select(ObtentionDiplome).where(ObtentionDiplome.id_etudiant == student_id)):
        raise HTTPException(422, 'Enregistrez le diplome avant de choisir le statut diplome')
    old_email = record.email
    validated_update(record, payload, StudentCreate)
    if record.email.lower() != old_email.lower():
        account = db.scalar(select(Utilisateur).where(Utilisateur.id_etudiant == student_id))
        # Conserve les identifiants de connexion volontairement distincts de la fiche.
        if account and account.role == 'alumni' and account.email.lower() == old_email.lower():
            account.email = record.email
            account.invitation_hash = None
            account.invitation_expiration = None
            account.invitation_envoyee = None
            account.invitation_erreur = False
    commit(db)
    db.refresh(record)
    return record


@router.delete('/{student_id}', status_code=204)
def delete_student(student_id: int, db: Db, user: CurrentUser):
    require_roles(user, {'administrateur'})
    record = get_record(db, Etudiant, student_id)
    linked_admin = db.scalar(select(Utilisateur).where(Utilisateur.id_etudiant == student_id, Utilisateur.role == 'administrateur'))
    if linked_admin:
        raise HTTPException(409, 'Detachez le compte administrateur avant de supprimer ce profil')
    db.delete(record)
    commit(db)


@router.post('/{student_id}/alumni', response_model=AlumniRead, status_code=201)
def promote_student(student_id: int, payload: AlumniCreate, db: Db, user: CurrentUser):
    require_roles(user, STAFF)
    record = promote(db, get_record(db, Etudiant, student_id), payload)
    commit(db)
    db.refresh(record)
    return record


@router.patch('/{student_id}/alumni', response_model=AlumniRead)
def alumni_preferences(student_id: int, payload: AlumniPatch, db: Db, user: CurrentUser):
    require_student(user, student_id)
    require_roles(user, STAFF | {'alumni'})
    if user.role == 'alumni' and 'date_passage_alumni' in payload.model_fields_set:
        raise HTTPException(403, 'Date reservee a la scolarite')
    record = get_record(db, Alumni, student_id)
    validated_update(record, payload, AlumniCreate)
    commit(db)
    db.refresh(record)
    return record
