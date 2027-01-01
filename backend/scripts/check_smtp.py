"""Diagnostic SMTP sans envoyer d'email ni afficher de secret."""
import json
import smtplib
import socket
import ssl

from sqlalchemy import select

from app.core.config import get_settings
from app.db.session import SessionLocal
from app.models import Utilisateur
from app.services.invitation_service import smtp_ready


def main():
    settings = get_settings()
    result = {'configuration_complete': smtp_ready(settings), 'smtp_active': settings.smtp_enabled}
    with SessionLocal() as db:
        accounts = db.scalars(select(Utilisateur).where(Utilisateur.id_etudiant.is_not(None))
                              .order_by(Utilisateur.id_utilisateur.desc()).limit(3)).all()
        result['derniers_comptes'] = [dict(id=a.id_utilisateur, premiere_connexion=a.changement_password_requis,
                                         invitation_envoyee=bool(a.invitation_envoyee), erreur_envoi=a.invitation_erreur)
                                      for a in accounts]
    if not smtp_ready(settings):
        result['diagnostic'] = 'configuration_incomplete'
    else:
        try:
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
            result['diagnostic'] = 'authentification_smtp_reussie_aucun_email_envoye'
        except smtplib.SMTPResponseException as error:
            message = error.smtp_error.decode('utf-8', errors='replace').lower() if isinstance(error.smtp_error, bytes) else str(error.smtp_error).lower()
            result['code_smtp'] = error.smtp_code
            result['diagnostic'] = ('ip_non_autorisee' if 'ip' in message and any(w in message for w in ('authoriz', 'allow', 'block'))
                                    else 'authentification_refusee' if isinstance(error, smtplib.SMTPAuthenticationError)
                                    else 'serveur_smtp_refuse_la_connexion')
        except (socket.timeout, TimeoutError):
            result['diagnostic'] = 'delai_connexion_depasse'
        except ssl.SSLError:
            result['diagnostic'] = 'erreur_certificat_tls'
        except OSError as error:
            result['diagnostic'] = 'connexion_reseau_impossible'
            result['code_reseau'] = error.errno
    print(json.dumps(result, ensure_ascii=False))


if __name__ == '__main__':
    main()
