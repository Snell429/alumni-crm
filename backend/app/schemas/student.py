from datetime import date
from typing import Annotated, Literal

from pydantic import EmailStr, Field, model_validator

from app.schemas.common import Schema
from app.schemas.common import PositiveID


class StudentCreate(Schema):
    matricule: Annotated[str | None, Field(max_length=30, description='Genere automatiquement ; une valeur fournie a la creation est ignoree')] = None
    nom: Annotated[str, Field(min_length=1, max_length=80)]
    prenom: Annotated[str, Field(min_length=1, max_length=80)]
    email: Annotated[EmailStr, Field(max_length=150)]
    telephone: Annotated[str | None, Field(max_length=30)] = None
    etablissement_origine: Annotated[str | None, Field(max_length=150)] = None
    diplome_anterieur: Annotated[str | None, Field(max_length=150)] = None
    date_inscription: date = Field(default_factory=date.today)
    statut: Literal['inscrit', 'diplome', 'alumni', 'abandon'] = 'inscrit'


class StudentRead(StudentCreate):
    id_etudiant: int
    matricule: str


class StudentEnrollmentCreate(StudentCreate):
    id_formation: PositiveID | None = None
    id_promotion: PositiveID | None = None

    @model_validator(mode='after')
    def enrollment_pair(self):
        if (self.id_formation is None) != (self.id_promotion is None):
            raise ValueError('Formation et promotion doivent etre renseignees ensemble')
        return self


class StudentCreated(StudentRead):
    compte: dict | None = None
    invitation: str = 'smtp_non_configure'


class AlumniCreate(Schema):
    date_passage_alumni: date = Field(default_factory=date.today)
    disponible_mentorat: bool = False
    accueille_stagiaires: bool = False


class AlumniRead(AlumniCreate):
    id_etudiant: int


class Graduation(Schema):
    id_inscription: PositiveID
    id_diplome: PositiveID
    date_obtention: date
    mention: Annotated[str | None, Field(max_length=30)] = None
    passage_alumni: bool = True
