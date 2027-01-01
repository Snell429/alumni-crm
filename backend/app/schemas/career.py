from datetime import date
from decimal import Decimal
from typing import Annotated, Literal
from pydantic import Field
from app.schemas.common import PositiveID, Schema


class CompanyCreate(Schema):
    nom: Annotated[str, Field(min_length=1, max_length=150)]
    secteur: Annotated[str | None, Field(max_length=100)] = None
    ville: Annotated[str | None, Field(max_length=80)] = None
    pays: Annotated[str, Field(min_length=1, max_length=80)] = 'Cameroun'


class CompanyRead(CompanyCreate):
    id_entreprise: int


class ExperienceCreate(Schema):
    id_etudiant: PositiveID
    id_entreprise: PositiveID
    poste: Annotated[str, Field(min_length=1, max_length=150)]
    type_contrat: Literal['CDI', 'CDD', 'stage', 'independant']
    date_debut: date
    date_fin: date | None = None
    salaire: Annotated[Decimal | None, Field(ge=0, max_digits=12, decimal_places=2)] = None
    lie_formation: bool | None = None
    description: Annotated[str | None, Field(max_length=20000)] = None


class ExperienceRead(ExperienceCreate):
    id_experience: int
    date_mise_a_jour: date
