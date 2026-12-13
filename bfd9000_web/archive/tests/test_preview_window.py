"""Verify display-window computation, upload persistence and source preservation."""

from __future__ import annotations

from datetime import date
from io import BytesIO
from tempfile import TemporaryDirectory
from unittest.mock import patch

from PIL import Image
from django.test import SimpleTestCase, TestCase
from django.core.files.uploadedfile import SimpleUploadedFile
from rest_framework.exceptions import ValidationError

from archive.media_utils import convert_tiff_preview, convert_tiff_to_png_bytes
from archive.constants import SYSTEM_RECORD_TYPE, SYSTEM_MODALITY
from archive.models import Collection, Subject, Encounter, Coding, DigitalRecord
from archive.serializers import DigitalRecordUploadSerializer

from archive.preview_window import compute_window


class PreviewWindowTests(SimpleTestCase):
    def test_tiff_preview_stretches_full_depth_before_conversion(self) -> None:
        image = Image.frombytes("I;16", (2, 1), b"\x10\x27\x20\x4e")
        upload = BytesIO()
        image.save(upload, format="TIFF")
        upload.seek(0)
        preview = Image.open(BytesIO(convert_tiff_to_png_bytes(upload)))
        self.assertEqual(preview.mode, "L")
        self.assertEqual(list(preview.getdata()), [0, 255])

    def test_window_fields_accept_only_complete_ordered_pairs(self) -> None:
        serializer = DigitalRecordUploadSerializer()
        for data in (
            {"window_low": 1},
            {"window_high": 2},
            {"window_low": 2, "window_high": 1},
        ):
            with self.assertRaises(ValidationError):
                serializer.validate(data)
        self.assertEqual(
            serializer.validate({"window_low": 1, "window_high": 2}),
            {"window_low": 1, "window_high": 2},
        )

    def test_white_is_zero_uses_original_sample_window(self) -> None:
        image = Image.frombytes("I;16", (2, 1), b"\x10\x27\x20\x4e")
        upload = BytesIO()
        image.save(upload, format="TIFF", tiffinfo={262: 0})
        upload.seek(0)
        png, window = convert_tiff_preview(upload)
        self.assertEqual(window, (10100, 19900))
        self.assertEqual(list(Image.open(BytesIO(png)).getdata()), [255, 0])

    def test_rejects_nonfinite_window_limits(self) -> None:
        serializer = DigitalRecordUploadSerializer()
        for field in ("window_low", "window_high"):
            value = serializer.fields[field].run_validation("nan")
            with self.assertRaises(ValidationError):
                serializer.validate({"window_low": 1, "window_high": 2, field: value})

    def test_excludes_either_polarity_of_border_surround(self) -> None:
        for surround in (0, 65535):
            samples = [surround] * 144
            for y in range(1, 11):
                for x in range(1, 11):
                    samples[y * 12 + x] = 10000 + ((y - 1) * 10 + x - 1) * 100
            self.assertEqual(compute_window(samples, 12, 12), (10099, 19801))


class WindowUploadTests(TestCase):
    def test_upload_persists_window_and_does_not_change_source(self) -> None:
        collection = Collection.objects.create(
            short_name="WINDOW", full_name="Window tests"
        )

        subject = Subject.objects.create(
            collection=collection, birth_date=date(2000, 1, 1)
        )
        encounter = Encounter.objects.create(
            subject=subject,
            actual_period_start=date(2010, 1, 1),
            procedure_code=Coding.objects.create(system="urn:test", code="visit"),
        )
        record_type = Coding.objects.create(
            system=SYSTEM_RECORD_TYPE, code="WINDOW", display="Test film"
        )
        modality = Coding.objects.create(
            system=SYSTEM_MODALITY, code="WINDOW", display="Test modality"
        )
        image = Image.frombytes("I;16", (2, 1), b"\x10\x27\x20\x4e")
        source = BytesIO()
        image.save(source, format="TIFF")
        original = source.getvalue()
        for supplied in (False, True):
            with self.subTest(supplied=supplied), TemporaryDirectory() as media:
                data = {
                    "file": SimpleUploadedFile(
                        "scan.tif", original, content_type="image/tiff"
                    ),
                    "encounter": encounter.pk,
                    "record_type": record_type.code,
                    "modality": modality.code,
                }
                if supplied:
                    preview = convert_tiff_to_png_bytes(BytesIO(original))
                    data.update(
                        thumbnail_preview=SimpleUploadedFile("preview.png", preview),
                        window_low=10100.0,
                        window_high=19900.0,
                    )
                serializer = DigitalRecordUploadSerializer(data=data)
                self.assertTrue(serializer.is_valid(), serializer.errors)
                stored = []

                def save_source(name, content, **kwargs):
                    stored.append(content.read())
                    return name

                with (
                    self.settings(MEDIA_ROOT=media),
                    patch.object(
                        DigitalRecord._meta.get_field("source_file").storage,
                        "save",
                        side_effect=save_source,
                    ),
                ):
                    record = serializer.save()
                record.refresh_from_db()
                self.assertEqual(
                    (record.window_low, record.window_high), (10100, 19900)
                )
                self.assertTrue(record.thumbnail)
                self.assertEqual(stored, [original])
