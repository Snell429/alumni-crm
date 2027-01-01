import { useMemo, useState } from 'react';
import Table from './Table.jsx';
import { Icon } from './Brand.jsx';
import { useWorkspace } from './context/Workspace.jsx';
import { SCHEMA } from './schema.js';
import { matchesReference, REFERENCE_TYPES } from './referenceSearch.js';

const icons = { formation: 'book', diplome: 'cap', promotion: 'people', certification: 'shield', entreprise: 'briefcase' };

export default function References() {
  const { db } = useWorkspace();
  const [query, setQuery] = useState('');
  const [category, setCategory] = useState('');
  const counts = useMemo(() => Object.fromEntries(REFERENCE_TYPES.map((type) => [type,
    db[type].filter((record) => matchesReference(db, type, record, query)).length])), [db, query]);
  const total = Object.values(counts).reduce((sum, count) => sum + count, 0);
  const shown = category ? counts[category] : total;
  return <div className="references-page"><div className="card reference-search-panel">
    <div className="reference-search-heading"><span className="auth-lock"><Icon name="search" size={23} /></span><div><h3>Tous vos référentiels, une seule recherche.</h3><p>Recherchez un nom, un niveau, une spécialité, un organisme, un secteur, une ville ou une année.</p></div></div>
    <div className="reference-search-field"><label>Recherche globale dans les référentiels<input type="search" value={query} maxLength={150} placeholder="Informatique, Master 2, 2027, Douala…" onChange={(e) => setQuery(e.target.value)} /></label><button type="button" disabled={!query} onClick={() => setQuery('')}>Effacer la recherche</button></div>
    <div className="reference-categories" role="group" aria-label="Catégorie de référentiel">
      <button type="button" className={!category ? 'selected' : ''} aria-pressed={!category} onClick={() => setCategory('')}><Icon name="grid" size={16} />Tout<span>{total}</span></button>
      {REFERENCE_TYPES.map((type) => <button key={type} type="button" className={category === type ? 'selected' : ''} aria-pressed={category === type} onClick={() => setCategory(type)}><Icon name={icons[type]} size={16} />{SCHEMA[type].label}<span>{counts[type]}</span></button>)}
    </div>
  </div><p className="reference-results" role="status" aria-live="polite">{shown} résultat(s){category ? ` dans ${SCHEMA[category].label.toLocaleLowerCase('fr')}` : ' dans tous les référentiels'}{query.trim() ? ` pour « ${query.trim()} »` : ''}.</p>
    {!shown && <div className="card reference-empty"><Icon name="search" size={28} /><h3>Aucun résultat pour cette recherche</h3><p>Essayez un autre mot-clé ou choisissez une autre catégorie. Vous pouvez aussi ajouter une nouvelle référence dans sa catégorie.</p></div>}
    {REFERENCE_TYPES.map((type) => <div key={type} hidden={category ? category !== type : Boolean(query.trim()) && !counts[type]}>
      <Table t={type} searchQuery={query} showFormationSearch={false} />
    </div>)}
  </div>;
}
