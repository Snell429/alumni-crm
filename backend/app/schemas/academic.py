from datetime import date
from typing import Annotated, Literal
from pydantic import Field
from app.schemas.common import PositiveID, Schema


class FormationCreate(Schema):
    nom: Annotated[str, Field(min_length=1, max_length=150)]
    niveau: Annotated[str, Field(min_length=1, max_length=30)]
    specialite: Annotated[str | None, Field(max_length=100)] = None


class FormationRead(FormationCreate):
    id_formation: int


class PromotionCreate(Schema):
    annee: Annotated[int, Field(ge=1950, le=2100)]


class PromotionRead(PromotionCreate):
    id_promotion: int


class InscriptionCreate(Schema):
    id_etudiant: PositiveID
    id_formation: PositiveID
    id_promotion: PositiveID
    date_debut: date
    date_fin: date | None = None
    statut: Literal['en_cours', 'terminee', 'abandonnee'] = 'en_cours'


class InscriptionRead(InscriptionCreate):
    id_inscription: int
