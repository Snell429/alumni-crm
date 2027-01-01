import { SCHEMA } from './schema.js';
import { allPages, api } from './api/http.js';

export const today = () => {
  const date = new Date();
  return `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, '0')}-${String(date.getDate()).padStart(2, '0')}`;
};
export const ENDPOINTS = {
  etudiant: '/students', alumni: '/alumni', formation: '/formations', diplome: '/diplomas',
  promotion: '/promotions', inscription: '/inscriptions', obtention_diplome: '/diploma-awards',
  certification: '/certifications', obtention_certification: '/certification-awards',
  entreprise: '/companies', experience: '/experiences', consentement: '/consents',
  campagne: '/campaigns', solliciter: '/solicitations',
};
export const emptyDb = () => Object.fromEntries([...Object.keys(ENDPOINTS), 'utilisateur'].map((key) => [key, []]));
export const keyOf = (table, row) => SCHEMA[table].pk.map((key) => row[key]).join('-');

export async function loadWorkspace(user, signal) {
  const endpoints = { ...ENDPOINTS, ...(user.role === 'administrateur' ? { utilisateur: '/users' } : {}) };
  const pairs = await Promise.all(Object.entries(endpoints).map(async ([name, path]) => [name, await allPages(path, { signal })]));
  const data = { ...emptyDb(), ...Object.fromEntries(pairs) };
  data.promotion.sort((a, b) => b.annee - a.annee);
  data.formation.sort((a, b) => a.nom.localeCompare(b.nom, 'fr', { numeric: true }));
  return data;
}

export function formPayload(table, values, row, locked = []) {
  const payload = {};
  for (const field of SCHEMA[table].fields) {
    if (table === 'etudiant' && field.n === 'matricule') continue;
    if (row && (locked.includes(field.n) || SCHEMA[table].pk.includes(field.n))) continue;
    let value = values[field.n];
    if (value === '' || value === undefined) {
      if (field.r) continue;
      value = null;
    }
    if (value !== null && (field.t === 'ref' || field.t === 'number')) value = Number(value);
    payload[field.n] = value;
  }
  return payload;
}

export async function upsert(table, values, row, locked = []) {
  let path = ENDPOINTS[table];
  const payload = formPayload(table, values, row, locked);
  if (table === 'etudiant' && !row) {
    payload.id_formation = values.id_formation ? Number(values.id_formation) : null;
    payload.id_promotion = values.id_promotion ? Number(values.id_promotion) : null;
  }
  if (table === 'alumni') {
    const student = values.id_etudiant;
    delete payload.id_etudiant;
    return api(`/students/${student}/alumni`, { method: row ? 'PATCH' : 'POST', body: payload });
  }
  if (row) path += '/' + SCHEMA[table].pk.map((key) => row[key]).join('/');
  if (table === 'solliciter' && !row) path += `?mentors_only=${!!values.mentors_only}`;
  return api(path, { method: row ? 'PATCH' : 'POST', body: payload });
}

export async function remove(table, row) {
  if (table === 'consentement') return api(`/consents/${row.id_consentement}/withdraw`, { method: 'POST', body: {} });
  return api(ENDPOINTS[table] + '/' + SCHEMA[table].pk.map((key) => row[key]).join('/'), { method: 'DELETE' });
}

export const canWrite = (user, table) => ['administrateur', 'gestionnaire'].includes(user.role)
  || (user.role === 'alumni' && ['etudiant', 'alumni', 'experience', 'obtention_certification', 'consentement'].includes(table));
