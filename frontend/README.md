# Frontend connecte a FastAPI

## Tableaux de bord et aide à la décision

Le tableau de bord présente les indicateurs essentiels, la répartition des statuts en anneau, les secteurs en barres horizontales et l'emploi/couverture par promotion en barres groupées. Le rapport d'insertion ajoute l'adéquation formation–emploi, un anneau des situations à six mois et un anneau des réponses aux campagnes. Chaque graphique possède une légende sous la figure, avec des libellés, des effectifs et, pour les anneaux, des pourcentages. Les graphiques SVG sont locaux, accompagnés de descriptions accessibles et de tableaux de valeurs exactes pour les comparaisons.

Les mêmes filtres de profils et une date de référence pilotent les deux pages. Les dénominateurs sont affichés : situations connues pour l'emploi, emplois évalués pour l'adéquation, alumni observables pour la couverture. Les données manquantes ne sont pas assimilées à du chômage ; `ND` distingue un taux non calculable d'un taux réellement nul. Les priorités de suivi s'appuient sur les nombres de situations manquantes, de réponses en attente et d'emplois non qualifiés, sans objectif arbitraire ni classement sur des taux sans effectif.

Le rapport conserve l'export CSV avec la date de référence et propose une impression/PDF avec styles dédiés. Les promotions sans effectif sont masquées des graphiques ; une option permet de les inclure dans le tableau et son export. Les données d'un précédent filtre sont retirées pendant le recalcul et ne restent pas visibles si la nouvelle requête échoue.

## Recherche globale des référentiels

La page **Référentiels** dispose d'une barre commune aux formations, diplômes, promotions, certifications et entreprises. La recherche porte sur les champs affichés et, pour les diplômes, sur la formation liée, son niveau et sa spécialité. Elle ignore les accents et la casse, accepte plusieurs mots et les abréviations L1/L2/L3/M1/M2. Les catégories affichent leurs nombres de résultats et permettent de restreindre la recherche. Les filtres de niveau et spécialité continuent d'affiner les formations. L'ajout, la modification, la suppression et les droits en lecture seule sont conservés.

Les listes sont recherchées sur l'ensemble des référentiels chargés par l'espace, avant pagination, et la pagination revient au début lorsque la recherche change. La recherche utilise les API de lecture existantes et ne nécessite aucune modification du schéma PostgreSQL.

Le frontend utilise une identité graphique commune pour l'accueil, la connexion, les espaces de gestion et l'espace étudiant. Les fonctionnalités sont reliées à FastAPI ; les comptes de démonstration et la base locale ont été remplacés par les API.

## Identité visuelle

Palette vert émeraude, bleu profond, ivoire et abricot. `src/Brand.jsx` contient le logo SVG original, les icônes et l'illustration de l'accueil ; `public/favicon.svg` fournit l'icône du navigateur. Les ressources graphiques et polices système fonctionnent sans service externe. `src/styles.css` définit les composants partagés et les adaptations ordinateur, tablette et mobile. La navigation indique la page active, les contrôles ont un focus clavier visible et les animations respectent la préférence de réduction des mouvements.

Les captures et le rapport de vérification visuelle se trouvent dans `../outputs/20261231_design`. Le script de vérification utilise des données isolées dans le navigateur : il ne crée ni compte réel ni email et ne remplace aucune donnée de l'application.

```powershell
npm ci
npm run dev
```

Adresse : http://localhost:5173 ; FastAPI doit tourner sur le port 8000. Un port occupe produit une erreur au lieu de changer silencieusement l'adresse.

`vite.config.ts` redirige `/api` vers FastAPI. `VITE_API_URL` dans un fichier `.env` local peut fournir une autre URL complete terminee par `/api/v1`. Ne placez aucun mot de passe PostgreSQL ou secret JWT dans les variables `VITE_*` : elles sont publiques.

Le point d'entree actif est `src/main.jsx`, puis `src/App.jsx`. Les fichiers TypeScript vides de l'ancienne arborescence ne sont pas utilises.

## Comptes

- Administrateur et gestionnaire : espace de gestion ; seule l'administration gere les comptes et supprime les profils.
- Lecteur : consultation et export, sans boutons d'ecriture.
- Etudiant/alumni : son profil, son parcours, ses experiences, ses certifications, ses consentements et son mot de passe.

La session est restauree depuis `GET /auth/me`, jamais depuis un role stocke localement. Un `401` termine la session ; un `403` affiche le refus ; une panne reseau propose de recharger les donnees.

L'inscription publique propose les formations/promotions servies par `/auth/catalog`. Elle cree le profil, le compte, l'inscription et les consentements en une seule transaction. Le serveur genere le matricule au format `ETU-AAAA-000001`, avec l'annee d'inscription et un compteur partage. Le formulaire ne permet pas de le choisir ou de le modifier. Pour une fiche existante, l'administrateur doit creer un compte lie : email et matricule seuls ne permettent pas d'activer le compte.

## Donnees et actions

`src/api/http.js` centralise les appels, les erreurs, le jeton et les fichiers. `src/store.js` contient seulement le cache React et l'adaptation des formulaires aux schemas API. Aucune donnee metier n'est lue depuis l'ancien `localStorage` et aucune graine de demonstration n'est injectee dans la base.

Les donnees sont rechargees apres chaque mutation. Toutes les pages API sont parcourues, avec un garde-fou de 10000 lignes par rubrique ; si cette limite est atteinte, une erreur explicite est affichee au lieu de presenter une liste incomplete. Pour des annuaires plus importants, ce chargement global devra etre remplace par des requetes ciblees par ecran.

Les tableaux sont pagines dans l'interface. Les filtres secteur/entreprise portent sur l'historique, comme dans le backend. Les indicateurs et rapports viennent de `/analytics/dashboard`. Le taux d'emploi a six mois utilise les situations connues ; leur taux de couverture est affiche pour rendre le resultat interpretable.

