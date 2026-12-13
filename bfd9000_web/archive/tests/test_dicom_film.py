"""Synthetic sample-preservation and source-orientation regressions."""

from __future__ import annotations

# Test names state their assertions; repetitive test docstrings add no contract.
# ruff: noqa: D101, D102
import struct
from dataclasses import replace
from io import BytesIO
from itertools import product
from unittest import TestCase

from PIL import Image
from pydicom import dcmread

from archive.dicom.film import FilmMetadata, encode_film
from archive.dicom.orientation import source_orientation


class OrientationTests(TestCase):
    def test_inverts_every_cardinal_transform_and_ordered_composition(self) -> None:
        opposite = {"L": "R", "R": "L", "A": "P", "P": "A", "H": "F", "F": "H"}
        operations = ("rotate_right", "rotate_left", "rotate_180", "flip")
        for row, column in product(opposite, repeat=2):
            if column in {row, opposite[row]}:
                continue
            for length in range(4):
                for ops in product(operations, repeat=length):
                    preview = (row, column)
                    for op in ops:
                        x, y = preview
                        if op == "rotate_right":
                            preview = (opposite[y], x)
                        elif op == "rotate_left":
                            preview = (y, opposite[x])
                        elif op == "rotate_180":
                            preview = (opposite[x], opposite[y])
                        else:
                            preview = (opposite[x], y)
                    with self.subTest(source=(row, column), ops=ops):
                        self.assertEqual(
                            source_orientation(preview, ops), (row, column)
                        )

    def test_rejects_noncardinal_parallel_and_unknown_operations(self) -> None:
        for pair in (
            ("LL", "F"),
            ("PA", "H"),
            ("HAND", "F"),
            ("L", "L"),
            ("L", "R"),
            ("H", "F"),
        ):
            with self.subTest(pair=pair), self.assertRaises(ValueError):
                source_orientation(pair, [])
        for op in ("rotate", "90", "rotate_45", "flip_vertical", ""):
            with self.subTest(op=op), self.assertRaises(ValueError):
                source_orientation(("L", "F"), [op])


