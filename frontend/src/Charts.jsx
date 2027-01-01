import { useId } from 'react';
import { count, formatCount, formatPercent } from './analyticsPresentation.js';

function Legend({ items, showValues = false, total }) {
  return <ul className="chart-legend" aria-label="Légende du graphique">{items.map((item) => <li key={item.label}><span className="legend-swatch" style={{ backgroundColor: item.color }} /><span>{item.label}</span>{showValues && <strong>{formatCount(item.value)}</strong>}{showValues && total > 0 && <small>({formatPercent(item.value / total * 100)})</small>}</li>)}</ul>;
}

export function DonutChart({ title, subtitle, segments, centerLabel, note }) {
  const id = useId();
  const total = segments.reduce((sum, segment) => sum + count(segment.value), 0);
  const circumference = 2 * Math.PI * 76;
  let offset = 0;
  return <figure className="card chart-card"><figcaption><h3 id={`${id}-title`}>{title}</h3><p>{subtitle}</p></figcaption>
    <div className="donut-stage"><svg viewBox="0 0 220 220" role="img" aria-labelledby={`${id}-title ${id}-description`}>
      <desc id={`${id}-description`}>{total ? segments.map((s) => `${s.label} : ${s.value}`).join('. ') : 'Aucune donnée à représenter.'}</desc>
      <circle cx="110" cy="110" r="76" fill="none" stroke="#edf1ef" strokeWidth="26" />
      {total > 0 && segments.filter((s) => s.value > 0).map((segment) => {
        const length = count(segment.value) / total * circumference;
        const start = offset; offset += length;
        return <circle key={segment.label} cx="110" cy="110" r="76" fill="none" stroke={segment.color} strokeWidth="26" strokeDasharray={`${length} ${circumference - length}`} strokeDashoffset={-start} transform="rotate(-90 110 110)"><title>{segment.label} : {segment.value} ({formatPercent(segment.value / total * 100)})</title></circle>;
      })}
      <text x="110" y="109" textAnchor="middle" className="donut-total">{formatCount(total)}</text><text x="110" y="132" textAnchor="middle" className="donut-label">{centerLabel}</text>
    </svg></div>{!total && <p className="chart-empty">Aucune donnée pour cette sélection.</p>}
    <Legend items={segments} showValues total={total} />{note && <p className="chart-note">{note}</p>}
  </figure>;
}

export function PromotionBars({ title, subtitle, rows, series, note }) {
  const id = useId();
  const width = Math.max(580, rows.length * 115 + 70);
  const height = 270, top = 27, bottom = 220, left = 43, right = 18;
  const groupWidth = (width - left - right) / Math.max(rows.length, 1);
  const barWidth = Math.min(24, (groupWidth - 26) / Math.max(series.length, 1));
  return <figure className="card chart-card chart-wide"><figcaption><h3 id={`${id}-title`}>{title}</h3><p>{subtitle}</p></figcaption>
    {!rows.length ? <div className="chart-empty chart-empty-large">Aucune promotion avec un effectif dans cette sélection.</div> : <div className="chart-scroll" tabIndex={0} role="region" aria-label="Graphique des promotions, défilement horizontal si nécessaire"><svg viewBox={`0 0 ${width} ${height}`} style={{ minWidth: width }} role="img" aria-labelledby={`${id}-title ${id}-desc`}>
      <desc id={`${id}-desc`}>Comparaison des taux par promotion, de 0 à 100 pour cent. ND indique un taux non calculable. Les valeurs détaillées sont disponibles sous le graphique.</desc>
      {[0, 25, 50, 75, 100].map((tick) => { const y = bottom - tick / 100 * (bottom - top); return <g key={tick}><line x1={left} x2={width - right} y1={y} y2={y} stroke="#e7ede9" strokeDasharray="3 4" /><text x={left - 8} y={y + 4} textAnchor="end" className="chart-axis">{tick} %</text></g>; })}
      {rows.map((row, i) => <g key={row.annee}>{series.map((metric, j) => {
        const value = row[metric.key];
        const valid = Number.isFinite(value) && value >= 0 && value <= 100;
        const barHeight = valid ? value / 100 * (bottom - top) : 0;
        const x = left + i * groupWidth + (groupWidth - series.length * (barWidth + 5)) / 2 + j * (barWidth + 5);
        return <g key={metric.key}>{valid && <rect x={x} y={bottom - barHeight} width={barWidth} height={barHeight} rx="3" fill={metric.color}><title>{row.annee} — {metric.label} : {formatPercent(value)}</title></rect>}
          <text x={x + barWidth / 2} y={bottom - barHeight - 8} textAnchor="middle" className={`chart-value${valid ? '' : ' chart-value-missing'}`}>{valid ? Math.round(value) : 'ND'}</text></g>;
      })}<text x={left + i * groupWidth + groupWidth / 2} y={bottom + 24} textAnchor="middle" className="chart-category">{row.annee}</text></g>)}
    </svg></div>}
    {rows.length > 0 && <p className={`chart-scroll-hint${rows.length > 7 ? ' chart-scroll-hint-wide' : ''}`}>Si nécessaire, faites défiler le graphique horizontalement pour voir toutes les promotions.</p>}
    <Legend items={series} />{note && <p className="chart-note">{note}</p>}
    {rows.length > 0 && <details className="chart-data"><summary>Voir les valeurs exactes et les effectifs</summary><div className="scroll"><table><caption className="sr-only">Données du graphique : {title}</caption><thead><tr><th>Promotion</th><th>Effectif</th><th>Situations connues / observables</th>{series.map((s) => <th key={s.key}>{s.label}</th>)}</tr></thead><tbody>{rows.map((r) => <tr key={r.annee}><td>{r.annee}</td><td>{formatCount(r.effectif)}</td><td>{formatCount(r.situations_connues)} / {formatCount(r.eligibles)}</td>{series.map((s) => <td key={s.key}>{formatPercent(r[s.key])}</td>)}</tr>)}</tbody></table></div></details>}
  </figure>;
}

export function SectorBars({ rows, colors }) {
  const sorted = [...rows].sort((a, b) => b.effectif - a.effectif || a.secteur.localeCompare(b.secteur, 'fr'));
  const max = Math.max(1, ...sorted.map((r) => r.effectif));
  return <figure className="card chart-card"><figcaption><h3>Où travaillent les alumni ?</h3><p>Dernier emploi en cours par alumni, hors stages, à la date de référence.</p></figcaption>
    {!sorted.length ? <div className="chart-empty chart-empty-large">Aucun emploi en cours renseigné.</div> : <div className="sector-bars">{sorted.map((row, i) => <div key={row.secteur}><div className="sector-bar-label"><span>{row.secteur}</span><strong>{formatCount(row.effectif)}</strong></div><div className="sector-bar-track"><div style={{ width: `${row.effectif / max * 100}%`, backgroundColor: colors[i % colors.length] }} /></div></div>)}</div>}
    <Legend items={sorted.map((r, i) => ({ label: r.secteur, value: r.effectif, color: colors[i % colors.length] }))} showValues />
    <p className="chart-note">Les profils sans emploi en cours renseigné ne figurent pas dans cette répartition. Les barres représentent des personnes.</p>
  </figure>;
}
