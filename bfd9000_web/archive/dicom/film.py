"""Encode caller-identified digitized films without transforming their samples."""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from io import BytesIO
from typing import TYPE_CHECKING, cast

if TYPE_CHECKING:
    from PIL import Image

from pydicom.dataset import FileDataset, FileMetaDataset
from pydicom.uid import UID, ExplicitVRLittleEndian, SecondaryCaptureImageStorage

from .orientation import validate_orientation

_LONG_VALUE_LENGTH = 64
_DECIMAL_LENGTH = 16
_MAX_DIMENSION = 65535
_UID_PATTERN = r"(?:0|[1-9][0-9]*)(?:\.(?:0|[1-9][0-9]*))+"
_TIME_PATTERN = (
    r"(?:[01][0-9]|2[0-3])(?:[0-5][0-9]"
    r"(?:(?:[0-5][0-9]|60)(?:\.[0-9]{1,6})?)?)?"
)
_SPACING_PATTERN = r"[+]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?"


@dataclass(frozen=True)
class FilmMetadata:
    """Caller-supplied identity and optional facts about a digitized film.

    Orientation labels describe the unchanged source's rightward/downward axes.
    Scanned spacing is (row, column) in mm on the film, not patient calibration.
    Empty dates and ages mean unknown; this encoder never supplies today's date.
    """

    patient_id: str
    issuer: str
    study_uid: str
    series_uid: str
    sop_uid: str
    patient_sex: str = ""
    study_date: str = ""
    patient_age: str = ""
    source_orientation: tuple[str, str] | None = None
    scanned_spacing: tuple[str, str] | None = None
    capture_date: str = ""
    capture_time: str = ""


def _validate_text(value: object, pattern: str, maximum: int) -> str:
    if not isinstance(value, str) or len(value) > maximum:
        raise ValueError("Invalid DICOM value type or length")
    if not re.fullmatch(pattern, value):
        raise ValueError("Invalid DICOM value syntax; values are never repaired")
    return value


def _validate_date(value: object) -> None:
    text = _validate_text(value, r"(?:[0-9]{8})?", 8)
    if text:
        _ = date(int(text[:4]), int(text[4:6]), int(text[6:8]))


def _validate_spacing(spacing: tuple[str, str]) -> None:
    if len(spacing) != 2:  # noqa: PLR2004
        raise ValueError("Scanned spacing must be a row/column pair")  # pyright: ignore[reportUnreachable]
    for value in spacing:
        text = _validate_text(value, _SPACING_PATTERN, _DECIMAL_LENGTH)
        if Decimal(text) <= 0:
            raise ValueError("Scanned spacing must be positive")


def _validate_metadata(metadata: FilmMetadata) -> None:
    for value in (metadata.patient_id, metadata.issuer):
        text = _validate_text(value, r"[^\\\x00-\x1f\x7f]+", _LONG_VALUE_LENGTH)
        if text != text.strip():
            raise ValueError(
                "Patient ID and issuer must be nonempty unpadded LO values"
            )
    for value in (metadata.study_uid, metadata.series_uid, metadata.sop_uid):
        _ = _validate_text(value, _UID_PATTERN, _LONG_VALUE_LENGTH)
    _ = _validate_text(metadata.patient_sex, r"[MFO]?", 1)
    _validate_date(metadata.study_date)
    _validate_date(metadata.capture_date)
    _ = _validate_text(metadata.capture_time, rf"(?:{_TIME_PATTERN})?", 16)
    _ = _validate_text(metadata.patient_age, r"(?:[0-9]{3}[DWMY])?", 4)
    if metadata.source_orientation is not None:
        validate_orientation(metadata.source_orientation)
    if metadata.scanned_spacing is not None:
        _validate_spacing(metadata.scanned_spacing)


