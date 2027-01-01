import { useWorkspace } from './context/Workspace.jsx';
import Brand, { Icon } from './Brand.jsx';

export const Charte = () => <div className="card">
  <h2>Charte de protection des données</h2>
  <p><b>Données collectées :</b> identité, coordonnées, parcours antérieur et académique, puis entreprises, postes et salaires (facultatifs).</p>
  <p><b>Finalités :</b> suivi de la scolarité, enquêtes d’insertion, newsletter et animation du réseau. Les statistiques publiées sont agrégées.</p>
  <p><b>Accès :</b> vous-même et le personnel habilité de l’institut. Vos données ne sont pas vendues.</p>
  <p><b>Conservation :</b> durée à fixer par l’institut et revue périodiquement.</p>
  <p>Le responsable du traitement, les coordonnées du service et les durées de conservation doivent être précisés par l’institut dans cette charte.</p>
  <p><b>Vos droits :</b> accès, rectification, suppression et retrait du consentement à tout moment, auprès du service des relations entreprises.</p>
</div>;
export const Steps = ({ student, db }) => {
  const done = [true, ['diplome', 'alumni'].includes(student.statut), db.alumni.some((a) => a.id_etudiant === student.id_etudiant)];
  return <ol className="steps">{['Inscrit', 'Diplômé', 'Alumni'].map((s, i) => <li key={s} className={done[i] ? 'done' : ''}>{s}</li>)}</ol>;
};
export const Shell = ({ title, items, page, go, logout, children }) => {
  const { refresh, loading, user } = useWorkspace();
  const icons = { 'Tableau de bord': 'grid', 'Étudiants': 'people', 'Campagnes': 'mail', 'Rapport d’insertion': 'chart', 'Référentiels': 'book', 'Charte RGPD': 'shield', 'Comptes': 'settings', 'Mon profil': 'people', 'Mon parcours': 'cap', 'Confidentialité': 'shield', 'Mon compte': 'settings' };
  const descriptions = { 'Tableau de bord': 'Une vue d’ensemble pour accompagner chaque parcours.', 'Étudiants': 'Les parcours d’aujourd’hui, le réseau de demain.', 'Campagnes': 'Gardez le lien et donnez vie à votre réseau.', 'Rapport d’insertion': 'Comprenez les trajectoires et mesurez les résultats.', 'Référentiels': 'Les fondations de votre communauté.', 'Comptes': 'Des accès adaptés à chaque membre de votre communauté.', 'Mon profil': 'Votre histoire commence avec vous.', 'Mon parcours': 'Chaque étape vous mène plus loin.', 'Confidentialité': 'Vos données, vos choix.', 'Mon compte': 'Un espace qui vous ressemble.', 'Charte RGPD': 'La confiance au cœur de notre communauté.' };
  const initials = (user.nom_affichage || title).split(' ').filter(Boolean).slice(0, 2).map((w) => w[0]).join('').toUpperCase();
  return <div className="shell">
  <aside className="sidebar"><Brand inverse /><div className="sidebar-caption">LE RÉSEAU QUI VOUS ACCOMPAGNE</div><div className="nav-label">VOTRE ESPACE</div>
    <nav aria-label="Navigation de votre espace">{items.map((i) => <button key={i} className={page === i ? 'on' : ''} aria-current={page === i ? 'page' : undefined} onClick={() => go(i)}><Icon name={icons[i]} size={19} /><span>{i}</span>{page === i && <span className="nav-active-dot" />}</button>)}</nav>
    <div className="sidebar-note"><Icon name="spark" size={21} /><strong>Ensemble, plus loin.</strong><p>Un parcours se construit.<br />Un réseau se cultive.</p></div>
    <div className="sidebar-bottom"><div className="account-chip"><span className="avatar">{initials}</span><div><strong>{user.nom_affichage}</strong><small>{user.role === 'alumni' ? 'Espace personnel' : user.role === 'administrateur' ? 'Administration' : title.replace('Administration · ', '')}</small></div></div>
    <button className="logout-button" onClick={logout}><Icon name="logout" size={17} />Se déconnecter</button></div></aside>
  <div className="workspace"><header className="workspace-topbar"><div className="breadcrumb">Mon espace <span>/</span><strong>{page}</strong></div><div className="topbar-actions"><span className="connection-state"><span className="status-dot" />Connecté</span><button className="icon-button" disabled={loading} onClick={refresh} aria-label="Actualiser les données" title="Actualiser les données"><Icon name="refresh" size={18} className={loading ? 'spinning' : undefined} /></button><span className="topbar-avatar" aria-label={user.nom_affichage}>{initials}</span></div></header>
  <main className="workspace-main"><div className="page-heading"><div><span className="eyebrow">ALUMNI CRM · VOTRE COMMUNAUTÉ</span><h2>{page}</h2><p>{descriptions[page]}</p></div><span className="page-date">{new Intl.DateTimeFormat('fr-FR', { day: 'numeric', month: 'long', year: 'numeric' }).format(new Date())}</span></div>{children}<footer className="workspace-footer"><span>Alumni CRM</span><span>Créer des liens. Construire l’avenir.</span></footer></main></div>
</div>;
};
