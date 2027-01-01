"""Import explicite des informations professionnelles et du reseau alumni."""

from datetime import date
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import Field, model_validator
from sqlalchemy import func, select

from app.models import (Alumni, Campagne, Certification, Consentement, Entreprise, Experience,
                        ObtentionCertification, Solliciter)
from app.schemas.career import CompanyCreate, ExperienceCreate
from app.schemas.common import PositiveID, Schema
from app.schemas.credential import CertificationCreate, CertificationAwardCreate
from app.schemas.engagement import CampaignCreate, ConsentCreate, SolicitationCreate

PROFILE_HEADERS = [
    'poste', 'type_contrat', 'id_entreprise', 'entreprise', 'secteur', 'ville', 'pays',
    'experience_date_debut', 'experience_date_fin', 'salaire', 'lie_formation', 'description_experience',
    'experience_date_mise_a_jour', 'id_certification', 'certification', 'organisme_certification',
    'certification_date_obtention', 'certification_date_expiration',
    'finalite', 'consentement_accorde', 'date_accord', 'date_retrait',
    'id_campagne', 'campagne', 'campagne_date_lancement', 'campagne_date_cloture',
    'date_envoi', 'date_relance', 'date_reponse', 'disponible_mentorat', 'accueille_stagiaires',
]


class ProfileImport(Schema):
    poste: Annotated[str | None, Field(max_length=150)] = None
    type_contrat: Literal['CDI', 'CDD', 'stage', 'independant'] | None = None
    id_entreprise: PositiveID | None = None
    entreprise: Annotated[str | None, Field(max_length=150)] = None
    secteur: Annotated[str | None, Field(max_length=100)] = None
    ville: Annotated[str | None, Field(max_length=80)] = None
    pays: Annotated[str | None, Field(max_length=80)] = None
    experience_date_debut: date | None = None
    experience_date_fin: date | None = None
    salaire: Annotated[Decimal | None, Field(ge=0, max_digits=12, decimal_places=2)] = None
    lie_formation: bool | None = None
    description_experience: Annotated[str | None, Field(max_length=20000)] = None
    experience_date_mise_a_jour: date | None = None
    id_certification: PositiveID | None = None
    certification: Annotated[str | None, Field(max_length=150)] = None
    organisme_certification: Annotated[str | None, Field(max_length=150)] = None
    certification_date_obtention: date | None = None
    certification_date_expiration: date | None = None
    finalite: Annotated[str | None, Field(max_length=50)] = None
    consentement_accorde: bool | None = None
    date_accord: date | None = None
    date_retrait: date | None = None
    id_campagne: PositiveID | None = None
    campagne: Annotated[str | None, Field(max_length=150)] = None
    campagne_date_lancement: date | None = None
    campagne_date_cloture: date | None = None
    date_envoi: date | None = None
    date_relance: date | None = None
    date_reponse: date | None = None
    disponible_mentorat: bool | None = None
    accueille_stagiaires: bool | None = None

    @model_validator(mode='after')
    def profile_consistency(self):
        if any(v is not None for v in (self.poste, self.type_contrat, self.entreprise, self.id_entreprise,
            self.experience_date_debut, self.experience_date_fin, self.salaire, self.lie_formation,
            self.description_experience, self.experience_date_mise_a_jour, self.secteur, self.ville, self.pays)):
            if not self.poste or not self.type_contrat or not self.experience_date_debut or not (self.entreprise or self.id_entreprise):
                raise ValueError('Experience : poste, type_contrat, entreprise et experience_date_debut requis ensemble')
            if self.experience_date_fin and self.experience_date_fin < self.experience_date_debut:
                raise ValueError('La fin de l experience doit suivre son debut')
            if self.experience_date_mise_a_jour and self.experience_date_mise_a_jour > date.today():
                raise ValueError('La mise a jour d experience ne peut pas etre future')
        if any(v is not None for v in (self.id_certification, self.certification, self.organisme_certification,
            self.certification_date_obtention, self.certification_date_expiration)):
            if not (self.id_certification or (self.certification and self.organisme_certification)) or not self.certification_date_obtention:
                raise ValueError('Certification : nom et organisme (ou identifiant) et date d obtention requis')
            if self.certification_date_obtention > date.today():
                raise ValueError('Une certification obtenue ne peut pas avoir une date future')
            if self.certification_date_expiration and self.certification_date_expiration <= self.certification_date_obtention:
                raise ValueError('L expiration de certification doit suivre son obtention')
        if self.consentement_accorde:
            if not self.finalite or not self.date_accord or self.date_accord > date.today():
                raise ValueError('Consentement : finalite et date_accord non future requises')
        elif self.date_accord or self.date_retrait:
            raise ValueError('Indiquez explicitement consentement_accorde=true pour importer un accord')
        if self.date_retrait and (not self.date_accord or not self.date_accord <= self.date_retrait <= date.today()):
            raise ValueError('Date de retrait du consentement incoherente')
        if self.campagne and (not self.campagne_date_lancement or not self.finalite):
            raise ValueError('Campagne : finalite et campagne_date_lancement requises')
        if self.campagne_date_cloture and (not self.campagne_date_lancement or self.campagne_date_cloture < self.campagne_date_lancement):
            raise ValueError('Dates de campagne incoherentes')
        if any(v is not None for v in (self.date_envoi, self.date_relance, self.date_reponse)):
            if not (self.id_campagne or self.campagne) or not self.date_envoi:
                raise ValueError('Sollicitation : campagne et date_envoi requises')
            if getattr(self, 'statut', None) != 'alumni':
                raise ValueError('Les sollicitations de campagne sont reservees aux profils alumni')
            for value in (self.date_envoi, self.date_relance, self.date_reponse):
                if value and value > date.today():
                    raise ValueError('Les dates de contact ou de reponse ne peuvent pas etre futures')
            if self.date_relance and self.date_relance < self.date_envoi or self.date_reponse and self.date_reponse < self.date_envoi:
                raise ValueError('Une relance ou reponse doit suivre l envoi')
        if getattr(self, 'statut', None) != 'alumni' and (self.disponible_mentorat or self.accueille_stagiaires):
            raise ValueError('Les preferences alumni exigent le statut alumni')
        return self


