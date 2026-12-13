"""Translate cardinal image-axis labels without changing image pixels."""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Sequence

OPPOSITE: dict[str, str] = {"R": "L", "L": "R", "A": "P", "P": "A", "H": "F", "F": "H"}


def validate_orientation(orientation: tuple[str, str]) -> None:
    """Require perpendicular single-letter biped row and column directions.

    Raises:
        ValueError: The pair is not two perpendicular cardinal directions.

    """
    if len(orientation) != 2:  # noqa: PLR2004
        raise ValueError("Orientation must be a pair of cardinal directions")  # pyright: ignore[reportUnreachable]
    row, column = orientation
    if row not in OPPOSITE or column not in OPPOSITE:
        raise ValueError("Orientation requires single cardinal R/L/A/P/H/F directions")
    if column in {row, OPPOSITE[row]}:
        raise ValueError("Orientation directions must be perpendicular")


def source_orientation(
    thumbnail: tuple[str, str], ops: Sequence[str]
) -> tuple[str, str]:
    """Recover stored-source (rightward, downward) anatomical axis labels.

    ``ops`` lists source-to-thumbnail operations in application order:
    rotate_right/rotate_left are clockwise/counterclockwise quarter turns,
    rotate_180 is a half turn, and flip mirrors left/right. These match the
    preview's separate rotation and flip controls, not combined object ops.
    Only labels are inverted, in reverse order; no pixels are transformed.

    Returns:
        Source rightward and downward anatomical directions.

    Raises:
        ValueError: Orientation is invalid or an operation is unsupported.

    """
    validate_orientation(thumbnail)
    row, column = thumbnail
    for op in reversed(ops):
        if op == "rotate_right":
            row, column = column, OPPOSITE[row]
        elif op == "rotate_left":
            row, column = OPPOSITE[column], row
        elif op == "rotate_180":
            row, column = OPPOSITE[row], OPPOSITE[column]
        elif op == "flip":
            row = OPPOSITE[row]
        else:
            raise ValueError(f"Unsupported image transform: {op!r}")
    return row, column