class FilmTests(TestCase):
    def test_rejects_grayscale_transparency(self) -> None:
        image = Image.new("L", (2, 2))
        image.info["transparency"] = 0
        with self.assertRaises(ValueError):
            encode_film(
                image, FilmMetadata("synthetic", "test", "1.2.3", "1.2.4", "1.2.5")
            )

    def test_invalid_metadata_is_rejected_without_normalization(self) -> None:
        base = FilmMetadata("synthetic", "test", "1.2.3", "1.2.4", "1.2.5")
        cases = {
            "patient_id": ("", " ", "x\\y", "x\n", "x" * 65),
            "issuer": ("", "x\\y", "x" * 65),
            "study_uid": ("", " 1.2.3", "1.02.3", "1.2.3 ", "abc", "1." + "2" * 63),
            "series_uid": ("1.02",),
            "sop_uid": ("1.2.03",),
            "patient_sex": ("X", "m"),
            "study_date": ("20230229", "2024-01-01"),
            "capture_date": ("20241301",),
            "capture_time": ("240000", "126000", "12:00", "1200.1"),
            "patient_age": ("15Y", "015y", "1000Y"),
            "source_orientation": (("LL", "F"), ("L", "R"), ("PA", "H"), ("HAND", "F")),
            "scanned_spacing": (
                ("0", "1"),
                ("NaN", "1"),
                ("-1", "1"),
                ("1\\2", "1"),
                ("1" * 17, "1"),
            ),
        }
        for field, values in cases.items():
            for value in values:
                with (
                    self.subTest(field=field, value=value),
                    self.assertRaises(ValueError),
                ):
                    encode_film(Image.new("L", (2, 2)), replace(base, **{field: value}))

    def test_rejects_unsupported_and_lossy_sources(self) -> None:
        metadata = FilmMetadata("synthetic", "test", "1.2.3", "1.2.4", "1.2.5")
        for mode in ("1", "RGB", "RGBA", "P", "LA", "I", "F"):
            with self.subTest(mode=mode), self.assertRaises(ValueError):
                encode_film(Image.new(mode, (2, 2)), metadata)
        for format_name in ("JPEG", "WEBP", "JPEG2000", "MPO"):
            image = Image.new("L", (2, 2))
            image.format = format_name
            with self.subTest(format_name=format_name), self.assertRaises(ValueError):
                encode_film(image, metadata)
        animated = BytesIO()
        Image.new("L", (2, 2)).save(
            animated,
            format="TIFF",
            save_all=True,
            append_images=[Image.new("L", (2, 2))],
        )
        animated.seek(0)
        with Image.open(animated) as image, self.assertRaises(ValueError):
            encode_film(image, metadata)
        image = Image.new("L", (2, 2))
        image.info["compression"] = "jpeg"
        with self.assertRaises(ValueError):
            encode_film(image, metadata)
        with self.assertRaises(ValueError):
            encode_film(Image.new("L", (0, 2)), metadata)

    def test_explicit_metadata_and_spacing_ignore_dpi(self) -> None:
        image = Image.new("L", (3, 2))
        image.info["dpi"] = (300, 600)
        metadata = FilmMetadata(
            "synthétique",
            "test",
            "1.2.3",
            "1.2.4",
            "1.2.5",
            patient_sex="O",
            study_date="20240229",
            patient_age="015Y",
            source_orientation=("L", "F"),
            scanned_spacing=("0.15", "0.30"),
            capture_date="20250301",
            capture_time="120102.123",
        )
        before = image.tobytes()
        dataset = dcmread(BytesIO(encode_film(image, metadata)))
        self.assertEqual(dataset.PatientID, "synthétique")
        self.assertEqual(dataset.PatientSex, "O")
        self.assertEqual(dataset.PatientAge, "015Y")
        self.assertEqual(dataset.StudyDate, "20240229")
        self.assertEqual(dataset.DateOfSecondaryCapture, "20250301")
        self.assertEqual(dataset.TimeOfSecondaryCapture, "120102.123")
        self.assertEqual(list(dataset.PatientOrientation), ["L", "F"])
        self.assertEqual(
            [str(v) for v in dataset.NominalScannedPixelSpacing], ["0.15", "0.30"]
        )
        self.assertNotIn("PixelSpacing", dataset)
        self.assertEqual(image.tobytes(), before)
        absent = dcmread(
            BytesIO(
                encode_film(
                    image,
                    FilmMetadata(
                        "synthetic",
                        "test",
                        "1.2.3",
                        "1.2.4",
                        "1.2.5",
                    ),
                )
            )
        )
        self.assertNotIn("NominalScannedPixelSpacing", absent)

    def test_profile_modules_and_unknown_values(self) -> None:
        dataset = dcmread(
            BytesIO(
                encode_film(
                    Image.new("L", (2, 2)),
                    FilmMetadata(
                        "synthetic",
                        "test",
                        "1.2.3",
                        "1.2.4",
                        "1.2.5",
                    ),
                )
            )
        )
        for keyword in (
            "PatientName",
            "PatientBirthDate",
            "PatientSex",
            "StudyDate",
            "StudyTime",
            "ReferringPhysicianName",
            "StudyID",
            "AccessionNumber",
            "SeriesNumber",
            "Laterality",
            "InstanceNumber",
            "PatientOrientation",
        ):
            with self.subTest(keyword=keyword):
                self.assertIn(keyword, dataset)
                self.assertFalse(dataset.get(keyword))
        self.assertEqual(dataset.Modality, "RG")
        self.assertEqual(dataset.ConversionType, "DF")
        self.assertEqual(str(dataset.SOPClassUID), "1.2.840.10008.5.1.4.1.1.7")
        self.assertEqual(
            dataset.file_meta.MediaStorageSOPInstanceUID, dataset.SOPInstanceUID
        )
        self.assertEqual(dataset.file_meta.MediaStorageSOPClassUID, dataset.SOPClassUID)
        self.assertTrue(dataset.file_meta.ImplementationClassUID.is_valid)
        self.assertNotIn("Manufacturer", dataset)
        for keyword in (
            "DateOfSecondaryCapture",
            "TimeOfSecondaryCapture",
            "AcquisitionDate",
            "SeriesDate",
            "ContentDate",
            "PixelSpacing",
            "NominalScannedPixelSpacing",
        ):
            self.assertNotIn(keyword, dataset)

    def test_sixteen_bit_modes_preserve_unsigned_endpoints(self) -> None:
        samples = (0, 1, 255, 256, 32768, 65535)
        for mode, endian in (("I;16", "<"), ("I;16L", "<"), ("I;16B", ">")):
            with self.subTest(mode=mode):
                image = Image.frombytes(
                    mode, (3, 2), struct.pack(endian + "6H", *samples)
                )
                dataset = dcmread(
                    BytesIO(
                        encode_film(
                            image,
                            FilmMetadata(
                                "synthetic",
                                "test",
                                "1.2.3",
                                "1.2.4",
                                "1.2.5",
                            ),
                        )
                    )
                )
                self.assertEqual(struct.unpack("<6H", dataset.PixelData), samples)
                self.assertEqual(dataset.BitsAllocated, 16)
                self.assertEqual(dataset.BitsStored, 16)
                self.assertEqual(dataset.HighBit, 15)
                self.assertEqual(dataset.PixelRepresentation, 0)

    def test_eight_bit_part10_preserves_samples(self) -> None:
        image = Image.frombytes("L", (3, 1), bytes([0, 127, 255]))
        metadata = FilmMetadata("synthetic", "test", "1.2.3", "1.2.4", "1.2.5")
        encoded = encode_film(image, metadata)
        self.assertEqual(encoded[128:132], b"DICM")
        dataset = dcmread(BytesIO(encoded))
        self.assertEqual(dataset.PixelData, bytes([0, 127, 255, 0]))
        self.assertEqual(dataset.PhotometricInterpretation, "MONOCHROME2")
        self.assertEqual(dataset.BitsStored, 8)
        self.assertEqual(dataset.SOPInstanceUID, metadata.sop_uid)
        self.assertEqual(
            str(dataset.file_meta.TransferSyntaxUID), "1.2.840.10008.1.2.1"
        )
