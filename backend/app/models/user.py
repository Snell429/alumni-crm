from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Column,
    DateTime,
    ForeignKey,
    Identity,
    Index,
    Integer,
    String,
    func,
    text,
)

from app.db.base import Base


class Utilisateur(Base):
    __tablename__ = 'utilisateur'
    __table_args__ = (
        CheckConstraint("role <> 'alumni' OR id_etudiant IS NOT NULL"),
    )

    id_utilisateur = Column(Integer, Identity(always=True), primary_key=True)
    id_etudiant = Column(Integer, ForeignKey('etudiant.id_etudiant', ondelete="CASCADE"), nullable=True, unique=True)
    nom_affichage = Column(String(160), nullable=False)
    email = Column(String(150), nullable=False)
    mot_de_passe_hash = Column(String(255), nullable=False)
    role = Column(String(20), CheckConstraint("role IN ('administrateur', 'gestionnaire', 'lecteur', 'alumni')"), nullable=False)
    actif = Column(Boolean, nullable=False, server_default=text('true'))
    date_creation = Column(DateTime(timezone=True), nullable=False, server_default=text('now()'))
    changement_password_requis = Column(Boolean, nullable=False, server_default=text('false'))
    invitation_hash = Column(String(64), nullable=True)
    invitation_expiration = Column(DateTime(timezone=True), nullable=True)
    invitation_envoyee = Column(DateTime(timezone=True), nullable=True)
    invitation_erreur = Column(Boolean, nullable=False, server_default=text('false'))

Index("uq_utilisateur_email", func.lower(Utilisateur.email), unique=True)
