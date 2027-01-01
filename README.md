# Alumni CRM

Application de suivi du parcours étudiant, de l’inscription à la vie professionnelle, et d’animation du réseau des anciens diplômés. Le frontend React communique avec une API FastAPI et une base PostgreSQL.

## Accéder à l’application en ligne

**[Ouvrir Alumni CRM sur Vercel](https://alumni-crm-nine.vercel.app)**

Connectez-vous avec votre compte existant. Aucun démarrage local du frontend, du backend ou de PostgreSQL n’est nécessaire pour utiliser cette version.

- [Documentation interactive de l’API](https://alumni-crm-api.vercel.app/docs)
- [Guide de déploiement et état des services](DEPLOYMENT.md)

## Fonctionnalités

- **Étudiants et alumni** : annuaire, recherche multicritère, fiche complète, matricule automatique et statuts scolaires distincts.
- **Parcours** : formations de Licence 1 à Master 2, promotions, diplômes, certifications et expériences professionnelles.
- **Référentiels** : recherche globale sur les formations, diplômes, promotions, certifications et entreprises, avec filtre par catégorie.
- **Comptes** : accès personnel lié à la fiche, rôles, invitation par email et choix obligatoire du mot de passe initial.
- **Campagnes** : enquêtes, newsletter, mentorat et contact réseau, avec consentements, destinataires éligibles et suivi des sollicitations.
- **Import/export** : Excel ou CSV, simulation, rapport d’erreurs, mise à jour des profils existants et création contrôlée des références manquantes.
- **Pilotage** : graphiques en barres et diagrammes circulaires, légendes, comparaison des promotions, date de référence et priorités de suivi.
- **Rapport d’insertion** : détail des effectifs, emploi à six mois, adéquation, couverture, participation, export CSV et impression/PDF.
- **Interface** : identité graphique commune, logo SVG, navigation et affichage adaptés aux ordinateurs et mobiles.

## Documentation

| Document | Contenu |
| --- | --- |
| [Backend](backend/README.md) | Installation, configuration PostgreSQL, démarrage, catalogue et dépannage. |
| [API](backend/API.md) | Routes, permissions et règles métier. |
| [Invitations email](backend/EMAIL_INVITATIONS.md) | SMTP, liens d’invitation, première connexion et suivi d’envoi. |
| [Frontend](frontend/README.md) | Interface, recherche globale, graphiques et intégration à FastAPI. |
| [Déploiement Vercel](DEPLOYMENT.md) | Deux projets frontend/API, PostgreSQL distant et variables d'environnement. |

## Installation initiale

Prévoyez Python, PostgreSQL, Node.js et npm. Les dépendances backend figurent dans `backend/requirements.txt` ; celles du frontend et les contraintes Node figurent dans `frontend/package.json`.

Depuis la racine du projet, dans PowerShell :

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
```

Créez la base PostgreSQL, puis renseignez ses paramètres et un `JWT_SECRET` aléatoire d’au moins 32 caractères dans `backend/.env`, en suivant le [guide backend](backend/README.md). Conservez un `.env` déjà configuré.

Depuis `backend`, créez le premier administrateur :

```powershell
.\.venv\Scripts\python.exe -m scripts.seed
```

Le script demande les informations du compte et ne remplace aucun compte existant. Aucun mot de passe de démonstration n’est fourni.

Depuis la racine, installez aussi les dépendances frontend :

```powershell
cd frontend
npm ci
```

## Démarrage quotidien

PostgreSQL doit être démarré. Ouvrez deux terminaux depuis la racine du projet.

**Terminal 1 — backend :**

```powershell
cd backend
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

**Terminal 2 — frontend :**

```powershell
cd frontend
npm run dev
```

- Application : **http://localhost:5173**
- Documentation API : **http://127.0.0.1:8000/docs**
- Contrôle PostgreSQL : **http://127.0.0.1:8000/health/db**

Gardez les deux terminaux ouverts. Pour redémarrer un serveur, utilisez Ctrl + C dans son terminal puis relancez sa commande. Redémarrez FastAPI après une modification de `backend/.env`.

Vite transmet `/api/v1` vers `http://127.0.0.1:8000`. Le point d’entrée actif est `frontend/src/main.jsx`, chargé par `frontend/index.html`. Les fichiers TypeScript de l’arborescence ne constituent pas le point d’entrée actuel.

## Catalogue de démonstration

Depuis `backend`, après initialisation de la base :

```powershell
.\.venv\Scripts\python.exe -m scripts.seed_academic --year 2029 --history 13
```

Cette commande complète les promotions **2016 à 2029**, les **60 formations** de Licence 1 à Master 2 dans douze spécialités et les **24 références de diplômes** correspondantes de Licence/Master. Les anciennes références sont conservées. Elle peut être relancée sans doublons et ne crée ni étudiant, ni diplôme obtenu, ni email.

Pour limiter l’historique à 2016–2026, utilisez `--year 2026 --history 10`. Les promotions peuvent représenter une année d’entrée ou de diplôme selon la convention de l’établissement ; une promotion future n’est pas automatiquement une erreur.

## Comptes et invitations

Un nouvel étudiant créé par la scolarité reçoit un compte lié à sa fiche. Avec SMTP configuré, une invitation contenant un lien personnel à usage unique lui permet de choisir son mot de passe. Le lien expire après 48 heures par défaut. Le mot de passe initial de secours exige également un changement avant l’accès à l’espace.

Le rôle technique `alumni` est utilisé pour l’espace personnel des étudiants et des anciens : il ne transforme pas le statut scolaire `inscrit` en statut `alumni`.

Les paramètres SMTP restent dans `backend/.env`. La page **Comptes** permet de vérifier les statuts, créer les comptes manquants et renvoyer une invitation. Une acceptation par le serveur SMTP ne prouve pas la réception finale. Les sollicitations de campagne sont distinctes des invitations et ne déclenchent pas d’email automatique de campagne.

Lors d’un changement de réseau, Brevo peut demander d’autoriser la nouvelle IP publique. Pour un lien utilisable sur un autre appareil, `FRONTEND_URL` doit pointer vers une adresse HTTPS accessible à ce destinataire ; `localhost` est réservé aux essais sur le même ordinateur. Voir le [guide email](backend/EMAIL_INVITATIONS.md).

## Données et indicateurs

Les données métier sont conservées dans PostgreSQL. Le navigateur stocke le jeton de session dans `sessionStorage` ; les droits sont vérifiés par FastAPI. Le backend crée les tables manquantes et applique les évolutions de démarrage prévues, sans synchroniser arbitrairement tout le schéma.

La création complète, la validation d’un diplôme et l’import sont transactionnels. Un import en simulation ou contenant une erreur ne conserve ni ligne ni compte nouvellement créé. Les réimports préservent les comptes et leurs mots de passe existants.

Les graphiques utilisent les effectifs calculés par l’API et affichent leurs dénominateurs. Une donnée absente ne signifie pas du chômage ; un taux non calculable apparaît sous la forme **ND**. Les filtres et la date de référence sont communs au tableau de bord et au rapport d’insertion.

## Vérification

Depuis `backend`, avec PostgreSQL accessible :

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

Depuis `frontend` :

```powershell
npm test
npm run build
```

Les tests backend utilisent des schémas PostgreSQL isolés avec annulation des données de test ; l’envoi SMTP y est simulé. Les contrôles visuels locaux utilisent des données isolées dans le navigateur et n’écrivent pas dans la base de l’application.

## Guide d’animation du réseau Alumni

Le guide opérationnel destiné au service relations entreprises complète le rapport de projet. Il couvre les responsabilités, l’accueil des diplômés, la mise à jour des profils, les campagnes, le mentorat, les newsletters et le suivi de l’insertion. Il inclut un calendrier annuel, des fiches de suivi et des modèles de messages, en distinguant les fonctionnalités actuelles des procédures proposées.

- [Version Word modifiable](docs/guides/Guide_processus_animation_reseau_Alumni_CRM.docx)
- [Version PDF](docs/guides/Guide_processus_animation_reseau_Alumni_CRM.pdf)

Les paramètres de messagerie de production doivent être configurés et testés avant d’activer les invitations. Le lancement d’une campagne enregistre des sollicitations dans l’application et n’envoie pas d’email de campagne.

## Confidentialité

Conservez les secrets dans `.env`, exclu de Git. Ne publiez ni mots de passe, ni clés SMTP/API, ni jetons ou liens d’invitation. Pour les captures d’écran du rapport et la démonstration, privilégiez des données fictives et masquez les informations personnelles.
