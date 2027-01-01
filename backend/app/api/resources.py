"""Routes CRUD partagees, avec validation complete des mises a jour."""

from datetime import date
from typing import Generic, TypeVar

from fastapi import APIRouter, HTTPException, Query
from sqlalchemy import func, inspect, or_, select

from app.api.deps import CurrentUser, Db, READERS, STAFF, require_roles, require_student
from app.api.helpers import commit, get_record, validated_update
from app.schemas.common import Schema, patch_schema
from app.models import Diplome, Inscription, ObtentionDiplome

T = TypeVar('T')


class Page(Schema, Generic[T]):
    items: list[T]
    total: int
    skip: int
    limit: int


def resource_router(prefix, model, create_schema, read_schema, *, personal=False, self_write=False, deletable=True):
    router = APIRouter(prefix=prefix, tags=[prefix.strip('/')])
    patch = patch_schema(create_schema)
    primary = [c.key for c in inspect(model).primary_key]
    path = '/{record_id}' + ('/{second_id}' if len(primary) == 2 else '')

    def academic_integrity(db):
        enrolled = select(Inscription.id_inscription).where(
            Inscription.id_etudiant == ObtentionDiplome.id_etudiant,
            Inscription.id_formation == Diplome.id_formation,
        ).correlate(ObtentionDiplome, Diplome).exists()
        invalid = db.scalar(select(ObtentionDiplome.id_etudiant).join(Diplome).where(~enrolled).limit(1))
        if invalid is not None:
            raise HTTPException(422, 'Un diplome obtenu exige au moins une inscription dans sa formation')

    validator = academic_integrity if model in (Diplome, Inscription) else None

    def authorize(user, record, write=False):
        if personal:
            require_student(user, record.id_etudiant)
        if write:
            require_roles(user, STAFF | ({'alumni'} if self_write else set()))

    def key(record_id, second_id):
        return (record_id, second_id) if len(primary) == 2 else record_id

    @router.get('', response_model=Page[read_schema])
    def listing(db: Db, user: CurrentUser, skip: int = Query(0, ge=0), limit: int = Query(50, ge=1, le=200),
                id_etudiant: int | None = Query(None, gt=0), id_formation: int | None = Query(None, gt=0),
                id_promotion: int | None = Query(None, gt=0), id_entreprise: int | None = Query(None, gt=0),
                id_campagne: int | None = Query(None, gt=0), q: str | None = Query(None, max_length=150)):
        stmt = select(model)
        if personal and user.role not in READERS:
            stmt = stmt.where(model.id_etudiant == user.id_etudiant)
        for field, value in {'id_etudiant': id_etudiant, 'id_formation': id_formation, 'id_promotion': id_promotion, 'id_entreprise': id_entreprise, 'id_campagne': id_campagne}.items():
            if value is not None:
                if not hasattr(model, field):
                    raise HTTPException(422, f'Filtre non disponible : {field}')
                stmt = stmt.where(getattr(model, field) == value)
        if q:
            fields = [getattr(model, n) for n in ('nom', 'intitule', 'titre', 'poste', 'organisme') if hasattr(model, n)]
            if not fields:
                raise HTTPException(422, 'Recherche textuelle non disponible ici')
            stmt = stmt.where(or_(*(c.icontains(q, autoescape=True) for c in fields)))
        total = db.scalar(select(func.count()).select_from(stmt.subquery()))
        return {'items': db.scalars(stmt.order_by(*(getattr(model, n) for n in primary)).offset(skip).limit(limit)).all(), 'total': total, 'skip': skip, 'limit': limit}

    @router.post('', response_model=read_schema, status_code=201)
    def create(payload: create_schema, db: Db, user: CurrentUser):
        record = model(**payload.model_dump())
        authorize(user, record, write=True)
        db.add(record)
        commit(db, validate=validator)
        db.refresh(record)
        return record

    @router.get(path, response_model=read_schema)
    def retrieve(record_id: int, db: Db, user: CurrentUser, second_id: int | None = None):
        record = get_record(db, model, key(record_id, second_id))
        authorize(user, record)
        return record

    @router.patch(path, response_model=read_schema)
    def update(record_id: int, payload: patch, db: Db, user: CurrentUser, second_id: int | None = None):
        record = get_record(db, model, key(record_id, second_id))
        authorize(user, record, write=True)
        changes = payload.model_dump(exclude_unset=True)
        if any(name in changes and changes[name] != getattr(record, name) for name in primary):
            raise HTTPException(422, 'Les cles primaires ne sont pas modifiables')
        if personal and 'id_etudiant' in changes:
            require_student(user, changes['id_etudiant'])
        validated_update(record, payload, create_schema)
        if hasattr(record, 'date_mise_a_jour'):
            record.date_mise_a_jour = date.today()
        commit(db, validate=validator)
        db.refresh(record)
        return record

    if deletable:
        @router.delete(path, status_code=204)
        def delete(record_id: int, db: Db, user: CurrentUser, second_id: int | None = None):
            record = get_record(db, model, key(record_id, second_id))
            authorize(user, record, write=True)
            db.delete(record)
            commit(db, validate=validator)

    return router
