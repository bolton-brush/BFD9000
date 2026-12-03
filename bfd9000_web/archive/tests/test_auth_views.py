"""Tests for project auth endpoints."""
# pyright: reportUnknownMemberType=false, reportAttributeAccessIssue=false
# ruff: noqa: S106

from __future__ import annotations

from BFD9000.conf import AuthUser
from django.test import TestCase, override_settings
from django.urls import reverse


@override_settings(
    STORAGES={
        "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
        "staticfiles": {
            "BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"
        },
    }
)
class AuthViewTests(TestCase):
    """Validate login/logout view behavior."""

    def test_logout_get_redirects_without_error(self) -> None:
        """Test logging out redirects without erroring"""
        user = AuthUser.objects.create_user(
            username="testuser", password="testpassword"
        )
        self.client.force_login(user)

        response = self.client.get(reverse("logout"))
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url, reverse("login"))
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_logout_post_logs_user_out(self) -> None:
        """Test logging out redirects without erroring"""
        user = AuthUser.objects.create_user(
            username="testuser", password="testpassword"
        )
        self.client.force_login(user)

        response = self.client.post(reverse("logout"))
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url, reverse("login"))
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_local_login_page_renders(self) -> None:
        """Test the local login page loads (#113)"""
        response = self.client.get(reverse("login_local"))
        self.assertEqual(response.status_code, 200)

    def test_local_login_failure_lists_form_errors(self) -> None:
        """Test a failed local login renders the form error list (#113)"""
        response = self.client.post(
            reverse("login_local"), {"username": "nobody", "password": "wrong"}
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Please enter a correct username and password")
        self.assertNotIn("_auth_user_id", self.client.session)
