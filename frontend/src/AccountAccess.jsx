import { exportCSV } from './actions.js';

export default function AccountAccess({ accounts = [], onClose }) {
  if (!accounts.length) return null;
  return <div className="card notice" role="status"><h3>Accès personnels créés ({accounts.length})</h3>
    <p>Si la messagerie est configurée, chaque nouveau compte reçoit une invitation pour choisir son mot de passe. Le changement du mot de passe initial est obligatoire avant tout accès à l’espace. En secours, téléchargez ces accès maintenant et transmettez chacun à son propriétaire par un canal privé ; ils ne seront plus affichés après fermeture.</p>
    <button type="button" onClick={() => exportCSV('acces-etudiants', [['matricule', 'email', 'mot_de_passe_initial'], ...accounts.map((a) => [a.matricule, a.email, a.password_initial])])}>Télécharger les accès</button>
    <button type="button" onClick={onClose}>Fermer les accès</button></div>;
}
