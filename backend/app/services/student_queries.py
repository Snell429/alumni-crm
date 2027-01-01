from sqlalchemy import or_, select

from app.models import Alumni, Entreprise, Etudiant, Experience, Inscription


def students_query(q=None, id_promotion=None, secteur=None, id_entreprise=None, statut=None, alumni_only=False):
    stmt = select(Etudiant)
    if q:
        stmt = stmt.where(or_(*(getattr(Etudiant, col).icontains(q, autoescape=True) for col in ('matricule', 'nom', 'prenom', 'email'))))
    if statut:
        stmt = stmt.where(Etudiant.statut == statut)
    if alumni_only:
        stmt = stmt.where(select(Alumni.id_etudiant).where(Alumni.id_etudiant == Etudiant.id_etudiant).exists())
    if id_promotion:
        stmt = stmt.where(select(Inscription.id_inscription).where(Inscription.id_etudiant == Etudiant.id_etudiant, Inscription.id_promotion == id_promotion).exists())
    if secteur or id_entreprise:
        jobs = select(Experience.id_experience).join(Entreprise).where(Experience.id_etudiant == Etudiant.id_etudiant)
        if secteur:
            jobs = jobs.where(Entreprise.secteur == secteur)
        if id_entreprise:
            jobs = jobs.where(Experience.id_entreprise == id_entreprise)
        stmt = stmt.where(jobs.exists())
    return stmt