L'import accepte `.xlsx` et `.csv` UTF-8 avec les colonnes du modele telechargeable. Il est simule avant confirmation et affiche les erreurs par ligne. Les colonnes historiques `formation` (nom exact, insensible a la casse) et `promotion` (annee) sont aussi acceptees : elles doivent correspondre sans ambiguite aux referentiels existants. L'export d'annuaire utilise le backend et les filtres actifs ; le rapport agrege est exporte en CSV.

## Inscrits, diplomes et alumni

Les statuts sont distincts : `inscrit`, `diplome`, `alumni` ; `abandon` reste disponible. L'action de validation du diplome permet de creer aussi le profil alumni, ou de conserver le statut diplome puis de passer alumni plus tard. Le tableau de bord affiche les trois effectifs.

Le fichier fictif mis a jour contient 8 inscrits, 6 diplomes et 6 alumni avec des parcours coherents. Comme les memes emails etaient deja dans le premier fichier, cochez **Mettre a jour les profils deja presents, identifies par email** avant de choisir le fichier. Les identifiants internes et les comptes lies sont conserves. L'import cree les comptes manquants et propose le telechargement de leurs acces individuels apres validation.

Dans **Campagnes**, le filtre **Uniquement les mentors disponibles** limite les destinataires aux alumni ayant coche leur disponibilite et donne le consentement correspondant. La liste du formulaire de sollicitation depend de la campagne choisie. Le mentorat exige toujours la disponibilite ; les mises en relation et recommandations utilisent `contact_reseau`. La disponibilite ne signifie pas qu'un binome mentor/mentore existe deja.

L'ajout manuel d'un etudiant cree aussi son compte et l'inscription a la formation/promotion choisies. Telechargez les acces apres creation, puis transmettez chaque acces a son proprietaire. Pour les anciennes fiches sans compte : **Comptes > Creer les comptes manquants des etudiants existants**. Aucun compte existant n'est reinitialise. L'etudiant se connecte avec son email et le mot de passe individuel, puis peut le changer dans **Mon compte**.

Les nouveaux comptes personnels créés par la scolarité doivent maintenant choisir leur mot de passe avant d'accéder à leurs données. Si SMTP est configuré, ils reçoivent automatiquement un lien d'invitation de 48 heures. Le formulaire de première connexion fonctionne aussi avec le mot de passe initial de secours. La page **Comptes** présente le statut des invitations et permet leur renvoi. Configuration : [backend/EMAIL_INVITATIONS.md](../backend/EMAIL_INVITATIONS.md).

Cochez aussi **Creer les referentiels manquants** si les formations, promotions, diplomes, entreprises, certifications ou campagnes du fichier n'existent pas. Le niveau d'une nouvelle formation doit etre indique dans `niveau`. Les deux options sont desactivees par defaut et la simulation affiche les creations et mises a jour prevues avant confirmation.

Une ligne `diplome` ou `alumni` doit indiquer sa formation, sa promotion, sa date de debut, son diplome et sa date d'obtention. Le statut `alumni` cree aussi le profil alumni, avec `date_passage_alumni` (ou la date d'obtention si absente). Un matricule fourni doit respecter le format et l'annee d'inscription ; si la cellule est vide, le serveur l'attribue. Une erreur annule tout le fichier, y compris les referentiels crees pendant l'import.

## Fichier fictif enrichi

Le fichier complet conserve les 20 identites, matricules, statuts et parcours. Il ajoute une experience et une certification par personne : stages pour les inscrits, premiers emplois ou stages professionnels pour les diplomes, fonctions confirmees ou activite independante pour les alumni. Les niveaux et formations precedents sont conserves. Les salaires sont des exemples fictifs, sans valeur de reference.

L'import enregistre aussi les finalites, les dates d'accord et, pour les 6 alumni, leurs campagnes et sollicitations. Aucune campagne n'est attribuee a un profil encore inscrit ou simplement diplome. Le rapport affiche le nombre d'experiences, certifications, consentements et sollicitations associes.

Les champs professionnels utilisent `experience_date_debut`, `experience_date_fin` et `description_experience`, pour les distinguer de l'inscription scolaire. Les certifications ont leurs propres dates, `certification_date_obtention` et `certification_date_expiration`. Les contacts ont `date_envoi`, `date_relance` et `date_reponse`.

Un consentement n'est jamais deduit du statut : il faut fournir explicitement `consentement_accorde=true`, sa finalite et sa date. Un consentement retire ne peut pas etre reactive par reimport. Un nouveau contact de campagne exige un consentement actif correspondant, donne au plus tard a la date d'envoi. Les campagnes restent des traces dans l'application ; aucun email n'est envoye.

Le reimport du meme fichier met a jour les informations associees sans dupliquer les experiences, certifications ou sollicitations. Les autres elements d'historique ne sont pas supprimes. Un fichier porte une experience, une certification et une finalite par ligne etudiant ; les elements supplementaires peuvent etre ajoutes dans les ecrans correspondants.

Le retrait d'un consentement appelle la route de retrait et conserve l'historique. Une campagne cible uniquement les alumni ayant consenti a sa finalite. Son lancement ne declenche aucun envoi d'email.

La charte fournie reste a completer par l'institut (responsable du traitement, contact, durees de conservation).

## Tests et livraison

```powershell
npm test
npm run build
```

`dist/` contient le resultat de compilation. Pour le deployer, configurez le serveur web afin de transmettre `/api` a FastAPI, ou fournissez `VITE_API_URL` lors de la compilation et autorisez l'origine du frontend dans le CORS du backend. Le proxy Vite concerne uniquement le developpement.
