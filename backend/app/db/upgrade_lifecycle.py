"""Ajoute le statut alumni sans effacer de profil ni changer les anciens matricules."""

from sqlalchemy import inspect, text


def upgrade_lifecycle(connection):
    inspector = inspect(connection)
    if not inspector.has_table('etudiant'):
        return
    constraints = [item for item in inspector.get_check_constraints('etudiant') if 'statut' in item['sqltext']]
    if not any("'alumni'" in item['sqltext'] for item in constraints):
        quote = connection.dialect.identifier_preparer.quote
        for item in constraints:
            connection.exec_driver_sql('ALTER TABLE etudiant DROP CONSTRAINT ' + quote(item['name']))
        connection.exec_driver_sql("ALTER TABLE etudiant ADD CONSTRAINT ck_etudiant_statut CHECK (statut IN ('inscrit','diplome','alumni','abandon'))")
    # Les profils alumni historiques avaient jusque-la le statut diplome.
    connection.execute(text("UPDATE etudiant SET statut='alumni' WHERE statut='diplome' AND EXISTS (SELECT 1 FROM alumni a WHERE a.id_etudiant=etudiant.id_etudiant)"))
