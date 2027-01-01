import { useState } from 'react';
import Table, { Form } from './Table.jsx';
import { answer } from './actions.js';
import { api } from './api/http.js';
import { useWorkspace } from './context/Workspace.jsx';
import { Shell, Steps, Charte } from './ui.jsx';

export default function Etudiant({ logout }) {
  const { db, user, refresh, loading } = useWorkspace();
  const [page, go] = useState('Mon profil');
  const [message, setMessage] = useState('');
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const student = db.etudiant.find((s) => s.id_etudiant === user.id_etudiant);
  const [passwords, setPasswords] = useState({ ancien_password: '', nouveau_password: '', confirmation: '' });
  const perform = async (task, success) => {
    setBusy(true); setError(''); setMessage('');
    try { await task(); await refresh(); setMessage(success); }
    catch (e) { setError(e.message); }
    finally { setBusy(false); }
  };
  const changePassword = (e) => {
    e.preventDefault();
    if (passwords.nouveau_password !== passwords.confirmation) return setError('Les mots de passe ne correspondent pas.');
    perform(async () => {
      await api('/auth/change-password', { method: 'POST', body: { ancien_password: passwords.ancien_password, nouveau_password: passwords.nouveau_password } });
      setPasswords({ ancien_password: '', nouveau_password: '', confirmation: '' });
    }, 'Mot de passe modifié.');
  };
  const fixed = { id_etudiant: user.id_etudiant };
  const pending = db.solliciter.filter((s) => s.id_etudiant === user.id_etudiant && !s.date_reponse);
  return <Shell title={user.nom_affichage} items={['Mon profil', 'Mon parcours', 'Confidentialité', 'Mon compte']} page={page} go={(p) => { go(p); setMessage(''); setError(''); }} logout={logout}>
    {message && <p className="card success" role="status">{message}</p>}{error && <p className="error" role="alert">{error}</p>}
    {!student ? <p>{loading ? 'Chargement du profil…' : 'Votre fiche n’est pas disponible. Contactez l’administration ou actualisez les données.'}</p> : <>
      <Steps student={student} db={db} />
      {pending.map((s) => <div key={s.id_campagne} className="card notice"><b>{db.campagne.find((c) => c.id_campagne === s.id_campagne)?.titre || 'Mise à jour de votre profil'}</b>
        <p>Vérifiez votre profil et vos expériences, puis confirmez.</p><button disabled={busy} className="primary" onClick={() => perform(() => answer(s.id_campagne), 'Votre confirmation a été enregistrée.')}>Mes informations sont à jour</button></div>)}
      {page === 'Mon profil' && <><Form key={student.id_etudiant} t="etudiant" row={student} onDone={(r) => r && setMessage('Profil enregistré.')} />
        {db.alumni.some((a) => a.id_etudiant === student.id_etudiant) && <Table t="alumni" fixed={fixed} />}</>}
      {page === 'Mon parcours' && <><Table t="inscription" fixed={fixed} ro /><Table t="obtention_diplome" fixed={fixed} ro />
        <Table t="experience" fixed={fixed} /><Table t="obtention_certification" fixed={fixed} /></>}
      {page === 'Confidentialité' && <><Table t="consentement" fixed={fixed} /><Charte /></>}
    </>}
    {page === 'Mon compte' && <form className="card" onSubmit={changePassword}><h3>Changer mon mot de passe</h3><p>Email de connexion : {user.email}</p>
      <fieldset disabled={busy}><div className="grid">{[['ancien_password', 'Mot de passe actuel'], ['nouveau_password', 'Nouveau mot de passe'], ['confirmation', 'Confirmation']].map(([key, label]) =>
        <label key={key}>{label}<input type="password" required minLength={key === 'ancien_password' ? undefined : 12} maxLength={128}
          autoComplete={key === 'ancien_password' ? 'current-password' : 'new-password'} value={passwords[key]} onChange={(e) => setPasswords({ ...passwords, [key]: e.target.value })} /></label>)}</div>
        <button className="primary">Modifier le mot de passe</button></fieldset></form>}
  </Shell>;
}
