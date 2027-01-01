# API Alumni CRM

## Effectifs des graphiques de pilotage

`GET /analytics/dashboard` conserve ses taux et expose aussi, dans `summary` et pour chaque promotion : `situations_non_renseignees`, `autres_situations_connues`, `adequations_connues`, `emplois_adequats`, `sollicitations` et `reponses`. Le résumé ajoute `abandons` pour compléter la répartition des statuts. Ces compteurs donnent les dénominateurs exacts des graphiques et ne modifient pas les règles de calcul.

Les taux sans dénominateur restent `null` (affichés « ND ») ; un taux calculable et nul vaut `0`. Les autres situations connues sont les situations renseignées sans emploi hors stage actif à six mois ; elles ne sont pas toutes du chômage. Les sollicitations comptent des contacts, pas des personnes uniques. Les effectifs de promotions différentes peuvent se recouper lorsqu'une personne possède plusieurs inscriptions.

Base : `http://localhost:8000/api/v1`. Documentation interactive : `http://localhost:8000/docs`.

## Démarrer et se connecter

Depuis `backend`, créez votre premier administrateur :

```powershell
.\.venv\Scripts\python.exe -m scripts.seed
```

Le script demande l'email, le nom affiché et un mot de passe de 12 caractères minimum, sans l'afficher. Il ne remplace aucun compte existant. Aucun compte ni mot de passe par défaut n'est créé. Les mots de passe sont hachés avec Argon2 via pwdlib.

