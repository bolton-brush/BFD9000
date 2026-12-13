"""Tests for scan page TIFF preview conversion."""
# pyright: reportUninitializedInstanceVariable=false
# ruff: noqa: S106

from __future__ import annotations

import io
from typing import TYPE_CHECKING, override
from unittest.mock import patch

from BFD9000.conf import AuthUser
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse
from PIL import Image

if TYPE_CHECKING:
    from collections.abc import Sequence


class ScanTiffPreviewTests(TestCase):
    """Validate TIFF-to-PNG preview conversion behavior."""

    if TYPE_CHECKING:
        user: AuthUser

    @override
    def setUp(self) -> None:
        self.user = AuthUser.objects.create_user(
            username="scanuser", password="testpassword"
        )
        self.client.force_login(self.user)

    @staticmethod
    def _build_16bit_tiff(
        values: Sequence[float] | Sequence[Sequence[int]], size: tuple[int, int]
    ) -> bytes:
        image = Image.new("I", size)
        image.putdata(values)
        buf = io.BytesIO()
        image.save(buf, format="TIFF")
        return buf.getvalue()

    def test_tiff_preview_supports_16bit_grayscale(self) -> None:
        """Endpoint should convert 16-bit grayscale TIFF into PNG."""
        payload = self._build_16bit_tiff([0, 1024, 2048, 65535], (2, 2))
        upload = SimpleUploadedFile("scan.tiff", payload, content_type="image/tiff")

        response = self.client.post(
            reverse("archive:scan_tiff_preview"), {"file": upload}
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "image/png")

        converted = Image.open(io.BytesIO(response.content))
        self.assertEqual(converted.mode, "L")

    def test_tiff_preview_stretches_12bit_values_to_8bit_png(self) -> None:
        """Check that 12-bit values are windowed before 8-bit conversion."""
        payload = self._build_16bit_tiff([0, 4095], (2, 1))
        upload = SimpleUploadedFile("scan.tif", payload, content_type="image/tiff")

        with patch("archive.media_utils.get_bits_per_sample", return_value=12):
            response = self.client.post(
                reverse("archive:scan_tiff_preview"), {"file": upload}
            )

        self.assertEqual(response.status_code, 200)
        converted = Image.open(io.BytesIO(response.content))
        self.assertEqual(converted.mode, "L")
        self.assertEqual(converted.getpixel((1, 0)), 255)
        self.assertAlmostEqual(float(response["X-Window-Low"]), 40.95)
        self.assertAlmostEqual(float(response["X-Window-High"]), 4054.05)
