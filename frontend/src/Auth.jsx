import { useEffect, useState } from 'react';
import { login, register } from './actions.js';
import { api } from './api/http.js';
import { Charte } from './ui.jsx';
import Brand, { Icon, NetworkArt } from './Brand.jsx';

export default function Auth({ onLogin }) {
  const [signup, setSignup] = useState(false);
  const [values, setValues] = useState({ enquete: false, news: false, rgpd: false });
  const [catalog, setCatalog] = useState({ formations: [], promotions: [] });
  const [catalogError, setCatalogError] = useState('');
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const [passwordShown, setPasswordShown] = useState(false);
  const loadCatalog = async () => {
    try { setCatalog(await api('/auth/catalog', { auth: false })); setCatalogError(''); }
    catch (e) { setCatalogError(e.message); }
  };
  useEffect(() => { loadCatalog(); }, []);
  const set = (key) => (e) => setValues((v) => ({ ...v, [key]: e.target.type === 'checkbox' ? e.target.checked : e.target.value }));
  const input = (key, label, type = 'text', required = true, maxLength) => <label>{label}<span className="input-wrap"><input type={key === 'pwd' && passwordShown ? 'text' : type} required={required}
    maxLength={maxLength} minLength={type === 'password' && signup ? 12 : undefined} value={values[key] || ''}
    autoComplete={key === 'email' ? 'email' : type === 'password' ? (signup ? 'new-password' : 'current-password') : undefined} placeholder={key === 'email' ? 'vous@exemple.fr' : key === 'pwd' ? 'Votre mot de passe' : undefined} onChange={set(key)} />
    {key === 'pwd' && <button className="password-toggle" type="button" aria-label={passwordShown ? 'Masquer le mot de passe' : 'Afficher le mot de passe'} aria-pressed={passwordShown} onClick={() => setPasswordShown(!passwordShown)}><Icon name="eye" size={18} /></button>}</span></label>;
  const select = (key, label, list, id, name) => <label>{label}<select required value={values[key] || ''} onChange={set(key)}>
    <option value="">Choisir…</option>{list.map((row) => <option key={row[id]} value={row[id]}>{row[name]}</option>)}</select></label>;
  const check = (key, label, required = false) => <label className="check"><input type="checkbox" required={required} checked={values[key]} onChange={set(key)} />{label}</label>;
  const submit = async (e) => {
    e.preventDefault(); setError(''); setBusy(true);
    try {
      if (signup && values.pwd !== values.confirm) throw new Error('Les mots de passe ne correspondent pas.');
      if (signup && !values.rgpd) throw new Error('Veuillez lire la charte de protection des données.');
      const user = signup ? await register(values) : await login(values.email, values.pwd);
      onLogin(user);
    } catch (e) { setError(e.message); }
    finally { setBusy(false); }
  };
  return <div className="auth-site"><header className="public-header"><a className="brand-home" href="#accueil" aria-label="Alumni CRM, accueil"><Brand /></a>
    <nav aria-label="Navigation principale"><a href="#pour-vous">Un réseau pour vous</a><a href="#connexion" className="header-login">Mon espace <Icon name="arrow" size={16} /></a></nav></header>
    <main className="auth-layout" id="accueil"><div className="auth-story"><span className="eyebrow"><span className="status-dot" /> LE LIEN ENTRE VOTRE ÉCOLE ET VOTRE AVENIR</span>
      <h1>Un parcours.<br />Des rencontres.<br /><em>Tout un avenir.</em></h1>
      <p className="hero-description">De votre premier jour sur le campus à votre prochaine étape professionnelle, gardez le lien avec un réseau qui grandit avec vous.</p>
      <div className="hero-signature"><span className="signature-line" /> Votre parcours compte. Vos liens aussi.</div><NetworkArt /></div>
    <div className="auth-panel" id="connexion"><div className="auth-panel-head"><span className="auth-lock"><Icon name={signup ? 'cap' : 'lock'} size={24} /></span><span className="eyebrow">VOTRE ESPACE PERSONNEL</span></div>
    <form className="auth-form" onSubmit={submit}><h2>{signup ? 'L’aventure commence ici.' : 'Heureux de vous retrouver.'}</h2>
      <p className="auth-intro">{signup ? 'Créez votre profil et commencez à construire votre parcours.' : 'Connectez-vous pour suivre votre parcours et retrouver votre réseau.'}</p>
      <div className="auth-tabs" aria-label="Type d’accès"><button type="button" className={!signup ? 'selected' : ''} aria-pressed={!signup} onClick={() => { setSignup(false); setError(''); }}>Connexion</button><button type="button" className={signup ? 'selected' : ''} aria-pressed={signup} onClick={() => { setSignup(true); setError(''); }}>Inscription</button></div>
      <fieldset disabled={busy}>
        {signup && <><div className="grid">{input('prenom', 'Prénom', 'text', true, 80)}{input('nom', 'Nom', 'text', true, 80)}
          {input('telephone', 'Téléphone', 'tel', false, 30)}{input('etablissement', 'Établissement d’origine', 'text', false, 150)}
          {input('diplome', 'Dernier diplôme', 'text', false, 150)}
          {select('formation', 'Formation', catalog.formations, 'id_formation', 'nom')}
          {select('promotion', 'Promotion', catalog.promotions, 'id_promotion', 'annee')}</div>
          {catalogError ? <p className="error" role="alert">{catalogError} <button type="button" onClick={loadCatalog}>Réessayer</button></p>
            : (!catalog.formations.length || !catalog.promotions.length) && <p className="notice">L’école doit renseigner les formations et les promotions avant votre inscription.</p>}
          <small>Votre matricule sera attribué automatiquement au format ETU-AAAA-000001. Si votre fiche existe déjà, demandez à l’administration de créer votre accès.</small></>}
        {input('email', 'Email', 'email', true, 150)}{input('pwd', signup ? 'Mot de passe (12 caractères minimum)' : 'Mot de passe', 'password', true, 128)}
        {signup && <>{input('confirm', 'Confirmer le mot de passe', 'password', true, 128)}
          {check('enquete', 'J’accepte les enquêtes d’insertion')}{check('news', 'J’accepte la newsletter')}
          {check('rgpd', 'J’ai lu la charte de protection des données', true)}</>}
        {error && <p className="error" role="alert">{error}</p>}
        <button className="primary auth-submit" disabled={signup && (!catalog.formations.length || !catalog.promotions.length)}>{busy ? 'Veuillez patienter…' : signup ? 'Créer mon compte' : 'Accéder à mon espace'}<Icon name="arrow" size={18} /></button>
        <p className="auth-help">{signup ? 'Une fiche existe déjà à votre nom ? Contactez votre établissement pour recevoir votre invitation.' : 'Vous avez reçu une invitation ? Utilisez le lien de votre email pour définir votre premier mot de passe.'}</p>
      </fieldset></form><div className="auth-assurance"><Icon name="shield" size={16} /><span>Un espace dédié à votre parcours et à vos données.</span></div>{signup && <details className="auth-charter"><summary>Lire la charte de protection des données</summary><Charte /></details>}</div>
    </main><section className="public-features" id="pour-vous" aria-label="Les possibilités de votre espace">
      {[['book', '01', 'Votre histoire, au même endroit', 'Formations, diplômes et certifications : retrouvez les étapes qui construisent votre parcours.'], ['people', '02', 'Des liens qui durent', 'Restez en contact avec votre école et participez à la vie du réseau alumni.'], ['briefcase', '03', 'La suite vous appartient', 'Valorisez vos expériences, partagez vos compétences et ouvrez de nouvelles perspectives.']].map(([icon, number, title, text]) => <article key={number}><div className="feature-top"><span className="feature-icon"><Icon name={icon} size={22} /></span><span>{number}</span></div><h3>{title}</h3><p>{text}</p></article>)}
    </section><footer className="public-footer"><span>© {new Date().getFullYear()} Alumni CRM</span><span>Apprendre. Se rencontrer. Avancer ensemble.</span><a href="#connexion">Rejoindre mon espace <Icon name="arrow" size={14} /></a></footer></div>;
}
