from datetime import date
from fastapi import APIRouter, Query
from app.api.deps import CurrentUser, Db, READERS, require_roles
from app.schemas.analytics import Indicators
from app.services.stats_service import dashboard, indicators

router = APIRouter(prefix='/analytics', tags=['Indicateurs insertion'])


@router.get('/dashboard')
def dashboard_data(db: Db, user: CurrentUser, date_reference: date | None = None,
                   id_promotion: int | None = Query(None, gt=0), secteur: str | None = None,
                   id_entreprise: int | None = Query(None, gt=0), q: str | None = Query(None, max_length=150),
                   statut: str | None = None):
    require_roles(user, READERS)
    return dashboard(db, date_reference or date.today(), id_promotion, secteur, id_entreprise, q, statut)


@router.get('/insertion', response_model=Indicators)
def insertion(db: Db, user: CurrentUser, date_reference: date | None = None,
              id_promotion: int | None = Query(None, gt=0), secteur: str | None = None,
              id_entreprise: int | None = Query(None, gt=0)):
    require_roles(user, READERS)
    return indicators(db, date_reference or date.today(), id_promotion, secteur, id_entreprise)
