import { useState } from 'react';
import { Icon } from './Brand.jsx';
import { DonutChart, PromotionBars, SectorBars } from './Charts.jsx';
import { COLORS, count, formatCount, formatPercent, communitySegments, insertionSegments, activePromotions, followUpPriorities } from './analyticsPresentation.js';
import { exportCSV } from './actions.js';

const employmentSeries = { key: 'taux_emploi', label: 'Emploi à six mois', color: COLORS.green };
const coverageSeries = { key: 'taux_couverture', label: 'Situations connues', color: COLORS.blue };
const alignmentSeries = { key: 'taux_adequation', label: 'Adéquation formation–emploi', color: COLORS.purple };
const sample = (a, b, text) => `${formatCount(a)} / ${formatCount(b)} ${text}`;

function Kpis({ summary: s, report = false }) {
  const entries = report ? [
    ['Emploi à six mois', formatPercent(s.taux_emploi), sample(s.emplois, s.situations_connues, 'situations connues'), 'briefcase', 'green'],
    ['Adéquation formation–emploi', formatPercent(s.taux_adequation), sample(s.emplois_adequats, s.adequations_connues, 'emplois évalués'), 'cap', 'purple'],
    ['Couverture de la collecte', formatPercent(s.taux_couverture), sample(s.situations_connues, s.eligibles, 'alumni observables'), 'people', 'blue'],
    ['Réponses aux campagnes', formatPercent(s.taux_reponse), sample(s.reponses, s.sollicitations, 'sollicitations'), 'mail', 'amber'],
  ] : [
    ['Profils dans la sélection', formatCount(s.effectif), `${formatCount(s.inscrits)} inscrits · ${formatCount(s.diplomes)} diplômés · ${formatCount(s.alumni)} alumni`, 'people', 'blue'],
    ['Emploi à six mois', formatPercent(s.taux_emploi), sample(s.emplois, s.situations_connues, 'situations connues'), 'briefcase', 'green'],
    ['Situations connues', formatPercent(s.taux_couverture), sample(s.situations_connues, s.eligibles, 'alumni observables'), 'chart', 'purple'],
    ['Réponses en attente', formatCount(s.reponses_en_attente), 'Sollicitations sans réponse dans la sélection', 'mail', 'amber'],
  ];
  return <div className="decision-kpis">{entries.map(([label, value, caption, icon, tone]) => <div className={`decision-kpi kpi-${tone}`} key={label}><div><span>{label}</span><Icon name={icon} size={19} /></div><strong>{value}</strong><p>{caption}</p></div>)}</div>;
}

function Priorities({ report, onCampaign }) {
  const { missing, pending, priority, noObservation } = followUpPriorities(report);
  const unqualified = Math.max(0, count(report.summary.emplois) - count(report.summary.adequations_connues));
  return <section className="decision-priorities"><div className="analytics-section-heading"><div><span className="eyebrow">PASSER DES CHIFFRES À L’ACTION</span><h3>Priorités de suivi</h3></div><button onClick={onCampaign}>Ouvrir les campagnes <Icon name="arrow" size={16} /></button></div>
    <div className="priority-grid"><article><span className="priority-icon"><Icon name="people" /></span><h4>{noObservation ? 'Attendre la fenêtre des six mois' : `${formatCount(missing)} situation(s) à actualiser`}</h4><p>{noObservation ? 'Aucun alumni de cette sélection n’a encore atteint la date d’observation à six mois.' : priority ? `Commencez par la promotion ${priority.annee} : ${count(priority.eligibles) - count(priority.situations_connues)} situation(s) non renseignée(s) sur ${priority.eligibles} observables.` : 'Toutes les situations observables de cette sélection sont renseignées.'}</p></article>
      <article><span className="priority-icon"><Icon name="mail" /></span><h4>{formatCount(pending)} réponse(s) à suivre</h4><p>{pending ? 'Examinez les sollicitations sans réponse avant de préparer une relance, selon les consentements actifs.' : 'Aucune sollicitation sans réponse dans cette sélection.'}</p></article>
      <article><span className="priority-icon"><Icon name="cap" /></span><h4>{unqualified ? `${formatCount(unqualified)} emploi(s) à qualifier` : 'Lire les taux avec leur effectif'}</h4><p>{unqualified ? 'Le lien entre ces emplois et la formation n’est pas renseigné. Complétez cette information pour interpréter l’adéquation.' : 'Un taux basé sur un petit nombre de réponses reste fragile. Vérifiez les effectifs et la couverture avant de comparer les promotions.'}</p></article></div>
  </section>;
}

function Methodology({ report }) {
  return <details className="card analytics-method"><summary>Comprendre les calculs et les données manquantes</summary><p>{report.methodologie}</p><p><strong>ND</strong> signifie « non disponible » : aucun dénominateur ne permet de calculer le taux. Une situation non renseignée ne signifie pas que la personne est au chômage. Les promotions peuvent partager des profils inscrits dans plusieurs parcours ; leurs effectifs ne doivent pas être additionnés comme un total de personnes uniques.</p></details>;
}

