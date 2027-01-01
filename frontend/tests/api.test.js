import test from 'node:test';
import assert from 'node:assert/strict';
import { allPages, api, errorMessage, queryString, setToken } from '../src/api/http.js';
import { formPayload, upsert } from '../src/store.js';

const response = (data, status = 200) => new Response(JSON.stringify(data), { status, headers: { 'Content-Type': 'application/json' } });

test('creation : inscription atomique et filtre mentors envoye au serveur', async () => {
  const original = global.fetch; const calls = [];
  global.fetch = async (url, options) => { calls.push({ url, body: JSON.parse(options.body) }); return response({}); };
  try {
    await upsert('etudiant', { nom: 'Nom', prenom: 'P', email: 'test@example.com', id_formation: '3', id_promotion: '4' }, null);
    assert.equal(calls[0].body.id_formation, 3); assert.equal(calls[0].body.id_promotion, 4);
    await upsert('solliciter', { id_campagne: 1, id_etudiant: 2, date_envoi: '2026-12-30', mentors_only: true }, null);
    assert.match(calls[1].url, /mentors_only=true/);
    assert.equal('mentors_only' in calls[1].body, false);
  } finally { global.fetch = original; }
});

test('formulaire : champs autorisés, clés et champs verrouillés', () => {
  const data = formPayload('etudiant', { id_etudiant: 7, matricule: 'M', nom: 'Nom', prenom: 'P', email: 'mail@example.com', pays: 'Cameroun', statut: 'diplome' }, { id_etudiant: 7 }, ['email', 'statut', 'matricule']);
  assert.equal(data.nom, 'Nom');
  for (const key of ['pays', 'id_etudiant', 'email', 'statut', 'matricule']) assert.equal(key in data, false);
});

test('le matricule automatique n est jamais envoye par les formulaires', () => {
  const values = {matricule:'MANUEL',nom:'Nom',prenom:'Prenom',email:'test@example.com',statut:'inscrit'};
  assert.equal('matricule' in formPayload('etudiant',values,null),false);
  assert.equal('matricule' in formPayload('etudiant',values,{id_etudiant:1}),false);
});

test('formulaire : salaire numérique, dates absentes et booléen inconnu', () => {
  const data = formPayload('experience', { id_etudiant: 1, id_entreprise: '2', poste: 'Poste', type_contrat: 'CDI', date_debut: '2026-01-01', date_fin: '', salaire: '1200.50', lie_formation: null });
  assert.equal(data.id_entreprise, 2); assert.equal(data.salaire, 1200.5);
  assert.equal(data.date_fin, null); assert.equal(data.lie_formation, null);
});

test('toutes les pages sont chargées, sans limite silencieuse à 200', async () => {
  const original = global.fetch; const calls = [];
  global.fetch = async (url) => { calls.push(url); return response(url.includes('skip=0') ? { items: Array.from({ length: 200 }, (_, id) => ({ id })), total: 201 } : { items: [{ id: 200 }], total: 201 }); };
  try { assert.equal((await allPages('/students')).length, 201); assert.equal(calls.length, 2); }
  finally { global.fetch = original; }
});

test('mise à jour composite : URL et corps correspondent à FastAPI', async () => {
  const original = global.fetch; let sent;
  global.fetch = async (url, options) => { sent = { url, options }; return response({}); };
  try {
    await upsert('obtention_certification', { id_etudiant: 3, id_certification: 4, date_obtention: '2026-01-01', date_expiration: '' }, { id_etudiant: 3, id_certification: 4 });
    assert.equal(sent.url, '/api/v1/certification-awards/3/4');
    assert.deepEqual(JSON.parse(sent.options.body), { date_obtention: '2026-01-01', date_expiration: null });
  } finally { global.fetch = original; }
});

test('401 authentifié termine la session, erreur de connexion ne la termine pas', async () => {
  const original = global.fetch; const originalWindow = global.window;
  const events = new EventTarget(); let expired = 0;
  events.addEventListener('session-expired', () => expired++); global.window = events;
  try {
    setToken('test-token'); global.fetch = async () => response({ detail: 'Incorrect' }, 401);
    await assert.rejects(api('/auth/token', { auth: false }), /Incorrect/); assert.equal(expired, 0);
    await assert.rejects(api('/students'), /Incorrect/); assert.equal(expired, 1);
    global.fetch = async () => { throw new TypeError('offline'); };
    await assert.rejects(api('/students'), /Connexion au serveur impossible/); assert.equal(expired, 1);
  } finally { setToken(null); global.fetch = original; global.window = originalWindow; }
});

test('les erreurs de validation et paramètres restent lisibles', () => {
  assert.equal(errorMessage([{ loc: ['body', 'email'], msg: 'Email invalide' }]), 'email : Email invalide');
  assert.equal(queryString({ id_promotion: 2, empty: '', missing: null, dry_run: false }), '?id_promotion=2&dry_run=false');
});
