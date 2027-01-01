from fastapi import HTTPException
from sqlalchemy import select

from app.models import Alumni, ObtentionDiplome


def promote(db, student, payload):
    if db.get(Alumni, student.id_etudiant):
        raise HTTPException(409, 'Ce profil est deja alumni')
    award = db.scalar(select(ObtentionDiplome).where(
        ObtentionDiplome.id_etudiant == student.id_etudiant,
        ObtentionDiplome.date_obtention <= payload.date_passage_alumni,
    ))
    if award is None:
        raise HTTPException(422, 'Enregistrez un diplome obtenu avant le passage alumni')
    student.statut = 'alumni'
    record = Alumni(id_etudiant=student.id_etudiant, **payload.model_dump())
    db.add(record)
    return record
