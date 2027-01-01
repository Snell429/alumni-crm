# Déployer Alumni CRM sur Vercel

Le dépôt contient deux projets déployables : **frontend** (React/Vite) et **backend** (FastAPI). PostgreSQL doit être hébergé en ligne, par exemple via une intégration PostgreSQL du Marketplace Vercel. La base locale sur votre ordinateur n'est pas accessible depuis les fonctions Vercel.

## Instance en ligne

D?ploiement initial v?rifi? le 1er janvier 2027 :

- Application : https://alumni-crm-nine.vercel.app
- API : https://alumni-crm-api.vercel.app
- Documentation API : https://alumni-crm-api.vercel.app/docs
- Base : Neon PostgreSQL, offre gratuite, r?gion Francfort.

Les deux projets Vercel sont reli?s au d?p?t GitHub `Snell429/alumni-crm`, avec les r?pertoires racines `frontend` et `backend`. Les modifications publi?es sur la branche de production sont d?ploy?es par Vercel.

La base locale a ?t? sauvegard?e puis copi?e : 21 ?tudiants, 23 comptes et 15 tables. Le contenu int?gral, les s?quences, les contraintes et les d?clencheurs ont ?t? compar?s. Les mots de passe existants sont conserv?s. Les deux bases sont d?sormais ind?pendantes : aucune synchronisation automatique n'est install?e. Les sauvegardes et param?tres priv?s restent dans `outputs/deployment/`, ignor? par Git.

**Emails : les invitations sont d?sactiv?es en production (`SMTP_ENABLED=false`).** Configurer une nouvelle cl? SMTP d?di?e et les autorisations du fournisseur, puis tester une invitation avant activation. Les anciens liens d'invitation locaux doivent ?tre renouvel?s pour pointer vers le site public. Les comptes dont le mot de passe n'a pas encore ?t? d?fini n?cessitent une nouvelle invitation.

La recette HTTP a v?rifi? les pages principales, le bundle utilisant l'API distante, les autorisations CORS, la sant? PostgreSQL et la lecture authentifi?e avec le compte administrateur migr?. Une requ?te anonyme vers les ?tudiants re?oit bien une erreur 401. La connexion interactive avec votre mot de passe habituel reste ? confirmer dans le navigateur.

## Architecture

```text
Navigateur → projet frontend Vercel → projet FastAPI Vercel → PostgreSQL distant
```

Le frontend ne reçoit aucun mot de passe PostgreSQL, secret JWT ou secret SMTP. Sa seule variable de connexion est l'URL publique de l'API.

## 1. Préparer les comptes et la base

1. Connectez-vous à Vercel avec le compte GitHub autorisé à accéder à `Snell429/alumni-crm`.
2. Créez une base PostgreSQL dans le service de votre choix. Le Marketplace Vercel propose plusieurs intégrations, dont Neon.
3. Récupérez la chaîne de connexion PostgreSQL avec TLS. Gardez-la privée ; elle contient les identifiants de la base.

Utilisez une base et des secrets distincts pour une prévisualisation et pour la production. Vérifiez le forfait et les éventuelles limites avant de provisionner une ressource ; ce dépôt ne souscrit aucun service automatiquement.

### Base vide pour une démonstration

Depuis `backend` :

```powershell
Copy-Item vercel.env.example .env.vercel.local
```

Renseignez `DATABASE_URL` et un nouveau `JWT_SECRET` dans `.env.vercel.local`. Ce fichier est ignoré par Git. Ne remplacez pas votre `.env` local.

```powershell
.\.venv\Scripts\python.exe -m scripts.setup_cloud --catalog --admin
```

La commande initialise le schéma distant, ajoute les promotions 2016–2029 et le catalogue L1–M2, puis demande les informations du premier administrateur. Elle ne copie pas les étudiants locaux et n'envoie pas d'email.

### Conserver les données actuelles

Ne lancez pas la création d'un catalogue ou d'un administrateur de démonstration avant d'avoir choisi la procédure de migration. La reprise complète nécessite une sauvegarde PostgreSQL locale et sa restauration dans une base distante vide, avec contrôle des comptes, relations et séquences. Le déploiement du code ne copie pas les données automatiquement. Conservez votre base locale pendant cette opération.

## 2. Créer le projet API

Dans Vercel, **Add New → Project**, importez le dépôt GitHub :

| Paramètre | Valeur |
| --- | --- |
| Nom proposé | `alumni-crm-api` |
| Root Directory | `backend` |
| Framework | FastAPI, détecté depuis `requirements.txt` |
| Entrée | `app/main.py` |
| Python | 3.12, défini dans `.python-version` |
| Build Command / Output Directory | Conserver les paramètres du framework FastAPI |

Ajoutez les variables dans **Settings → Environment Variables**, pour le bon environnement :

