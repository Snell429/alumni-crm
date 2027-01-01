# Backend Alumni CRM

API FastAPI de suivi des étudiants et des anciens diplômés. Elle gère les parcours académiques, les expériences professionnelles, les comptes personnels, les consentements, les campagnes et les indicateurs utilisés par le frontend React.

## Documentation

- [Vue d’ensemble et démarrage de l’application](../README.md)
- [Routes, permissions et règles métier](API.md)
- [Configuration des invitations par email](EMAIL_INVITATIONS.md)
- [Frontend et interface utilisateur](../frontend/README.md)
- [Déploiement Vercel et PostgreSQL distant](../DEPLOYMENT.md)

## Prérequis

- Python et un environnement virtuel pour les dépendances de `requirements.txt`.
- Un serveur PostgreSQL démarré et une base existante.
- pgAdmin, facultatif, pour administrer la base.
- Une connexion Internet et un service SMTP pour envoyer les invitations.

pgAdmin n’a pas besoin de rester ouvert lorsque l’application fonctionne. C’est le service PostgreSQL qui doit être démarré.

## Installation initiale

Depuis la racine du projet, dans PowerShell :

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
```

Conservez votre fichier `.env` s’il existe déjà. Il contient les paramètres locaux et ne doit pas être publié dans Git ou dans une capture d’écran.

### Base de données et authentification

Créez la base dans pgAdmin : **Databases → Create → Database**. Renseignez ensuite les variables suivantes dans `.env` :

| Variable | Rôle |
| --- | --- |
| `POSTGRES_HOST` | Adresse du serveur PostgreSQL, généralement `localhost` en développement. |
| `POSTGRES_PORT` | Port du serveur sélectionné dans pgAdmin ; reprendre sa valeur exacte. |
| `POSTGRES_DB` | Nom de la base créée. |
| `POSTGRES_USER` | Utilisateur PostgreSQL autorisé à accéder à cette base. |
| `POSTGRES_PASSWORD` | Mot de passe PostgreSQL, conservé uniquement en local. |
| `JWT_SECRET` | Secret aléatoire d’au moins 32 caractères pour signer les sessions. |
| `ACCESS_TOKEN_MINUTES` | Durée des sessions ; 60 minutes par défaut. |

Le port se vérifie dans les propriétés du serveur pgAdmin, onglet **Connection**. Les identifiants PostgreSQL sont assemblés avec SQLAlchemy : les caractères spéciaux du mot de passe n’exigent pas de construire une URL manuellement.

Pour générer un nouveau secret JWT localement lors d’une installation :

```powershell
.\.venv\Scripts\python.exe -c "import secrets; print(secrets.token_urlsafe(48))"
```

Copiez le résultat dans `JWT_SECRET` et conservez-le dans `.env`. Si un secret est déjà configuré, conservez-le ; son remplacement invalide les sessions existantes.

### Premier administrateur

```powershell
.\.venv\Scripts\python.exe -m scripts.seed
```

Le script initialise les tables si nécessaire, puis demande un email, un nom affiché et un mot de passe d’au moins 12 caractères. Il conserve les comptes existants et ne crée aucun identifiant de démonstration prédéfini.

## Démarrer ou redémarrer FastAPI

Depuis le dossier `backend` :

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Attendez `Application startup complete` et gardez le terminal ouvert. Pour redémarrer, arrêtez ce processus avec **Ctrl + C**, puis relancez la commande. Après une modification de `.env`, effectuez ce redémarrage pour recharger la configuration.

| Adresse | Utilisation |
| --- | --- |
| http://127.0.0.1:8000/docs | Documentation interactive et essais des routes. |
| http://127.0.0.1:8000/health | Vérification du serveur FastAPI. |
| http://127.0.0.1:8000/health/db | Vérification de PostgreSQL avec `SELECT 1`. |
| http://127.0.0.1:8000/api/v1 | Préfixe des routes métier ; consulter `/docs` pour les chemins disponibles. |

Le contrôle de la base renvoie `{"status":"ok","database":"postgresql"}` lorsqu’elle est accessible. Dans `/docs`, **Authorize** utilise l’email du compte comme nom d’utilisateur.

Le frontend démarre séparément depuis `frontend` avec `npm run dev` et utilise le port **5173**. Le proxy Vite transmet `/api/v1` au backend sur **127.0.0.1:8000**. Les origines locales `localhost:5173` et `127.0.0.1:5173` sont autorisées par la configuration CORS.

## Fonctionnalités et règles métier

| Domaine | Fonctionnement |
| --- | --- |
| Étudiants | Création, modification, recherche, fiche complète et matricule automatique `ETU-AAAA-NNNNNN`. |
| Parcours | Formations, promotions, inscriptions, diplômes et certifications. |
| Statuts scolaires | `inscrit`, `diplome`, `alumni`, `abandon`. Le passage diplômé/alumni est encadré par les validations du parcours. |
| Comptes | Compte personnel lié à l’étudiant, rôles, activation et première connexion. |
| Carrière | Entreprises, expériences, contrats et lien entre emploi et formation. |
| Consentements | Accords par finalité et retrait avec conservation de l’historique. |
| Campagnes | Enquêtes, mentorat, newsletter et contact réseau ; suivi des sollicitations, réponses et relances. |
| Import/export | XLSX ou CSV UTF-8, simulation, rapport d’erreurs, mise à jour par email et export Excel. |
| Analyse | Effectifs, emploi à six mois, adéquation, couverture et participation aux campagnes. |

Le rôle technique `alumni` donne accès à l’espace personnel des étudiants comme des anciens diplômés. Il ne remplace pas le statut scolaire : un étudiant peut être `inscrit` tout en utilisant ce rôle pour se connecter.

Les rôles `administrateur`, `gestionnaire` et `lecteur` définissent les droits de gestion ou de consultation. Les permissions restent vérifiées par l’API ; masquer un bouton dans le navigateur ne constitue pas un contrôle d’accès.

La création d’un étudiant par la scolarité crée son compte dans la même transaction et peut créer l’inscription lorsque formation et promotion sont renseignées. L’import complet enregistre aussi les associations fournies : diplômes, certifications, expériences, consentements et sollicitations. Une erreur annule tout l’import, y compris les nouveaux référentiels et comptes. Les mises à jour ne réinitialisent pas les mots de passe existants.

## Catalogue académique

Après l’initialisation de la base :

```powershell
.\.venv\Scripts\python.exe -m scripts.seed_academic --year 2026 --history 10
```

Cette commande complète les promotions **2016 à 2026**, ajoute au maximum **60 formations** et **24 références de diplômes**, et conserve les données déjà présentes. Elle est transactionnelle et relançable sans doublons.

Les cinq niveaux sont **Licence 1, Licence 2, Licence 3, Master 1 et Master 2**. Les douze spécialités couvrent le génie logiciel, les réseaux et la cybersécurité, les données et l’intelligence artificielle, les systèmes et le cloud, la gestion, la comptabilité/finance, le marketing/communication, le commerce, les ressources humaines, la logistique, la gestion de projets et l’économie.

Pour reproduire la plage **2016 à 2029** utilisée dans la démonstration :

```powershell
.\.venv\Scripts\python.exe -m scripts.seed_academic --year 2029 --history 13
```

Le catalogue ne crée aucun étudiant, n’attribue aucun diplôme à une personne et n’envoie aucun email. Les diplômes ajoutés sont des références liées aux formations de Licence 3 et Master 2.

Une promotion future peut représenter une année prévue d’obtention du diplôme. Une correction explicite est disponible avec `--merge-promotion SOURCE DESTINATION` après choix de la convention d’année : les identifiants des inscriptions sont conservés et les conflits de doublons sont refusés.

## Invitations et première connexion

Pour les nouveaux comptes personnels créés par la scolarité, l’envoi SMTP démarre après l’enregistrement réussi des données. L’email contient un lien personnel, à usage unique, pour choisir son mot de passe. Sa durée de validité par défaut est **48 heures**.

Le changement du mot de passe initial est obligatoire avant l’accès aux données métier. L’inscription publique conserve le mot de passe directement choisi par l’utilisateur. Les comptes déjà activés ne sont pas réinitialisés automatiquement.

| Variable | Utilisation |
| --- | --- |
| `FRONTEND_URL` | Adresse utilisée dans le lien d’invitation ; `http://localhost:5173` pour un essai sur la même machine. |
| `SMTP_ENABLED` | `true` pour activer l’envoi, `false` pour le désactiver. |
| `SMTP_HOST`, `SMTP_PORT` | Serveur et port fournis par la messagerie. |
| `SMTP_SECURITY` | `starttls` ou `ssl`, selon le service utilisé. |
| `SMTP_USERNAME` | Identifiant SMTP fourni par le service. |
| `SMTP_PASSWORD` | Clé ou secret SMTP ; pour Brevo, utiliser une clé SMTP. |
| `SMTP_FROM` | Expéditeur autorisé et vérifié auprès du service. |
| `INVITATION_HOURS` | Durée de validité du lien ; 48 par défaut. |

