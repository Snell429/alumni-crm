"""Tests PostgreSQL isoles : aucun changement conserve dans la base.

Lancer depuis backend : python -m unittest discover -s tests -v
"""

from pathlib import Path
import unittest
from uuid import uuid4

from sqlalchemy import inspect, text
from sqlalchemy.exc import DBAPIError

from app.db.base import Base
from app.db.init_db import install_diploma_trigger
from app.db.session import engine


class SchemaV2Tests(unittest.TestCase):
    def setUp(self):
        self.connection = engine.connect()
        self.addCleanup(self.connection.close)
        self.transaction = self.connection.begin()
        self.addCleanup(self.transaction.rollback)
        self.schema = "test_models_" + uuid4().hex
        self.connection.exec_driver_sql('CREATE SCHEMA "' + self.schema + '"')
        self.connection.exec_driver_sql('SET LOCAL search_path TO "' + self.schema + '"')
        Base.metadata.create_all(self.connection)
        install_diploma_trigger(self.connection)

    def execute(self, sql):
        return self.connection.execute(text(sql))

    def rejected(self, sql):
        with self.assertRaises(DBAPIError):
            with self.connection.begin_nested():
                self.execute(sql)

    def student(self):
        return self.execute(
            "INSERT INTO etudiant (matricule, nom, prenom, email, date_inscription) "
            "VALUES ('TEST', 'Nom', 'Prenom', 'Test@example.invalid', CURRENT_DATE) "
            "RETURNING id_etudiant"
        ).scalar_one()

    def test_models_match_supplied_sql(self):
        reference = "test_reference_" + uuid4().hex
        self.connection.exec_driver_sql('CREATE SCHEMA "' + reference + '"')
        self.connection.exec_driver_sql('SET LOCAL search_path TO "' + reference + '"')
        source = Path("app/db/schema_v2.sql").read_text(encoding="utf-8")
        # Sans parametres : les % de RAISE EXCEPTION restent des caracteres SQL.
        with self.connection.connection.driver_connection.cursor() as cursor:
            cursor.execute(source)
        inspector = inspect(self.connection)
        expected = set(inspector.get_table_names(schema=reference))
        self.assertEqual(len(expected), 15)
        self.assertEqual(set(inspector.get_table_names(schema=self.schema)), expected)
        for table in sorted(expected):
            with self.subTest(table=table):
                def columns(schema):
                    return [
                        (c['name'], str(c['type']), c['nullable'], c['default'], c.get('identity'))
                        for c in inspector.get_columns(table, schema=schema)
                    ]
                self.assertEqual(columns(self.schema), columns(reference))
                def definitions(schema):
                    constraints = self.connection.execute(text(
                        "SELECT pg_get_constraintdef(c.oid) FROM pg_constraint c "
                        "JOIN pg_class t ON t.oid = c.conrelid "
                        "JOIN pg_namespace n ON n.oid = t.relnamespace "
                        "WHERE n.nspname = :schema AND t.relname = :table"
                    ), {"schema": schema, "table": table}).scalars()
                    return sorted(d.replace(self.schema + '.', '').replace(reference + '.', '') for d in constraints)
                self.assertEqual(definitions(self.schema), definitions(reference))
                def indexes(schema):
                    rows = self.connection.execute(text(
                        "SELECT indexname, indexdef FROM pg_indexes "
                        "WHERE schemaname = :schema AND tablename = :table"
                    ), {"schema": schema, "table": table})
                    return sorted((n, d.replace(schema + '.', '')) for n, d in rows)
                self.assertEqual(indexes(self.schema), indexes(reference))

    def test_defaults_identity_email_and_role(self):
        student = self.student()
        self.assertEqual(self.execute('SELECT statut FROM etudiant').scalar_one(), 'inscrit')
        self.rejected("INSERT INTO etudiant (matricule, nom, prenom, email, date_inscription) VALUES ('T2','N','P','test@EXAMPLE.invalid',CURRENT_DATE)")
        self.rejected("INSERT INTO etudiant (id_etudiant,matricule,nom,prenom,email,date_inscription) VALUES (999,'T3','N','P','other@example.invalid',CURRENT_DATE)")
        self.rejected("INSERT INTO utilisateur (nom_affichage,email,mot_de_passe_hash,role) VALUES ('Test','user@example.invalid','dummy','alumni')")
        self.execute(f"INSERT INTO alumni (id_etudiant,date_passage_alumni) VALUES ({student},CURRENT_DATE)")
        self.assertEqual(self.execute('SELECT disponible_mentorat, accueille_stagiaires FROM alumni').one(), (False, False))
        self.execute(f"DELETE FROM etudiant WHERE id_etudiant={student}")
        self.assertEqual(self.execute('SELECT count(*) FROM alumni').scalar_one(), 0)

    def test_consent_and_dates(self):
        student = self.student()
        self.execute(f"INSERT INTO consentement (id_etudiant,finalite,date_accord) VALUES ({student},'contact',CURRENT_DATE)")
        self.rejected(f"INSERT INTO consentement (id_etudiant,finalite,date_accord) VALUES ({student},'contact',CURRENT_DATE)")
        self.execute('UPDATE consentement SET date_retrait=CURRENT_DATE')
        self.execute(f"INSERT INTO consentement (id_etudiant,finalite,date_accord) VALUES ({student},'contact',CURRENT_DATE)")
        self.rejected("INSERT INTO campagne (titre,date_lancement,date_cloture) VALUES ('Test','2026-02-02','2026-02-01')")
        self.rejected('INSERT INTO promotion (annee) VALUES (1800)')

    def test_diploma_trigger(self):
        student = self.student()
        formation = self.execute("INSERT INTO formation (nom,niveau) VALUES ('Formation','Master') RETURNING id_formation").scalar_one()
        diploma = self.execute(f"INSERT INTO diplome (id_formation,intitule) VALUES ({formation},'Diplome') RETURNING id_diplome").scalar_one()
        award = f"INSERT INTO obtention_diplome (id_etudiant,id_diplome,date_obtention) VALUES ({student},{diploma},CURRENT_DATE)"
        self.rejected(award)
        promotion = self.execute('INSERT INTO promotion (annee) VALUES (2026) RETURNING id_promotion').scalar_one()
        self.execute(f"INSERT INTO inscription (id_etudiant,id_formation,id_promotion,date_debut) VALUES ({student},{formation},{promotion},CURRENT_DATE)")
        self.execute(award)
        self.assertEqual(self.execute('SELECT count(*) FROM obtention_diplome').scalar_one(), 1)

    def test_migration_refuses_existing_data(self):
        from scripts.migrate_schema_v2 import OLD_TABLES, migrate

        legacy = "test_legacy_" + uuid4().hex
        self.connection.exec_driver_sql('CREATE SCHEMA "' + legacy + '"')
        self.connection.exec_driver_sql('SET LOCAL search_path TO "' + legacy + '"')
        for table in sorted(OLD_TABLES):
            self.connection.exec_driver_sql('CREATE TABLE "' + table + '" (id integer)')
        self.execute('INSERT INTO etudiant (id) VALUES (42)')
        with self.assertRaisesRegex(RuntimeError, 'contient des donnees'):
            migrate(self.connection)
        self.assertEqual(set(inspect(self.connection).get_table_names(schema=legacy)), OLD_TABLES)
        self.assertEqual(self.execute('SELECT id FROM etudiant').scalar_one(), 42)


if __name__ == '__main__':
    unittest.main()
