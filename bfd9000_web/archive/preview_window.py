"""Compute film display brightness without modifying original grayscale samples."""

from __future__ import annotations

from array import array
from math import ceil, floor
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Sequence

_SAMPLE_LEVELS = 65536
_MIN_FILM_EDGE = 3


def _otsu(histogram: Sequence[int], size: int) -> float:
    total: int = sum(i * count for i, count in enumerate(histogram))
    count: int = 0
    intensity_sum: int = 0
    best: float = -1
    threshold: int = 0
    for value, frequency in enumerate(histogram):
        count += frequency
        intensity_sum += value * frequency
        if not count or count == size:
            continue
        difference: float = intensity_sum / count - (total - intensity_sum) / (
            size - count
        )
        score: float = count * (size - count) * difference * difference
        if score > best:
            best, threshold = score, value
    return threshold + 0.5


def _surround(
    samples: Sequence[int], width: int, cutoff: float, *, bright: bool
) -> bytearray:
    excluded: bytearray = bytearray(len(samples))
    queue: array[int] = array("I")

    def visit(index: int) -> None:
        if not excluded[index] and (
            samples[index] > cutoff if bright else samples[index] < cutoff
        ):
            excluded[index] = 1
            queue.append(index)

    for index in _border(len(samples), width):
        visit(index)
    at: int = 0
    while at < len(queue):
        index = queue[at]
        at += 1
        if index % width:
            visit(index - 1)
        if index % width != width - 1:
            visit(index + 1)
        if index >= width:
            visit(index - width)
        if index + width < len(samples):
            visit(index + width)
    return excluded


def _border(size: int, width: int) -> list[int]:
    return [
        i
        for i in range(size)
        if i < width or i >= size - width or i % width in {0, width - 1}
    ]


def _percentile(counts: Sequence[int], size: int, fraction: float) -> float:
    rank: float = (size - 1) * fraction
    lower: int = floor(rank)
    upper: int = ceil(rank)
    cumulative: int = 0
    first: int | None = None
    for value, count in enumerate(counts):
        cumulative += count
        if first is None and cumulative > lower:
            first = value
        if cumulative > upper and first is not None:
            return first + (value - first) * (rank - lower)
    raise ValueError("Empty grayscale histogram")


def compute_window(
    samples: Sequence[int], width: int, height: int
) -> tuple[float, float]:
    """Compute a display window from unsigned 8/12/16-bit grayscale samples.

    Returns:
        The interpolated 1st and 99th percentiles of the film area.

    """
    minimum: int = min(samples)
    maximum: int = max(samples)
    if minimum == maximum:
        return 0.0, float(max(1, maximum))
    histogram: list[int] = [0] * _SAMPLE_LEVELS
    for value in samples:
        histogram[value] += 1
    threshold: float = _otsu(histogram, len(samples))
    border: list[int] = _border(len(samples), width)
    bright: bool = (
        sum(samples[i] for i in border) / len(border) > (minimum + maximum) / 2
    )
    cutoff: float = (
        max(threshold, maximum - (maximum - minimum) * 0.1)
        if bright
        else min(threshold, minimum + (maximum - minimum) * 0.1)
    )
    excluded: bytearray = _surround(samples, width, cutoff, bright=bright)
    film: list[int] = [0] * _SAMPLE_LEVELS
    for index, value in enumerate(samples):
        if not excluded[index]:
            film[value] += 1
    size: int = sum(film)
    if size <= 1 or min(width, height) < _MIN_FILM_EDGE:
        film, size = histogram, len(samples)
    low: float = _percentile(film, size, 0.01)
    high: float = _percentile(film, size, 0.99)
    return (low, high) if high > low else (float(minimum), float(maximum))
