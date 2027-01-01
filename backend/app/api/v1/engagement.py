from datetime import date, timedelta

from fastapi import APIRouter, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert

from app.api.deps import CurrentUser, Db, READERS, STAFF, require_roles, require_student
from app.api.helpers import commit, get_record, validated_update
from app.api.resources import resource_router
from app.models import Alumni, Campagne, Consentement, Etudiant, Solliciter
from app.schemas.common import Withdrawal, patch_schema
from app.schemas.engagement import CampaignCreate, CampaignRead, ConsentCreate, ConsentRead, SolicitationCreate

router = APIRouter(tags=['Consentements et campagnes'])
router.include_router(resource_router('/campaigns', Campagne, CampaignCreate, CampaignRead))
SolicitationPatch = patch_schema(SolicitationCreate)


def active_consent(student_id, purpose='contact_reseau'):
    return select(Consentement.id_consentement).where(
        Consentement.id_etudiant == student_id, Consentement.finalite == purpose,
        Consentement.date_accord <= date.today(), Consentement.date_retrait.is_(None),
    ).exists()


def eligible_targets(purpose, mentors_only=False):
    stmt = select(Alumni.id_etudiant).where(active_consent(Alumni.id_etudiant, purpose))
    if purpose == 'mentorat' or mentors_only:
        stmt = stmt.where(Alumni.disponible_mentorat.is_(True))
    return stmt


@router.get('/consents', response_model=list[ConsentRead])
def list_consents(db: Db, user: CurrentUser, id_etudiant: int | None = Query(None, gt=0), skip: int = Query(0, ge=0), limit: int = Query(50, ge=1, le=200)):
    stmt = select(Consentement)
    if user.role not in READERS:
        stmt = stmt.where(Consentement.id_etudiant == user.id_etudiant)
    if id_etudiant:
        stmt = stmt.where(Consentement.id_etudiant == id_etudiant)
    return db.scalars(stmt.order_by(Consentement.id_consentement).offset(skip).limit(limit)).all()


@router.post('/consents', response_model=ConsentRead, status_code=201)
def grant_consent(payload: ConsentCreate, db: Db, user: CurrentUser):
    require_roles(user, STAFF | {'alumni'})
    require_student(user, payload.id_etudiant)
    if payload.date_accord > date.today() or (payload.date_retrait and payload.date_retrait > date.today()):
        raise HTTPException(422, 'Un consentement ne peut pas etre enregistre dans le futur')
    record = Consentement(**payload.model_dump())
    db.add(record)
    commit(db)
    db.refresh(record)
    return record


@router.post('/consents/{consent_id}/withdraw', response_model=ConsentRead)
def withdraw_consent(consent_id: int, payload: Withdrawal, db: Db, user: CurrentUser):
    require_roles(user, STAFF | {'alumni'})
    record = get_record(db, Consentement, consent_id)
    require_student(user, record.id_etudiant)
    if record.date_retrait is not None:
        raise HTTPException(409, 'Consentement deja retire')
    if not record.date_accord <= payload.date_retrait <= date.today():
        raise HTTPException(422, 'Date de retrait incoherente')
    record.date_retrait = payload.date_retrait
    commit(db)
    db.refresh(record)
    return record


@router.get('/campaigns/{campaign_id}/targets')
def campaign_targets(campaign_id: int, db: Db, user: CurrentUser, mentors_only: bool = False, skip: int = Query(0, ge=0), limit: int = Query(50, ge=1, le=200)):
    require_roles(user, STAFF)
    campaign = get_record(db, Campagne, campaign_id)
    targets = select(Etudiant).where(Etudiant.id_etudiant.in_(eligible_targets(campaign.finalite, mentors_only)))
    return [{'id_etudiant': s.id_etudiant, 'nom': s.nom, 'prenom': s.prenom, 'email': s.email}
            for s in db.scalars(targets.order_by(Etudiant.id_etudiant).offset(skip).limit(limit))]


@router.get('/solicitations', response_model=list[SolicitationCreate])
def list_solicitations(db: Db, user: CurrentUser, id_campagne: int | None = Query(None, gt=0), skip: int = Query(0, ge=0), limit: int = Query(50, ge=1, le=200)):
    stmt = select(Solliciter)
    if user.role not in READERS:
        stmt = stmt.where(Solliciter.id_etudiant == user.id_etudiant)
    if id_campagne:
        stmt = stmt.where(Solliciter.id_campagne == id_campagne)
    return db.scalars(stmt.order_by(Solliciter.id_campagne, Solliciter.id_etudiant).offset(skip).limit(limit)).all()


