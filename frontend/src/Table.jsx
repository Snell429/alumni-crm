import { useEffect, useState } from 'react';
import { SCHEMA } from './schema.js';
import { canWrite, keyOf, remove, today, upsert } from './store.js';
import { useWorkspace } from './context/Workspace.jsx';
import { eligibleStudents } from './campaignTargets.js';
import { matchesReference } from './referenceSearch.js';

const label = (db, field, value) => {
  if (value === null || value === undefined || value === '') return '—';
  if (field.t === 'bool') return value ? 'Oui' : 'Non';
  if (field.t !== 'ref') return String(value);
  const row = db[field.o].find((r) => r[SCHEMA[field.o].pk[0]] === value);
  return row ? SCHEMA[field.o].name?.(row) || String(value) : `#${value}`;
};

export function Form({ t, row, fixed = {}, locked = [], onDone = () => {}, onAccess = () => {} }) {
  const { db, user, refresh } = useWorkspace();
  const implicitLocks = user.role === 'alumni' ? (t === 'etudiant' ? ['matricule', 'email', 'statut', 'date_inscription'] : t === 'alumni' ? ['date_passage_alumni'] : []) : [];
  const locks = [...locked, ...implicitLocks, ...(row ? SCHEMA[t].pk : [])];
  const fields = SCHEMA[t].fields.filter((f) => !(f.n in fixed) && !(row && t === 'consentement'));
  const [values, setValues] = useState(() => {
    const defaults = Object.fromEntries(SCHEMA[t].fields.map((f) => [f.n, f.t === 'bool' ? (f.n === 'lie_formation' ? null : false) : '']));
    return { ...defaults, ...(t === 'entreprise' ? { pays: 'Cameroun' } : {}),
      ...(t === 'etudiant' ? { date_inscription: today(), statut: 'inscrit' } : {}),
      ...(t === 'consentement' ? { date_accord: today() } : {}),
      ...(t === 'campagne' ? { finalite: 'enquete_insertion', date_lancement: today() } : {}),
      ...(t === 'inscription' ? { statut: 'en_cours' } : {}), ...row, ...fixed };
  });
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [mentorsOnly, setMentorsOnly] = useState(true);
  const submit = async (e) => {
    e.preventDefault(); setBusy(true); setError('');
    try { const result = await upsert(t, t === 'solliciter' ? { ...values, mentors_only: mentorsOnly } : values, row, locks); if (result?.compte) onAccess(result.compte); await refresh(); onDone(result); }
    catch (e) { setError(e.message); }
    finally { setBusy(false); }
  };
  return <form onSubmit={submit} className="card"><fieldset disabled={busy || !canWrite(user, t)}><div className="grid">{fields.map((field) => {
    const set = (value) => setValues((v) => ({ ...v, [field.n]: value }));
    const off = locks.includes(field.n) || (t === 'etudiant' && (field.n === 'matricule'
      || (field.n === 'statut' && ['diplome', 'alumni'].includes(row?.statut))));
    if (field.n === 'lie_formation') return <label key={field.n}>{field.l}<select disabled={off} value={values[field.n] === null ? '' : String(values[field.n])}
      onChange={(e) => set(e.target.value === '' ? null : e.target.value === 'true')}><option value="">Non renseigné</option><option value="true">Oui</option><option value="false">Non</option></select></label>;
    if (field.t === 'bool') return <label key={field.n} className="check"><input type="checkbox" disabled={off} checked={!!values[field.n]} onChange={(e) => set(e.target.checked)} />{field.l}</label>;
    if (field.t === 'select' || field.t === 'ref') {
      const allowed = t === 'etudiant' && field.n === 'statut' && !['diplome', 'alumni'].includes(row?.statut) ? ['inscrit', 'abandon'] : field.o;
      const references = t === 'solliciter' && field.n === 'id_etudiant' && !row ? eligibleStudents(db, values.id_campagne, mentorsOnly, today()) : db[field.o];
      const options = field.t === 'select' ? allowed.map((o) => [o, o === 'diplome' ? 'Diplômé' : o === 'alumni' ? 'Alumni' : o]) : references.map((r) => [r[SCHEMA[field.o].pk[0]], SCHEMA[field.o].name?.(r) || r[SCHEMA[field.o].pk[0]]]);
      return <label key={field.n}>{field.l}<select required={field.r} disabled={off} value={values[field.n] ?? ''}
        onChange={(e) => { set(field.t === 'ref' && e.target.value ? Number(e.target.value) : e.target.value); if (t === 'solliciter' && field.n === 'id_campagne') setValues((v) => ({ ...v, id_etudiant: fixed.id_etudiant || '' })); }}><option value="">Choisir…</option>
        {options.map(([id, name]) => <option key={id} value={id}>{name}</option>)}</select></label>;
    }
    return <label key={field.n}>{field.l}<input type={field.t} required={field.r} disabled={off} value={values[field.n] ?? ''} placeholder={field.n === 'matricule' ? 'Attribué lors de l’enregistrement' : undefined}
      min={field.n === 'salaire' ? 0 : field.n === 'annee' ? 1950 : undefined} max={field.n === 'annee' ? 2100 : undefined}
      step={field.n === 'salaire' ? '0.01' : undefined} onChange={(e) => set(e.target.value)} /></label>;
  })}</div>
  {t === 'etudiant' && !row && <><p>Un compte personnel sera créé avec un mot de passe individuel à télécharger après l’enregistrement.</p><div className="grid">
    {[['id_formation', 'Formation', db.formation, 'nom'], ['id_promotion', 'Promotion', db.promotion, 'annee']].map(([key, title, records, name]) => <label key={key}>{title}<select required value={values[key] || ''} onChange={(e) => setValues((v) => ({ ...v, [key]: Number(e.target.value) || '' }))}><option value="">Choisir…</option>{records.map((r) => <option key={r[key]} value={r[key]}>{r[name]}</option>)}</select></label>)}</div></>}
  {t === 'solliciter' && !row && <><label className="check"><input type="checkbox" checked={mentorsOnly} onChange={(e) => { setMentorsOnly(e.target.checked); setValues((v) => ({ ...v, id_etudiant: fixed.id_etudiant || '' })); }} />Uniquement les alumni disponibles pour le mentorat</label>
    <p>Choisissez une campagne : seuls les alumni ayant le consentement actif correspondant sont proposés. Pour le mentorat, la disponibilité est toujours obligatoire. Les mises en relation et recommandations utilisent la finalité contact_reseau.</p>
    {values.id_campagne && !eligibleStudents(db, values.id_campagne, mentorsOnly, today()).length && <p>Aucun profil éligible. Vérifiez la disponibilité et les consentements dans la fiche alumni.</p>}</>}
  {error && <p className="error" role="alert">{error}</p>}<div className="bar"><button className="primary">{busy ? 'Enregistrement…' : 'Enregistrer'}</button>
    <button type="button" onClick={() => onDone()}>Annuler</button></div></fieldset></form>;
}

