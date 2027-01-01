from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Column,
    Date,
    ForeignKey,
    Identity,
    Index,
    Integer,
    Sequence,
    String,
    func,
    text,
)

from app.db.base import Base

MATRICULE_SEQUENCE = Sequence('etudiant_matricule_seq', metadata=Base.metadata)


class Etudiant(Base):
    __tablename__ = 'etudiant'

    id_etudiant = Column(Integer, Identity(always=True), primary_key=True)
    matricule = Column(String(30), nullable=False, unique=True)
    nom = Column(String(80), nullable=False)
    prenom = Column(String(80), nullable=False)
    email = Column(String(150), nullable=False)
    telephone = Column(String(30), nullable=True)
    etablissement_origine = Column(String(150), nullable=True)
    diplome_anterieur = Column(String(150), nullable=True)
    date_inscription = Column(Date, nullable=False)
    statut = Column(String(20), CheckConstraint("statut IN ('inscrit', 'diplome', 'alumni', 'abandon')", name='ck_etudiant_statut'), nullable=False, server_default=text("'inscrit'"))


class Alumni(Base):
    __tablename__ = 'alumni'

    id_etudiant = Column(Integer, ForeignKey('etudiant.id_etudiant', ondelete="CASCADE"), primary_key=True)
    date_passage_alumni = Column(Date, nullable=False)
    disponible_mentorat = Column(Boolean, nullable=False, server_default=text('false'))
    accueille_stagiaires = Column(Boolean, nullable=False, server_default=text('false'))

Index("uq_etudiant_email", func.lower(Etudiant.email), unique=True)