Une clé JWT aléatoire a été ajoutée à `.env`, exclu de Git. Sur une autre machine, générez votre propre `JWT_SECRET` d'au moins 32 caractères. Ne publiez pas de secret dans `.env.example`.

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
```

Dans `/docs`, cliquez sur **Authorize** : `username` est votre email. Le client obtient un jeton via `POST /auth/token` au format formulaire OAuth2, puis envoie `Authorization: Bearer <access_token>`. Durée de validité par défaut : 60 minutes. Le rôle et l'état actif sont relus en base à chaque requête ; un compte désactivé perd son accès immédiatement. Un changement de mot de passe n'invalide pas les jetons existants, qui expirent à leur échéance.

## Permissions

| Rôle | Accès |
| --- | --- |
| administrateur | Lecture et gestion métier, comptes et rôles, suppression des profils |
| gestionnaire | Lecture et gestion métier, campagnes, imports et exports ; création automatique des accès personnels lors d'une admission, sans administration des rôles |
| lecteur | Consultation, statistiques et exports ; aucune écriture |
| alumni | Son profil, ses expériences, ses préférences alumni et consentements ; référentiels en lecture ; réponse aux sollicitations reçues |

L'inscription publique crée un nouveau profil `inscrit` et un compte de rôle `alumni`, utilisé aussi pour l'accès étudiant. Elle ne crée pas de ligne dans la table `alumni`, ne permet pas de choisir un rôle administratif ni de rattacher un profil existant. L'administrateur peut créer un compte lié à un profil existant via `/users`.

L'alumni ne modifie pas son matricule, son statut scolaire, sa date d'inscription, ses inscriptions ou ses diplômes. Il choisit une entreprise existante pour saisir une expérience ; le catalogue des entreprises est géré par l'école.

## Routes

| Domaine | Méthodes et chemins |
| --- | --- |
| Authentification | `GET /auth/catalog`, `POST /auth/register`, `POST /auth/token`, `GET /auth/me`, `POST /auth/change-password` |
| Comptes | `GET/POST /users`, `PATCH/DELETE /users/{id}` |
| Annuaire | `GET/POST /students`, `GET/PATCH/DELETE /students/{id}`, `GET /students/{id}/profile` |
| Passage alumni et préférences | `GET /alumni`, `POST/PATCH /students/{id}/alumni`, `POST /students/{id}/graduate` |
| Référentiels | `GET/POST /formations`, `/promotions`, `/companies`, `/diplomas`, `/certifications` ; `GET/PATCH/DELETE /…/{id}` |
| Inscriptions | `GET/POST /inscriptions`, `GET/PATCH/DELETE /inscriptions/{id}` |
| Diplômes obtenus | `GET/POST /diploma-awards`, `GET/PATCH/DELETE /diploma-awards/{id_etudiant}/{id_diplome}` |
| Certifications obtenues | `GET/POST /certification-awards`, `GET/PATCH/DELETE /certification-awards/{id_etudiant}/{id_certification}` |
| Carrière | `GET/POST /experiences`, `GET/PATCH/DELETE /experiences/{id}` |
| Consentements | `GET/POST /consents`, `POST /consents/{id}/withdraw` |
| Campagnes | `GET/POST /campaigns`, `GET/PATCH/DELETE /campaigns/{id}` |
| Suivi des campagnes | `GET /campaigns/{id}/targets`, `/report`, `/follow-ups`, `POST /campaigns/{id}/launch` |
| Sollicitations | `GET/POST /solicitations`, `PATCH /solicitations/{id_campagne}/{id_etudiant}`, `POST /campaigns/{id}/respond` |
| Indicateurs | `GET /analytics/insertion`, `GET /analytics/dashboard` |
| Excel | `GET /excel/template`, `POST /excel/import`, `GET /excel/export` |

Les listes CRUD renvoient `{items, total, skip, limit}`. Valeurs par défaut : `skip=0`, `limit=50`, maximum 200. Les listes de comptes, consentements et sollicitations renvoient des tableaux avec les mêmes paramètres de pagination. Les identifiants sont générés par PostgreSQL.

Dans les chemins CRUD composites affichés par Swagger, `record_id` désigne l'étudiant et `second_id` le diplôme ou la certification. Les listes prennent les filtres pertinents pour leur ressource : `id_etudiant`, `id_formation`, `id_promotion`, `id_entreprise`, `id_campagne`. Une recherche `q` est disponible pour les référentiels textuels.

`PATCH` valide l'état complet après fusion avec les valeurs existantes. Un champ obligatoire ne peut pas devenir `null`. Les clés primaires ne sont pas modifiables. Les dates, statuts et montants sont validés.

## Parcours et recherche

1. Créez une formation, une promotion et un étudiant.
2. Créez une inscription qui relie ces trois identifiants.
3. Créez un diplôme lié à cette formation, puis son obtention dans `/diploma-awards`. Le déclencheur SQL refuse une obtention sans inscription dans la formation correspondante.
4. Appelez `POST /students/{id}/alumni` avec `date_passage_alumni`. Un diplôme obtenu au plus tard à cette date est requis. Le statut devient `diplome` dans la même transaction.
5. Créez une entreprise, puis une expérience.

Exemple d'expérience :

```json
{
  "id_etudiant": 1,
  "id_entreprise": 1,
  "poste": "Développeur",
  "type_contrat": "CDI",
  "date_debut": "2026-09-01",
  "salaire": "250000.00",
  "lie_formation": true
}
```

L'annuaire accepte `q`, `id_promotion`, `secteur`, `id_entreprise`, `statut`, `alumni_only`. Exemple : `/students?id_promotion=1&secteur=Informatique&alumni_only=true`. Les filtres sont combinés sans doublonner les étudiants. Secteur et entreprise portent sur tout l'historique professionnel. La fiche `/profile` inclut les inscriptions, diplômes et certifications obtenus, expériences et consentements, sans données de connexion.

## Indicateurs

`/analytics/insertion?date_reference=2026-12-23&id_promotion=1` accepte aussi `secteur` et `id_entreprise`.

Méthode : dernier diplôme obtenu par alumni, observation six mois calendaires après son obtention, uniquement pour les diplômés ayant atteint cette échéance. Un CDI, CDD ou contrat indépendant actif à cette date compte comme emploi renseigné ; les stages sont exclus. L'adéquation porte sur le dernier emploi actif, si `lie_formation` est renseigné. La répartition par secteur sert aux graphiques.

Une absence d'expérience n'établit pas le chômage : le résultat est un taux d'emploi **renseigné**, pas un résultat d'enquête exhaustif. Un dénominateur nul donne `null`. Les effectifs et la méthode sont fournis avec les taux.

## Consentements et animation du réseau

Chaque campagne possède une `finalite` : `enquete_insertion` (par défaut), `newsletter`, `mentorat` ou `contact_reseau`. Seul le consentement actif correspondant autorise le contact. Un consentement actif par personne et par finalité est autorisé. Le retrait conserve l'historique ; aucune route ne supprime ou ne réécrit le consentement initial.

`/campaigns/{id}/targets` renvoie les alumni disposant de ce consentement actif. La création d'une sollicitation et l'enregistrement d'une relance vérifient ce consentement et les dates de la campagne. `/follow-ups?after_days=30` liste les sollicitations sans réponse à relancer, avec consentement toujours actif. `/report` fournit les nombres de sollicitations, relances et réponses, et le taux de réponse.

Ces routes suivent les contacts ; elles n'envoient aucun email et ne planifient pas de tâche. Un prestataire de messagerie et un ordonnanceur devront être intégrés pour automatiser les envois. Il n'y a pas de questionnaire personnalisable : les alumni actualisent leur profil et enregistrent leur réponse à la campagne.

## Excel

Téléchargez `/excel/template`. Un seul onglet `.xlsx`, ou un `.csv` UTF-8 séparé par point-virgule, virgule ou tabulation ; 5 Mo et 5000 lignes maximum. Colonnes minimales : `nom`, `prenom`, `email`. Le matricule est facultatif et attribue automatiquement si la cellule est vide. `date_inscription` vaut la date du jour si absente ; le statut reste `inscrit`. Pour inscrire aussi à une formation, fournissez ensemble `id_formation`, `id_promotion` et `date_debut`. Les colonnes historiques `formation` (nom exact, insensible à la casse) et `promotion` (année) sont également acceptées ; la date de début vaut alors la date d'inscription si elle est absente. Formation et promotion doivent exister et être identifiées sans ambiguïté. Aucune mise à jour implicite d'un profil existant n'est effectuée.

Envoyez le fichier en multipart sous le champ `file` à `/excel/import`. Par défaut, `dry_run=true` valide sans conserver d'insertion. Pour appliquer, utilisez `dry_run=false`.

L'import est atomique : une ligne invalide annule tout le fichier. Le rapport contient les numéros de lignes et les erreurs, y compris les doublons en base ou dans le fichier. Les formules sont refusées. `/excel/export` prend les filtres de l'annuaire, retourne au plus 10000 profils et neutralise les valeurs interprétables comme formules. Il exporte les coordonnées et le profil initial, sans mot de passe ni salaire.

## Tests et erreurs

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

Les tests HTTP et SQL utilisent des schémas PostgreSQL isolés dans des transactions annulées. Ils ne créent pas de compte dans votre annuaire réel.

Erreurs usuelles : `401` session absente/invalide, `403` permission insuffisante, `404` élément absent, `409` doublon ou référence encore utilisée, `422` données invalides, `413` fichier ou export trop volumineux, `503` base indisponible. Les suppressions de profils par l'administrateur appliquent les cascades SQL. Le dernier administrateur actif est protégé.

## Adaptations pour l'interface fournie

- `GET /auth/catalog` expose uniquement les formations et promotions nécessaires au formulaire public. `POST /auth/register` accepte aussi `id_formation`, `id_promotion`, `enquete`, `newsletter` et `charte_lue`. Le matricule est attribué par le serveur ; la date d'inscription publique est fixée au jour courant. Tout est créé dans une seule transaction. La lecture de charte est enregistrée séparément sous `lecture_charte`.
- L'activation par simple email/matricule n'est pas reprise. Pour une fiche existante, l'administrateur crée un compte via `/users` en indiquant `id_etudiant`.
- `POST /students/{id}/graduate` reçoit `id_inscription`, `id_diplome`, `date_obtention`, éventuellement `mention` et `passage_alumni` (défaut `true`). Il contrôle la formation, termine l'inscription et enregistre le diplôme. Avec `passage_alumni=false`, le statut devient `diplome` ; sinon il devient `alumni` avec création du profil alumni dans la même transaction.
- Un alumni peut déclarer et modifier ses propres certifications obtenues. Les diplômes scolaires restent réservés au personnel habilité.
- `POST /campaigns/{id}/launch` crée les sollicitations pour les alumni consentants, sans doublons lors d'un nouvel appel. La campagne doit être ouverte le jour de l'appel. Aucun email n'est envoyé.
- `/analytics/dashboard` fournit les KPI, rapports par promotion et secteurs des emplois actuels avec les filtres de l'annuaire. Son taux d'emploi est calculé parmi les situations connues après six mois ; il expose la couverture de ces situations. `/analytics/insertion` conserve le taux d'emploi renseigné sur l'ensemble des diplômés éligibles, pour compatibilité. Ces deux dénominateurs sont distincts et documentés.
- Au démarrage, une évolution additive ajoute `campagne.finalite` si nécessaire. Les anciennes campagnes conservent `contact_reseau`, les nouvelles ont pour défaut `enquete_insertion`. Aucune table ni donnée n'est supprimée.

## Matricules et import des statuts

`POST /students` et `POST /auth/register` attribuent toujours le matricule. Une ancienne valeur envoyée dans le corps est ignorée. Format : `ETU-AAAA-NNNNNN`, où AAAA est l'année d'inscription et le suffixe contient au moins six chiffres. Une séquence PostgreSQL et un verrou transactionnel assurent des attributions distinctes et permettent de sauter les numéros déjà importés. Les compteurs peuvent présenter des trous après une simulation ou un échec. `PATCH /students/{id}` refuse toute modification du matricule.

L'import accepte une colonne `matricule` facultative. Une valeur fournie doit respecter le format et correspondre à l'année de `date_inscription`. Les anciens matricules existants sont conservés jusqu'à une mise à jour explicitement confirmée par import.

Les statuts sont `inscrit`, `diplome`, `alumni`, `abandon`. Les anciens profils déjà liés à la table alumni sont migrés de `diplome` vers `alumni` au démarrage, sans toucher à leurs identifiants ni leurs comptes.

`POST /excel/import` ajoute deux paramètres, tous deux `false` par défaut :

- `update_existing=true` : identifie les profils par email (sans distinction de casse) et les met à jour, sans changer l'identifiant étudiant ni le compte lié. Les doublons dans le fichier ou les matricules déjà attribués à une autre personne sont refusés. Aucun diplôme ni profil alumni existant n'est rétrogradé.
- `create_references=true` : autorise la création des formations, promotions, diplômes, entreprises, certifications et campagnes explicitement décrits dans le fichier. Les références ambiguës restent refusées. Ces créations sont incluses dans la transaction et annulées en simulation ou si une ligne est invalide.

Pour une ligne diplômée ou alumni, indiquez formation, promotion, `date_debut`, diplôme (`id_diplome` ou `intitule_diplome`) et `date_obtention`. Le serveur crée ou met à jour l'inscription terminée et l'obtention du diplôme. Une ligne alumni crée aussi le profil alumni et sa date de passage. Les valeurs françaises accentuées comme `diplômé` sont normalisées à l'import.

Le rapport précise `prevus_creation`, `prevus_mise_a_jour`, `crees`, `mis_a_jour`. En simulation ou en cas d'erreur, aucune ligne, référence ou compte n'est conservé. L'import crée les comptes personnels manquants et conserve tous les accès existants.

## Import des profils professionnels et du réseau

Le même onglet peut contenir ces colonnes facultatives :

| Groupe | Colonnes |
| --- | --- |
| Entreprise | `id_entreprise` ou `entreprise`, `secteur`, `ville`, `pays` |
| Expérience | `poste`, `type_contrat`, `experience_date_debut`, `experience_date_fin`, `salaire`, `lie_formation`, `description_experience`, `experience_date_mise_a_jour` |
| Certification | `id_certification` ou `certification` et `organisme_certification`, `certification_date_obtention`, `certification_date_expiration` |
| Consentement | `finalite`, `consentement_accorde`, `date_accord`, `date_retrait` |
| Campagne | `id_campagne` ou `campagne`, `campagne_date_lancement`, `campagne_date_cloture`, `finalite` |
| Sollicitation | `date_envoi`, `date_relance`, `date_reponse` |
| Préférences alumni | `disponible_mentorat`, `accueille_stagiaires` |

Une expérience demande ensemble son poste, son contrat, une entreprise et sa date de début. Les dates, salaires et références sont validés par les mêmes schémas que les routes de gestion. Au reimport, l'expérience est identifiée par étudiant, entreprise, poste et date de début ; les autres expériences restent conservées. Les certifications obtenues utilisent la clé étudiant/certification, les sollicitations la clé campagne/étudiant.

Une certification demande un nom et un organisme (ou un identifiant) et une date d'obtention non future. Son expiration est strictement postérieure à son obtention. Les booléens sont de vrais booléens Excel ou `true`/`false` dans un CSV.

L'import d'un accord exige `consentement_accorde=true`, une finalité et une date d'accord. Un retrait existant n'est jamais effacé ou réécrit. Un autre consentement actif pour la même finalité provoque une erreur au lieu de remplacer l'historique.

Seuls les profils `alumni` peuvent recevoir une sollicitation de campagne. Un nouveau contact exige un consentement actif pour la finalité de la campagne, antérieur ou égal à l'envoi. Les dates de contact respectent le passage alumni, l'ordre envoi/relance/réponse et la période de campagne. Aucun email n'est envoyé.

Le rapport `associations_prevues` donne les nombres d'expériences, certifications obtenues, consentements et sollicitations traités dans les lignes valides. Une erreur annule aussi ces associations, leurs référentiels et les nouveaux comptes. Les comptes et mots de passe existants restent inchangés.

## Accès personnels et mentors

`POST /students` crée le profil et son compte personnel de rôle `alumni` dans une seule transaction. Ce rôle donne accès à l'espace personnel même lorsque le statut scolaire est `inscrit`. `id_formation` et `id_promotion`, renseignés ensemble, créent aussi l'inscription (obligatoires dans le formulaire web). Le serveur ne fabrique pas de diplômes, expériences ou consentements non renseignés. Les relations complètes d'un import sont validées dans la même transaction.

La réponse de création contient `compte` avec `email`, `matricule`, `id_etudiant`, `password_initial`. Le mot de passe aléatoire individuel est stocké uniquement sous forme de hash Argon2. Les lectures de profils et comptes ne le renvoient jamais. Le navigateur propose un téléchargement CSV des accès, à transmettre individuellement et à conserver de manière privée ; aucune copie n'est enregistrée dans le stockage local du navigateur. Les réponses contenant des accès portent `Cache-Control: no-store`.

L'import renvoie `comptes_prevus` et, uniquement après validation complète hors simulation, `acces_crees`. Une réimportation ne réinitialise aucun mot de passe. Un conflit d'email avec un autre compte annule toute l'opération. `POST /users/provision-students`, réservé à l'administrateur, crée les comptes manquants des profils historiques et renvoie leurs accès une seule fois ; il conserve les comptes déjà liés, y compris leurs emails de connexion distincts et leur état actif.

`GET /campaigns/{id}/targets` et `POST /campaigns/{id}/launch` acceptent `mentors_only=true`. Une campagne `mentorat` exige toujours `Alumni.disponible_mentorat=true` et le consentement actif `mentorat`. Pour une mise en relation ou recommandation, utiliser la finalité `contact_reseau` et le filtre mentors si souhaité. La création manuelle `POST /solicitations?mentors_only=true` vérifie les mêmes conditions. Les anciennes sollicitations restent consultables après un retrait ; les nouvelles prises de contact sont refusées. Aucune relation mentor/mentoré effective n'est déduite d'une simple disponibilité.

## Invitations et première connexion

Configuration et parcours : [EMAIL_INVITATIONS.md](EMAIL_INVITATIONS.md). La création d'un compte personnel par la scolarité marque `changement_password_requis=true`. Les seuls endpoints authentifiés accessibles avant changement sont `/auth/me` et `/auth/change-password` ; les sessions initiales sont inutilisables une fois le nouveau mot de passe défini. L'inscription publique avec mot de passe choisi par l'utilisateur ne déclenche pas ce verrou.

- `POST /auth/accept-invitation`, public : `{token, nouveau_password}`. Réponse 204 ; lien invalide, expiré, déjà consommé ou compte désactivé : 400. Mot de passe faible ou identique : 422. Le lien est consommé dans une transaction avec verrou de ligne.
- `GET /users/invitation-status`, administrateur : `{smtp_configure}` sans identifiants de messagerie.
- `POST /users/{id}/invite`, administrateur : renvoi pour un compte personnel actif en attente. Réponse 202 et `invitation=en_cours` ; SMTP absent : 503 ; compte déjà activé : 409. Le statut d'envoi est visible ensuite dans `GET /users` (`invitation_envoyee`, `invitation_erreur`).
- Les réponses de création, import et provisionnement indiquent `invitation` : `en_cours`, `smtp_non_configure` ou `aucun_nouveau_compte`. Un échec SMTP n'annule pas une admission déjà enregistrée. Les simulations n'envoient aucun email.

Les nouvelles colonnes sont ajoutées au démarrage sans modifier les accès des comptes historiques. Les invitations sont distinctes des sollicitations de campagne : aucun email de campagne n'est envoyé par ces endpoints.