La page **Comptes** indique les invitations en attente, les erreurs et les messages acceptés par le serveur d’envoi. Elle permet de renvoyer une invitation pour un compte en attente. L’acceptation SMTP ne garantit pas la livraison dans la boîte du destinataire.

Diagnostic sans envoyer d’email ni afficher de secret :

```powershell
.\.venv\Scripts\python.exe -m scripts.check_smtp
```

Les tâches d’envoi s’exécutent en arrière-plan dans FastAPI. Après un arrêt brutal, vérifiez les invitations en attente et utilisez le renvoi si nécessaire. Pour la configuration complète, consultez [EMAIL_INVITATIONS.md](EMAIL_INVITATIONS.md).

Les invitations de compte et les sollicitations de campagne sont distinctes : les sollicitations restent enregistrées dans l’espace alumni et ne déclenchent pas d’envoi automatique d’email de campagne.

## Indicateurs et aide à la décision

`GET /api/v1/analytics/dashboard` fournit les taux et leurs effectifs, filtrés par profil, statut, promotion, secteur, entreprise et date de référence. Le frontend les représente en diagrammes circulaires et graphiques en barres, avec des légendes, un détail par promotion et des priorités de suivi.

- **Emploi à six mois** : emplois hors stage actifs à la date d’observation, parmi les situations connues.
- **Adéquation** : emplois liés à la formation parmi les emplois pour lesquels ce lien est renseigné.
- **Couverture** : situations connues parmi les alumni ayant atteint la date d’observation à six mois.
- **Participation** : réponses reçues parmi les sollicitations envoyées au plus tard à la date de référence.