export function DashboardAnalytics({ report, onCampaign }) {
  return <div className="analytics-content"><Kpis summary={report.summary} /><div className="analytics-charts-grid">
    <DonutChart title="Votre communauté en un regard" subtitle="Répartition des profils selon leur statut scolaire." segments={communitySegments(report.summary)} centerLabel="profils" />
    <SectorBars rows={report.secteurs_actuels || []} colors={[COLORS.green, COLORS.blue, COLORS.amber, COLORS.purple, COLORS.red]} />
  </div><PromotionBars title="Emploi et couverture par promotion" subtitle="Comparer les résultats tout en tenant compte des informations disponibles." rows={activePromotions(report)} series={[employmentSeries, coverageSeries]} note="L’emploi est calculé parmi les situations connues ; la couverture parmi les alumni observables à six mois. ND = taux non calculable. Les promotions sans effectif sont exclues de ce graphique." />
    <Priorities report={report} onCampaign={onCampaign} /><Methodology report={report} />
  </div>;
}

export function InsertionAnalytics({ report, onCampaign }) {
  const [includeEmpty, setIncludeEmpty] = useState(false);
  const s = report.summary;
  const rows = includeEmpty ? report.promotions || [] : activePromotions(report);
  const headers = ['Promotion', 'Effectif', 'Situations connues / observables', 'Emploi à six mois', 'Adéquation', 'Couverture', 'Réponses aux campagnes'];
  const values = rows.map((p) => [p.annee, formatCount(p.effectif), `${formatCount(p.situations_connues)} / ${formatCount(p.eligibles)}`, formatPercent(p.taux_emploi), formatPercent(p.taux_adequation), formatPercent(p.taux_couverture), formatPercent(p.taux_reponse)]);
  return <div className="analytics-content"><div className="report-intro"><div><span className="eyebrow">ANALYSER, COMPARER, ACCOMPAGNER</span><h3>Une lecture claire de l’insertion professionnelle</h3><p>Les graphiques et le tableau suivent les mêmes filtres et la même date de référence.</p></div><div className="report-actions"><button className="primary" onClick={() => exportCSV(`insertion-${report.date_reference}`, [['Date de référence', ...headers], ...values.map((row) => [report.date_reference, ...row])])}>Exporter le rapport CSV</button><button onClick={() => window.print()}>Imprimer / PDF</button></div></div>
    <Kpis summary={s} report /><PromotionBars title="Comparer l’insertion des promotions" subtitle="Emploi, adéquation et couverture : trois lectures complémentaires, sur une échelle de 0 à 100 %." rows={activePromotions(report)} series={[employmentSeries, alignmentSeries, coverageSeries]} note="Les dénominateurs diffèrent : situations connues pour l’emploi ; emplois évalués pour l’adéquation ; alumni observables pour la couverture. Les valeurs sont arrondies sur les barres et détaillées ci-dessous." />
    <div className="analytics-charts-grid"><DonutChart title="Situation à six mois après le diplôme" subtitle="Uniquement les alumni ayant atteint la date d’observation." segments={insertionSegments(s)} centerLabel="observables" note="Les parts de l’anneau portent sur tous les observables. Le taux d’emploi en haut de page porte uniquement sur les situations connues. La catégorie grise indique un manque d’information, pas du chômage." />
      <DonutChart title="Participation aux campagnes" subtitle="Suivi des sollicitations envoyées au plus tard à la date de référence." segments={[{ label: 'Réponses reçues', value: count(s.reponses), color: COLORS.green }, { label: 'Réponses en attente', value: count(s.reponses_en_attente), color: COLORS.amber }]} centerLabel="sollicitations" note="Une personne peut recevoir plusieurs sollicitations. Ce graphique compte les sollicitations, pas des personnes uniques." />
    </div><Priorities report={report} onCampaign={onCampaign} />
    <section className="card promotion-detail"><div className="analytics-section-heading"><div><h3>Détail par promotion</h3><p>Des effectifs visibles pour interpréter chaque résultat.</p></div><label className="check"><input type="checkbox" checked={includeEmpty} onChange={(e) => setIncludeEmpty(e.target.checked)} />Afficher les promotions sans effectif</label></div>
      <div className="scroll"><table><caption className="sr-only">Indicateurs d’insertion par promotion</caption><thead><tr>{headers.map((header) => <th key={header}>{header}</th>)}</tr></thead><tbody>{values.map((row) => <tr key={row[0]}>{row.map((value, i) => <td key={i}>{value}</td>)}</tr>)}{!values.length && <tr><td colSpan={headers.length}>Aucune promotion avec un effectif pour cette sélection.</td></tr>}</tbody></table></div>
    </section><Methodology report={report} />
  </div>;
}
