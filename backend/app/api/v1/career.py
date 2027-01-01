from fastapi import APIRouter
from app.api.resources import resource_router
from app.models import Entreprise, Experience
from app.schemas.career import CompanyCreate, CompanyRead, ExperienceCreate, ExperienceRead

router = APIRouter()
router.include_router(resource_router('/companies', Entreprise, CompanyCreate, CompanyRead))
router.include_router(resource_router('/experiences', Experience, ExperienceCreate, ExperienceRead, personal=True, self_write=True))
