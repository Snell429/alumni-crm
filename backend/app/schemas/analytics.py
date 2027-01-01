from datetime import date
from app.schemas.common import Schema


class Indicators(Schema):
    date_reference: date
    total_alumni: int
    diplomes_observables_a_6_mois: int
    en_emploi_renseigne_a_6_mois: int
    sans_emploi_renseigne_a_6_mois: int
    taux_emploi_renseigne_a_6_mois: float | None
    adequation_renseignee: int
    taux_adequation: float | None
    repartition_secteurs: dict[str, int]
    methodologie: str
