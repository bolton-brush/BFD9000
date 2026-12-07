"""Check Django template syntax and rendered search guidance."""

from __future__ import annotations

from pathlib import Path
from site import getsitepackages

from BFD9000.conf import AuthUser
from BFD9000.settings import BASE_DIR
from django.apps import apps
from django.template import engines
from django.template.backends.django import DjangoTemplates
from django.test import SimpleTestCase, TestCase, override_settings
from django.urls import reverse


def _project_template_dirs(backend: DjangoTemplates) -> set[Path]:
    """Find configured project template roots from settings and installed apps.

    Returns:
        Project-local template roots from Django's settings and installed apps.

    """
    # Exclude site-packages even if the virtual environment is inside the project.
    package_dirs: tuple[Path, ...] = tuple(
        Path(directory).resolve() for directory in getsitepackages()
    )
    candidates: set[Path] = {Path(directory) for directory in backend.dirs}
    candidates.update(
        Path(app.path) / backend.app_dirname for app in apps.get_app_configs()
    )
    return {
        directory
        for path in candidates
        if (directory := path.resolve()).is_relative_to(BASE_DIR)
        and not any(
            directory.is_relative_to(package_dir) for package_dir in package_dirs
        )
    }


class ProjectTemplateTests(SimpleTestCase):
    """Compile project templates through the configured Django backend."""

    def test_project_templates_compile(self) -> None:
        """Find invalid templates even when no view renders them during tests."""
        backend = engines["django"]
        if not isinstance(backend, DjangoTemplates):
            self.fail("Expected the 'django' backend to use DjangoTemplates.")

        found_template: bool = False
        for root in sorted(_project_template_dirs(backend)):
            # Include every file: Django does not require a filename extension.
            for path in sorted(root.rglob("*")):
                if not path.is_file():
                    continue
                found_template = True
                name: str = path.relative_to(root).as_posix()
                with self.subTest(path=path.relative_to(BASE_DIR).as_posix()):
                    template = backend.get_template(name)
                    # Reject a match from another root that would hide this file.
                    self.assertEqual(
                        Path(template.origin.name).resolve(),
                        path.resolve(),
                        f"Django loaded a different file for {name!r}.",
                    )

        self.assertTrue(found_template, "No project Django templates were found.")


@override_settings(
    STORAGES={
        "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
        "staticfiles": {
            "BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"
        },
    },
)
class RecordSearchTemplateTests(TestCase):
    """Check search guidance on the digital and physical record lists."""

    def test_record_search_describes_identifier_prefix(self) -> None:
        """The search input and its tooltip both describe prefix matching."""
        self.client.force_login(AuthUser.objects.create_user(username="reader"))
        for route in ("archive:physical_records", "archive:records"):
            with self.subTest(route=route):
                reply = self.client.get(reverse(route))
                self.assertEqual(reply.status_code, 200)
                page = reply.content.decode()
                self.assertIn('placeholder="Search by record identifier prefix"', page)
                self.assertIn("Search matches the start of record identifiers", page)
                self.assertIn("attachSearchTooltip();", page)
