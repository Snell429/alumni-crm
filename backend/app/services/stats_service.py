from calendar import monthrange
from collections import Counter, defaultdict
from datetime import date

from sqlalchemy import func, select

from app.models import Alumni, Entreprise, Etudiant, Experience, Inscription, ObtentionDiplome, Promotion, Solliciter
from app.services.student_queries import students_query


def six_months_after(day):
    month = day.month + 6
    year = day.year + (month - 1) // 12
    month = (month - 1) % 12 + 1
    return date(year, month, min(day.day, monthrange(year, month)[1]))


def indicators(db, reference, id_promotion=None, secteur=None, id_entreprise=None):
    students = list(db.scalars(students_query(id_promotion=id_promotion, secteur=secteur, id_entreprise=id_entreprise, alumni_only=True)))
    ids = {s.id_etudiant for s in students}
    if not ids:
        return summarize(reference, 0, [], [], [])
    diplomas = dict(db.execute(select(ObtentionDiplome.id_etudiant, func.max(ObtentionDiplome.date_obtention)).where(
        ObtentionDiplome.id_etudiant.in_(ids), ObtentionDiplome.date_obtention <= reference,
    ).group_by(ObtentionDiplome.id_etudiant)).all())
    jobs = list(db.scalars(select(Experience).where(Experience.id_etudiant.in_(ids))))
    eligible, employed, matches = [], [], []
    sectors = Counter()
    company_sectors = dict(db.execute(select(Entreprise.id_entreprise, Entreprise.secteur)).all())
    for student_id, diploma_day in diplomas.items():
        observation = six_months_after(diploma_day)
        if observation > reference:
            continue
        eligible.append(student_id)
        at_six = [j for j in jobs if j.id_etudiant == student_id and j.type_contrat != 'stage'
                  and j.date_debut <= observation and (j.date_fin is None or j.date_fin >= observation)]
        if at_six:
            employed.append(student_id)
            latest = max(at_six, key=lambda j: (j.date_debut, j.id_experience))
            if latest.lie_formation is not None:
                matches.append(latest.lie_formation)
            sectors[company_sectors.get(latest.id_entreprise) or 'Non renseigne'] += 1
    result = summarize(reference, len(students), eligible, employed, matches)
    result['repartition_secteurs'] = dict(sorted(sectors.items()))
    return result


def summarize(reference, alumni, eligible, employed, matches):
    return {
        'date_reference': reference,
        'total_alumni': alumni,
        'diplomes_observables_a_6_mois': len(eligible),
        'en_emploi_renseigne_a_6_mois': len(employed),
        'sans_emploi_renseigne_a_6_mois': len(eligible) - len(employed),
        'taux_emploi_renseigne_a_6_mois': round(100 * len(employed) / len(eligible), 2) if eligible else None,
        'adequation_renseignee': len(matches),
        'taux_adequation': round(100 * sum(matches) / len(matches), 2) if matches else None,
        'repartition_secteurs': {},
        'methodologie': 'Dernier diplome obtenu, observation six mois calendaires apres. CDI/CDD/independant actifs a cette date ; stages exclus. Absence d experience ne signifie pas chomage. Adequation sur le dernier emploi actif dont lie_formation est renseigne. Filtres secteur/entreprise sur tout l historique du profil.',
    }


