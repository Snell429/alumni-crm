CREATE TABLE etudiant (
    id_etudiant           integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    matricule             varchar(30)  NOT NULL UNIQUE,
    nom                   varchar(80)  NOT NULL,
    prenom                varchar(80)  NOT NULL,
    email                 varchar(150) NOT NULL,
    telephone             varchar(30),
    etablissement_origine varchar(150),
    diplome_anterieur     varchar(150),
    date_inscription      date         NOT NULL,
    statut                varchar(20)  NOT NULL DEFAULT 'inscrit'
                          CONSTRAINT ck_etudiant_statut CHECK (statut IN ('inscrit', 'diplome', 'alumni', 'abandon'))
);
CREATE UNIQUE INDEX uq_etudiant_email ON etudiant (lower(email));

CREATE TABLE alumni (
    id_etudiant         integer PRIMARY KEY REFERENCES etudiant ON DELETE CASCADE,
    date_passage_alumni date    NOT NULL,
    disponible_mentorat boolean NOT NULL DEFAULT false,
    accueille_stagiaires boolean NOT NULL DEFAULT false
);

CREATE TABLE utilisateur (
    id_utilisateur    integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    id_etudiant       integer UNIQUE REFERENCES etudiant ON DELETE CASCADE,
    nom_affichage     varchar(160) NOT NULL,
    email             varchar(150) NOT NULL,
    mot_de_passe_hash varchar(255) NOT NULL,
    role              varchar(20)  NOT NULL
                      CHECK (role IN ('administrateur', 'gestionnaire', 'lecteur', 'alumni')),
    actif             boolean      NOT NULL DEFAULT true,
    date_creation     timestamptz  NOT NULL DEFAULT now(),
    changement_password_requis boolean NOT NULL DEFAULT false,
    invitation_hash varchar(64),
    invitation_expiration timestamptz,
    invitation_envoyee timestamptz,
    invitation_erreur boolean NOT NULL DEFAULT false,
    CHECK (role <> 'alumni' OR id_etudiant IS NOT NULL)
);
CREATE UNIQUE INDEX uq_utilisateur_email ON utilisateur (lower(email));

CREATE TABLE consentement (
    id_consentement integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    id_etudiant     integer     NOT NULL REFERENCES etudiant ON DELETE CASCADE,
    finalite        varchar(50) NOT NULL,
    date_accord     date        NOT NULL,
    date_retrait    date,
    CHECK (date_retrait IS NULL OR date_retrait >= date_accord)
);
-- Un seul consentement actif par personne et par finalité
CREATE UNIQUE INDEX uq_consentement_actif ON consentement (id_etudiant, finalite) WHERE date_retrait IS NULL;

CREATE TABLE campagne (
    id_campagne    integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    titre          varchar(150) NOT NULL,
    finalite       varchar(50) NOT NULL DEFAULT 'enquete_insertion'
                   CONSTRAINT ck_campagne_finalite CHECK (finalite IN ('enquete_insertion', 'newsletter', 'mentorat', 'contact_reseau')),
    date_lancement date         NOT NULL,
    date_cloture   date,
    CHECK (date_cloture IS NULL OR date_cloture >= date_lancement)
);

CREATE TABLE solliciter (
    id_campagne  integer NOT NULL REFERENCES campagne ON DELETE CASCADE,
    id_etudiant  integer NOT NULL REFERENCES alumni ON DELETE CASCADE,
    date_envoi   date    NOT NULL,
    date_relance date,
    date_reponse date,
    PRIMARY KEY (id_campagne, id_etudiant),
    CHECK (date_relance IS NULL OR date_relance >= date_envoi),
    CHECK (date_reponse IS NULL OR date_reponse >= date_envoi)
);

CREATE TABLE formation (
    id_formation integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    nom          varchar(150) NOT NULL,
    niveau       varchar(30)  NOT NULL,
    specialite   varchar(100)
);

