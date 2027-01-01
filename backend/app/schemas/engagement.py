from datetime import date
from typing import Annotated, Literal
from pydantic import Field
from app.schemas.common import PositiveID, Schema


class ConsentCreate(Schema):
    id_etudiant: PositiveID
    finalite: Annotated[str, Field(min_length=1, max_length=50)]
    date_accord: date = Field(default_factory=date.today)
    date_retrait: date | None = None


class ConsentRead(ConsentCreate):
    id_consentement: int


class CampaignCreate(Schema):
    titre: Annotated[str, Field(min_length=1, max_length=150)]
    finalite: Literal['enquete_insertion', 'newsletter', 'mentorat', 'contact_reseau'] = 'enquete_insertion'
    date_lancement: date
    date_cloture: date | None = None


class CampaignRead(CampaignCreate):
    id_campagne: int


class SolicitationCreate(Schema):
    id_campagne: PositiveID
    id_etudiant: PositiveID
    date_envoi: date = Field(default_factory=date.today)
    date_relance: date | None = None
    date_reponse: date | None = None
