from sqlalchemy import (
    CheckConstraint,
    Column,
    Date,
    ForeignKey,
    Identity,
    Integer,
    String,
    UniqueConstraint,
)

from app.db.base import Base


class Diplome(Base):
    __tablename__ = 'diplome'

    id_diplome = Column(Integer, Identity(always=True), primary_key=True)
    id_formation = Column(Integer, ForeignKey('formation.id_formation'), nullable=False)
    intitule = Column(String(150), nullable=False)


class ObtentionDiplome(Base):
    __tablename__ = 'obtention_diplome'

    id_etudiant = Column(Integer, ForeignKey('etudiant.id_etudiant', ondelete="CASCADE"), primary_key=True)
    id_diplome = Column(Integer, ForeignKey('diplome.id_diplome'), primary_key=True)
    date_obtention = Column(Date, nullable=False)
    mention = Column(String(30), nullable=True)


class Certification(Base):
    __tablename__ = 'certification'
    __table_args__ = (
        UniqueConstraint('nom', 'organisme'),
    )

    id_certification = Column(Integer, Identity(always=True), primary_key=True)
    nom = Column(String(150), nullable=False)
    organisme = Column(String(150), nullable=False)


class ObtentionCertification(Base):
    __tablename__ = 'obtention_certification'
    __table_args__ = (
        CheckConstraint('date_expiration IS NULL OR date_expiration > date_obtention'),
    )

    id_etudiant = Column(Integer, ForeignKey('etudiant.id_etudiant', ondelete="CASCADE"), primary_key=True)
    id_certification = Column(Integer, ForeignKey('certification.id_certification'), primary_key=True)
    date_obtention = Column(Date, nullable=False)
    date_expiration = Column(Date, nullable=True)
