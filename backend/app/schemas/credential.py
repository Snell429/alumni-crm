from datetime import date
from typing import Annotated
from pydantic import Field
from app.schemas.common import PositiveID, Schema


class DiplomaCreate(Schema):
    id_formation: PositiveID
    intitule: Annotated[str, Field(min_length=1, max_length=150)]


class DiplomaRead(DiplomaCreate):
    id_diplome: int


class CertificationCreate(Schema):
    nom: Annotated[str, Field(min_length=1, max_length=150)]
    organisme: Annotated[str, Field(min_length=1, max_length=150)]


class CertificationRead(CertificationCreate):
    id_certification: int


class DiplomaAwardCreate(Schema):
    id_etudiant: PositiveID
    id_diplome: PositiveID
    date_obtention: date
    mention: Annotated[str | None, Field(max_length=30)] = None


class CertificationAwardCreate(Schema):
    id_etudiant: PositiveID
    id_certification: PositiveID
    date_obtention: date
    date_expiration: date | None = None
