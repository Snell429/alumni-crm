import { api, queryString, saveDownload, setToken } from './api/http.js';
import { today } from './store.js';

export async function login(email, password) {
  const data = await api('/auth/token', { method: 'POST', body: new URLSearchParams({ username: email, password }), auth: false });
  setToken(data.access_token);
  return api('/auth/me');
}
export async function register(values) {
  const profil = { nom: values.nom, prenom: values.prenom, email: values.email, telephone: values.telephone || null,
    etablissement_origine: values.etablissement || null, diplome_anterieur: values.diplome || null };
  await api('/auth/register', { method: 'POST', auth: false, body: { profil, password: values.pwd,
    id_formation: Number(values.formation), id_promotion: Number(values.promotion), enquete: !!values.enquete,
    newsletter: !!values.news, charte_lue: !!values.rgpd } });
  return login(values.email, values.pwd);
}
export const graduate = (student, values) => api(`/students/${student.id_etudiant}/graduate`, { method: 'POST', body: values });
export const launch = (campaign, mentorsOnly = false) => api(`/campaigns/${campaign}/launch?mentors_only=${mentorsOnly}`, { method: 'POST' });
export const answer = (campaign) => api(`/campaigns/${campaign}/respond`, { method: 'POST' });
export const consented = (db, id, purpose) => db.consentement.some((c) => c.id_etudiant === id && c.finalite === purpose && !c.date_retrait && c.date_accord <= today());

export async function exportStudents(filters) {
  const blob = await api('/excel/export' + queryString(filters), { blob: true });
  saveDownload(blob, 'etudiants.xlsx');
}
export async function importFile(file, dryRun = true, options = {}) {
  const body = new FormData(); body.append('file', file);
  return api('/excel/import' + queryString({ dry_run: dryRun, update_existing: !!options.updateExisting, create_references: !!options.createReferences }), { method: 'POST', body });
}
export async function downloadTemplate() {
  saveDownload(await api('/excel/template', { blob: true }), 'modele_admissions.xlsx');
}
export function exportCSV(name, table) {
  const cell = (value) => {
    let text = String(value ?? '');
    if (/^\s*[=+\-@]/.test(text)) text = "'" + text;
    return `"${text.replaceAll('"', '""')}"`;
  };
  saveDownload(new Blob(['\ufeff' + table.map((row) => row.map(cell).join(';')).join('\r\n')], { type: 'text/csv;charset=utf-8' }), name + '.csv');
}
