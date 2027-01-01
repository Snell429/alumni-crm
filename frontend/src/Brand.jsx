export function Icon({ name = 'grid', size = 20, ...props }) {
  const paths = {
    search: <><circle cx="10.5" cy="10.5" r="6.5" /><path d="m16 16 5 5" /></>,
    grid: <><rect x="3" y="3" width="7" height="7" rx="2" /><rect x="14" y="3" width="7" height="7" rx="2" /><rect x="3" y="14" width="7" height="7" rx="2" /><rect x="14" y="14" width="7" height="7" rx="2" /></>,
    people: <><circle cx="9" cy="8" r="3" /><path d="M3 21v-2a6 6 0 0 1 12 0v2M16 5a3 3 0 0 1 0 6M21 21v-2a6 6 0 0 0-4-5.65" /></>,
    mail: <><rect x="3" y="5" width="18" height="14" rx="3" /><path d="m4 7 8 6 8-6" /></>,
    chart: <><path d="M4 3v17h17M8 15l4-5 4 2 5-7" /></>,
    book: <><path d="M12 5C8 2 4 3 2 4v15c3-1 6-1 10 1 4-2 7-2 10-1V4c-3-1-6-1-10 1Zm0 0v15" /></>,
    shield: <><path d="m12 3 8 3v5c0 5-4 8-8 10-4-2-8-5-8-10V6Z" /><path d="m8 12 3 3 5-6" /></>,
    settings: <><circle cx="12" cy="8" r="4" /><path d="M4 21a8 8 0 0 1 16 0M18 5l1-2M21 9l2-1" /></>,
    arrow: <path d="M4 12h16m-6-6 6 6-6 6" />,
    refresh: <><path d="M20 7v5h-5M4 17v-5h5" /><path d="M6 6a8 8 0 0 1 14 6M18 18A8 8 0 0 1 4 12" /></>,
    logout: <><path d="M10 4H4v16h6M10 12h12m-5-5 5 5-5 5" /></>,
    cap: <><path d="m2 9 10-5 10 5-10 5Zm4 2v6c4 3 8 3 12 0v-6M22 9v8" /></>,
    briefcase: <><rect x="3" y="7" width="18" height="14" rx="3" /><path d="M8 7V3h8v4M3 12c6 4 12 4 18 0M12 13v3" /></>,
    spark: <><path d="m12 3 2.5 6.5L21 12l-6.5 2.5L12 21l-2.5-6.5L3 12l6.5-2.5ZM20 2v4M18 4h4" /></>,
    lock: <><rect x="5" y="10" width="14" height="11" rx="3" /><path d="M8 10V7a4 4 0 0 1 8 0v3M12 14v3" /></>,
    eye: <><path d="M2 12s4-7 10-7 10 7 10 7-4 7-10 7S2 12 2 12Z" /><circle cx="12" cy="12" r="3" /></>,
  };
  return <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>{paths[name] || paths.grid}</svg>;
}

export default function Brand({ inverse = false }) {
  return <div className={`brand${inverse ? ' brand-inverse' : ''}`} aria-label="Alumni CRM">
    <svg className="brand-mark" width="42" height="42" viewBox="0 0 44 44" fill="none" aria-hidden="true"><rect width="44" height="44" rx="14" fill="currentColor" /><path d="m10 30 12-18 12 18M16 23h12" stroke="#fff" strokeWidth="3" strokeLinecap="round" strokeLinejoin="round" /><circle cx="32" cy="12" r="4" fill="#F2BA92" /></svg>
    <span className="brand-word">alumni<span className="brand-tag">CRM</span></span>
  </div>;
}

export function NetworkArt() {
  return <div className="network-art" aria-hidden="true">
    <svg viewBox="0 0 560 280" fill="none"><ellipse cx="285" cy="263" rx="198" ry="10" fill="#E3EAE4" />
      <circle cx="273" cy="137" r="117" fill="#E6EFE8" /><circle cx="273" cy="137" r="138" stroke="#D8E4DB" strokeDasharray="4 8" />
      <path d="M130 178c55-131 239-150 307-37M121 183c123 95 264 51 318-43" stroke="#90ACA1" strokeWidth="1.5" strokeDasharray="5 5" />
      <path d="M211 259V127a65 65 0 0 1 130 0v132" fill="#196D61" /><path d="M229 259V129a47 47 0 0 1 94 0v130" fill="#11453F" />
      <path d="M244 259V145a32 32 0 0 1 64 0v114" fill="#F1B893" /><path d="M261 259V167a15 15 0 0 1 30 0v92" fill="#F7D6BA" />
      <path d="M188 258h176M196 247h160M204 236h144" stroke="#427E71" strokeWidth="6" />
      <rect x="101" y="128" width="68" height="82" rx="17" fill="white" stroke="#DCE5DD" /><circle cx="135" cy="154" r="11" fill="#E9BD9F" /><path d="M116 191v-5a19 19 0 0 1 38 0v5" fill="#375B63" />
      <rect x="381" y="86" width="68" height="82" rx="17" fill="white" stroke="#DCE5DD" /><circle cx="415" cy="112" r="11" fill="#B48164" /><path d="M396 149v-5a19 19 0 0 1 38 0v5" fill="#D3AD72" />
      <circle cx="183" cy="64" r="19" fill="#FFF" stroke="#DCE5DD" /><path d="m173 63 10-5 10 5-10 5Zm4 3v6c4 2 8 2 12 0v-6" stroke="#196D61" strokeWidth="1.7" />
      <circle cx="369" cy="218" r="20" fill="#F2BA92" /><path d="m360 218 6 6 12-13" stroke="#174C43" strokeWidth="2.5" strokeLinecap="round" />
      <circle cx="345" cy="40" r="5" fill="#E8AF83" /><circle cx="92" cy="222" r="4" fill="#ABC2B0" /><path d="M456 209v16m-8-8h16" stroke="#8CA799" strokeWidth="2" />
    </svg>
    <span className="art-caption">Des liens qui ouvrent des portes.</span>
  </div>;
}
