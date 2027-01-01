import test from 'node:test';
import assert from 'node:assert/strict';
import { matchesReference, REFERENCE_TYPES } from '../src/referenceSearch.js';

const db = {
  formation: [{ id_formation: 1, nom: 'Master 2 - Génie logiciel', niveau: 'Master 2', specialite: 'Informatique' }],
  diplome: [{ id_diplome: 2, id_formation: 1, intitule: 'Diplôme national de master' }],
  promotion: [{ id_promotion: 3, annee: 2027 }],
  certification: [{ id_certification: 4, nom: 'Gestion de projet agile', organisme: 'École des métiers' }],
  entreprise: [{ id_entreprise: 5, nom: 'Horizon', secteur: 'Télécommunications', ville: 'Douala', pays: 'Cameroun' }],
};
const typesFor = (query) => REFERENCE_TYPES.filter((type) => db[type].some((row) => matchesReference(db, type, row, query)));

test('recherche globale : chaque categorie et ses champs metier sont accessibles', () => {
  assert.deepEqual(typesFor('2027'), ['promotion']);
  assert.deepEqual(typesFor('ecole metiers'), ['certification']);
  assert.deepEqual(typesFor('Douala'), ['entreprise']);
  assert.deepEqual(typesFor('telecommunications cameroun'), ['entreprise']);
});

test('diplomes : recherche sur la formation liee, son niveau et sa specialite', () => {
  assert.deepEqual(typesFor('informatique'), ['formation', 'diplome']);
  assert.deepEqual(typesFor('M2'), ['formation', 'diplome']);
  assert.deepEqual(typesFor('MASTER 2 GENIE'), ['formation', 'diplome']);
});

test('recherche : accents, casse, espaces et ponctuation ne bloquent pas les resultats', () => {
  assert.deepEqual(typesFor('  GÉNIE-LOGICIEL  '), ['formation', 'diplome']);
  assert.deepEqual(typesFor('éCOLE, MÉTIERS'), ['certification']);
  assert.deepEqual(typesFor('douala inconnu'), []);
});

test('recherche vide, valeurs facultatives et identifiants internes', () => {
  assert.deepEqual(typesFor('  '), REFERENCE_TYPES);
  assert.deepEqual(typesFor('introuvable'), []);
  assert.equal(matchesReference(db, 'entreprise', { nom: 'Société', secteur: null }, 'societe'), true);
  assert.equal(matchesReference(db, 'entreprise', { nom: 'Société', secteur: null }, 'null'), false);
  assert.equal(matchesReference(db, 'diplome', { id_formation: 999, intitule: 'Licence' }, '999'), false);
});
