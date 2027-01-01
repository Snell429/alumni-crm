from sqlalchemy import (
    CheckConstraint,
    Column,
    Date,
    ForeignKey,
    Identity,
    Index,
    Integer,
    String,
    text,
)

from app.db.base import Base


class Consentement(Base):
    __tablename__ = 'consentement'
    __table_args__ = (
        CheckConstraint('date_retrait IS NULL OR date_retrait >= date_accord'),
    )

    id_consentement = Column(Integer, Identity(always=True), primary_key=True)
    id_etudiant = Column(Integer, ForeignKey('etudiant.id_etudiant', ondelete="CASCADE"), nullable=False)
    finalite = Column(String(50), nullable=False)
    date_accord = Column(Date, nullable=False)
    date_retrait = Column(Date, nullable=True)


class Campagne(Base):
    __tablename__ = 'campagne'
    __table_args__ = (
        CheckConstraint('date_cloture IS NULL OR date_cloture >= date_lancement'),
        CheckConstraint("finalite IN ('enquete_insertion', 'newsletter', 'mentorat', 'contact_reseau')", name='ck_campagne_finalite'),
    )

    id_campagne = Column(Integer, Identity(always=True), primary_key=True)
    titre = Column(String(150), nullable=False)
    finalite = Column(String(50), nullable=False, server_default=text("'enquete_insertion'"))
    date_lancement = Column(Date, nullable=False)
    date_cloture = Column(Date, nullable=True)


class Solliciter(Base):
    __tablename__ = 'solliciter'
    __table_args__ = (
        CheckConstraint('date_relance IS NULL OR date_relance >= date_envoi'),
        CheckConstraint('date_reponse IS NULL OR date_reponse >= date_envoi'),
    )

    id_campagne = Column(Integer, ForeignKey('campagne.id_campagne', ondelete="CASCADE"), primary_key=True)
    id_etudiant = Column(Integer, ForeignKey('alumni.id_etudiant', ondelete="CASCADE"), primary_key=True)
    date_envoi = Column(Date, nullable=False)
    date_relance = Column(Date, nullable=True)
    date_reponse = Column(Date, nullable=True)

Index("uq_consentement_actif", Consentement.id_etudiant, Consentement.finalite, unique=True, postgresql_where=Consentement.date_retrait.is_(None))