def dashboard(db, reference, id_promotion=None, secteur=None, id_entreprise=None, q=None, statut=None):
    students = list(db.scalars(students_query(q=q, id_promotion=id_promotion, secteur=secteur,
                                              id_entreprise=id_entreprise, statut=statut)))
    ids = {s.id_etudiant for s in students}
    alumni = set(db.scalars(select(Alumni.id_etudiant).where(Alumni.id_etudiant.in_(ids))))
    awards = dict(db.execute(select(ObtentionDiplome.id_etudiant, func.max(ObtentionDiplome.date_obtention)).where(
        ObtentionDiplome.id_etudiant.in_(ids), ObtentionDiplome.date_obtention <= reference,
    ).group_by(ObtentionDiplome.id_etudiant)).all())
    jobs = defaultdict(list)
    for job in db.scalars(select(Experience).where(Experience.id_etudiant.in_(ids))):
        jobs[job.id_etudiant].append(job)
    replies = defaultdict(list)
    for item in db.scalars(select(Solliciter).where(Solliciter.id_etudiant.in_(ids), Solliciter.date_envoi <= reference)):
        replies[item.id_etudiant].append(item)
    sectors = dict(db.execute(select(Entreprise.id_entreprise, Entreprise.secteur)).all())

    def metrics(subset):
        eligible = known = employed = aligned = alignment_known = 0
        for student_id in subset & alumni:
            if student_id not in awards:
                continue
            observation = six_months_after(awards[student_id])
            if observation > reference:
                continue
            eligible += 1
            observed = any(observation <= e.date_mise_a_jour <= reference for e in jobs[student_id]) or any(
                s.date_reponse and observation <= s.date_reponse <= reference for s in replies[student_id])
            if not observed:
                continue
            known += 1
            active = [e for e in jobs[student_id] if e.type_contrat != 'stage' and e.date_debut <= observation
                      and (e.date_fin is None or e.date_fin >= observation)]
            if active:
                employed += 1
                latest = max(active, key=lambda e: (e.date_debut, e.id_experience))
                if latest.lie_formation is not None:
                    alignment_known += 1
                    aligned += int(latest.lie_formation)
        invitations = [s for student_id in subset for s in replies[student_id]]
        answered = sum(bool(s.date_reponse and s.date_reponse <= reference) for s in invitations)
        pct = lambda numerator, denominator: round(100 * numerator / denominator, 2) if denominator else None
        return {'effectif': len(subset), 'alumni': len(subset & alumni),
                'eligibles': eligible, 'situations_connues': known, 'emplois': employed,
                'situations_non_renseignees': eligible - known, 'autres_situations_connues': known - employed,
                'adequations_connues': alignment_known, 'emplois_adequats': aligned,
                'sollicitations': len(invitations), 'reponses': answered,
                'taux_emploi': pct(employed, known), 'taux_adequation': pct(aligned, alignment_known),
                'taux_couverture': pct(known, eligible), 'taux_reponse': pct(answered, len(invitations)),
                'reponses_en_attente': len(invitations) - answered}

    by_promotion = defaultdict(set)
    for student_id, promotion_id in db.execute(select(Inscription.id_etudiant, Inscription.id_promotion).where(Inscription.id_etudiant.in_(ids))):
        by_promotion[promotion_id].add(student_id)
    promotions = [{'id_promotion': p.id_promotion, 'annee': p.annee, **metrics(by_promotion[p.id_promotion])}
                  for p in db.scalars(select(Promotion).order_by(Promotion.annee)) if not id_promotion or p.id_promotion == id_promotion]
    current = Counter()
    for student_id in alumni:
        active = [e for e in jobs[student_id] if e.type_contrat != 'stage' and e.date_debut <= reference
                  and (e.date_fin is None or e.date_fin >= reference)]
        if active:
            latest = max(active, key=lambda e: (e.date_debut, e.id_experience))
            current[sectors.get(latest.id_entreprise) or 'Non renseigne'] += 1
    return {'date_reference': reference, 'summary': {**metrics(ids), 'inscrits': sum(s.statut == 'inscrit' for s in students), 'diplomes': sum(s.statut == 'diplome' for s in students), 'abandons': sum(s.statut == 'abandon' for s in students)},
            'promotions': promotions, 'secteurs_actuels': [{'secteur': key, 'effectif': value} for key, value in sorted(current.items())],
            'methodologie': 'Un alumni par dernier diplome. Situation connue si une experience a ete actualisee ou une campagne a recu une reponse entre six mois apres le diplome et la date de reference. Emploi a six mois hors stages, parmi les situations connues. Adequation parmi les emplois dont lie_formation est renseigne. Filtres secteur/entreprise sur tout l historique.'}
