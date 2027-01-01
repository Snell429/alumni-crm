from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Column,
    Date,
    ForeignKey,
    Identity,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    text,
)

from app.db.base import Base


class Entreprise(Base):
    __tablename__ = 'entreprise'

    id_entreprise = Column(Integer, Identity(always=True), primary_key=True)
    nom = Column(String(150), nullable=False)
    secteur = Column(String(100), nullable=True)
    ville = Column(String(80), nullable=True)
    pays = Column(String(80), nullable=False, server_default=text("'Cameroun'"))


class Experience(Base):
    __tablename__ = 'experience'
    __table_args__ = (
        CheckConstraint('date_fin IS NULL OR date_fin >= date_debut'),
    )

    id_experience = Column(Integer, Identity(always=True), primary_key=True)
    id_etudiant = Column(Integer, ForeignKey('etudiant.id_etudiant', ondelete="CASCADE"), nullable=False)
    id_entreprise = Column(Integer, ForeignKey('entreprise.id_entreprise'), nullable=False)
    poste = Column(String(150), nullable=False)
    type_contrat = Column(String(20), CheckConstraint("type_contrat IN ('CDI', 'CDD', 'stage', 'independant')"), nullable=False)
    date_debut = Column(Date, nullable=False)
    date_fin = Column(Date, nullable=True)
    salaire = Column(Numeric(12,2), CheckConstraint('salaire >= 0'), nullable=True)
    lie_formation = Column(Boolean, nullable=True)
    description = Column(Text, nullable=True)
    date_mise_a_jour = Column(Date, nullable=False, server_default=text('current_date'))

Index("ix_experience_etudiant", Experience.id_etudiant)
Index("ix_experience_entreprise", Experience.id_entreprise)
