"""Ajout des invitations sans modifier les mots de passe et acces existants."""


def upgrade_invitations(connection):
    for column in (
        'changement_password_requis BOOLEAN NOT NULL DEFAULT false',
        'invitation_hash VARCHAR(64)',
        'invitation_expiration TIMESTAMP WITH TIME ZONE',
        'invitation_envoyee TIMESTAMP WITH TIME ZONE',
        'invitation_erreur BOOLEAN NOT NULL DEFAULT false',
    ):
        connection.exec_driver_sql('ALTER TABLE utilisateur ADD COLUMN IF NOT EXISTS ' + column)
