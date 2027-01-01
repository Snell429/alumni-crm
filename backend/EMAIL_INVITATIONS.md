# Invitations des étudiants

Lors d'une création d'étudiant, d'un import validé ou de la création des comptes manquants, chaque nouveau compte personnel reçoit une invitation si SMTP est configuré. Les réimports et les simulations n'envoient rien aux comptes déjà présents. L'inscription publique conserve le mot de passe que la personne a elle-même choisi.

## Configuration locale

Les paramètres sont préparés dans `backend/.env`, exclu de Git. Renseignez les valeurs fournies par votre service de messagerie, sans communiquer votre mot de passe dans le chat :

```dotenv
FRONTEND_URL=http://localhost:5173
SMTP_ENABLED=true
SMTP_HOST=votre-serveur-smtp
SMTP_PORT=587
SMTP_SECURITY=starttls
SMTP_USERNAME=votre-adresse-email
SMTP_PASSWORD="votre-secret-smtp"
SMTP_FROM=votre-adresse-email
INVITATION_HOURS=48
```

`SMTP_SECURITY` accepte `starttls` ou `ssl` ; utilisez le port correspondant indiqué par votre fournisseur. Le client vérifie les certificats TLS. Une authentification configurée demande un secret SMTP. L'adresse `SMTP_FROM` doit être autorisée par votre messagerie. Un mot de passe d'application ou un relais autorisé peut être nécessaire selon le service ; cette intégration utilise SMTP avec identifiant/secret.

Redémarrez ensuite FastAPI. Dans **Comptes**, le bandeau de configuration doit disparaître. Créez un étudiant avec une adresse de test que vous contrôlez. La colonne **Invitation** affiche le statut après actualisation. Le succès SMTP signifie que le serveur a accepté le message, pas que le destinataire l'a lu ; vérifiez aussi les courriers indésirables.

`localhost` sert uniquement aux essais sur cette machine. Pour inviter une personne sur un autre appareil, `FRONTEND_URL` doit être l'URL HTTPS de l'application accessible depuis son appareil. Le serveur ne construit pas le lien à partir d'un en-tête Host fourni par le navigateur.

## Parcours

1. La fiche, son compte et les relations renseignées sont enregistrés dans la même transaction.
2. Après validation, une tâche en arrière-plan envoie le lien d'invitation. Aucun mot de passe n'est envoyé par email.
3. Le lien affiche un formulaire pour choisir un nouveau mot de passe de 12 caractères minimum.
4. Après validation, la personne se connecte avec son email et ce mot de passe.

Une connexion avec le mot de passe initial de secours affiche le même passage obligatoire de changement de mot de passe ; les données métier restent bloquées côté API. La session initiale ne donne jamais accès aux données après activation : une nouvelle connexion est demandée.

Le lien est aléatoire, personnel, à usage unique et expire après 48 heures par défaut. Seule son empreinte est conservée en base. Le navigateur retire le fragment de l'adresse dès l'ouverture. Une invitation renvoyée avec succès remplace le lien précédent. Un changement de mot de passe, d'email, de rôle ou une désactivation invalide le lien en cours.

## Échec ou expiration

Le compte reste créé si SMTP est indisponible. Dans **Comptes**, actualisez les statuts puis utilisez **Envoyer / renvoyer l'invitation** pour un compte personnel actif en attente de son premier mot de passe. Les détails SMTP, secrets et liens ne sont pas publiés dans les erreurs ou journaux. Le téléchargement des accès individuels reste disponible à la création comme solution de secours ; il impose aussi le changement de mot de passe.

L'envoi utilise les tâches en arrière-plan de FastAPI, sans file externe : après un arrêt brutal du serveur, vérifiez les invitations en attente et renvoyez-les. Aucun email n'est envoyé en mode désactivé ni pendant les tests, qui simulent le transport SMTP. Les comptes déjà activés ne sont ni réinitialisés ni invités de nouveau automatiquement.
