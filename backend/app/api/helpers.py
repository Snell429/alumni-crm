from fastapi import HTTPException
from pydantic import ValidationError
from sqlalchemy import inspect
from sqlalchemy.exc import DBAPIError


def get_record(db, model, key):
    result = db.get(model, key)
    if result is None:
        raise HTTPException(404, 'Enregistrement introuvable')
    return result


def commit(db, validate=None):
    try:
        if validate is not None:
            db.flush()
            validate(db)
        db.commit()
    except HTTPException:
        db.rollback()
        raise
    except DBAPIError as error:
        db.rollback()
        code = getattr(error.orig, 'sqlstate', None)
        if code in {'23505', '23503'}:
            raise HTTPException(409, 'Doublon, reference inexistante ou enregistrement encore utilise') from None
        if code in {'23502', '23514', 'P0001', '22001'}:
            raise HTTPException(422, 'Les donnees ne respectent pas les contraintes metier') from None
        raise HTTPException(503, 'Base de donnees indisponible') from None


def validated_update(record, payload, create_schema):
    original = {name: getattr(record, name) for name in create_schema.model_fields}
    original.update(payload.model_dump(exclude_unset=True))
    try:
        result = create_schema.model_validate(original)
    except ValidationError:
        raise HTTPException(422, 'Valeurs manquantes ou incoherentes pour la mise a jour') from None
    for name, value in result.model_dump().items():
        setattr(record, name, value)


def as_dict(record):
    return {col.key: getattr(record, col.key) for col in inspect(type(record)).columns}
