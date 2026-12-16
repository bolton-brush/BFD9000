"""Check that Create Record decodes TIFF previews in the browser (#130)."""

from __future__ import annotations

from pathlib import Path

from django.conf import settings
from django.contrib.staticfiles import finders
from django.template.loader import render_to_string
from django.test import RequestFactory, SimpleTestCase, override_settings


@override_settings(
    STORAGES={
        "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
        "staticfiles": {
            "BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"
        },
    }
)
class BrowserTiffPreviewTests(SimpleTestCase):
    """The page loads the decoder and keeps the server preview as a fallback."""

    def test_create_record_loads_the_browser_tiff_decoder(self) -> None:
        """The decoder script is included and resolves to a static file."""
        rendered: str = render_to_string(
            "archive/scan.dj.html", request=RequestFactory().get("/")
        )
        script_url: str = f"{settings.STATIC_URL}archive/js/tiff-preview.js"
        self.assertIn(f'<script src="{script_url}"></script>', rendered)
        self.assertIsNotNone(finders.find("archive/js/tiff-preview.js"))

    def test_tiff_preview_tries_the_browser_before_the_server(self) -> None:
        """A TIFF preview uses the browser decoder and falls back to the server."""
        rendered: str = render_to_string(
            "archive/scan.dj.html", request=RequestFactory().get("/")
        )
        self.assertIn("BFDTiffPreview.tiffFileToPreviewPng(file)", rendered)
        self.assertIn("instanceof window.BFDTiffPreview.UnsupportedTiffError", rendered)
        self.assertIn("await convertTiffToPng(file)", rendered)
        self.assertIn("const resized = await tiffToPreview(file);", rendered)

    def test_decoder_has_node_tests(self) -> None:
        """The decoder's unit tests live next to the Python tests."""
        tests: Path = Path(__file__).parent / "js" / "tiff-preview.test.js"
        self.assertTrue(tests.is_file())
