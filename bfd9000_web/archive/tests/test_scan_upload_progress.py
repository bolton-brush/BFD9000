"""Create Record loads the blocking upload dialog and shared request helper."""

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
class ScanUploadProgressTests(SimpleTestCase):
    def test_upload_dialog_and_helper_are_wired_to_all_upload_routes(self) -> None:
        rendered: str = render_to_string(
            "archive/scan.dj.html", request=RequestFactory().get("/")
        )
        self.assertIn('id="upload-progress-modal"', rendered)
        self.assertIn('aria-labelledby="upload-progress-title"', rendered)
        self.assertIn('id="upload-progress-bar"', rendered)
        self.assertIn('archive/js/upload-progress.js', rendered)
        self.assertIsNotNone(finders.find("archive/js/upload-progress.js"))
        self.assertIn('window.BFDUploadProgress.uploadWithProgress(', rendered)
        self.assertEqual(rendered.count("await uploadFile("), 3)
        dialog: str = rendered.split('id="upload-progress-modal"', 1)[1].split('</dialog>', 1)[0]
        self.assertNotIn('<button', dialog)
        self.assertNotIn('method="dialog"', dialog)
        self.assertNotIn('modal-backdrop', dialog)
