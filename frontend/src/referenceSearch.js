import { SCHEMA } from './schema.js';

export const REFERENCE_TYPES = ['formation', 'diplome', 'promotion', 'certification', 'entreprise'];

const normalize = (value) => String(value ?? '').normalize('NFKD').replace(/\p{M}/gu, '')
  .toLocaleLowerCase('fr').replace(/[^\p{L}\p{N}]+/gu, ' ').trim();

function searchableValues(type, record) {
  const values = SCHEMA[type].fields.filter((field) => field.t !== 'ref').map((field) => record[field.n]);
  const level = normalize(record.niveau).match(/^(licence|master)\s*(\d)$/);
  if (level) values.push(`${level[1][0]}${level[2]}`);
  return values;
}

export function matchesReference(db, type, record, query) {
  const terms = normalize(query).split(/\s+/).filter(Boolean);
  if (!terms.length) return true;
  if (!REFERENCE_TYPES.includes(type)) return false;
  const values = [SCHEMA[type].label, ...searchableValues(type, record)];
  for (const field of SCHEMA[type].fields.filter((f) => f.t === 'ref')) {
    const referenced = db[field.o]?.find((row) => row[SCHEMA[field.o].pk[0]] === record[field.n]);
    if (referenced) values.push(...searchableValues(field.o, referenced));
  }
  const document = normalize(values.join(' '));
  return terms.every((term) => document.includes(term));
}
