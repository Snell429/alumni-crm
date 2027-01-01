"""Invitations SMTP : lien aleatoire, expire et utilisable une seule fois."""
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage
from hashlib import sha256
import logging
from secrets import token_urlsafe
import smtplib
import ssl
from urllib.parse import urlsplit

from sqlalchemy import select

from app.core.config import get_settings
from app.db.session import SessionLocal
from app.models import Utilisateur

logger = logging.getLogger(__name__)


def smtp_ready(settings=None):
    settings = settings or get_settings()
    url = urlsplit(settings.frontend_url)
    return bool(settings.smtp_enabled and settings.smtp_host and settings.smtp_from
                and settings.smtp_security in ('starttls', 'ssl') and url.scheme in ('http', 'https')
                and url.hostname and not url.fragment and not url.query and not url.username
                and (url.scheme == 'https' or url.hostname in ('localhost', '127.0.0.1'))
                and (not settings.smtp_username or settings.smtp_password))


def invitation_digest(token):
    return sha256(token.encode('utf-8')).hexdigest()


def send_message(message, settings):
    context = ssl.create_default_context()
    client = smtplib.SMTP_SSL if settings.smtp_security == 'ssl' else smtplib.SMTP
    options = {'timeout': 15}
    if settings.smtp_security == 'ssl':
        options['context'] = context
    with client(settings.smtp_host, settings.smtp_port, **options) as server:
        if settings.smtp_security == 'starttls':
            server.starttls(context=context)
        if settings.smtp_username:
            server.login(settings.smtp_username, settings.smtp_password.get_secret_value())
        server.send_message(message)


def deliver_invitation(db, account_id):
    settings = get_settings()
    if not smtp_ready(settings):
        return False
    account = db.scalar(select(Utilisateur).where(Utilisateur.id_utilisateur == account_id).with_for_update())
    if not account or not account.actif or account.role != 'alumni' or not account.changement_password_requis:
        return False
    try:
        token = token_urlsafe(32)
        now = datetime.now(timezone.utc)
        account.invitation_hash = invitation_digest(token)
        account.invitation_expiration = now + timedelta(hours=settings.invitation_hours)
        url = settings.frontend_url.rstrip('/') + '/#invitation=' + token
        message = EmailMessage()
        message['Subject'] = 'Votre invitation à Alumni CRM'
        message['From'] = settings.smtp_from
        message['To'] = account.email
        message.set_content(
            f'Bonjour {account.nom_affichage},\n\nVotre espace personnel Alumni CRM est prêt.\n'
            f'Choisissez votre mot de passe pour votre première connexion :\n{url}\n\n'
            f'Ce lien est personnel, utilisable une seule fois et valable {settings.invitation_hours} heures.\n'
            f'Votre email de connexion : {account.email}\n'
            'Après avoir choisi votre mot de passe, connectez-vous à votre espace.\n'
            'Si vous ne connaissez pas cet établissement, ignorez ce message.\n'
        )
        # Le verrou serialise les renvois et l'activation. Aucun mot de passe n'est envoye.
        send_message(message, settings)
        account.invitation_envoyee = now
        account.invitation_erreur = False
        db.commit()
        return True
    except Exception:
        db.rollback()
        account = db.get(Utilisateur, account_id)
        if account:
            account.invitation_erreur = True
            db.commit()
        # Ne journalise ni lien, ni token, ni identifiants SMTP.
        logger.warning('Echec invitation pour compte %s ; renvoi disponible dans Comptes', account_id)
        return False


def send_invitations(student_ids):
    if not smtp_ready():
        return
    for student_id in student_ids:
        try:
            with SessionLocal() as db:
                account_id = db.scalar(select(Utilisateur.id_utilisateur).where(Utilisateur.id_etudiant == student_id))
                if account_id:
                    deliver_invitation(db, account_id)
        except Exception:
            logger.warning('Invitation non traitee pour profil %s ; renvoi necessaire', student_id)


def queue_invitations(background, credentials):
    if not credentials:
        return 'aucun_nouveau_compte'
    if not smtp_ready():
        return 'smtp_non_configure'
    background.add_task(send_invitations, [a['id_etudiant'] for a in credentials])
    return 'en_cours'