| Variable | Valeur |
| --- | --- |
| `DATABASE_URL` | Chaîne PostgreSQL distante privée, avec `sslmode=require` ou le réglage TLS du fournisseur. |
| `JWT_SECRET` | Nouveau secret aléatoire d'au moins 32 caractères. |
| `AUTO_CREATE_TABLES` | `false`, une fois le schéma distant initialisé. |
| `FRONTEND_URL` | URL HTTPS du projet frontend ; mettre sa valeur définitive dès qu'elle est connue. |
| `CORS_ORIGINS` | Tableau JSON des origines autorisées, par exemple `["https://votre-frontend.vercel.app"]`. |
| `SMTP_ENABLED` | `false` pendant la vérification initiale ; configurer les emails ensuite. |

Sur Vercel, la variable système `VERCEL` active le mode SQLAlchemy sans pool local persistant et désactive la préparation automatique des requêtes côté psycopg. Les paramètres TLS de `DATABASE_URL` sont conservés. En local, les variables `POSTGRES_*` continuent de fonctionner lorsque `DATABASE_URL` est absente.

Déployez puis vérifiez :

```text
https://URL-DE-VOTRE-API/health
https://URL-DE-VOTRE-API/health/db
https://URL-DE-VOTRE-API/docs
```

`/health/db` doit renvoyer `{"status":"ok","database":"postgresql"}`. Une connexion réussie ne remplace pas l'initialisation du schéma : testez aussi la connexion d'un compte dans l'application.

## 3. Créer le projet frontend

Importez le même dépôt dans un deuxième projet Vercel :

| Paramètre | Valeur |
| --- | --- |
| Nom proposé | `alumni-crm` |
| Root Directory | `frontend` |
| Framework | Vite |
| Install Command | `npm ci` |
| Build Command | `npm run build` |
| Output Directory | `dist` |

Ajoutez **uniquement** l'URL publique de l'API :

```dotenv
VITE_API_URL=https://URL-DE-VOTRE-API/api/v1
```

Le build Vercel refuse une URL absente, non HTTPS ou dépourvue du chemin `/api/v1`. Le proxy Vite vers `localhost:8000` sert au développement local, pas au site déployé. Les variables `VITE_*` sont intégrées au JavaScript public : elles ne doivent contenir aucun secret.

Déployez le frontend. Reportez son URL dans `FRONTEND_URL` et `CORS_ORIGINS` du projet API, puis redéployez l'API. Une modification de `VITE_API_URL` nécessite un nouveau build frontend.

Si une protection Vercel empêche l'accès anonyme au domaine API, la connexion du navigateur ne fonctionnera pas : vérifiez la configuration de protection du déploiement prévu pour le public. L'authentification métier et les droits restent contrôlés par FastAPI. Les prévisualisations utilisent leur propre URL : ajoutez seulement les origines explicites nécessaires, pas une autorisation générale pour tous les domaines Vercel.

## 4. Activer les invitations

Renseignez les paramètres SMTP dans le **projet backend**, en reprenant le [guide des invitations](backend/EMAIL_INVITATIONS.md). Utilisez une nouvelle clé dédiée au déploiement ; ne réutilisez pas une clé déjà publiée dans un message ou une capture.

L'IP sortante de Vercel ne correspond pas à celle de votre box. Une autorisation Brevo de votre ancienne IP ne suffit donc pas. Si le blocage des IP inconnues est activé, définissez avec le fournisseur une configuration autorisant les sorties de l'hébergement. Ne considérez pas cette étape validée avant un vrai test d'invitation.

Les envois actuels utilisent les tâches en arrière-plan FastAPI, dans la même fonction et sans file durable. Ils sont soumis à la durée maximale de la fonction ; les gros imports ou envois groupés doivent être fractionnés ou confiés à une file de tâches avant un usage intensif. Un arrêt brutal peut nécessiter un renvoi depuis **Comptes**.

Le lien reçu doit pointer vers l'URL HTTPS publique du frontend, jamais vers `localhost`. L'acceptation SMTP ne garantit pas la livraison finale : contrôlez la boîte du destinataire et le suivi de votre service email.

## 5. Recette avant présentation

- Vérifier `/health/db` et une connexion avec le compte administrateur distant.
- Contrôler les référentiels, les promotions et les graphiques.
- Créer un étudiant de test, vérifier son compte lié, puis l'invitation et le premier mot de passe.
- Tester un import en simulation avant une validation.
- Tester une déconnexion, une reconnexion et les droits d'un compte étudiant.
- Vérifier le site depuis un autre appareil.

Le backend est configuré avec une durée maximale de 60 secondes. Les limites de requêtes et de fichiers du service d'hébergement s'appliquent également : commencez par des fichiers Excel de petite taille. Les captures, `.env`, environnements virtuels et données PostgreSQL locales ne sont pas inclus dans le dépôt ou le bundle Vercel.

## Références officielles

- [FastAPI sur Vercel](https://vercel.com/docs/frameworks/backend/fastapi)
- [Runtime Python](https://vercel.com/docs/functions/runtimes/python)
- [PostgreSQL et intégrations](https://vercel.com/docs/postgres)
- [Envoi d'emails depuis Vercel](https://vercel.com/kb/guide/sending-emails-from-an-application-on-vercel)
