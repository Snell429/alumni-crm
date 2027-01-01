import { useState } from 'react';
import { api } from './api/http.js';
import Brand, { Icon } from './Brand.jsx';

export default function FirstPassword({ token, user, onDone, logout }) {
  const [values, setValues] = useState({ old: '', password: '', confirm: '' });
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [complete, setComplete] = useState(false);
  const submit = async (e) => {
    e.preventDefault(); setError('');
    if (values.password !== values.confirm) return setError('Les mots de passe ne correspondent pas.');
    setBusy(true);
    try {
      await api(token ? '/auth/accept-invitation' : '/auth/change-password', { method: 'POST', auth: !token,
        body: token ? { token, nouveau_password: values.password }
          : { ancien_password: values.old, nouveau_password: values.password } });
      setValues({ old: '', password: '', confirm: '' });
      setComplete(true);
    } catch (e) { setError(e.message); } finally { setBusy(false); }
  };
  return <main className="card first-password-page"><Brand /><span className="auth-lock"><Icon name={complete ? 'shield' : 'lock'} size={26} /></span><h1>{complete ? 'Votre compte est prêt' : 'Choisissez votre mot de passe'}</h1>
    {complete ? <><p>Votre mot de passe a été enregistré. Connectez-vous avec votre email et votre nouveau mot de passe.</p><button className="primary" onClick={onDone}>Se connecter à mon espace</button></>
      : <><p>{token ? 'Bienvenue dans Alumni CRM. Définissez votre mot de passe personnel pour activer votre accès.'
        : `Première connexion pour ${user.email} : changez votre mot de passe initial pour accéder à votre espace.`}</p>
      <form onSubmit={submit}><fieldset disabled={busy}><div className="grid">
        {!token && <label>Mot de passe initial<input type="password" required autoComplete="current-password" value={values.old} onChange={(e) => setValues({ ...values, old: e.target.value })} /></label>}
        {[['password', 'Nouveau mot de passe'], ['confirm', 'Confirmer le mot de passe']].map(([key, label]) => <label key={key}>{label}<input type="password" minLength={12} maxLength={128} required autoComplete="new-password" value={values[key]} onChange={(e) => setValues({ ...values, [key]: e.target.value })} /></label>)}
      </div><p>Au moins 12 caractères, différent du mot de passe initial.</p>{error && <p className="error" role="alert">{error}</p>}
      <button className="primary">{busy ? 'Enregistrement…' : 'Enregistrer mon mot de passe'}</button>
      <button type="button" onClick={token ? onDone : logout}>{token ? 'Retour à la connexion' : 'Se déconnecter'}</button></fieldset></form></>}
  </main>;
}
