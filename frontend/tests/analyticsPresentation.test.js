import test from 'node:test';
import assert from 'node:assert/strict';
import { formatPercent, insertionSegments, communitySegments, activePromotions, followUpPriorities } from '../src/analyticsPresentation.js';

test('graphiques : un taux nul est distinct d un taux non calculable', () => {
  assert.equal(formatPercent(0), '0 %');
  assert.equal(formatPercent(null), 'ND');
  assert.equal(formatPercent(undefined), 'ND');
  assert.equal(formatPercent(75.25), '75,3 %');
});

test('diagramme insertion : conserve les inconnues et exclut les non observables', () => {
  const parts=insertionSegments({alumni:9,eligibles:6,situations_connues:5,emplois:4});
  assert.deepEqual(parts.map((p)=>p.value),[4,1,1]);
  assert.equal(parts.reduce((sum,p)=>sum+p.value,0),6);
  assert.match(parts[1].label,/situations connues/);
  assert.match(parts[2].label,/non renseignées/);
});

test('repartition des statuts : inclut les abandons sans double comptage', () => {
  assert.deepEqual(communitySegments({inscrits:9,diplomes:6,alumni:6,abandons:1}).map((s)=>s.value),[9,6,6,1]);
});

test('priorites : collecte manquante plutot que classement sur des taux fragiles', () => {
  const report={summary:{eligibles:16,situations_connues:11,reponses_en_attente:3},promotions:[
    {annee:2025,effectif:10,eligibles:10,situations_connues:10,taux_emploi:10},
    {annee:2024,effectif:6,eligibles:6,situations_connues:1,taux_emploi:100},
    {annee:2016,effectif:0,eligibles:0,situations_connues:0,taux_emploi:null}]};
  const result=followUpPriorities(report);
  assert.equal(result.priority.annee,2024);
  assert.equal(result.missing,5);
  assert.equal(result.pending,3);
  assert.deepEqual(activePromotions(report).map((p)=>p.annee),[2024,2025]);
  assert.equal(followUpPriorities({summary:{eligibles:0},promotions:[]}).noObservation,true);
});
