"""Common numerical conventions for variance forecasts."""

import numpy as np

FLOOR = 1e-12


def positive(values: np.ndarray) -> np.ndarray:
    """Reject non-finite quantities before flooring decimal variances."""
    data = np.asarray(values, dtype=float)
    if not np.isfinite(data).all():
        raise ValueError("Non-finite variance")
    return np.maximum(data, FLOOR)


def qlike(actual: np.ndarray, predicted: np.ndarray) -> np.ndarray:
    """Return one normalized QLIKE loss per aligned observation."""
    if np.shape(actual) != np.shape(predicted):
        raise ValueError("QLIKE requires equal shapes")
    ratio = positive(actual) / positive(predicted)
    return ratio - np.log(ratio) - 1
