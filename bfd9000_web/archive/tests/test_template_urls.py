"""Check URL substitutions in the archive's rendered JavaScript."""

from __future__ import annotations

import re
from typing import TYPE_CHECKING

from django.template.loader import render_to_string
from django.test import RequestFactory, SimpleTestCase, override_settings
from django.urls import get_script_prefix, reverse, set_script_prefix

if TYPE_CHECKING:
    from django.http import HttpRequest

URL_REPLACEMENT: re.Pattern[str] = re.compile(
    r""""(?P<url>/[^"\n]+)"\.replace\(\s*'(?P<needle>[^']+)'\s*,\s*"""
    r"""(?P<replacement>`[^`]+`|[\w.]+)\s*\)"""
)

TEMPLATE_ROUTES: dict[str, dict[str, int]] = {
    "physical_records": {"archive:subject_detail": 1},
    "record_detail": {
        "archive:api:digitalrecord-detail": 1,
        "archive:api:digitalrecord-image": 1,
        "archive:api:digitalrecord-thumbnail": 1,
    },
    "records": {"archive:record_detail": 1},
    "scan": {
        "archive:api:encounter-detail": 1,
        "archive:api:subject-physical-records-list": 1,
        "archive:api:encounter-records-list": 1,
        "archive:record_detail": 1,
    },
    "subject_detail": {"archive:api:subject-detail": 1},
    "subjects": {"archive:subject_detail": 1},
}


def _substitute_url(call: re.Match[str], object_id: int) -> str:
    """Apply the rendered string replacement with a sample numeric ID.

    Returns:
        The URL after the first matching substring is replaced.

    """
    # Model JavaScript's first-match replacement for these two operand forms.
    replacement: str = call["replacement"]
    value: str = str(object_id)
    if replacement.startswith("`"):
        value = re.sub(r"\$\{[\w.]+\}", value, replacement[1:-1])
    return call["url"].replace(call["needle"], value, 1)


@override_settings(
    STORAGES={
        "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
        "staticfiles": {
            "BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"
        },
    }
)
class TemplateUrlTests(SimpleTestCase):
    """Check that dynamic archive URLs keep Django's deployment prefix."""

    def test_numeric_id_substitution_preserves_script_prefix(self) -> None:
        """Substituting the ID should produce the URL Django reverses for that ID."""
        self.addCleanup(set_script_prefix, get_script_prefix())
        object_id: int = 42
        factory: RequestFactory = RequestFactory()
        for prefix in ("/", "/bfd9000/"):
            set_script_prefix(prefix)
            request: HttpRequest = factory.get(prefix)
            for page, routes in TEMPLATE_ROUTES.items():
                rendered: str = render_to_string(
                    f"archive/{page}.dj.html", request=request
                )
                for route, expected_count in routes.items():
                    with self.subTest(prefix=prefix, page=page, route=route):
                        placeholder_url: str = reverse(route, args=[0])
                        calls: list[re.Match[str]] = [
                            call
                            for call in URL_REPLACEMENT.finditer(rendered)
                            if call["url"] == placeholder_url
                        ]
                        self.assertEqual(len(calls), expected_count)
                        expected_url: str = reverse(route, args=[object_id])
                        for call in calls:
                            self.assertEqual(
                                _substitute_url(call, object_id), expected_url
                            )
