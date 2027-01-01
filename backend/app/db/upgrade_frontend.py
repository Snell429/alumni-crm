"""Evolution additive : finalite des campagnes, sans supprimer les donnees."""

from sqlalchemy import inspect


def upgrade_campaigns(connection):
    inspector = inspect(connection)
    if not inspector.has_table('campagne'):
        return
    if 'finalite' not in {c['name'] for c in inspector.get_columns('campagne')}:
        # Conserve le sens des campagnes creees avec les anciennes API.
        connection.exec_driver_sql("ALTER TABLE campagne ADD COLUMN finalite varchar(50) NOT NULL DEFAULT 'contact_reseau'")
        connection.exec_driver_sql("ALTER TABLE campagne ALTER COLUMN finalite SET DEFAULT 'enquete_insertion'")
        connection.exec_driver_sql("ALTER TABLE campagne ADD CONSTRAINT ck_campagne_finalite CHECK (finalite IN ('enquete_insertion', 'newsletter', 'mentorat', 'contact_reseau'))")
