from datetime import date
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, create_model, model_validator

PositiveID = Annotated[int, Field(gt=0)]


class Schema(BaseModel):
    model_config = ConfigDict(from_attributes=True, extra="forbid", str_strip_whitespace=True)

    @model_validator(mode="after")
    def valid_dates(self):
        for start, end, strict in (
            ("date_debut", "date_fin", False),
            ("date_obtention", "date_expiration", True),
            ("date_accord", "date_retrait", False),
            ("date_lancement", "date_cloture", False),
            ("date_envoi", "date_relance", False),
            ("date_envoi", "date_reponse", False),
        ):
            first, last = getattr(self, start, None), getattr(self, end, None)
            if first and last and (last < first or (strict and last == first)):
                raise ValueError(f"{end} doit etre {'apres' if strict else 'a partir de'} {start}")
        return self


def patch_schema(schema):
    return create_model(
        schema.__name__ + "Patch",
        __base__=Schema,
        **{name: (field.rebuild_annotation() | None, None) for name, field in schema.model_fields.items()},
    )


class Withdrawal(Schema):
    date_retrait: date = Field(default_factory=date.today)
