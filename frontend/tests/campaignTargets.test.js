import test from 'node:test';
import assert from 'node:assert/strict';
import { eligibleStudents } from '../src/campaignTargets.js';

test('destinataires : mentors disponibles et consentement de la campagne', () => {
  const db = { etudiant: [1, 2, 3, 4, 5].map((id_etudiant) => ({ id_etudiant })),
    alumni: [{ id_etudiant: 1, disponible_mentorat: true }, { id_etudiant: 2, disponible_mentorat: false },
      { id_etudiant: 3, disponible_mentorat: true }, { id_etudiant: 4, disponible_mentorat: true }],
    campagne: [{ id_campagne: 1, finalite: 'mentorat' }, { id_campagne: 2, finalite: 'contact_reseau' }],
    consentement: [1, 2, 3, 4, 5].flatMap((id_etudiant) => ['mentorat', 'contact_reseau'].map((finalite) => ({
      id_etudiant, finalite, date_accord: id_etudiant === 4 ? '2027-01-01' : '2026-01-01',
      date_retrait: id_etudiant === 3 ? '2026-02-01' : null }))) };
  const ids = (campaign, mentors) => eligibleStudents(db, campaign, mentors, '2026-12-30').map((s) => s.id_etudiant);
  assert.deepEqual(ids('', true), []);
  assert.deepEqual(ids(1, false), [1]);
  assert.deepEqual(ids(2, true), [1]);
  assert.deepEqual(ids(2, false), [1, 2]);
});
