from sqlalchemy import (
    CheckConstraint,
    Column,
    Date,
    ForeignKey,
    Identity,
    Index,
    Integer,
    String,
    UniqueConstraint,
    text,
)

from app.db.base import Base


class Formation(Base):
    __tablename__ = 'formation'

    id_formation = Column(Integer, Identity(always=True), primary_key=True)
    nom = Column(String(150), nullable=False)
    niveau = Column(String(30), nullable=False)
    specialite = Column(String(100), nullable=True)


class Promotion(Base):
    __tablename__ = 'promotion'

    id_promotion = Column(Integer, Identity(always=True), primary_key=True)
    annee = Column(Integer, CheckConstraint('annee BETWEEN 1950 AND 2100'), nullable=False, unique=True)


class Inscription(Base):
    __tablename__ = 'inscription'
    __table_args__ = (
        UniqueConstraint('id_etudiant', 'id_formation', 'id_promotion'),
        CheckConstraint('date_fin IS NULL OR date_fin >= date_debut'),
    )

    id_inscription = Column(Integer, Identity(always=True), primary_key=True)
    id_etudiant = Column(Integer, ForeignKey('etudiant.id_etudiant', ondelete="CASCADE"), nullable=False)
    id_formation = Column(Integer, ForeignKey('formation.id_formation'), nullable=False)
    id_promotion = Column(Integer, ForeignKey('promotion.id_promotion'), nullable=False)
    date_debut = Column(Date, nullable=False)
    date_fin = Column(Date, nullable=True)
    statut = Column(String(20), CheckConstraint("statut IN ('en_cours', 'terminee', 'abandonnee')"), nullable=False, server_default=text("'en_cours'"))

Index("ix_inscription_promotion", Inscription.id_promotion)