def _validate_image(image: Image.Image) -> None:
    if image.mode not in {"L", "I;16", "I;16L", "I;16B"}:
        raise ValueError("Only unsigned 8-bit and 16-bit grayscale film is supported")
    if getattr(image, "n_frames", 1) != 1:
        raise ValueError("Multi-frame sources are not supported")
    if not (0 < image.width <= _MAX_DIMENSION and 0 < image.height <= _MAX_DIMENSION):
        raise ValueError("Image dimensions must fit positive DICOM US values")
    # This interface cannot carry lossy history; reject formats that may conceal it.
    if image.format not in {None, "PNG", "TIFF", "BMP", "PGM", "PPM"}:
        raise ValueError("Source compression history cannot be preserved")
    info = cast("dict[str, object]", image.info)
    if "transparency" in info:
        raise ValueError("Grayscale transparency cannot be preserved")
    compression = info.get("compression")
    if compression not in {
        None,
        "raw",
        "tiff_lzw",
        "packbits",
        "tiff_adobe_deflate",
        "tiff_deflate",
    }:
        raise ValueError("Unsupported source compression history")


def _set_metadata(dataset: FileDataset, metadata: FilmMetadata) -> None:
    dataset.SOPClassUID = SecondaryCaptureImageStorage
    dataset.SOPInstanceUID = metadata.sop_uid
    dataset.StudyInstanceUID = metadata.study_uid
    dataset.SeriesInstanceUID = metadata.series_uid
    dataset.PatientID = metadata.patient_id
    dataset.IssuerOfPatientID = metadata.issuer
    dataset.Modality = "RG"
    dataset.ConversionType = "DF"
    # PS3.3 C.7.1, C.7.2, C.7.3 and C.7.6: unknown Type 2/2C values stay empty.
    for keyword in (
        "PatientName",
        "PatientBirthDate",
        "StudyTime",
        "ReferringPhysicianName",
        "StudyID",
        "AccessionNumber",
        "SeriesNumber",
        "Laterality",
        "InstanceNumber",
        "PatientOrientation",
    ):
        setattr(dataset, keyword, "")
    dataset.SpecificCharacterSet = "ISO_IR 192"
    dataset.PatientSex = metadata.patient_sex
    dataset.StudyDate = metadata.study_date
    if metadata.patient_age:
        dataset.PatientAge = metadata.patient_age
    if metadata.source_orientation is not None:
        dataset.PatientOrientation = list(metadata.source_orientation)
    if metadata.scanned_spacing is not None:
        dataset.NominalScannedPixelSpacing = list(metadata.scanned_spacing)
    if metadata.capture_date:
        dataset.DateOfSecondaryCapture = metadata.capture_date
    if metadata.capture_time:
        dataset.TimeOfSecondaryCapture = metadata.capture_time


def encode_film(image: Image.Image, metadata: FilmMetadata) -> bytes:
    """Encode an unchanged grayscale film as uncompressed Secondary Capture.

    The caller supplies real identity and optional acquisition facts. Required
    unknown attributes remain empty. DPI is not used as a calibration source.
    A Pillow image stripped of its original compression metadata cannot reveal
    earlier lossy processing: callers must retain source format/history.

    Returns:
        DICOM Part 10 bytes with explicit VR little-endian unsigned pixel data.

    Raises:
        ValueError: The image or metadata is outside this film profile.

    """  # noqa: DOC502
    _validate_metadata(metadata)
    _validate_image(image)
    file_meta = FileMetaDataset()
    file_meta.MediaStorageSOPClassUID = SecondaryCaptureImageStorage
    file_meta.MediaStorageSOPInstanceUID = UID(metadata.sop_uid)
    file_meta.TransferSyntaxUID = ExplicitVRLittleEndian
    dataset = FileDataset(BytesIO(), {}, file_meta=file_meta, preamble=b"\0" * 128)
    _set_metadata(dataset, metadata)
    dataset.Rows = image.height
    dataset.Columns = image.width
    dataset.SamplesPerPixel = 1
    dataset.PhotometricInterpretation = "MONOCHROME2"
    bits = 8 if image.mode == "L" else 16
    dataset.BitsAllocated = bits
    dataset.BitsStored = bits
    dataset.HighBit = bits - 1
    dataset.PixelRepresentation = 0
    pixels = image.tobytes()
    if image.mode == "I;16B":
        swapped = bytearray(len(pixels))
        swapped[0::2] = pixels[1::2]
        swapped[1::2] = pixels[0::2]
        pixels = bytes(swapped)
    dataset.PixelData = pixels
    output = BytesIO()
    dataset.save_as(output, enforce_file_format=True)
    return output.getvalue()
