"""Tests HTTP sur schemas PostgreSQL isoles et annules apres chaque test."""

from datetime import date, timedelta
from io import BytesIO
import unittest
from uuid import uuid4
from unittest.mock import patch
from datetime import datetime, timezone
from urllib.parse import urlsplit, parse_qs

from fastapi.testclient import TestClient
from openpyxl import load_workbook
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.api.deps import get_db
from app.core.security import hash_password
from app.db.base import Base
from app.db.init_db import install_diploma_trigger
from app.db.session import engine
from app.main import app
from app.services.excel_service import workbook_bytes

PASSWORD = 'Test-Only-Password-12345'


class APITests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.encoded = hash_password(PASSWORD)

    def setUp(self):
        from app.core.config import get_settings
        self.mail_settings = get_settings().model_copy(update={'smtp_enabled': False})
        self.mail_patch = patch('app.services.invitation_service.get_settings', return_value=self.mail_settings)
        self.mail_mock = self.mail_patch.start()
        self.addCleanup(self.mail_patch.stop)
        self.connection = engine.connect()
        self.addCleanup(self.connection.close)
        self.transaction = self.connection.begin()
        self.addCleanup(self.transaction.rollback)
        schema = 'test_api_' + uuid4().hex
        self.connection.exec_driver_sql('CREATE SCHEMA "' + schema + '"')
        self.connection.exec_driver_sql('SET LOCAL search_path TO "' + schema + '"')
        Base.metadata.create_all(self.connection)
        install_diploma_trigger(self.connection)
        self.connection.execute(text(
            "INSERT INTO utilisateur (nom_affichage,email,mot_de_passe_hash,role) "
            "VALUES ('Admin','admin@example.com',:password,'administrateur')"
        ), {'password': self.encoded})

        def session_override():
            with Session(bind=self.connection, join_transaction_mode='create_savepoint', expire_on_commit=False) as db:
                yield db

        app.dependency_overrides[get_db] = session_override
        self.addCleanup(app.dependency_overrides.clear)
        self.client = TestClient(app)
        self.addCleanup(self.client.close)
        result = self.client.post('/api/v1/auth/token', data={'username': 'admin@example.com', 'password': PASSWORD})
        self.assertEqual(result.status_code, 200, result.text)
        self.headers = {'Authorization': 'Bearer ' + result.json()['access_token']}

    def request(self, method, path, status=200, **kwargs):
        kwargs.setdefault('headers', self.headers)
        response = self.client.request(method, '/api/v1' + path, **kwargs)
        self.assertEqual(response.status_code, status, response.text)
        return response.json() if response.content else None

    def student(self, suffix='1'):
        result = self.request('POST', '/students', 201, json={
            'matricule': 'M' + suffix, 'nom': 'Nom', 'prenom': 'Prenom',
            'email': f'etudiant{suffix}@example.com', 'date_inscription': '2020-01-01',
        })
        # Les anciens scenarios concernent des comptes ayant deja choisi leur mot de passe.
        self.connection.execute(text('UPDATE utilisateur SET changement_password_requis=false WHERE id_etudiant=:id'), {'id': result['id_etudiant']})
        return result

    def graduate(self):
        student = self.student()
        student_id = student['id_etudiant']
        formation = self.request('POST', '/formations', 201, json={'nom': 'Informatique', 'niveau': 'Master'})
        promotion = self.request('POST', '/promotions', 201, json={'annee': 2020})
        self.request('POST', '/inscriptions', 201, json={'id_etudiant': student_id,
            'id_formation': formation['id_formation'], 'id_promotion': promotion['id_promotion'], 'date_debut': '2018-09-01'})
        diploma = self.request('POST', '/diplomas', 201, json={'id_formation': formation['id_formation'], 'intitule': 'Master'})
        self.request('POST', '/diploma-awards', 201, json={'id_etudiant': student_id, 'id_diplome': diploma['id_diplome'], 'date_obtention': '2020-01-01'})
        self.request('POST', f'/students/{student_id}/alumni', 201, json={'date_passage_alumni': '2020-01-01'})
        return student_id, promotion['id_promotion']

    def test_auth_and_permissions(self):
        self.request('GET', '/students', 401, headers={})
        self.request('POST', '/auth/token', 401, headers={}, data={'username': 'admin@example.com', 'password': 'wrong'})
        profile = {'matricule': 'SELF', 'nom': 'Self', 'prenom': 'Test', 'email': 'self@example.com'}
        registered = self.request('POST', '/auth/register', 201, headers={}, json={'profil': profile, 'password': PASSWORD})
        self.assertEqual(registered['role'], 'alumni')
        self.assertNotIn('mot_de_passe_hash', registered)
        token = self.request('POST', '/auth/token', headers={}, data={'username': profile['email'], 'password': PASSWORD})
        own = {'Authorization': 'Bearer ' + token['access_token']}
        other = self.student()
        self.request('GET', f"/students/{other['id_etudiant']}/profile", 403, headers=own)
        self.request('POST', '/formations', 403, headers=own, json={'nom': 'X', 'niveau': 'X'})
        self.request('PATCH', f"/students/{registered['id_etudiant']}", 403, headers=own, json={'statut': 'diplome'})
        self.request('PATCH', f"/students/{registered['id_etudiant']}", headers=own, json={'telephone': '123'})
        page = self.request('GET', '/students', headers=own)
        self.assertEqual(page['total'], 1)
        self.request('POST', '/auth/register', 422, headers={}, json={'profil': profile, 'password': PASSWORD, 'role': 'administrateur'})

    def test_crud_validation_and_conflicts(self):
        first = self.student()
        self.request('POST', '/students', 409, json={k: v for k, v in first.items() if k not in ('id_etudiant', 'compte', 'invitation')})
        self.request('PATCH', f"/students/{first['id_etudiant']}", 422, json={'nom': None})
        self.request('GET', '/students/999999', 404)
        self.request('POST', '/promotions', 422, json={'annee': 1700})
        formation = self.request('POST', '/formations', 201, json={'nom': 'Formation', 'niveau': 'M1'})
        diploma = self.request('POST', '/diplomas', 201, json={'id_formation': formation['id_formation'], 'intitule': 'Master'})
        self.request('POST', '/diploma-awards', 422, json={'id_etudiant': first['id_etudiant'], 'id_diplome': diploma['id_diplome'], 'date_obtention': '2020-01-01'})
        self.request('DELETE', f"/formations/{formation['id_formation']}", 409)
        self.request('DELETE', f"/students/{first['id_etudiant']}", 204)

    def test_full_journey_and_indicators(self):
        student, promotion = self.graduate()
        company = self.request('POST', '/companies', 201, json={'nom': 'Entreprise', 'secteur': 'Informatique'})
        experience = self.request('POST', '/experiences', 201, json={'id_etudiant': student, 'id_entreprise': company['id_entreprise'],
            'poste': 'Developpeur', 'type_contrat': 'CDI', 'date_debut': '2020-03-01', 'lie_formation': True, 'salaire': '100000.50'})
        self.request('PATCH', f"/experiences/{experience['id_experience']}", 422, json={'date_fin': '2019-01-01'})
        self.request('PATCH', f"/experiences/{experience['id_experience']}", json={'description': 'Profil actualise'})
        self.assertEqual(len(self.request('GET', f'/students/{student}/profile')['experiences']), 1)
        filtered = self.request('GET', '/students', params={'id_promotion': promotion, 'secteur': 'Informatique', 'alumni_only': True})
        self.assertEqual(filtered['total'], 1)
        stats = self.request('GET', '/analytics/insertion', params={'date_reference': '2021-01-01', 'id_promotion': promotion})
        self.assertEqual(stats['taux_emploi_renseigne_a_6_mois'], 100)
        self.assertEqual(stats['taux_adequation'], 100)
        self.request('GET', '/diploma-awards/1/1')

    def test_consent_campaign_and_withdrawal(self):
        student, _ = self.graduate()
        campaign = self.request('POST', '/campaigns', 201, json={'titre': 'Enquete', 'date_lancement': '2020-01-01'})
        payload = {'id_campagne': campaign['id_campagne'], 'id_etudiant': student, 'date_envoi': (date.today() - timedelta(days=40)).isoformat()}
        self.request('POST', '/solicitations', 422, json=payload)
        consent = self.request('POST', '/consents', 201, json={'id_etudiant': student, 'finalite': 'enquete_insertion'})
        self.request('POST', '/solicitations', 201, json=payload)
        self.assertEqual(len(self.request('GET', f"/campaigns/{campaign['id_campagne']}/targets")), 1)
        self.assertEqual(len(self.request('GET', f"/campaigns/{campaign['id_campagne']}/follow-ups")), 1)
        self.assertEqual(self.request('GET', f"/campaigns/{campaign['id_campagne']}/report")['sollicitations'], 1)
        self.connection.execute(text('UPDATE utilisateur SET mot_de_passe_hash=:password WHERE id_etudiant=:id'), {'password': self.encoded, 'id': student})
        account = next(u for u in self.request('GET', '/users') if u['id_etudiant'] == student)
        token = self.request('POST', '/auth/token', headers={}, data={'username': account['email'], 'password': PASSWORD})
        own = {'Authorization': 'Bearer ' + token['access_token']}
        self.request('POST', f"/campaigns/{campaign['id_campagne']}/respond", headers=own)
        self.assertEqual(self.request('GET', f"/campaigns/{campaign['id_campagne']}/report")['taux_reponse'], 100)
        summary = self.request('GET', '/analytics/dashboard')['summary']
        self.assertEqual(summary['sollicitations'], 1)
        self.assertEqual(summary['reponses'], 1)
        self.assertEqual(summary['reponses_en_attente'], 0)
        self.assertEqual(self.request('GET', f"/campaigns/{campaign['id_campagne']}/follow-ups"), [])
        self.request('POST', f"/consents/{consent['id_consentement']}/withdraw", json={})
        self.assertEqual(self.request('GET', f"/campaigns/{campaign['id_campagne']}/targets"), [])
        self.request('PATCH', f"/solicitations/{campaign['id_campagne']}/{student}", 422, json={'date_relance': date.today().isoformat()})

    def test_excel_atomic_import_export(self):
        fields = ['matricule', 'nom', 'prenom', 'email']
        invalid = workbook_bytes(fields, [[f'ETU-{date.today().year}-900001', 'Nom', 'Prenom', 'excel@example.com'], [f'ETU-{date.today().year}-900002', 'Nom', 'Prenom', 'pas-un-email']])
        result = self.request('POST', '/excel/import', files={'file': ('test.xlsx', invalid)}, params={'dry_run': False})
        self.assertEqual(result['importes'], 0)
        self.assertEqual(result['erreurs'][0]['ligne'], 3)
        self.assertEqual(self.request('GET', '/students')['total'], 0)
        valid = workbook_bytes(fields, [[f'ETU-{date.today().year}-900001', '=nom', 'Prenom', 'excel@example.com']])
        simulation = self.request('POST', '/excel/import', files={'file': ('test.xlsx', valid)})
        self.assertTrue(simulation['simulation'])
        self.assertEqual(self.request('GET', '/students')['total'], 0)
        result = self.request('POST', '/excel/import', files={'file': ('test.xlsx', valid)}, params={'dry_run': False})
        self.assertEqual(result['importes'], 1)
        response = self.client.get('/api/v1/excel/export', headers=self.headers)
        self.assertEqual(response.status_code, 200)
        workbook = load_workbook(BytesIO(response.content))
        self.assertEqual(workbook.active.max_row, 2)
        self.assertTrue(all(c.data_type != 'f' for row in workbook.active for c in row))
        workbook.close()

    def test_password_change_and_self_career(self):
        student = self.student()
        other = self.student('2')
        self.connection.execute(text('UPDATE utilisateur SET mot_de_passe_hash=:password WHERE id_etudiant=:id'), {'password': self.encoded, 'id': student['id_etudiant']})
        account = next(u for u in self.request('GET', '/users') if u['id_etudiant'] == student['id_etudiant'])
        token = self.request('POST', '/auth/token', headers={}, data={'username': account['email'], 'password': PASSWORD})
        own = {'Authorization': 'Bearer ' + token['access_token']}
        company = self.request('POST', '/companies', 201, json={'nom': 'Entreprise'})
        payload = {'id_etudiant': student['id_etudiant'], 'id_entreprise': company['id_entreprise'],
                   'poste': 'Stage', 'type_contrat': 'stage', 'date_debut': '2020-01-01'}
        experience = self.request('POST', '/experiences', 201, headers=own, json=payload)
        self.request('PATCH', f"/experiences/{experience['id_experience']}", 403,
                     headers=own, json={'id_etudiant': other['id_etudiant']})
        self.request('POST', '/auth/change-password', 400, headers=own,
                     json={'ancien_password': 'incorrect', 'nouveau_password': 'Replacement-Test-Password-12345'})
        self.request('POST', '/auth/change-password', 204, headers=own,
                     json={'ancien_password': PASSWORD, 'nouveau_password': 'Replacement-Test-Password-12345'})
        self.request('POST', '/auth/token', 401, headers={}, data={'username': account['email'], 'password': PASSWORD})
        self.request('POST', '/auth/token', headers={}, data={'username': account['email'], 'password': 'Replacement-Test-Password-12345'})

    def test_import_duplicates_and_inscription(self):
        formation = self.request('POST', '/formations', 201, json={'nom': 'Formation', 'niveau': 'Master'})
        promotion = self.request('POST', '/promotions', 201, json={'annee': 2026})
        fields = ['matricule', 'nom', 'prenom', 'email', 'id_formation', 'id_promotion', 'date_debut']
        row = [f'ETU-{date.today().year}-900003', 'Nom', 'Prenom', 'admission@example.com', formation['id_formation'], promotion['id_promotion'], '2026-09-01']
        duplicates = workbook_bytes(fields, [row, row])
        result = self.request('POST', '/excel/import', files={'file': ('test.xlsx', duplicates)}, params={'dry_run': False})
        self.assertEqual(result['importes'], 0)
        self.assertEqual(result['erreurs'][0]['ligne'], 3)
        self.assertEqual(self.request('GET', '/inscriptions')['total'], 0)
        valid = workbook_bytes(fields, [row])
        self.assertEqual(self.request('POST', '/excel/import', files={'file': ('test.xlsx', valid)}, params={'dry_run': False})['importes'], 1)
        self.assertEqual(self.request('GET', '/inscriptions')['total'], 1)

    def test_user_administration(self):
        me = self.request('GET', '/auth/me')
        self.request('PATCH', f"/users/{me['id_utilisateur']}", 409, json={'actif': False})
        reader = self.request('POST', '/users', 201, json={'nom_affichage': 'Lecteur', 'email': 'reader@example.com', 'password': PASSWORD, 'role': 'lecteur'})
        token = self.request('POST', '/auth/token', headers={}, data={'username': reader['email'], 'password': PASSWORD})
        headers = {'Authorization': 'Bearer ' + token['access_token']}
        self.request('GET', '/students', headers=headers)
        self.request('POST', '/students', 403, headers=headers, json={'matricule': 'NO', 'nom': 'N', 'prenom': 'P', 'email': 'denied@example.com'})
        self.request('GET', '/users', 403, headers=headers)
        self.request('PATCH', f"/users/{reader['id_utilisateur']}", json={'actif': False})
        self.request('GET', '/auth/me', 401, headers=headers)

    def test_registration_complete_and_catalog(self):
        formation = self.request('POST', '/formations', 201, json={'nom': 'Gestion', 'niveau': 'Master'})
        promotion = self.request('POST', '/promotions', 201, json={'annee': 2026})
        catalog = self.request('GET', '/auth/catalog', headers={})
        self.assertEqual(catalog['formations'][0]['nom'], 'Gestion')
        payload = {'profil': {'nom': 'Nom', 'prenom': 'Prenom', 'email': 'new@example.com'}, 'password': PASSWORD,
                   'id_formation': formation['id_formation'], 'id_promotion': promotion['id_promotion'],
                   'enquete': True, 'newsletter': False, 'charte_lue': True}
        self.request('POST', '/auth/register', 404, headers={}, json={**payload, 'id_promotion': 999999})
        self.assertEqual(self.request('GET', '/students')['total'], 0)
        user = self.request('POST', '/auth/register', 201, headers={}, json=payload)
        profile = self.request('GET', f"/students/{user['id_etudiant']}/profile")
        self.assertRegex(profile['etudiant']['matricule'], r'^ETU-[0-9]{4}-[0-9]{6,}$')
        self.assertEqual(len(profile['inscriptions']), 1)
        self.assertEqual({c['finalite'] for c in profile['consentements']}, {'enquete_insertion', 'lecture_charte'})

    def test_atomic_graduation_and_dashboard(self):
        student = self.student()
        sid = student['id_etudiant']
        formation = self.request('POST', '/formations', 201, json={'nom': 'Informatique', 'niveau': 'Master'})
        promotion = self.request('POST', '/promotions', 201, json={'annee': 2020})
        inscription = self.request('POST', '/inscriptions', 201, json={'id_etudiant': sid, 'id_formation': formation['id_formation'],
            'id_promotion': promotion['id_promotion'], 'date_debut': '2018-01-01'})
        diploma = self.request('POST', '/diplomas', 201, json={'id_formation': formation['id_formation'], 'intitule': 'Master'})
        payload = {'id_inscription': inscription['id_inscription'], 'id_diplome': diploma['id_diplome'], 'date_obtention': '2017-01-01'}
        self.request('POST', f'/students/{sid}/graduate', 422, json=payload)
        self.assertEqual(self.request('GET', f'/students/{sid}/profile')['diplomes'], [])
        self.assertEqual(self.request('GET', '/alumni')['total'], 0)
        payload['date_obtention'] = '2020-01-01'
        self.request('POST', f'/students/{sid}/graduate', json=payload)
        self.assertEqual(self.request('GET', '/alumni')['total'], 1)
        self.assertEqual(self.request('GET', '/inscriptions')['items'][0]['statut'], 'terminee')
        self.request('DELETE', f"/inscriptions/{inscription['id_inscription']}", 422)
        self.assertEqual(self.request('GET', '/inscriptions')['total'], 1)
        summary = self.request('GET', '/analytics/dashboard')['summary']
        self.assertEqual(summary['eligibles'], 1)
        self.assertEqual(summary['situations_connues'], 0)
        self.assertEqual(summary['situations_non_renseignees'], 1)
        self.assertEqual(summary['autres_situations_connues'], 0)
        self.assertEqual(summary['adequations_connues'], 0)
        self.assertEqual(summary['sollicitations'], 0)
        self.assertEqual(summary['reponses'], 0)
        self.assertIsNone(summary['taux_emploi'])
        company = self.request('POST', '/companies', 201, json={'nom': 'Entreprise', 'secteur': 'Tech'})
        self.request('POST', '/experiences', 201, json={'id_etudiant': sid, 'id_entreprise': company['id_entreprise'],
            'poste': 'Developpeur', 'type_contrat': 'CDI', 'date_debut': '2020-02-01', 'lie_formation': True})
        report = self.request('GET', '/analytics/dashboard', params={'id_promotion': promotion['id_promotion']})
        self.assertEqual(report['summary']['taux_emploi'], 100)
        self.assertEqual(report['summary']['emplois_adequats'], 1)
        self.assertEqual(report['summary']['adequations_connues'], 1)
        self.assertEqual(report['summary']['situations_non_renseignees'], 0)
        self.assertEqual(report['promotions'][0]['effectif'], 1)
        self.assertEqual(report['secteurs_actuels'], [{'secteur': 'Tech', 'effectif': 1}])

    def test_launch_campaign_purpose_and_idempotence(self):
        sid, _ = self.graduate()
        self.request('POST', '/consents', 201, json={'id_etudiant': sid, 'finalite': 'newsletter'})
        campaign = self.request('POST', '/campaigns', 201, json={'titre': 'Enquete', 'date_lancement': date.today().isoformat()})
        cid = campaign['id_campagne']
        self.assertEqual(self.request('POST', f'/campaigns/{cid}/launch')['creees'], 0)
        consent = self.request('POST', '/consents', 201, json={'id_etudiant': sid, 'finalite': 'enquete_insertion'})
        self.assertEqual(self.request('POST', f'/campaigns/{cid}/launch')['creees'], 1)
        self.assertEqual(self.request('POST', f'/campaigns/{cid}/launch')['creees'], 0)
        self.request('POST', f"/consents/{consent['id_consentement']}/withdraw", json={})
        self.assertEqual(self.request('GET', f'/campaigns/{cid}/targets'), [])

    def test_additive_campaign_upgrade(self):
        from app.db.upgrade_frontend import upgrade_campaigns
        self.connection.exec_driver_sql("INSERT INTO campagne (titre,date_lancement) VALUES ('Ancienne',CURRENT_DATE)")
        self.connection.exec_driver_sql('ALTER TABLE campagne DROP COLUMN finalite')
        upgrade_campaigns(self.connection)
        upgrade_campaigns(self.connection)
        self.assertEqual(self.connection.execute(text('SELECT finalite FROM campagne')).scalar_one(), 'contact_reseau')

    def test_csv_import_with_reference_names(self):
        self.request('POST', '/formations', 201, json={'nom': 'Informatique', 'niveau': 'Master'})
        self.request('POST', '/promotions', 201, json={'annee': 2026})
        content = f'matricule;nom;prenom;email;formation;promotion\nETU-{date.today().year}-900004;"Nom;compose";Prenom;csv@example.com;Informatique;2026\n'.encode('utf-8')
        result = self.request('POST', '/excel/import', files={'file': ('admis.csv', content)}, params={'dry_run': False})
        self.assertEqual(result['importes'], 1)
        self.assertEqual(self.request('GET', '/students')['items'][0]['nom'], 'Nom;compose')
        self.assertEqual(self.request('GET', '/inscriptions')['total'], 1)
        bad = content.replace(b'900004', b'900005').replace(b'csv@example.com', b'csv2@example.com').replace(b'Informatique', b'Inconnue')
        result = self.request('POST', '/excel/import', files={'file': ('admis.csv', bad)}, params={'dry_run': False})
        self.assertEqual(result['importes'], 0)
        self.assertEqual(result['erreurs'][0]['ligne'], 2)

    def test_automatic_matricules_and_import_reservation(self):
        first = self.student()
        second = self.student('2')
        self.assertRegex(first['matricule'], r'^ETU-2020-[0-9]{6,}$')
        self.assertNotEqual(first['matricule'], second['matricule'])
        self.request('PATCH', f"/students/{first['id_etudiant']}", 422, json={'matricule': 'ETU-2020-999999'})
        number = self.connection.execute(text("SELECT nextval('etudiant_matricule_seq')")).scalar_one() + 1
        reserved = f'ETU-{date.today().year}-{number:06d}'
        file = workbook_bytes(['matricule','nom','prenom','email'], [[reserved,'Reserve','Test','reserved@example.com']])
        result = self.request('POST','/excel/import', files={'file':('test.xlsx',file)}, params={'dry_run': False})
        self.assertEqual(result['importes'], 1)
        new = self.request('POST','/students',201,json={'nom':'Auto','prenom':'Test','email':'auto@example.com'})
        self.assertNotEqual(new['matricule'], reserved)
        auto_file = workbook_bytes(['nom','prenom','email'], [['Import','Auto','autoimport@example.com']])
        self.assertEqual(self.request('POST','/excel/import',files={'file':('test.xlsx',auto_file)},params={'dry_run':False})['importes'],1)

    def lifecycle_file(self):
        headers = ['matricule','nom','prenom','email','date_inscription','statut','formation','niveau','promotion',
                   'date_debut','intitule_diplome','date_obtention','date_passage_alumni']
        rows = [
            ['ETU-2020-800001','Inscrit','Test','lifecycle1@example.com','2020-01-01','inscrit','Formation fictive','Licence',2023,'2020-01-01',None,None,None],
            ['ETU-2020-800002','Diplome','Test','lifecycle2@example.com','2020-01-01','diplome','Formation fictive','Licence',2023,'2020-01-01','Licence fictive','2023-07-01',None],
            ['ETU-2020-800003','Alumni','Test','lifecycle3@example.com','2020-01-01','alumni','Formation fictive','Licence',2023,'2020-01-01','Licence fictive','2023-07-01','2023-08-01'],
        ]
        return workbook_bytes(headers,rows)

    def test_lifecycle_import_and_update_are_atomic(self):
        # Un profil deja importe garde son identifiant et son compte lors de la mise a jour.
        existing = self.request('POST','/students',201,json={'nom':'Ancien','prenom':'Test','email':'lifecycle1@example.com','date_inscription':'2020-01-01'})
        self.connection.execute(text('UPDATE utilisateur SET email=:email, mot_de_passe_hash=:password WHERE id_etudiant=:id'),
            {'email':'login-linked@example.com','password':self.encoded,'id':existing['id_etudiant']})
        content=self.lifecycle_file()
        base={'create_references':True,'update_existing':True}
        preview=self.request('POST','/excel/import',files={'file':('statuts.xlsx',content)},params=base)
        self.assertEqual(preview['prevus_mise_a_jour'],1)
        self.assertEqual(self.request('GET','/formations')['total'],0)
        result=self.request('POST','/excel/import',files={'file':('statuts.xlsx',content)},params={**base,'dry_run':False})
        self.assertEqual(result['importes'],3)
        self.assertEqual(result['mis_a_jour'],1)
        self.assertEqual(result['crees'],2)
        students=self.request('GET','/students')['items']
        self.assertEqual({s['statut'] for s in students},{'inscrit','diplome','alumni'})
        self.assertEqual(self.request('GET','/alumni')['total'],1)
        self.assertEqual(self.request('GET','/diploma-awards')['total'],2)
        self.assertEqual(self.request('GET','/students',params={'statut':'alumni'})['total'],1)
        linked=next(s for s in students if s['email']=='lifecycle1@example.com')
        self.assertEqual(linked['id_etudiant'],existing['id_etudiant'])
        self.request('POST','/auth/token',headers={},data={'username':'login-linked@example.com','password':PASSWORD})
        repeat=self.request('POST','/excel/import',files={'file':('statuts.xlsx',content)},params={**base,'dry_run':False})
        self.assertEqual(repeat['mis_a_jour'],3)
        self.assertEqual(self.request('GET','/inscriptions')['total'],3)
        report=self.request('GET','/analytics/dashboard')['summary']
        self.assertEqual((report['inscrits'],report['diplomes'],report['alumni']),(1,1,1))

    def test_import_bad_matricule_and_status_roll_back_references(self):
        content=self.lifecycle_file()
        # Creation des referentiels non autorisee par defaut.
        result=self.request('POST','/excel/import',files={'file':('test.xlsx',content)},params={'dry_run':False})
        self.assertEqual(result['importes'],0)
        self.assertEqual(self.request('GET','/formations')['total'],0)
        rows=[['ETU-2020-800000','Nom','P','valid-before-error@example.com','2020-01-01','inscrit','Ref a annuler','Licence',2023],
              ['ETU-1999-800001','Nom','P','badmat@example.com','2020-01-01','inscrit','Ref a annuler','Licence',2023],
              ['ETU-2020-800002','Nom','P','badstatus@example.com','2020-01-01','alumni','Ref a annuler','Licence',2023]]
        data=workbook_bytes(['matricule','nom','prenom','email','date_inscription','statut','formation','niveau','promotion'],rows)
        result=self.request('POST','/excel/import',files={'file':('test.xlsx',data)},params={'dry_run':False,'create_references':True})
        self.assertEqual(len(result['erreurs']),2)
        self.assertEqual(self.request('GET','/formations')['total'],0)
        self.assertEqual(self.request('GET','/students')['total'],0)

    def test_diploma_then_alumni_and_schema_upgrade(self):
        sid,_ = self.graduate()
        self.assertEqual(self.request('GET',f'/students/{sid}')['statut'],'alumni')
        self.request('PATCH',f'/students/{sid}',422,json={'statut':'diplome'})
        from app.db.upgrade_lifecycle import upgrade_lifecycle
        self.connection.exec_driver_sql('ALTER TABLE etudiant DROP CONSTRAINT ck_etudiant_statut')
        self.connection.execute(text("UPDATE etudiant SET statut='diplome' WHERE id_etudiant=:id"),{'id':sid})
        self.connection.exec_driver_sql("ALTER TABLE etudiant ADD CONSTRAINT etudiant_statut_check CHECK(statut IN ('inscrit','diplome','abandon'))")
        upgrade_lifecycle(self.connection)
        upgrade_lifecycle(self.connection)
        self.assertEqual(self.request('GET',f'/students/{sid}')['statut'],'alumni')

    def test_manual_graduation_can_stop_at_diplome(self):
        student=self.student()
        sid=student['id_etudiant']
        formation=self.request('POST','/formations',201,json={'nom':'Formation','niveau':'Licence'})
        promotion=self.request('POST','/promotions',201,json={'annee':2023})
        inscription=self.request('POST','/inscriptions',201,json={'id_etudiant':sid,'id_formation':formation['id_formation'],
            'id_promotion':promotion['id_promotion'],'date_debut':'2020-01-01'})
        diploma=self.request('POST','/diplomas',201,json={'id_formation':formation['id_formation'],'intitule':'Licence'})
        result=self.request('POST',f'/students/{sid}/graduate',json={'id_inscription':inscription['id_inscription'],
            'id_diplome':diploma['id_diplome'],'date_obtention':'2023-07-01','passage_alumni':False})
        self.assertEqual(result['statut'],'diplome')
        self.assertEqual(self.request('GET','/alumni')['total'],0)
        self.request('POST',f'/students/{sid}/alumni',201,json={'date_passage_alumni':'2023-08-01'})
        self.assertEqual(self.request('GET',f'/students/{sid}')['statut'],'alumni')

    def full_profile_file(self, without_consent=False):
        source=load_workbook(BytesIO(self.lifecycle_file()),data_only=True)
        base=list(source.active.values)
        source.close()
        extras=['poste','type_contrat','entreprise','secteur','ville','pays','experience_date_debut',
            'salaire','lie_formation','description_experience','certification','organisme_certification',
            'certification_date_obtention','certification_date_expiration','finalite','consentement_accorde','date_accord',
            'campagne','campagne_date_lancement','campagne_date_cloture','date_envoi','date_reponse','disponible_mentorat']
        rows=[]
        for i,row in enumerate(base[1:]):
            alumni=i==2
            data=['Poste fictif '+str(i),['stage','CDI','independant'][i],'Societe fictive','Conseil','Douala','Cameroun','2024-01-01',
                100000+i*100000,True,'Experience fictive','Certification fictive','Organisme fictif','2024-02-01','2028-02-01',
                'enquete_insertion' if alumni else 'newsletter',not (alumni and without_consent),None if alumni and without_consent else '2026-01-01',
                'Campagne fictive' if alumni else None,'2026-01-01' if alumni else None,'2027-01-01' if alumni else None,
                '2026-02-01' if alumni else None,'2026-02-05' if alumni else None,True if alumni else None]
            rows.append(list(row)+data)
        return workbook_bytes(list(base[0])+extras,rows)

    def test_import_full_profiles_and_reimport_without_duplicates(self):
        content=self.full_profile_file()
        params={'create_references':True}
        preview=self.request('POST','/excel/import',files={'file':('complet.xlsx',content)},params=params)
        self.assertEqual(preview['associations_prevues'],{'experiences':3,'certifications':3,'consentements':3,'sollicitations':1})
        self.assertEqual(self.request('GET','/companies')['total'],0)
        result=self.request('POST','/excel/import',files={'file':('complet.xlsx',content)},params={**params,'dry_run':False})
        self.assertEqual(result['importes'],3)
        self.assertEqual(self.request('GET','/experiences')['total'],3)
        self.assertEqual(self.request('GET','/certification-awards')['total'],3)
        self.assertEqual(len(self.request('GET','/consents')),3)
        self.assertEqual(len(self.request('GET','/solicitations')),1)
        self.assertEqual(self.request('GET','/companies')['total'],1)
        self.assertEqual(self.request('GET','/certifications')['total'],1)
        self.assertEqual(self.request('GET','/campaigns')['total'],1)
        alumni=self.request('GET','/alumni')['items'][0]
        self.assertTrue(alumni['disponible_mentorat'])
        profile=self.request('GET',f"/students/{alumni['id_etudiant']}/profile")
        self.assertEqual(profile['experiences'][0]['poste'],'Poste fictif 2')
        result=self.request('POST','/excel/import',files={'file':('complet.xlsx',content)},params={**params,'dry_run':False,'update_existing':True})
        self.assertEqual(result['mis_a_jour'],3)
        self.assertEqual(self.request('GET','/experiences')['total'],3)
        self.assertEqual(self.request('GET','/certification-awards')['total'],3)
        self.assertEqual(len(self.request('GET','/consents')),3)
        self.assertEqual(len(self.request('GET','/solicitations')),1)

    def test_full_import_cannot_contact_without_consent(self):
        result=self.request('POST','/excel/import',files={'file':('complet.xlsx',self.full_profile_file(True))},
            params={'create_references':True,'dry_run':False})
        self.assertEqual(result['importes'],0)
        self.assertEqual(result['erreurs'][0]['ligne'],4)
        for path in ['/students','/companies','/experiences','/certifications','/campaigns','/formations']:
            self.assertEqual(self.request('GET',path)['total'],0)

    def test_full_import_preserves_withdrawn_consent(self):
        content=self.full_profile_file()
        params={'create_references':True,'dry_run':False}
        self.request('POST','/excel/import',files={'file':('complet.xlsx',content)},params=params)
        consent=next(c for c in self.request('GET','/consents') if c['finalite']=='enquete_insertion')
        self.request('POST',f"/consents/{consent['id_consentement']}/withdraw",json={'date_retrait':'2026-03-01'})
        result=self.request('POST','/excel/import',files={'file':('complet.xlsx',content)},params={**params,'update_existing':True})
        self.assertEqual(result['importes'],0)
        self.assertIn('retire',result['erreurs'][0]['message'])
        current=next(c for c in self.request('GET','/consents') if c['id_consentement']==consent['id_consentement'])
        self.assertEqual(current['date_retrait'],'2026-03-01')
        self.assertEqual(self.request('GET','/experiences')['total'],3)


    def test_creation_account_enrollment_login_and_atomic_collision(self):
        formation=self.request('POST','/formations',201,json={'nom':'Licence','niveau':'L1'})
        promotion=self.request('POST','/promotions',201,json={'annee':2026})
        result=self.request('POST','/students',201,json={'nom':'Compte','prenom':'Test','email':'access@example.com',
            'id_formation':formation['id_formation'],'id_promotion':promotion['id_promotion']})
        access=result['compte']
        token=self.request('POST','/auth/token',headers={},data={'username':access['email'],'password':access['password_initial']})
        own={'Authorization':'Bearer '+token['access_token']}
        self.assertTrue(self.request('GET','/auth/me',headers=own)['changement_password_requis'])
        self.request('GET',f"/students/{result['id_etudiant']}/profile",403,headers=own)
        self.request('POST','/auth/change-password',204,headers=own,json={'ancien_password':access['password_initial'],'nouveau_password':PASSWORD})
        self.request('GET','/students',401,headers=own)
        token=self.request('POST','/auth/token',headers={},data={'username':access['email'],'password':PASSWORD})
        own={'Authorization':'Bearer '+token['access_token']}
        profile=self.request('GET',f"/students/{result['id_etudiant']}/profile",headers=own)
        self.assertEqual(len(profile['inscriptions']),1)
        self.assertEqual(self.request('GET','/students',headers=own)['total'],1)
        self.assertNotIn('compte',self.request('GET',f"/students/{result['id_etudiant']}"))
        self.request('POST','/users',201,json={'nom_affichage':'Collision','email':'collision@example.com','password':PASSWORD,'role':'lecteur'})
        self.request('POST','/students',409,json={'nom':'Collision','prenom':'Test','email':'collision@example.com'})
        self.assertEqual(self.request('GET','/students')['total'],1)

    def test_import_accounts_preview_rollback_login_and_preservation(self):
        content=self.lifecycle_file()
        base={'create_references':True}
        preview=self.request('POST','/excel/import',files={'file':('test.xlsx',content)},params=base)
        self.assertEqual(preview['comptes_prevus'],3)
        self.assertEqual(preview['acces_crees'],[])
        self.assertEqual(len(self.request('GET','/users')),1)
        result=self.request('POST','/excel/import',files={'file':('test.xlsx',content)},params={**base,'dry_run':False})
        self.assertEqual(len(result['acces_crees']),3)
        for access in result['acces_crees']:
            self.request('POST','/auth/token',headers={},data={'username':access['email'],'password':access['password_initial']})
        again=self.request('POST','/excel/import',files={'file':('test.xlsx',content)},params={**base,'dry_run':False,'update_existing':True})
        self.assertEqual(again['acces_crees'],[])
        self.assertEqual(len(self.request('GET','/users')),4)

    def test_provision_legacy_accounts_does_not_reset_existing(self):
        existing=self.student()
        legacy=self.student('legacy')
        self.connection.execute(text('DELETE FROM utilisateur WHERE id_etudiant=:id'),{'id':legacy['id_etudiant']})
        result=self.request('POST','/users/provision-students')
        self.assertEqual(result['crees'],1)
        self.assertEqual(result['acces_crees'][0]['id_etudiant'],legacy['id_etudiant'])
        self.assertEqual(self.request('POST','/users/provision-students')['crees'],0)
        for access in (existing['compte'],result['acces_crees'][0]):
            token=self.request('POST','/auth/token',headers={},data={'username':access['email'],'password':access['password_initial']})
            self.request('POST','/users/provision-students',403,headers={'Authorization':'Bearer '+token['access_token']})

    def test_mentor_campaign_excludes_unavailable_and_withdrawn(self):
        sid,_=self.graduate()
        campaign=self.request('POST','/campaigns',201,json={'titre':'Mentorat','finalite':'mentorat','date_lancement':date.today().isoformat()})
        consent=self.request('POST','/consents',201,json={'id_etudiant':sid,'finalite':'mentorat'})
        path=f"/campaigns/{campaign['id_campagne']}"
        self.assertEqual(self.request('GET',path+'/targets'),[])
        self.assertEqual(self.request('POST',path+'/launch')['creees'],0)
        self.request('POST','/solicitations',422,json={'id_etudiant':sid,'id_campagne':campaign['id_campagne']})
        network=self.request('POST','/campaigns',201,json={'titre':'Recommandation','finalite':'contact_reseau','date_lancement':date.today().isoformat()})
        self.request('POST','/consents',201,json={'id_etudiant':sid,'finalite':'contact_reseau'})
        network_path=f"/campaigns/{network['id_campagne']}"
        self.assertEqual(len(self.request('GET',network_path+'/targets')),1)
        self.assertEqual(self.request('GET',network_path+'/targets',params={'mentors_only':True}),[])
        self.assertEqual(self.request('POST',network_path+'/launch',params={'mentors_only':True})['creees'],0)
        self.request('POST','/solicitations',422,params={'mentors_only':True},json={'id_etudiant':sid,'id_campagne':network['id_campagne']})
        self.request('PATCH',f'/students/{sid}/alumni',json={'disponible_mentorat':True})
        self.assertEqual(len(self.request('GET',path+'/targets')),1)
        self.assertEqual(self.request('POST',path+'/launch')['creees'],1)
        self.assertEqual(self.request('POST',path+'/launch')['creees'],0)
        self.request('POST',f"/consents/{consent['id_consentement']}/withdraw",json={})
        self.assertEqual(self.request('GET',path+'/targets'),[])


    def invitation_account(self):
        created=self.request('POST','/students',201,json={'nom':'Invite','prenom':'Test','email':'invitation@example.com'})
        account=next(u for u in self.request('GET','/users') if u['id_etudiant']==created['id_etudiant'])
        self.mail_mock.return_value=self.mail_settings.model_copy(update={'smtp_enabled':True,'smtp_host':'smtp.example.invalid',
            'smtp_from':'ecole@example.invalid','smtp_username':'','frontend_url':'https://alumni.example.invalid'})
        return created,account

    def test_invitation_email_activation_single_use_and_restricted_login(self):
        from app.services.invitation_service import deliver_invitation
        created,account=self.invitation_account()
        with patch('app.services.invitation_service.send_message') as mail:
            with Session(bind=self.connection,join_transaction_mode='create_savepoint') as db:
                self.assertTrue(deliver_invitation(db,account['id_utilisateur']))
            body=mail.call_args.args[0].get_content()
            link=next(line for line in body.splitlines() if line.startswith('https://'))
            token=parse_qs(urlsplit(link).fragment)['invitation'][0]
            self.assertNotIn(created['compte']['password_initial'],body)
        users=self.request('GET','/users')
        account=next(u for u in users if u['id_utilisateur']==account['id_utilisateur'])
        self.assertTrue(account['invitation_envoyee'])
        self.assertNotIn('invitation_hash',account)
        self.assertNotIn('invitation_expiration',account)
        session=self.request('POST','/auth/token',headers={},data={'username':created['email'],'password':created['compte']['password_initial']})
        own={'Authorization':'Bearer '+session['access_token']}
        self.request('GET','/students',403,headers=own)
        self.request('POST','/auth/accept-invitation',400,headers={},json={'token':'x'*43,'nouveau_password':PASSWORD})
        self.request('POST','/auth/accept-invitation',422,headers={},json={'token':token,'nouveau_password':created['compte']['password_initial']})
        self.request('POST','/auth/accept-invitation',204,headers={},json={'token':token,'nouveau_password':PASSWORD})
        self.request('GET','/students',401,headers=own)
        self.request('POST','/auth/accept-invitation',400,headers={},json={'token':token,'nouveau_password':PASSWORD})
        self.request('POST','/auth/token',401,headers={},data={'username':created['email'],'password':created['compte']['password_initial']})
        signed=self.request('POST','/auth/token',headers={},data={'username':created['email'],'password':PASSWORD})
        own={'Authorization':'Bearer '+signed['access_token']}
        self.assertEqual(self.request('GET','/students',headers=own)['total'],1)
        self.request('POST',f"/users/{account['id_utilisateur']}/invite",403,headers=own)

    def test_invitation_failure_expiration_and_automatic_dispatch_after_commit(self):
        from app.services.invitation_service import deliver_invitation, invitation_digest
        from app.db.upgrade_invitations import upgrade_invitations
        import smtplib
        created,account=self.invitation_account()
        with patch('app.services.invitation_service.send_message',side_effect=smtplib.SMTPException('test')):
            with Session(bind=self.connection,join_transaction_mode='create_savepoint') as db:
                self.assertFalse(deliver_invitation(db,account['id_utilisateur']))
        self.assertTrue(next(u for u in self.request('GET','/users') if u['id_utilisateur']==account['id_utilisateur'])['invitation_erreur'])
        expired='expired-token-'+'x'*32
        self.connection.execute(text('UPDATE utilisateur SET invitation_hash=:hash, invitation_expiration=:expiry WHERE id_utilisateur=:id'),
            {'hash':invitation_digest(expired),'expiry':datetime.now(timezone.utc)-timedelta(hours=1),'id':account['id_utilisateur']})
        self.request('POST','/auth/accept-invitation',400,headers={},json={'token':expired,'nouveau_password':PASSWORD})
        with patch('app.services.invitation_service.send_invitations') as queued:
            created2=self.request('POST','/students',201,json={'nom':'Auto','prenom':'Test','email':'auto@example.com'})
            self.assertEqual(created2['invitation'],'en_cours')
            queued.assert_called_once_with([created2['id_etudiant']])
            queued.reset_mock()
            content=self.lifecycle_file()
            self.request('POST','/excel/import',files={'file':('test.xlsx',content)},params={'create_references':True})
            queued.assert_not_called()
            result=self.request('POST','/excel/import',files={'file':('test.xlsx',content)},params={'create_references':True,'dry_run':False})
            self.assertEqual(result['invitation'],'en_cours')
            queued.assert_called_once()
            self.assertEqual(len(queued.call_args.args[0]),3)
        upgrade_invitations(self.connection)
        upgrade_invitations(self.connection)


    def test_correct_student_email_syncs_login_and_invalidates_old_invitation(self):
        student=self.request('POST','/students',201,json={'nom':'Correction','prenom':'Test','email':'typo@gmail.corm'})
        sid=student['id_etudiant']
        account=next(u for u in self.request('GET','/users') if u['id_etudiant']==sid)
        self.connection.execute(text('UPDATE utilisateur SET invitation_hash=:hash, invitation_envoyee=CURRENT_TIMESTAMP WHERE id_utilisateur=:id'),
                                {'hash':'a'*64,'id':account['id_utilisateur']})
        self.request('PATCH',f'/students/{sid}',json={'email':'correct@example.com'})
        updated=next(u for u in self.request('GET','/users') if u['id_etudiant']==sid)
        self.assertEqual(updated['email'],'correct@example.com')
        self.assertIsNone(updated['invitation_envoyee'])
        self.assertIsNone(self.connection.execute(text('SELECT invitation_hash FROM utilisateur WHERE id_utilisateur=:id'),{'id':account['id_utilisateur']}).scalar())
        self.request('POST','/auth/token',headers={},data={'username':'correct@example.com','password':student['compte']['password_initial']})
        self.request('POST','/users',201,json={'nom_affichage':'Autre','email':'collision@example.com','password':PASSWORD,'role':'lecteur'})
        self.request('PATCH',f'/students/{sid}',409,json={'email':'collision@example.com'})
        self.assertEqual(self.request('GET',f'/students/{sid}')['email'],'correct@example.com')
        self.request('PATCH',f"/users/{account['id_utilisateur']}",json={'email':'separate-login@example.com'})
        self.request('PATCH',f'/students/{sid}',json={'email':'contact@example.com'})
        self.assertEqual(next(u for u in self.request('GET','/users') if u['id_etudiant']==sid)['email'],'separate-login@example.com')


    def test_academic_catalog_history_levels_and_idempotence(self):
        from app.services.academic_catalog_service import populate_catalog, LEVELS, TRACKS
        with Session(bind=self.connection,join_transaction_mode='create_savepoint') as db:
            result=populate_catalog(db,2026,10)
            db.commit()
        self.assertEqual(result['promotions_ajoutees'],11)
        self.assertEqual(result['formations_ajoutees'],len(LEVELS)*len(TRACKS))
        self.assertEqual(result['diplomes_ajoutes'],24)
        self.assertEqual(sorted(p['annee'] for p in self.request('GET','/promotions',params={'limit':200})['items']),list(range(2016,2027)))
        formations=self.request('GET','/formations',params={'limit':200})['items']
        self.assertEqual({f['niveau'] for f in formations},set(LEVELS))
        self.assertTrue(all(f['specialite'] for f in formations))
        with Session(bind=self.connection,join_transaction_mode='create_savepoint') as db:
            again=populate_catalog(db,2026,10)
            db.commit()
        self.assertEqual(again['formations_ajoutees'],0)
        self.assertEqual(again['diplomes_ajoutes'],0)
        self.assertEqual(again['promotions_ajoutees'],0)
        self.assertEqual(self.request('GET','/students')['total'],0)
        self.assertEqual(len(self.request('GET','/users')),1)

    def test_promotion_correction_preserves_enrollment_ids_and_checks_conflicts(self):
        from app.services.academic_catalog_service import merge_promotion
        student=self.student()
        formation=self.request('POST','/formations',201,json={'nom':'Formation existante','niveau':'Licence'})
        source=self.request('POST','/promotions',201,json={'annee':2029})
        target=self.request('POST','/promotions',201,json={'annee':2026})
        enrollment=self.request('POST','/inscriptions',201,json={'id_etudiant':student['id_etudiant'],
            'id_formation':formation['id_formation'],'id_promotion':source['id_promotion'],'date_debut':'2026-09-01'})
        with Session(bind=self.connection,join_transaction_mode='create_savepoint') as db:
            self.assertEqual(merge_promotion(db,2029,2026),1)
            db.commit()
        saved=self.request('GET',f"/inscriptions/{enrollment['id_inscription']}")
        self.assertEqual(saved['id_promotion'],target['id_promotion'])
        self.assertEqual(saved['id_etudiant'],student['id_etudiant'])
        source=self.request('POST','/promotions',201,json={'annee':2029})
        self.request('POST','/inscriptions',201,json={'id_etudiant':student['id_etudiant'],
            'id_formation':formation['id_formation'],'id_promotion':source['id_promotion'],'date_debut':'2026-09-01'})
        with self.assertRaises(ValueError):
            with Session(bind=self.connection,join_transaction_mode='create_savepoint') as db:
                merge_promotion(db,2029,2026)
        self.assertEqual(self.request('GET','/inscriptions')['total'],2)
        self.assertEqual(self.request('GET','/promotions')['total'],2)


    def test_dashboard_stage_and_unknown_are_not_unemployment(self):
        sid,_=self.graduate()
        company=self.request('POST','/companies',201,json={'nom':'Stage'})
        self.request('POST','/experiences',201,json={'id_etudiant':sid,'id_entreprise':company['id_entreprise'],
            'poste':'Stagiaire','type_contrat':'stage','date_debut':'2020-02-01'})
        summary=self.request('GET','/analytics/dashboard')['summary']
        self.assertEqual(summary['eligibles'],1)
        self.assertEqual(summary['situations_connues'],1)
        self.assertEqual(summary['emplois'],0)
        self.assertEqual(summary['autres_situations_connues'],1)
        self.assertEqual(summary['situations_non_renseignees'],0)
        self.assertEqual(summary['taux_emploi'],0)
        self.assertIsNone(summary['taux_adequation'])
        past=self.request('GET','/analytics/dashboard',params={'date_reference':'2019-01-01'})['summary']
        self.assertEqual(past['eligibles'],0)
        self.assertIsNone(past['taux_emploi'])


if __name__ == '__main__':
    unittest.main()