Un taux sans dénominateur vaut `null` et s’affiche **ND** ; un taux calculable et nul vaut `0`. Une situation non renseignée ne signifie pas du chômage. Les sollicitations comptent des contacts, pas des personnes uniques. Une personne peut appartenir à plusieurs promotions ; leurs effectifs ne doivent pas être additionnés comme un total unique.

Le rapport propose un export CSV daté et une impression/PDF depuis le frontend. Les règles détaillées se trouvent dans [API.md](API.md).

## Base de données et évolutions

Au démarrage, l’application crée les tables manquantes du schéma v2 :

```text
etudiant, alumni, utilisateur, consentement, campagne, solliciter,
formation, diplome, promotion, inscription, obtention_diplome,
certification, obtention_certification, entreprise, experience
```

La base elle-même doit déjà exister. PostgreSQL génère les identifiants ; le profil alumni utilise directement l’identifiant étudiant. Le SQL de référence est [app/db/schema_v2.sql](app/db/schema_v2.sql). Le déclencheur `trg_verifier_diplome` vérifie la présence d’une inscription cohérente avant l’enregistrement d’un diplôme obtenu.

Les évolutions actuellement appliquées au démarrage comprennent la finalité des campagnes, la distinction diplômé/alumni et les colonnes d’invitation. Elles ne constituent pas une synchronisation générale des tables existantes avec les modèles. Alembic est présent dans le projet ; toute nouvelle évolution doit disposer d’une migration adaptée.

Le script `python -m scripts.migrate_schema_v2` concerne uniquement l’ancien schéma initial. Il remplace les anciennes tables seulement si elles sont vides et refuse de supprimer les données existantes. Il ne doit pas être utilisé comme procédure de démarrage d’une base déjà en service.

## Organisation

```text
app/
├── api/         # Dépendances, permissions et routes /api/v1
├── core/        # Configuration, mots de passe et sessions JWT
├── db/          # Connexion, schéma SQL et évolutions de démarrage
├── models/      # Tables SQLAlchemy
├── schemas/     # Validation Pydantic
├── services/    # Import, catalogue, invitations et statistiques
└── main.py      # FastAPI, CORS et contrôles de disponibilité
scripts/         # Administrateur, catalogue et diagnostic SMTP
tests/           # Vérifications HTTP et contraintes PostgreSQL
```

## Vérification

Depuis `backend`, avec PostgreSQL accessible :

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

Les tests créent des schémas PostgreSQL isolés dans des transactions annulées. L’utilisateur de test doit pouvoir créer ces schémas. Le transport des invitations est simulé dans les tests HTTP : aucun email réel n’est envoyé et aucun compte de test n’est conservé dans l’annuaire.

Les commandes frontend s’exécutent depuis `frontend` :

```powershell
npm test
npm run build
```

## Dépannage

| Symptôme | Vérification |
| --- | --- |
| `WinError 10013` sur le port 8000 | Rechercher le port 8000 dans la sortie de `netstat -ano`, puis arrêter le serveur concerné dans son terminal avec Ctrl + C. Si le port est libre, vérifier les restrictions réseau locales. |
| Échec de connexion PostgreSQL | Vérifier le service, le port du bon serveur, le nom de base et les identifiants de `.env`. |
| Modifications de `.env` ignorées | Arrêter puis relancer FastAPI. |
| Invitation non reçue | Vérifier l’adresse exacte, le statut dans Comptes, le diagnostic SMTP et les courriers indésirables. |
| Brevo refuse une IP inconnue | Autoriser l’IP publique de la connexion utilisée par le backend dans Brevo, puis renvoyer l’invitation. |
| Lien inutilisable sur un autre appareil | `localhost` désigne cet autre appareil ; configurer une URL HTTPS accessible aux destinataires dans `FRONTEND_URL`. |
| Même email pour deux comptes | Les emails de connexion sont uniques sans distinction de casse ; utiliser une adresse distincte par compte. |
| Nouvelles promotions ou formations absentes de l’écran | Cliquer sur Actualiser les données dans l’application. |

Pour une démonstration à l’école, testez le réseau prévu avant la présentation : le changement de point d’accès peut nécessiter l’autorisation d’une nouvelle IP dans Brevo. Les emails exigent Internet ; le suivi local reste possible si les services et ressources sont disponibles sur l’ordinateur.
