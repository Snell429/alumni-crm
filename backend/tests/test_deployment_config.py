from unittest import TestCase
from unittest.mock import patch

from pydantic import ValidationError

from app.core.config import Settings


class DeploymentConfigTests(TestCase):
    def settings(self, **values):
        with patch.dict('os.environ', {}, clear=True):
            return Settings(_env_file=None, **values)

    def test_managed_postgres_url_keeps_tls_and_special_characters(self):
        settings = self.settings(DATABASE_URL='postgresql://demo:fake%40pass@db.example.invalid/catalogue?sslmode=require', vercel=True)
        url = settings.database_url
        self.assertEqual(url.drivername, 'postgresql+psycopg')
        self.assertEqual(url.password, 'fake@pass')
        self.assertEqual(url.query['sslmode'], 'require')
        self.assertTrue(settings.vercel)

    def test_local_fields_still_work_and_url_has_priority(self):
        local = self.settings(postgres_password='local-test-only', postgres_port=5433)
        self.assertEqual(local.database_url.port, 5433)
        self.assertTrue(local.auto_create_tables)
        remote = self.settings(postgres_password='local-test-only', DATABASE_URL='postgres://demo:fake@db.example.invalid/cloud')
        self.assertEqual(remote.database_url.host, 'db.example.invalid')
        self.assertEqual(remote.database_url.database, 'cloud')

    def test_missing_or_invalid_database_does_not_expose_secret(self):
        with self.assertRaises(ValidationError):
            self.settings()
        with self.assertRaises(ValidationError) as error:
            self.settings(DATABASE_URL='invalid-test-secret-value')
        self.assertNotIn('invalid-test-secret-value', str(error.exception))
        with self.assertRaises(ValidationError):
            self.settings(DATABASE_URL='sqlite:///example.db')

    def test_explicit_cors_origins_and_frontend_url(self):
        settings = self.settings(postgres_password='test-only', frontend_url='https://alumni.example.invalid/',
                                 cors_origins=['https://other.example.invalid'])
        self.assertEqual(settings.allowed_origins, ['https://other.example.invalid', 'https://alumni.example.invalid'])
        for origin in ('*', 'https://*.vercel.app', 'https://user:pass@example.invalid', 'https://example.invalid/path'):
            with self.subTest(origin=origin):
                with self.assertRaises(ValidationError):
                    self.settings(postgres_password='test-only', cors_origins=[origin])
