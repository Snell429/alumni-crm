from fastapi import APIRouter
from app.api.resources import resource_router
from app.models import Certification, Diplome, ObtentionCertification, ObtentionDiplome
from app.schemas.credential import (CertificationAwardCreate, CertificationCreate, CertificationRead,
    DiplomaAwardCreate, DiplomaCreate, DiplomaRead)

router = APIRouter()
router.include_router(resource_router('/diplomas', Diplome, DiplomaCreate, DiplomaRead))
router.include_router(resource_router('/certifications', Certification, CertificationCreate, CertificationRead))
router.include_router(resource_router('/diploma-awards', ObtentionDiplome, DiplomaAwardCreate, DiplomaAwardCreate, personal=True))
router.include_router(resource_router('/certification-awards', ObtentionCertification, CertificationAwardCreate, CertificationAwardCreate, personal=True, self_write=True))