def reference(db, model, key, conditions, data, create_references, label):
    statement = select(model).where(*conditions)
    if key is not None:
        statement = statement.where(getattr(model, next(iter(model.__table__.primary_key)).key) == key)
    matches = db.scalars(statement).all()
    if len(matches) > 1:
        raise ValueError(f'{label} ambigu : utilisez son identifiant')
    if matches:
        return matches[0]
    if key is not None or not create_references:
        raise ValueError(f'{label} inexistant ou incoherent ; verifiez les references ou autorisez leur creation')
    record = model(**data())
    db.add(record)
    db.flush()
    return record


def save_profile(db, student, payload, create_references):
    counts = dict.fromkeys(('experiences', 'certifications', 'consentements', 'sollicitations'), 0)
    if payload.poste:
        conditions = []
        for field in ('nom', 'ville', 'pays'):
            value = payload.entreprise if field == 'nom' else getattr(payload, field)
            if value:
                conditions.append(func.lower(getattr(Entreprise, field)) == value.lower())
        company = reference(db, Entreprise, payload.id_entreprise, conditions,
            lambda: CompanyCreate(nom=payload.entreprise, secteur=payload.secteur, ville=payload.ville, pays=payload.pays or 'Cameroun').model_dump(),
            create_references, 'Entreprise')
        data = ExperienceCreate(id_etudiant=student.id_etudiant, id_entreprise=company.id_entreprise,
            poste=payload.poste, type_contrat=payload.type_contrat, date_debut=payload.experience_date_debut,
            date_fin=payload.experience_date_fin, salaire=payload.salaire, lie_formation=payload.lie_formation,
            description=payload.description_experience).model_dump()
        matches = db.scalars(select(Experience).where(Experience.id_etudiant == student.id_etudiant,
            Experience.id_entreprise == company.id_entreprise, Experience.poste == payload.poste,
            Experience.date_debut == payload.experience_date_debut)).all()
        if len(matches) > 1:
            raise ValueError('Experience deja presente plusieurs fois : corrigez la fiche avant import')
        job = matches[0] if matches else Experience()
        for field, value in data.items():
            setattr(job, field, value)
        job.date_mise_a_jour = payload.experience_date_mise_a_jour or date.today()
        db.add(job)
        counts['experiences'] = 1
    if payload.certification_date_obtention:
        conditions = []
        if payload.certification:
            conditions.append(func.lower(Certification.nom) == payload.certification.lower())
        if payload.organisme_certification:
            conditions.append(func.lower(Certification.organisme) == payload.organisme_certification.lower())
        cert = reference(db, Certification, payload.id_certification, conditions,
            lambda: CertificationCreate(nom=payload.certification, organisme=payload.organisme_certification).model_dump(),
            create_references, 'Certification')
        data = CertificationAwardCreate(id_etudiant=student.id_etudiant, id_certification=cert.id_certification,
            date_obtention=payload.certification_date_obtention, date_expiration=payload.certification_date_expiration).model_dump()
        award = db.get(ObtentionCertification, (student.id_etudiant, cert.id_certification)) or ObtentionCertification()
        for field, value in data.items():
            setattr(award, field, value)
        db.add(award)
        counts['certifications'] = 1
    if payload.consentement_accorde:
        data = ConsentCreate(id_etudiant=student.id_etudiant, finalite=payload.finalite,
            date_accord=payload.date_accord, date_retrait=payload.date_retrait).model_dump()
        matches = db.scalars(select(Consentement).where(Consentement.id_etudiant == student.id_etudiant,
            Consentement.finalite == payload.finalite, Consentement.date_accord == payload.date_accord)).all()
        if len(matches) > 1:
            raise ValueError('Historique de consentement ambigu pour cette date')
        if matches:
            consent = matches[0]
            if consent.date_retrait is not None and payload.date_retrait != consent.date_retrait:
                raise ValueError('Un consentement retire ne peut pas etre reactive ou reecrit par import')
            consent.date_retrait = payload.date_retrait
        else:
            consent = Consentement(**data)
            db.add(consent)
        counts['consentements'] = 1
    alumni = db.get(Alumni, student.id_etudiant)
    if alumni:
        for field in ('disponible_mentorat', 'accueille_stagiaires'):
            if getattr(payload, field) is not None:
                setattr(alumni, field, getattr(payload, field))
    db.flush()
    if payload.campagne or payload.id_campagne:
        conditions = []
        if payload.campagne:
            conditions.append(func.lower(Campagne.titre) == payload.campagne.lower())
        if payload.finalite:
            conditions.append(Campagne.finalite == payload.finalite)
        campaign = reference(db, Campagne, payload.id_campagne, conditions,
            lambda: CampaignCreate(titre=payload.campagne, finalite=payload.finalite,
                date_lancement=payload.campagne_date_lancement, date_cloture=payload.campagne_date_cloture).model_dump(),
            create_references, 'Campagne')
        if payload.campagne_date_lancement and campaign.date_lancement != payload.campagne_date_lancement or payload.campagne_date_cloture and campaign.date_cloture != payload.campagne_date_cloture:
            raise ValueError('Les dates fournies ne correspondent pas a la campagne existante')
        if payload.date_envoi:
            if alumni is None or payload.date_envoi < alumni.date_passage_alumni:
                raise ValueError('La sollicitation doit suivre le passage alumni')
            data = SolicitationCreate(id_campagne=campaign.id_campagne, id_etudiant=student.id_etudiant,
                date_envoi=payload.date_envoi, date_relance=payload.date_relance, date_reponse=payload.date_reponse).model_dump()
            last_contact = payload.date_relance or payload.date_envoi
            if payload.date_envoi < campaign.date_lancement or campaign.date_cloture and last_contact > campaign.date_cloture:
                raise ValueError('Contact en dehors des dates de campagne')
            invitation = db.get(Solliciter, (campaign.id_campagne, student.id_etudiant))
            new_contact = invitation is None or invitation.date_envoi != payload.date_envoi or (payload.date_relance and invitation.date_relance != payload.date_relance)
            if new_contact:
                if campaign.finalite == 'mentorat' and not alumni.disponible_mentorat:
                    raise ValueError('Un alumni disponible pour le mentorat est requis')
                consent = db.scalar(select(Consentement).where(Consentement.id_etudiant == student.id_etudiant,
                    Consentement.finalite == campaign.finalite, Consentement.date_retrait.is_(None),
                    Consentement.date_accord <= payload.date_envoi))
                if consent is None:
                    raise ValueError('Consentement actif correspondant a la campagne requis avant le contact')
            invitation = invitation or Solliciter()
            for field, value in data.items():
                setattr(invitation, field, value)
            db.add(invitation)
            counts['sollicitations'] = 1
    db.flush()
    return counts
