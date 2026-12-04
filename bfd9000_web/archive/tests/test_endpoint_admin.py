"""Exercise endpoint credential entry through Django admin."""

from __future__ import annotations

import os
import subprocess  # noqa: S404
import sys
from typing import override

from BFD9000.conf import AuthUser
from cryptography.fernet import Fernet
from django.test import SimpleTestCase, override_settings
from django.urls import reverse

from archive.models import Endpoint

from .base import CleanupTestCase

_KEY = Fernet.generate_key().decode()
_SAMPLE = "synthetic-endpoint-value"


class EndpointCredentialSettingsTests(SimpleTestCase):
    """Check the settings loaded by a fresh Python process."""

    def test_application_loads_key_from_environment(self) -> None:
        """Load the encryption key without replacing Django's settings in the test."""
        result = subprocess.run(
            [
                sys.executable,
                "-c",
                "from django.conf import settings; import os; "
                "assert settings.ENDPOINT_CREDENTIALS_KEY == "
                "os.environ['ENDPOINT_CREDENTIALS_KEY']",
            ],
            env={**os.environ, "ENDPOINT_CREDENTIALS_KEY": _KEY},
            capture_output=True,
            text=True,
            check=False,
            timeout=30,
        )
        self.assertEqual(result.returncode, 0, result.stderr)


@override_settings(
    ENDPOINT_CREDENTIALS_KEY=_KEY,
    STORAGES={
        "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
        "staticfiles": {
            "BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"
        },
    },
)
class EndpointAdminTests(CleanupTestCase):
    """Verify credential storage and rendering through real admin requests."""

    @override
    def setUp(self) -> None:
        """Sign in to Django admin as a superuser."""
        self.client.force_login(
            AuthUser.objects.create_superuser(username="endpoint-admin")
        )

    def test_add_and_replace_credentials_without_displaying_them(self) -> None:
        """Verify that add and change store decryptable ciphertext."""
        add_url = reverse("admin:archive_endpoint_add")
        self.assertEqual(
            self.client.post(
                add_url, self._data(f'{{"token": "{_SAMPLE}"}}')
            ).status_code,
            302,
        )
        endpoint = Endpoint.objects.get(name="Fixture endpoint")
        self.assertEqual(endpoint.get_credentials(), {"token": _SAMPLE})
        original = endpoint.credentials_encrypted
        self.assertNotIn(_SAMPLE, original)
        change_url = reverse("admin:archive_endpoint_change", args=[endpoint.pk])
        page = self.client.get(change_url)
        self.assertNotContains(page, original)
        self.assertNotContains(page, _SAMPLE)
        self.assertNotContains(page, 'name="credentials_encrypted"')
        self.assertEqual(
            self.client.post(
                change_url, self._data('{"replacement": true}')
            ).status_code,
            302,
        )
        endpoint.refresh_from_db()
        self.assertNotEqual(endpoint.credentials_encrypted, original)
        self.assertEqual(endpoint.get_credentials(), {"replacement": True})

    def test_blank_credentials_on_add_and_edit(self) -> None:
        """Allow blank entry without a key and preserve any stored value."""
        with override_settings(ENDPOINT_CREDENTIALS_KEY=""):
            reply = self.client.post(
                reverse("admin:archive_endpoint_add"), self._data("")
            )
        self.assertEqual(reply.status_code, 302)
        endpoint = Endpoint.objects.get(name="Fixture endpoint")
        self.assertEqual(endpoint.credentials_encrypted, "")
        endpoint.set_credentials({"token": _SAMPLE})
        endpoint.save(update_fields=["credentials_encrypted"])
        original = endpoint.credentials_encrypted
        change_url = reverse("admin:archive_endpoint_change", args=[endpoint.pk])
        with override_settings(ENDPOINT_CREDENTIALS_KEY=""):
            reply = self.client.post(change_url, self._data("  "))
        self.assertEqual(reply.status_code, 302)
        endpoint.refresh_from_db()
        self.assertEqual(endpoint.credentials_encrypted, original)

    def test_invalid_credentials_do_not_save_or_echo(self) -> None:
        """Reject malformed JSON and JSON values other than objects."""
        for submitted in (f'{{"token": "{_SAMPLE}"', f'["{_SAMPLE}"]', "null"):
            with self.subTest(submitted=submitted):
                page = self.client.post(
                    reverse("admin:archive_endpoint_add"), self._data(submitted)
                )
                self.assertContains(page, "Enter credentials as a JSON object.")
                self.assertNotContains(page, _SAMPLE)
                self.assertFalse(Endpoint.objects.exists())

    def test_unavailable_key_rejects_all_changes_without_echoing_credentials(
        self,
    ) -> None:
        """Leave the endpoint unchanged when encryption is unavailable."""
        endpoint = Endpoint.objects.create(
            name="Original", connection_type=Endpoint.ConnectionType.FILE
        )
        endpoint.set_credentials({"token": "previous"})
        endpoint.save(update_fields=["credentials_encrypted"])
        original = endpoint.credentials_encrypted
        change_url = reverse("admin:archive_endpoint_change", args=[endpoint.pk])
        for key in ("", "not-a-fernet-key"):
            with (
                self.subTest(configured=bool(key)),
                override_settings(ENDPOINT_CREDENTIALS_KEY=key),
            ):
                page = self.client.post(
                    change_url, self._data(f'{{"token": "{_SAMPLE}"}}')
                )
                self.assertContains(page, "Credential encryption is unavailable.")
                self.assertNotContains(page, original)
                self.assertNotContains(page, _SAMPLE)
                endpoint.refresh_from_db()
                self.assertEqual(endpoint.name, "Original")
                self.assertEqual(endpoint.credentials_encrypted, original)

    def test_valid_credentials_are_not_echoed_when_other_fields_fail_validation(
        self,
    ) -> None:
        """Keep the input blank even when a different field blocks the save."""
        data = self._data(f'{{"token": "{_SAMPLE}"}}')
        data["name"] = ""
        page = self.client.post(reverse("admin:archive_endpoint_add"), data)
        self.assertContains(page, "This field is required.")
        self.assertNotContains(page, _SAMPLE)
        self.assertFalse(Endpoint.objects.exists())

    @staticmethod
    def _data(credentials: str) -> dict[str, str]:
        return {
            "name": "Fixture endpoint",
            "connection_type": Endpoint.ConnectionType.FILE,
            "status": Endpoint.Status.ACTIVE,
            "credentials_json": credentials,
        }
