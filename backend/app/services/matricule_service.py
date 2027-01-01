"""Matricules communs a l'API, l'inscription publique et l'import."""

import re

from sqlalchemy import select, text

from app.models.student import Etudiant, MATRICULE_SEQUENCE

MATRICULE_PATTERN = r'^ETU-[0-9]{4}-[0-9]{6,10}$'


def lock_matricules(db):
    # Serialise attribution automatique et imports a matricule fourni.
    db.execute(text('SELECT pg_advisory_xact_lock(734102862)'))


def validate_matricule(value, inscription_date):
    if not re.fullmatch(MATRICULE_PATTERN, value) or value[4:8] != str(inscription_date.year) or int(value.rsplit('-', 1)[1]) < 1:
        raise ValueError('Matricule attendu : ETU-AAAA-000001, avec AAAA egal a l annee d inscription')
    return value


def generate_matricule(db, inscription_date):
    lock_matricules(db)
    while True:
        number = db.scalar(select(MATRICULE_SEQUENCE.next_value()))
        value = f'ETU-{inscription_date.year:04d}-{number:06d}'
        if db.scalar(select(Etudiant.id_etudiant).where(Etudiant.matricule == value)) is None:
            return value