CREATE TABLE diplome (
    id_diplome   integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    id_formation integer      NOT NULL REFERENCES formation,
    intitule     varchar(150) NOT NULL
);

CREATE TABLE promotion (
    id_promotion integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    annee        integer NOT NULL UNIQUE CHECK (annee BETWEEN 1950 AND 2100)
);

CREATE TABLE inscription (
    id_inscription integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    id_etudiant    integer     NOT NULL REFERENCES etudiant ON DELETE CASCADE,
    id_formation   integer     NOT NULL REFERENCES formation,
    id_promotion   integer     NOT NULL REFERENCES promotion,
    date_debut     date        NOT NULL,
    date_fin       date,
    statut         varchar(20) NOT NULL DEFAULT 'en_cours'
                   CHECK (statut IN ('en_cours', 'terminee', 'abandonnee')),
    UNIQUE (id_etudiant, id_formation, id_promotion),
    CHECK (date_fin IS NULL OR date_fin >= date_debut)
);

CREATE TABLE obtention_diplome (
    id_etudiant    integer NOT NULL REFERENCES etudiant ON DELETE CASCADE,
    id_diplome     integer NOT NULL REFERENCES diplome,
    date_obtention date    NOT NULL,
    mention        varchar(30),
    PRIMARY KEY (id_etudiant, id_diplome)
);

CREATE TABLE certification (
    id_certification integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    nom              varchar(150) NOT NULL,
    organisme        varchar(150) NOT NULL,
    UNIQUE (nom, organisme)
);

CREATE TABLE obtention_certification (
    id_etudiant      integer NOT NULL REFERENCES etudiant ON DELETE CASCADE,
    id_certification integer NOT NULL REFERENCES certification,
    date_obtention   date    NOT NULL,
    date_expiration  date,
    PRIMARY KEY (id_etudiant, id_certification),
    CHECK (date_expiration IS NULL OR date_expiration > date_obtention)
);

CREATE TABLE entreprise (
    id_entreprise integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    nom           varchar(150) NOT NULL,
    secteur       varchar(100),
    ville         varchar(80),
    pays          varchar(80) NOT NULL DEFAULT 'Cameroun'
);

CREATE TABLE experience (
    id_experience     integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    id_etudiant       integer      NOT NULL REFERENCES etudiant ON DELETE CASCADE,
    id_entreprise     integer      NOT NULL REFERENCES entreprise,
    poste             varchar(150) NOT NULL,
    type_contrat      varchar(20)  NOT NULL
                      CHECK (type_contrat IN ('CDI', 'CDD', 'stage', 'independant')),
    date_debut        date         NOT NULL,
    date_fin          date,
    salaire           numeric(12,2) CHECK (salaire >= 0),
    lie_formation     boolean,
    description       text,
    date_mise_a_jour  date         NOT NULL DEFAULT current_date,
    CHECK (date_fin IS NULL OR date_fin >= date_debut)
);

CREATE INDEX ix_experience_etudiant ON experience (id_etudiant);
CREATE INDEX ix_experience_entreprise ON experience (id_entreprise);
CREATE INDEX ix_inscription_promotion ON inscription (id_promotion);

-- La boucle du MCD v2 : un diplôme exige une inscription dans sa formation
CREATE FUNCTION verifier_diplome() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM diplome d JOIN inscription i USING (id_formation)
                   WHERE d.id_diplome = NEW.id_diplome AND i.id_etudiant = NEW.id_etudiant) THEN
        RAISE EXCEPTION 'Etudiant % non inscrit à la formation du diplôme %', NEW.id_etudiant, NEW.id_diplome;
    END IF;
    RETURN NEW;
END $$;
CREATE TRIGGER trg_verifier_diplome BEFORE INSERT OR UPDATE ON obtention_diplome
    FOR EACH ROW EXECUTE PROCEDURE verifier_diplome();
