export function eligibleStudents(db, campaignId, mentorsOnly, day) {
  const campaign = db.campagne.find((c) => c.id_campagne === Number(campaignId));
  if (!campaign) return [];
  return db.etudiant.filter((student) => {
    const alumni = db.alumni.find((a) => a.id_etudiant === student.id_etudiant);
    return alumni && (!(mentorsOnly || campaign.finalite === 'mentorat') || alumni.disponible_mentorat)
      && db.consentement.some((c) => c.id_etudiant === student.id_etudiant && c.finalite === campaign.finalite
        && !c.date_retrait && c.date_accord <= day);
  });
}