def can_contact(db, record, mentors_only=False):
    campaign = get_record(db, Campagne, record.id_campagne)
    alumni = db.get(Alumni, record.id_etudiant)
    if not alumni or ((campaign.finalite == 'mentorat' or mentors_only) and not alumni.disponible_mentorat):
        raise HTTPException(422, 'Un alumni disponible pour le mentorat est requis pour cette campagne')
    if not db.scalar(select(active_consent(record.id_etudiant, campaign.finalite))):
        raise HTTPException(422, f'Consentement actif {campaign.finalite} requis')
    sent = record.date_relance or record.date_envoi
    if sent < campaign.date_lancement or (campaign.date_cloture and sent > campaign.date_cloture):
        raise HTTPException(422, 'La sollicitation doit se situer dans la campagne')


@router.post('/solicitations', response_model=SolicitationCreate, status_code=201)
def create_solicitation(payload: SolicitationCreate, db: Db, user: CurrentUser, mentors_only: bool = False):
    require_roles(user, STAFF)
    record = Solliciter(**payload.model_dump())
    can_contact(db, record, mentors_only)
    db.add(record)
    commit(db)
    return record


@router.patch('/solicitations/{campaign_id}/{student_id}', response_model=SolicitationCreate)
def update_solicitation(campaign_id: int, student_id: int, payload: SolicitationPatch, db: Db, user: CurrentUser):
    require_roles(user, STAFF)
    record = get_record(db, Solliciter, (campaign_id, student_id))
    if payload.model_fields_set & {'id_campagne', 'id_etudiant'}:
        raise HTTPException(422, 'Les identifiants ne sont pas modifiables')
    validated_update(record, payload, SolicitationCreate)
    if 'date_relance' in payload.model_fields_set and payload.date_relance:
        can_contact(db, record)
    commit(db)
    return record


@router.post('/campaigns/{campaign_id}/respond', response_model=SolicitationCreate)
def respond(campaign_id: int, db: Db, user: CurrentUser):
    require_roles(user, {'alumni'})
    record = get_record(db, Solliciter, (campaign_id, user.id_etudiant))
    if date.today() < record.date_envoi:
        raise HTTPException(422, 'La sollicitation est prevue pour une date future')
    record.date_reponse = date.today()
    commit(db)
    return record


@router.get('/campaigns/{campaign_id}/report')
def campaign_report(campaign_id: int, db: Db, user: CurrentUser):
    require_roles(user, READERS)
    get_record(db, Campagne, campaign_id)
    counts = db.execute(select(
        func.count(),
        func.count().filter(Solliciter.date_reponse.is_not(None)),
        func.count().filter(Solliciter.date_relance.is_not(None)),
    ).where(Solliciter.id_campagne == campaign_id)).one()
    return {'sollicitations': counts[0], 'reponses': counts[1], 'relances': counts[2],
            'taux_reponse': round(100 * counts[1] / counts[0], 2) if counts[0] else None}


@router.get('/campaigns/{campaign_id}/follow-ups', response_model=list[SolicitationCreate])
def pending_followups(campaign_id: int, db: Db, user: CurrentUser,
                     after_days: int = Query(30, ge=1, le=366),
                     skip: int = Query(0, ge=0), limit: int = Query(50, ge=1, le=200)):
    require_roles(user, STAFF)
    campaign = get_record(db, Campagne, campaign_id)
    if campaign.date_cloture and campaign.date_cloture < date.today():
        return []
    stmt = select(Solliciter).where(
        Solliciter.id_campagne == campaign_id, Solliciter.date_reponse.is_(None),
        func.coalesce(Solliciter.date_relance, Solliciter.date_envoi) <= date.today() - timedelta(days=after_days),
        active_consent(Solliciter.id_etudiant, campaign.finalite),
        Solliciter.id_etudiant.in_(eligible_targets(campaign.finalite)),
    )
    return db.scalars(stmt.order_by(Solliciter.date_envoi, Solliciter.id_etudiant).offset(skip).limit(limit)).all()


@router.post('/campaigns/{campaign_id}/launch')
def launch_campaign(campaign_id: int, db: Db, user: CurrentUser, mentors_only: bool = False):
    require_roles(user, STAFF)
    campaign = db.scalar(select(Campagne).where(Campagne.id_campagne == campaign_id).with_for_update())
    if campaign is None:
        raise HTTPException(404, 'Campagne introuvable')
    today = date.today()
    if campaign.date_lancement > today or (campaign.date_cloture and campaign.date_cloture < today):
        raise HTTPException(422, 'La campagne doit etre ouverte a la date du jour')
    targets = eligible_targets(campaign.finalite, mentors_only)
    # Une seule requete d'insertion, sans doublons si la campagne est relancee.
    source = select(Campagne.id_campagne, Alumni.id_etudiant, func.current_date()).select_from(Alumni).join(
        Campagne, Campagne.id_campagne == campaign_id,
    ).where(Alumni.id_etudiant.in_(targets))
    statement = insert(Solliciter).from_select(['id_campagne', 'id_etudiant', 'date_envoi'], source).on_conflict_do_nothing().returning(Solliciter.id_etudiant)
    count = len(db.scalars(statement).all())
    commit(db)
    return {'creees': count, 'message': 'Sollicitations enregistrees dans l application ; aucun email envoye'}