export default function Table({ t, fixed = {}, ro = false, searchQuery = '', showFormationSearch = true }) {
  const { db, user, refresh } = useWorkspace();
  const [edit, setEdit] = useState(undefined);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const [page, setPage] = useState(0);
  const [catalogFilters, setCatalogFilters] = useState({ q: '', niveau: '', specialite: '' });
  useEffect(() => { setPage(0); }, [searchQuery]);
  const schema = SCHEMA[t];
  const cols = schema.fields.filter((f) => !(f.n in fixed));
  const list = db[t].filter((r) => Object.entries(fixed).every(([key, value]) => r[key] === value)
    && matchesReference(db, t, r, searchQuery)
    && (t !== 'formation' || ((!catalogFilters.niveau || r.niveau === catalogFilters.niveau)
      && (!catalogFilters.specialite || r.specialite === catalogFilters.specialite)
      && `${r.nom} ${r.niveau} ${r.specialite || ''}`.toLocaleLowerCase('fr').includes(catalogFilters.q.trim().toLocaleLowerCase('fr')))));
  const writable = !ro && canWrite(user, t);
  const full = t === 'alumni' && list.length > 0;
  const currentPage = Math.min(page, Math.max(0, Math.ceil(list.length / 10) - 1));
  const del = async (row) => {
    if (!confirm(t === 'consentement' ? 'Retirer ce consentement ? L’historique sera conservé.' : 'Supprimer cet enregistrement ?')) return;
    setBusy(true); setError('');
    try { await remove(t, row); await refresh(); }
    catch (e) { setError(e.message); }
    finally { setBusy(false); }
  };
  return <section><h3>{schema.label} <small>({list.length})</small></h3>
    {t === 'formation' && <div className="grid filters">{showFormationSearch && <label>Rechercher une formation<input value={catalogFilters.q} placeholder="Informatique, finance…" onChange={(e) => { setCatalogFilters({ ...catalogFilters, q: e.target.value }); setPage(0); }} /></label>}
      {['niveau', 'specialite'].map((key) => <label key={key}>{key === 'niveau' ? 'Niveau' : 'Spécialité'}<select value={catalogFilters[key]} onChange={(e) => { setCatalogFilters({ ...catalogFilters, [key]: e.target.value }); setPage(0); }}><option value="">Tous</option>{[...new Set(db.formation.map((f) => f[key]).filter(Boolean))].sort((a, b) => a.localeCompare(b, 'fr', { numeric: true })).map((value) => <option key={value} value={value}>{value}</option>)}</select></label>)}</div>}
    {error && <p className="error" role="alert">{error}</p>}
    <div className="scroll"><table><thead><tr>{cols.map((c) => <th key={c.n}>{c.l}</th>)}<th>Actions</th></tr></thead>
      <tbody>{list.slice(currentPage * 10, currentPage * 10 + 10).map((row) => <tr key={keyOf(t, row)}>{cols.map((c) => <td key={c.n}>{label(db, c, row[c.n])}</td>)}
        <td>{writable && <>{t !== 'consentement' && <button disabled={busy} onClick={() => setEdit(row)}>Modifier</button>}
          {!['alumni', 'solliciter'].includes(t) && (t !== 'consentement' || (!row.date_retrait && row.finalite !== 'lecture_charte')) && <button disabled={busy} onClick={() => del(row)}>{t === 'consentement' ? 'Retirer le consentement' : 'Supprimer'}</button>}</>}</td></tr>)}
        {!list.length && <tr><td colSpan={cols.length + 1}>Aucun enregistrement.</td></tr>}</tbody></table></div>
    {list.length > 10 && <div className="bar"><button disabled={!currentPage} onClick={() => setPage(currentPage - 1)}>Précédent</button><span>Page {currentPage + 1} / {Math.ceil(list.length / 10)}</span><button disabled={(currentPage + 1) * 10 >= list.length} onClick={() => setPage(currentPage + 1)}>Suivant</button></div>}
    {writable && !full && edit === undefined && t !== 'alumni' && <button onClick={() => setEdit(null)}>Ajouter</button>}
    {writable && edit !== undefined && <Form key={edit ? keyOf(t, edit) : 'new'} t={t} row={edit} fixed={fixed} onDone={() => setEdit(undefined)} />}
  </section>;
}
