import { useEffect, useMemo, useState } from 'react';
import Table, { Form } from './Table.jsx';
import { remove, today } from './store.js';
import { consented, downloadTemplate, exportCSV, exportStudents, graduate, importFile, launch } from './actions.js';
import { api, queryString } from './api/http.js';
import { useWorkspace } from './context/Workspace.jsx';
import { Shell, Steps, Charte } from './ui.jsx';
import Users from './Users.jsx';
import AccountAccess from './AccountAccess.jsx';
import { Icon } from './Brand.jsx';
import References from './References.jsx';
import { DashboardAnalytics, InsertionAnalytics } from './AnalyticsViews.jsx';

const PAGES = ['Tableau de bord', 'Étudiants', 'Campagnes', 'Rapport d’insertion', 'Référentiels', 'Charte RGPD'];

function GraduationForm({ student, onGraduate }) {
  const { db } = useWorkspace();
  const options = db.inscription.filter((i) => i.id_etudiant === student.id_etudiant && i.statut === 'en_cours');
  const [inscription, setInscription] = useState(options.length === 1 ? String(options[0].id_inscription) : '');
  const [diploma, setDiploma] = useState('');
  const [day, setDay] = useState(today());
  const [alumni, setAlumni] = useState(true);
  const selected = options.find((i) => i.id_inscription === Number(inscription));
  const diplomas = db.diplome.filter((d) => d.id_formation === selected?.id_formation);
  const diplomaId = diploma || (diplomas.length === 1 ? String(diplomas[0].id_diplome) : '');
  return <form className="card notice" onSubmit={(e) => { e.preventDefault(); onGraduate({ id_inscription: Number(inscription), id_diplome: Number(diplomaId), date_obtention: day, passage_alumni: alumni }); }}>
    <h3>Valider le diplôme</h3><div className="grid"><label>Inscription<select required value={inscription} onChange={(e) => { setInscription(e.target.value); setDiploma(''); }}>
      <option value="">Choisir…</option>{options.map((i) => <option key={i.id_inscription} value={i.id_inscription}>{db.formation.find((f) => f.id_formation === i.id_formation)?.nom} · {db.promotion.find((p) => p.id_promotion === i.id_promotion)?.annee}</option>)}</select></label>
      <label>Diplôme<select required value={diplomaId} onChange={(e) => setDiploma(e.target.value)}><option value="">Choisir…</option>{diplomas.map((d) => <option key={d.id_diplome} value={d.id_diplome}>{d.intitule}</option>)}</select></label>
      <label>Date d’obtention<input type="date" required min={selected?.date_debut} max={today()} value={day} onChange={(e) => setDay(e.target.value)} /></label></div>
      <label className="check"><input type="checkbox" checked={alumni} onChange={(e) => setAlumni(e.target.checked)} />Créer également le profil alumni</label>
      {!options.length && <p>Ajoutez d’abord une inscription en cours et un diplôme pour sa formation.</p>}<button disabled={!options.length} className="primary">Valider</button></form>;
}

