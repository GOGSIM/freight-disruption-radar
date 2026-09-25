from __future__ import annotations

import os
import unittest
from unittest.mock import patch

from backend.app import settings


class DatabaseSettingsTests(unittest.TestCase):
    def test_psycopg_url_converts_sqlalchemy_driver_scheme(self) -> None:
        with patch.dict(settings._DOTENV, {}, clear=True), patch.dict(
            os.environ, {"DATABASE_URL": "postgresql+psycopg://user:pass@localhost:5432/freight"}, clear=True
        ):
            self.assertEqual(
                settings.psycopg_database_url(),
                "postgresql://user:pass@localhost:5432/freight",
            )

    def test_remote_database_url_defaults_to_ssl_require(self) -> None:
        with patch.dict(settings._DOTENV, {}, clear=True), patch.dict(
            os.environ, {"DATABASE_URL": "postgresql://user:pass@pooler.supabase.com:6543/postgres"}, clear=True
        ):
            self.assertEqual(
                settings.psycopg_database_url(),
                "postgresql://user:pass@pooler.supabase.com:6543/postgres?sslmode=require",
            )

    def test_alembic_url_uses_local_compose_default_without_database_url(self) -> None:
        with patch.dict(settings._DOTENV, {}, clear=True), patch.dict(os.environ, {}, clear=True):
            self.assertEqual(
                settings.sqlalchemy_database_url(),
                "postgresql+psycopg://freight:change_me@localhost:5432/freight",
            )

    def test_local_compose_url_escapes_special_password_characters(self) -> None:
        with patch.dict(
            settings._DOTENV,
            {"POSTGRES_USER": "freight", "POSTGRES_PASSWORD": "p@ss:word", "POSTGRES_DB": "freight"},
            clear=True,
        ), patch.dict(os.environ, {}, clear=True):
            self.assertEqual(
                settings.local_compose_database_url(),
                "postgresql+psycopg://freight:p%40ss%3Aword@localhost:5432/freight",
            )


if __name__ == "__main__":
    unittest.main()
