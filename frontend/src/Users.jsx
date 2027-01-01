import { useEffect, useState } from 'react';
import { api } from './api/http.js';
import { useWorkspace } from './context/Workspace.jsx';
import AccountAccess from './AccountAccess.jsx';

const ROLES = ['administrateur', 'gestionnaire', 'lecteur', 'alumni'];
const roleLabel = (role) => role === 'alumni' ? 'Espace étudiant / alumni' : role;
const schoolLabel = (status) => ({ inscrit: 'Inscrit', diplome: 'Diplômé', alumni: 'Alumni', abandon: 'Abandon' }[status] || '—');
const blank = { nom_affichage: '', email: '', password: '', role: 'lecteur', id_etudiant: '' };

export default function Users() {
  const { db, user, refresh } = useWorkspace();
  const [values, setValues] = useState(blank);
  const [error, setError] = useState('');
  const [message, setMessage] = useState('');
  const [busy, setBusy] = useState(false);
  const [accounts, setAccounts] = useState([]);
  const [smtpReady, setSmtpReady] = useState(null);
  useEffect(() => { api('/users/invitation-status').then((r) => setSmtpReady(r.smtp_configure)).catch((e) => setError(e.message)); }, []);
  const perform = async (task) => {
    setBusy(true); setError(''); setMessage('');
    try { await task(); await refresh(); }
    catch (e) { setError(e.message); }
    finally { setBusy(false); }
  };
  const create = (e) => {
    e.preventDefault();
    perform(async () => {
      await api('/users', { method: 'POST', body: { ...values, id_etudiant: values.id_etudiant ? Number(values.id_etudiant) : null } });
      setValues(blank); setMessage('Compte créé. Communiquez les accès à la personne par votre canal habituel.');
    });
  };
  return <section><h3>Comptes et rôles</h3>{error && <p className="error" role="alert">{error}</p>}{message && <p className="success" role="status">{message}</p>}
    <AccountAccess accounts={accounts} onClose={() => setAccounts([])} />
    {smtpReady === false && <p className="card notice">Envoi des invitations désactivé : renseignez les paramètres SMTP dans backend/.env puis redémarrez FastAPI. Les comptes sont créés et le changement de mot de passe initial reste obligatoire.</p>}
    <button disabled={busy} onClick={() => perform(refresh)}>Actualiser les statuts d’invitation</button>
    <button disabled={busy} onClick={() => perform(async () => { const result = await api('/users/provision-students', { method: 'POST' }); setAccounts((previous) => [...previous, ...result.acces_crees]); setMessage(`${result.crees} accès créé(s). Aucun compte existant modifié.`); })}>Créer les comptes manquants des étudiants existants</button>
    <p>Le rôle « Espace étudiant / alumni » permet de se connecter à son espace personnel. Le statut scolaire ci-dessous indique si la personne est inscrite, diplômée ou alumni ; créer un compte ne change pas ce statut.</p>
    <p>Une invitation acceptée par le serveur d’envoi n’est pas une confirmation de réception. Vérifiez l’adresse du destinataire et ses courriers indésirables.</p>
    <fieldset disabled={busy}><div className="scroll"><table><thead><tr><th>Nom</th><th>Email de connexion et d’invitation</th><th>Accès à l’application</th><th>Actif</th><th>Profil lié</th><th>Statut scolaire</th><th>Invitation</th><th>Actions</th></tr></thead>
      <tbody>{db.utilisateur.map((account) => <tr key={account.id_utilisateur}><td>{account.nom_affichage}{account.id_utilisateur === user.id_utilisateur ? ' (vous)' : ''}</td><td>{account.email}</td>
        <td><select aria-label={`Rôle de ${account.nom_affichage}`} value={account.role} onChange={(e) => perform(() => api(`/users/${account.id_utilisateur}`, { method: 'PATCH', body: { role: e.target.value } }))}>{ROLES.map((r) => <option key={r} value={r}>{roleLabel(r)}</option>)}</select></td>
        <td><input aria-label={`Compte actif pour ${account.nom_affichage}`} type="checkbox" checked={account.actif} onChange={(e) => perform(() => api(`/users/${account.id_utilisateur}`, { method: 'PATCH', body: { actif: e.target.checked } }))} /></td>
        <td>{db.etudiant.find((s) => s.id_etudiant === account.id_etudiant)?.matricule || '—'}</td>
        <td>{schoolLabel(db.etudiant.find((s) => s.id_etudiant === account.id_etudiant)?.statut)}</td>
        <td>{!account.changement_password_requis ? 'Accès activé' : account.invitation_erreur ? 'Échec d’envoi' : account.invitation_envoyee ? 'Acceptée par le serveur d’envoi · réception à vérifier' : 'En attente'}
          {account.role === 'alumni' && account.actif && account.changement_password_requis && <button disabled={!smtpReady} onClick={() => perform(async () => { await api(`/users/${account.id_utilisateur}/invite`, { method: 'POST' }); setMessage('Envoi demandé. Actualisez le statut dans quelques instants.'); })}>Envoyer / renvoyer l’invitation</button>}</td>
        <td><button className="danger" onClick={() => { if (confirm(`Supprimer le compte de ${account.nom_affichage} ? Sa fiche sera conservée.`)) perform(() => api(`/users/${account.id_utilisateur}`, { method: 'DELETE' })); }}>Supprimer</button></td></tr>)}</tbody></table></div>
    <form className="card" onSubmit={create}><h3>Créer un accès</h3><div className="grid">{[['nom_affichage', 'Nom affiché', 'text', 160], ['email', 'Email', 'email', 150], ['password', 'Mot de passe initial', 'password', 128]].map(([key, label, type, max]) =>
      <label key={key}>{label}<input required type={type} maxLength={max} minLength={type === 'password' ? 12 : 1} autoComplete={type === 'password' ? 'new-password' : undefined}
        value={values[key]} onChange={(e) => setValues({ ...values, [key]: e.target.value })} /></label>)}
      <label>Accès à l’application<select value={values.role} onChange={(e) => setValues({ ...values, role: e.target.value })}>{ROLES.map((r) => <option key={r} value={r}>{roleLabel(r)}</option>)}</select></label>
      <label>Profil étudiant lié<select required={values.role === 'alumni'} value={values.id_etudiant} onChange={(e) => setValues({ ...values, id_etudiant: e.target.value })}><option value="">Aucun</option>
        {db.etudiant.filter((s) => !db.utilisateur.some((u) => u.id_etudiant === s.id_etudiant)).map((s) => <option key={s.id_etudiant} value={s.id_etudiant}>{s.matricule} · {s.prenom} {s.nom}</option>)}</select></label></div>
      <button className="primary">Créer le compte</button></form></fieldset></section>;
}