export default function Admin({ logout }) {
  const { db, user, refresh } = useWorkspace();
  const writable = user.role !== 'lecteur';
  const pages = user.role === 'administrateur' ? [...PAGES, 'Comptes'] : PAGES;
  const [page, setPage] = useState(PAGES[0]);
  const [open, setOpen] = useState(undefined);
  const [filters, setFilters] = useState({ q: '', statut: '', id_promotion: '', secteur: '', id_entreprise: '' });
  const [campaign, setCampaign] = useState('');
  const [mentorsOnly, setMentorsOnly] = useState(true);
  const [accounts, setAccounts] = useState([]);
  const [message, setMessage] = useState('');
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const [report, setReport] = useState(null);
  const [reportError, setReportError] = useState('');
  const [reportLoading, setReportLoading] = useState(false);
  const [referenceDate, setReferenceDate] = useState(today());
  const [importState, setImportState] = useState(null);
  const [importOptions, setImportOptions] = useState({ updateExisting: false, createReferences: false });
  const go = (p) => { setPage(p); setOpen(undefined); setError(''); setMessage(''); };
  const params = queryString({ ...filters, date_reference: referenceDate });
  useEffect(() => {
    const controller = new AbortController(); setReportLoading(true); setReportError(''); setReport(null);
    const timer = setTimeout(() => {
      api('/analytics/dashboard' + params, { signal: controller.signal }).then((data) => { if (!controller.signal.aborted) setReport(data); })
        .catch((e) => { if (!controller.signal.aborted && e.name !== 'AbortError') setReportError(e.message); })
        .finally(() => { if (!controller.signal.aborted) setReportLoading(false); });
    }, 250);
    return () => { clearTimeout(timer); controller.abort(); };
  }, [db, params]);
  const perform = async (task, update = false) => {
    setBusy(true); setError(''); setMessage('');
    try { await task(); if (update) await refresh(); }
    catch (e) { setError(e.message); }
    finally { setBusy(false); }
  };
  const jobs = (id) => db.experience.filter((e) => e.id_etudiant === id);
  const currentJob = (id) => jobs(id).filter((e) => e.date_debut <= today() && (!e.date_fin || e.date_fin >= today()))
    .sort((a, b) => b.date_debut.localeCompare(a.date_debut) || b.id_experience - a.id_experience)[0];
  const companyOf = (job) => db.entreprise.find((c) => c.id_entreprise === job?.id_entreprise);
  const promotionLabels = (id) => [...new Set(db.inscription.filter((i) => i.id_etudiant === id).map((i) => db.promotion.find((p) => p.id_promotion === i.id_promotion)?.annee).filter(Boolean))].join(', ');
  const shown = useMemo(() => db.etudiant.filter((s) => {
    if (!`${s.prenom} ${s.nom} ${s.matricule} ${s.email}`.toLowerCase().includes(filters.q.trim().toLowerCase())) return false;
    if (filters.statut && s.statut !== filters.statut) return false;
    if (filters.id_promotion && !db.inscription.some((i) => i.id_etudiant === s.id_etudiant && i.id_promotion === Number(filters.id_promotion))) return false;
    if (filters.secteur || filters.id_entreprise) return jobs(s.id_etudiant).some((j) => (!filters.id_entreprise || j.id_entreprise === Number(filters.id_entreprise)) && (!filters.secteur || companyOf(j)?.secteur === filters.secteur));
    return true;
  }), [db, filters]);
  const [listPage, setListPage] = useState(0);
  const currentListPage = Math.min(listPage, Math.max(0, Math.ceil(shown.length / 20) - 1));
  const student = db.etudiant.find((s) => s.id_etudiant === open);
  const selector = (key, label, options) => <label>{label}<select value={filters[key]} onChange={(e) => { setFilters({ ...filters, [key]: e.target.value }); setListPage(0); }}>
    <option value="">Tous</option>{options.map(([id, name]) => <option key={id} value={id}>{name}</option>)}</select></label>;
  const fileChanged = (e) => {
    const file = e.target.files[0]; e.target.value = ''; if (!file) return;
    perform(async () => { const result = await importFile(file, true, importOptions); setImportState({ file, result, options: { ...importOptions } }); });
  };
  const newsletter = db.etudiant.filter((s) => consented(db, s.id_etudiant, 'newsletter'));
  return <Shell title={`Administration · ${user.role}`} items={pages} page={page} go={go} logout={logout}>
    <AccountAccess accounts={accounts} onClose={() => setAccounts([])} />
    {message && <p className="card success" role="status">{message}</p>}{error && <p className="error" role="alert">{error}</p>}
    {reportError && <p className="error" role="alert">Indicateurs indisponibles : {reportError}</p>}
    <fieldset disabled={busy}>
    {page === PAGES[0] && <div className="dashboard-welcome analytics-welcome"><div><span className="eyebrow">CHAQUE PARCOURS A DE L’AVENIR</span><h3>Des données pour mieux accompagner.</h3><p>Repérez les évolutions, mesurez la couverture et orientez vos actions.</p><button onClick={() => go(PAGES[1])}>Explorer les parcours <Icon name="arrow" size={17} /></button></div><div className="welcome-art" aria-hidden="true"><span className="welcome-orbit orbit-one" /><span className="welcome-orbit orbit-two" /><span className="welcome-cap"><Icon name="cap" size={42} /></span><span className="welcome-node node-one"><Icon name="people" size={24} /></span><span className="welcome-node node-two"><Icon name="briefcase" size={23} /></span><span className="welcome-dot" /></div></div>}
    {[PAGES[0], PAGES[1], PAGES[3]].includes(page) && open === undefined && <div className="grid filters"><label>Recherche<input maxLength={150} value={filters.q} onChange={(e) => { setFilters({ ...filters, q: e.target.value }); setListPage(0); }} /></label>
      {selector('statut', 'Statut', ['inscrit', 'diplome', 'alumni', 'abandon'].map((x) => [x, x === 'diplome' ? 'Diplômé' : x === 'alumni' ? 'Alumni' : x]))}
      {selector('id_promotion', 'Promotion', db.promotion.map((p) => [p.id_promotion, p.annee]))}
      {selector('secteur', 'Secteur (historique)', [...new Set(db.entreprise.map((c) => c.secteur).filter(Boolean))].sort().map((x) => [x, x]))}
      {selector('id_entreprise', 'Entreprise (historique)', db.entreprise.map((c) => [c.id_entreprise, c.nom]))}</div>}
    {[PAGES[0], PAGES[3]].includes(page) && <div className="analytics-toolbar"><label>Date de référence<input type="date" max={today()} value={referenceDate} onChange={(e) => setReferenceDate(e.target.value || today())} /></label><p>Les graphiques portent sur les profils correspondant aux filtres ci-dessus. <strong>ND = taux non calculable.</strong></p><button onClick={() => { setFilters({ q: '', statut: '', id_promotion: '', secteur: '', id_entreprise: '' }); setReferenceDate(today()); setListPage(0); }}>Réinitialiser les filtres</button></div>}
    {page === PAGES[0] && <>{reportLoading ? <p role="status">Calcul des indicateurs…</p> : report && <DashboardAnalytics report={report} onCampaign={() => go(PAGES[2])} />}</>}
    {page === PAGES[1] && (open !== undefined ? <div key={open ?? 'new'}><button onClick={() => setOpen(undefined)}>← Retour à la liste</button>
      {student && <><h3>{student.prenom} {student.nom}</h3><Steps student={student} db={db} /></>}
      {writable && student?.statut === 'inscrit' && <GraduationForm student={student} onGraduate={(values) => perform(async () => { await graduate(student, values); setMessage(values.passage_alumni ? 'Diplôme validé et profil alumni créé.' : 'Diplôme validé. Le profil a le statut diplômé.'); }, true)} />}
      {writable && student?.statut === 'diplome' && <div className="card notice"><button className="primary" onClick={() => perform(async () => {
        await api(`/students/${student.id_etudiant}/alumni`, { method: 'POST', body: { date_passage_alumni: today() } }); setMessage('Le profil a maintenant le statut alumni.');
      }, true)}>Passer ce diplômé en alumni</button></div>}
      {writable ? <Form t="etudiant" row={student || null} onAccess={(access) => setAccounts((previous) => [...previous, access])} onDone={(r) => r ? setOpen(r.id_etudiant) : !student && setOpen(undefined)} /> : student && <div className="card"><p>{student.email} · {student.telephone || 'Téléphone non renseigné'}</p></div>}
      {student && <>{['inscription', 'obtention_diplome', ...(db.alumni.some((a) => a.id_etudiant === open) ? ['alumni'] : []), 'experience', 'obtention_certification', 'consentement', 'solliciter'].map((t) => <Table key={t} t={t} fixed={{ id_etudiant: open }} />)}
        {user.role === 'administrateur' && <button className="danger" onClick={() => { if (confirm('Supprimer ce profil, son compte lié et ses données ?')) perform(async () => { await remove('etudiant', student); setOpen(undefined); }, true); }}>Supprimer l’étudiant</button>}</>}
    </div> : <><div className="bar">{writable && <button className="primary" onClick={() => setOpen(null)}>Ajouter</button>}
      <button onClick={() => perform(() => exportStudents(filters))}>Exporter en Excel</button>
      {writable && <><button onClick={() => perform(downloadTemplate)}>Modèle d’import Excel</button><label>Importer les admis (.xlsx, .csv)<input type="file" accept=".xlsx,.csv" onChange={fileChanged} /></label></>}</div>
      {writable && <div className="card"><h3>Options du prochain import</h3>
        <label className="check"><input type="checkbox" checked={importOptions.updateExisting} onChange={(e) => { setImportOptions({ ...importOptions, updateExisting: e.target.checked }); setImportState(null); }} />Mettre à jour les profils déjà présents, identifiés par email</label>
        <label className="check"><input type="checkbox" checked={importOptions.createReferences} onChange={(e) => { setImportOptions({ ...importOptions, createReferences: e.target.checked }); setImportState(null); }} />Créer les référentiels manquants : formations, diplômes, entreprises, certifications et campagnes du fichier</label></div>}
      {importState && <div className="card notice"><h3>Rapport d’import : {importState.file.name}</h3><p>{importState.result.lignes_lues} ligne(s) lue(s), {importState.result.lignes_valides} valide(s), {importState.result.importes} appliquée(s).</p>
        <p>{importState.result.prevus_creation ?? 0} création(s), {importState.result.prevus_mise_a_jour ?? 0} mise(s) à jour {importState.result.simulation ? 'prévues' : 'validées'}.</p>
        {importState.result.associations_prevues && <p>Informations associées : {importState.result.associations_prevues.experiences} expérience(s), {importState.result.associations_prevues.certifications} certification(s), {importState.result.associations_prevues.consentements} consentement(s), {importState.result.associations_prevues.sollicitations} sollicitation(s).</p>}
        <p>{importState.result.comptes_prevus ?? 0} compte(s) personnel(s) à créer. Les accès existants sont conservés.</p>
        {importState.result.erreurs.length > 0 && <><p className="error">Aucune ligne importée. Corrigez le fichier et chargez-le à nouveau.</p><ul>{importState.result.erreurs.map((e) => <li key={e.ligne}>Ligne {e.ligne} : {e.message}</li>)}</ul></>}
        {importState.result.simulation && !importState.result.erreurs.length && <button className="primary" onClick={() => perform(async () => { const result = await importFile(importState.file, false, importState.options); setAccounts((previous) => [...previous, ...(result.acces_crees || [])]); setImportState({ ...importState, result: { ...result, acces_crees: [] } }); }, true)}>Confirmer les créations et mises à jour</button>}
        <button onClick={() => setImportState(null)}>Fermer le rapport</button></div>}
      <p>{shown.length} profil(s)</p><div className="scroll"><table><thead><tr>{['Matricule', 'Nom', 'Promotion', 'Statut', 'Poste actuel / stage', 'Actions'].map((x) => <th key={x}>{x}</th>)}</tr></thead>
        <tbody>{shown.slice(currentListPage * 20, currentListPage * 20 + 20).map((s) => { const j = currentJob(s.id_etudiant); return <tr key={s.id_etudiant}><td>{s.matricule}</td><td>{s.prenom} {s.nom}</td><td>{promotionLabels(s.id_etudiant)}</td><td><span className={`badge ${s.statut}`}>{s.statut === 'diplome' ? 'Diplômé' : s.statut === 'alumni' ? 'Alumni' : s.statut}</span></td><td>{j ? `${j.poste}, ${companyOf(j)?.nom || 'Entreprise'}` : '—'}</td><td><button onClick={() => setOpen(s.id_etudiant)}>Consulter</button></td></tr>; })}
        {!shown.length && <tr><td colSpan={6}>Aucun profil trouvé.</td></tr>}</tbody></table></div>
      {shown.length > 20 && <div className="bar"><button disabled={!currentListPage} onClick={() => setListPage(currentListPage - 1)}>Précédent</button><span>Page {currentListPage + 1} / {Math.ceil(shown.length / 20)}</span><button disabled={(currentListPage + 1) * 20 >= shown.length} onClick={() => setListPage(currentListPage + 1)}>Suivant</button></div>}</>)}
    {page === PAGES[2] && <><div className="bar"><label>Campagne<select value={campaign} onChange={(e) => setCampaign(e.target.value)}><option value="">Choisir…</option>{db.campagne.map((c) => <option key={c.id_campagne} value={c.id_campagne}>{c.titre}</option>)}</select></label>
      <label className="check"><input type="checkbox" checked={mentorsOnly} onChange={(e) => setMentorsOnly(e.target.checked)} />Uniquement les mentors disponibles</label>
      {writable && <button className="primary" disabled={!campaign} onClick={() => perform(async () => { const result = await launch(Number(campaign), mentorsOnly); setMessage(`${result.creees} sollicitation(s) enregistrée(s). Aucun email envoyé.`); }, true)}>Solliciter les alumni consentants</button>}
      <button onClick={() => exportCSV('newsletter-consentants', [['email', 'prenom', 'nom'], ...newsletter.map((s) => [s.email, s.prenom, s.nom])])}>Exporter les contacts newsletter</button>
      {writable && newsletter.length > 0 && newsletter.length <= 30 && <a href={`mailto:?bcc=${encodeURIComponent(newsletter.map((s) => s.email).join(','))}&subject=Newsletter%20alumni`}>Rédiger la newsletter</a>}</div>
      <p>Les campagnes utilisent le consentement correspondant à leur finalité. Les sollicitations sont visibles dans l’espace de chaque alumni.</p><Table t="campagne" /><Table t="solliciter" /></>}
    {page === PAGES[3] && <>{reportLoading ? <p role="status">Calcul du rapport…</p> : report && <InsertionAnalytics report={report} onCampaign={() => go(PAGES[2])} />}</>}
    {page === PAGES[4] && <References />}
    {page === PAGES[5] && <Charte />}{page === 'Comptes' && user.role === 'administrateur' && <Users />}
    </fieldset>
  </Shell>;
}
