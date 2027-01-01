"""Provisionnement transactionnel des acces personnels, sans modifier les comptes existants."""
from secrets import token_urlsafe

from sqlalchemy import func, select

from app.core.security import hash_password
from app.models import Utilisateur


def ensure_student_account(db, student):
    account = db.scalar(select(Utilisateur).where(Utilisateur.id_etudiant == student.id_etudiant))
    if account:
        return None
    if db.scalar(select(Utilisateur.id_utilisateur).where(func.lower(Utilisateur.email) == student.email.lower())):
        raise ValueError('Cet email appartient deja a un autre compte ; rattachement manuel par un administrateur requis')
    password = token_urlsafe(18)
    account = Utilisateur(id_etudiant=student.id_etudiant,
                         nom_affichage=f'{student.prenom} {student.nom}'[:160], email=student.email,
                         mot_de_passe_hash=hash_password(password), role='alumni', actif=True,
                         changement_password_requis=True)
    db.add(account)
    db.flush()
    return {'id_etudiant': student.id_etudiant, 'matricule': student.matricule,
            'email': account.email, 'password_initial': password}
