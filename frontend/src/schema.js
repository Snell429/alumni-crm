// [colonne, libellé, type, options ou table référencée, obligatoire]
const f = (n, l, t = 'text', o, r = true) => ({ n, l, t, o, r });
const opt = (n, l, t, o) => f(n, l, t, o, false);
const etu = f('id_etudiant', 'Étudiant', 'ref', 'etudiant');
export const SCHEMA = {
  etudiant: { label: 'Identité', pk: ['id_etudiant'], name: (r) => `${r.prenom} ${r.nom}`, fields: [
    opt('matricule', 'Matricule automatique'), f('nom', 'Nom'), f('prenom', 'Prénom'), f('email', 'Email', 'email'), opt('telephone', 'Téléphone'),
    opt('etablissement_origine', 'Établissement d’origine'), opt('diplome_anterieur', 'Diplôme antérieur'),
    f('date_inscription', 'Inscrit le', 'date'), f('statut', 'Statut', 'select', ['inscrit', 'diplome', 'alumni', 'abandon'])] },
  alumni: { label: 'Profil alumni', pk: ['id_etudiant'], fields: [etu, f('date_passage_alumni', 'Alumni depuis', 'date'),
    opt('disponible_mentorat', 'Mentorat', 'bool'), opt('accueille_stagiaires', 'Accueille des stagiaires', 'bool')] },
  inscription: { label: 'Inscriptions', pk: ['id_inscription'], fields: [etu, f('id_formation', 'Formation', 'ref', 'formation'),
    f('id_promotion', 'Promotion', 'ref', 'promotion'), f('date_debut', 'Début', 'date'), opt('date_fin', 'Fin', 'date'),
    f('statut', 'Statut', 'select', ['en_cours', 'terminee', 'abandonnee'])] },
  obtention_diplome: { label: 'Diplômes obtenus', pk: ['id_etudiant', 'id_diplome'], fields: [etu,
    f('id_diplome', 'Diplôme', 'ref', 'diplome'), f('date_obtention', 'Obtenu le', 'date'), opt('mention', 'Mention')] },
  obtention_certification: { label: 'Certifications', pk: ['id_etudiant', 'id_certification'], fields: [etu,
    f('id_certification', 'Certification', 'ref', 'certification'), f('date_obtention', 'Obtenue le', 'date'), opt('date_expiration', 'Expire le', 'date')] },
  experience: { label: 'Expériences', pk: ['id_experience'], fields: [etu, f('id_entreprise', 'Entreprise', 'ref', 'entreprise'),
    f('poste', 'Poste'), f('type_contrat', 'Contrat', 'select', ['CDI', 'CDD', 'stage', 'independant']), f('date_debut', 'Début', 'date'),
    opt('date_fin', 'Fin', 'date'), opt('salaire', 'Salaire', 'number'), opt('lie_formation', 'Liée à la formation', 'bool'), opt('description', 'Description')] },
  consentement: { label: 'Consentements', pk: ['id_consentement'], fields: [etu,
    f('finalite', 'Finalité', 'select', ['enquete_insertion', 'newsletter', 'mentorat', 'contact_reseau']), f('date_accord', 'Accord le', 'date'), opt('date_retrait', 'Retiré le', 'date')] },
  solliciter: { label: 'Sollicitations', pk: ['id_campagne', 'id_etudiant'], fields: [f('id_campagne', 'Campagne', 'ref', 'campagne'), etu,
    f('date_envoi', 'Envoi', 'date'), opt('date_relance', 'Relance', 'date'), opt('date_reponse', 'Réponse', 'date')] },
  formation: { label: 'Formations', pk: ['id_formation'], name: (r) => r.nom, fields: [f('nom', 'Nom'), f('niveau', 'Niveau'), opt('specialite', 'Spécialité')] },
  diplome: { label: 'Diplômes', pk: ['id_diplome'], name: (r) => r.intitule, fields: [f('id_formation', 'Formation', 'ref', 'formation'), f('intitule', 'Intitulé')] },
  promotion: { label: 'Promotions', pk: ['id_promotion'], name: (r) => r.annee, fields: [f('annee', 'Année', 'number')] },
  certification: { label: 'Certifications', pk: ['id_certification'], name: (r) => r.nom, fields: [f('nom', 'Nom'), f('organisme', 'Organisme')] },
  entreprise: { label: 'Entreprises', pk: ['id_entreprise'], name: (r) => r.nom, fields: [f('nom', 'Nom'), opt('secteur', 'Secteur'), opt('ville', 'Ville'), f('pays', 'Pays')] },
  campagne: { label: 'Campagnes', pk: ['id_campagne'], name: (r) => r.titre, fields: [f('titre', 'Titre'),
    f('finalite', 'Finalité du contact', 'select', ['enquete_insertion', 'newsletter', 'mentorat', 'contact_reseau']),
    f('date_lancement', 'Lancement', 'date'), opt('date_cloture', 'Clôture', 'date')] },
};
