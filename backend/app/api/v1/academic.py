from fastapi import APIRouter
from app.api.resources import resource_router
from app.models import Formation, Inscription, Promotion
from app.schemas.academic import FormationCreate, FormationRead, InscriptionCreate, InscriptionRead, PromotionCreate, PromotionRead

router = APIRouter()
router.include_router(resource_router('/formations', Formation, FormationCreate, FormationRead))
router.include_router(resource_router('/promotions', Promotion, PromotionCreate, PromotionRead))
router.include_router(resource_router('/inscriptions', Inscription, InscriptionCreate, InscriptionRead, personal=True))
