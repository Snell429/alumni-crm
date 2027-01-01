export const COLORS = { green: '#217b68', blue: '#4d83bb', amber: '#d99b47', purple: '#8c73b8', gray: '#abb8b4', red: '#c76f78' };
export const count = (value) => Number.isFinite(value) && value >= 0 ? value : 0;
export const formatCount = (value) => Number.isFinite(value) ? new Intl.NumberFormat('fr-FR').format(value) : '—';
export const formatPercent = (value) => Number.isFinite(value) ? `${new Intl.NumberFormat('fr-FR', { maximumFractionDigits: 1 }).format(value)} %` : 'ND';

export function communitySegments(summary) {
  return [['Inscrits', summary.inscrits, COLORS.blue], ['Diplômés', summary.diplomes, COLORS.amber],
    ['Alumni', summary.alumni, COLORS.green], ['Abandons', summary.abandons, COLORS.red]]
    .map(([label, value, color]) => ({ label, value: count(value), color }));
}

export function insertionSegments(summary) {
  return [{ label: 'En emploi à six mois', value: count(summary.emplois), color: COLORS.green },
    { label: 'Autres situations connues', value: count(summary.autres_situations_connues ?? count(summary.situations_connues) - count(summary.emplois)), color: COLORS.amber },
    { label: 'Situations non renseignées', value: count(summary.situations_non_renseignees ?? count(summary.eligibles) - count(summary.situations_connues)), color: COLORS.gray }];
}

export function activePromotions(report) {
  return (report.promotions || []).filter((p) => p.effectif > 0).sort((a, b) => a.annee - b.annee);
}

export function followUpPriorities(report) {
  const summary = report.summary;
  const missing = count(summary.situations_non_renseignees ?? count(summary.eligibles) - count(summary.situations_connues));
  const priority = activePromotions(report).filter((p) => count(p.eligibles) > count(p.situations_connues))
    .sort((a, b) => (count(b.eligibles) - count(b.situations_connues)) - (count(a.eligibles) - count(a.situations_connues)) || a.annee - b.annee)[0];
  return { missing, pending: count(summary.reponses_en_attente), priority,
    noObservation: count(summary.eligibles) === 0 };
}
