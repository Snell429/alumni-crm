"""Catalogue de demonstration reproductible, sans creation de profils etudiants."""
from datetime import date
import unicodedata

from sqlalchemy import select, text

from app.models import Diplome, Formation, Inscription, Promotion
from app.schemas.academic import FormationCreate, PromotionCreate

LEVELS = ('Licence 1', 'Licence 2', 'Licence 3', 'Master 1', 'Master 2')
TRACKS = (
    ('Génie logiciel', 'Informatique - Génie logiciel'),
    ('Réseaux et cybersécurité', 'Informatique - Réseaux et cybersécurité'),
    ('Science des données et intelligence artificielle', 'Informatique - Données et intelligence artificielle'),
    ('Systèmes et cloud computing', 'Informatique - Systèmes et cloud'),
    ('Gestion des entreprises', 'Gestion et management'),
    ('Comptabilité et finance', 'Comptabilité et finance'),
    ('Marketing et communication digitale', 'Marketing et communication'),
    ('Commerce et négociation', 'Commerce et négociation'),
    ('Gestion des ressources humaines', 'Ressources humaines'),
    ('Logistique et transport', 'Logistique et transport'),
    ('Gestion de projets', 'Gestion de projets'),
    ('Économie et gestion', 'Économie et gestion'),
)


def normalized(value):
    return unicodedata.normalize('NFKC', value or '').strip().casefold()


def populate_catalog(db, reference_year=None, history=10):
    year = PromotionCreate(annee=reference_year if reference_year is not None else date.today().year).annee
    if not 0 <= history <= 50 or year - history < 1950:
        raise ValueError('Historique invalide')
    db.execute(text('SELECT pg_advisory_xact_lock(734102863)'))
    result = {'promotions_ajoutees': 0, 'formations_ajoutees': 0, 'diplomes_ajoutes': 0,
              'specialites_completees': 0, 'premiere_annee': year - history, 'derniere_annee': year}
    existing_years = set(db.scalars(select(Promotion.annee)))
    for promotion_year in range(year - history, year + 1):
        if promotion_year not in existing_years:
            db.add(Promotion(annee=promotion_year))
            result['promotions_ajoutees'] += 1
    formations = list(db.scalars(select(Formation)))
    existing = {}
    for formation in formations:
        existing.setdefault((normalized(formation.nom), normalized(formation.niveau)), []).append(formation)
        if not formation.specialite:
            for marker, specialty in (('informatique', 'Informatique'), ('gestion', 'Gestion et management'), ('commerce', 'Commerce')):
                if marker in normalized(formation.nom):
                    formation.specialite = specialty
                    result['specialites_completees'] += 1
                    break
    for level in LEVELS:
        for track, specialty in TRACKS:
            data = FormationCreate(nom=f'{level} - {track}', niveau=level, specialite=specialty)
            key = (normalized(data.nom), normalized(data.niveau))
            matches = existing.get(key, [])
            if len(matches) > 1:
                raise ValueError('Formation ambigue dans le catalogue : ' + data.nom)
            if matches:
                formation = matches[0]
            else:
                formation = Formation(**data.model_dump())
                db.add(formation)
                db.flush()
                existing[key] = [formation]
                result['formations_ajoutees'] += 1
            # Aucun diplome n'est attribue a une personne : ce sont des referentiels.
            if level in ('Licence 3', 'Master 2'):
                title = f'{"Licence" if level == "Licence 3" else "Master"} - {track}'
                if not db.scalar(select(Diplome.id_diplome).where(Diplome.id_formation == formation.id_formation,
                                                                 Diplome.intitule == title)):
                    db.add(Diplome(id_formation=formation.id_formation, intitule=title))
                    result['diplomes_ajoutes'] += 1
    db.flush()
    return result


def merge_promotion(db, source_year, target_year):
    """Correction explicite de l'annee, en conservant les identifiants des inscriptions."""
    db.execute(text('SELECT pg_advisory_xact_lock(734102863)'))
    source = db.scalar(select(Promotion).where(Promotion.annee == source_year).with_for_update())
    target = db.scalar(select(Promotion).where(Promotion.annee == target_year).with_for_update())
    if source_year == target_year or source is None:
        return 0
    if target is None:
        raise ValueError('Promotion de destination inexistante')
    records = list(db.scalars(select(Inscription).where(Inscription.id_promotion == source.id_promotion).with_for_update()))
    for record in records:
        if db.scalar(select(Inscription.id_inscription).where(Inscription.id_promotion == target.id_promotion,
                Inscription.id_etudiant == record.id_etudiant, Inscription.id_formation == record.id_formation)):
            raise ValueError('Deux inscriptions entreraient en conflit ; aucune fusion effectuee')
    for record in records:
        record.id_promotion = target.id_promotion
    db.flush()
    db.delete(source)
    db.flush()
    return len(records)
