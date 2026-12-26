"""The Chronos-3 forecasting network, in NumPy.

Chronos-3 is Amazon's, and has learned from many thousands of other series:
https://github.com/amazon-science/chronos-forecasting. This is the part of it
that forecasts one series from its past and from related series, without the
text and totals it can also handle. The names of the weights are its own.

Hours are read in patches of 16, each of which becomes a token. Every block lets
the tokens of one series look at each other, then the series at each other.
"""

from collections.abc import Mapping
import json
import math
from pathlib import Path
from statistics import NormalDist
from typing import TypedDict

import numpy as np
from numpy.typing import NDArray

from custom_components.hafo.calendar import Floats

type Singles = NDArray[np.floating]
"""Numbers at single precision, which is all the network needs."""

type Turn = tuple[Singles, Singles]
"""The cosine and sine of the angles to turn queries and keys by."""

PATCH = 16
MAX_HORIZON = 64 * PATCH
LEVELS = np.array([0.001, 0.005, *(percent / 100 for percent in range(1, 100)), 0.995, 0.999])
"""The quantiles the network forecasts."""

_MEDIAN = len(LEVELS) // 2
# How far apart the quantiles are for a normal distribution, which scales the network's steps between them
_STEPS = np.diff([NormalDist().inv_cdf(level) for level in LEVELS])[:, None] / math.log(2)

# Tokens before the first patch: two that would hold text, and one that describes the size of the values
_PREFIX = 3
_TIME_SCALE = 8192
_SLOWEST_TURN = 10000.0
_USUAL_TOKENS = 129
_USUAL_SERIES = 16
_EPSILON = 1e-6
_MASKED = np.float32(-1e30)
_QUERIES_AT_ONCE = 64
# The shares of the past whose spread the network is told
_SPREAD_SHARES = (1.0, 0.5, 0.25, 0.125)
_SMALLEST_SCALE = 1e-3


class _Entry(TypedDict):
    """Where a weight is in the file."""

    data_offsets: tuple[int, int]
    shape: list[int]


class Weights:
    """The weights in a safetensors file.

    They stay on disk at half precision, and are widened each time they are
    used, so they only take up memory during a forecast.
    """

    def __init__(self, path: Path) -> None:
        """Initialize from the file."""
        with path.open("rb") as file:
            length = int.from_bytes(file.read(8), "little")
            self._entries: Mapping[str, _Entry] = json.loads(file.read(length))
        self._data = np.memmap(path, np.uint8, "r", offset=8 + length)
        self.blocks = len({name.split(".")[2] for name in self._entries if name.startswith("encoder.block.")})

    def __getitem__(self, name: str) -> Singles:
        """Return the weights with a name."""
        entry = self._entries[name]
        start, end = entry["data_offsets"]
        return self._data[start:end].view(np.float16).reshape(entry["shape"]).astype(np.float32)

    def linear(self, name: str, values: Singles) -> Singles:
        """Multiply by a matrix."""
        flat = values.reshape(-1, values.shape[-1]) @ self[f"{name}.weight"].T
        return flat.reshape(*values.shape[:-1], -1)

    def norm(self, name: str, values: Singles) -> Singles:
        """Bring values to a common size, then scale each feature."""
        return values * _inverse_size(values) * self[f"{name}.weight"]

    def residual(self, name: str, values: Singles) -> Singles:
        """Apply a small network with a straight path around it."""

        def layer(part: str, layer_input: Singles) -> Singles:
            return self.linear(f"{name}.{part}", layer_input) + self[f"{name}.{part}.bias"]

        return layer("output_layer", _silu(layer("hidden_layer", values))) + layer("residual_layer", values)


def forecast_quantiles(weights: Weights, past: Floats, future: Floats) -> Floats:
    """Forecast the first of several series, with a row for each of ``LEVELS``.

    Both arrays have a row for each series and a column for each step, and are
    NaN where a value isn't known, as all of the first series' future is.
    """
    horizon = future.shape[1]
    past = np.pad(past, ((0, 0), (-past.shape[1] % PATCH, 0)), constant_values=np.nan)
    future = np.pad(future, ((0, 0), (0, -horizon % PATCH)), constant_values=np.nan)
    count, ahead = past.shape[1] // PATCH, future.shape[1] // PATCH
    center, scale = _center_and_scale(past)

    def learned(name: str) -> Singles:
        return np.broadcast_to(weights[name][-1], (len(past), 1, weights[name].shape[-1]))

    no_text = learned("text.sentinel.weight")
    tokens = np.concatenate(
        [
            no_text,
            no_text,
            weights.residual("frame.mlp", _describe(past, center, scale))[:, None],
            weights.residual("input_patch_embedding", _patches(past, center, scale, first=-past.shape[1])),
            learned("shared.weight"),
            weights.residual("input_patch_embedding", _patches(future, center, scale, first=0)),
        ],
        axis=1,
    )
    seen = np.isfinite(past).reshape(len(past), count, PATCH).sum(axis=2) > 0
    kept = np.pad(seen, ((0, 0), (_PREFIX, 1 + ahead)), constant_values=True)
    last = _encode(weights, tokens, seen, kept, ahead)[0]

    steps = weights.residual("output_patch_embedding", last).reshape(ahead, len(LEVELS), PATCH)
    raw = steps.transpose(1, 0, 2).reshape(len(LEVELS), -1).astype(np.float64)
    # The network gives the median, and how far each other quantile is from the one before it
    median = raw[_MEDIAN]
    below = np.logaddexp(0, raw[:_MEDIAN]) * _STEPS[:_MEDIAN]
    above = np.logaddexp(0, raw[_MEDIAN + 1 :]) * _STEPS[_MEDIAN:]
    scaled = np.vstack([median - below[::-1].cumsum(axis=0)[::-1], median, median + above.cumsum(axis=0)])
    return (np.sinh(scaled) * scale[0] + center[0])[:, :horizon]


def _center_and_scale(past: Floats) -> tuple[Floats, Floats]:
    """Return each series' average and standard deviation, as columns."""
    known = np.isfinite(past)
    count = np.maximum(known.sum(axis=1, keepdims=True), 1)
    center = np.where(known, past, 0.0).sum(axis=1, keepdims=True) / count
    scale = np.sqrt((np.where(known, past - center, 0.0) ** 2).sum(axis=1, keepdims=True) / count)
    # A constant series, and one that was never seen
    scale = np.where(scale <= 1e-9 * np.abs(center), 1e-5, scale)
    return center, np.where(known.any(axis=1, keepdims=True), scale, 1.0)


def _patches(series: Floats, center: Floats, scale: Floats, *, first: int) -> Singles:
    """Return each patch's times, values and which of them are known."""
    known = np.isfinite(series)
    values = np.arcsinh(np.where(known, (series - center) / scale, 0.0))
    times = np.broadcast_to((first + np.arange(series.shape[1])) / _TIME_SCALE, series.shape)
    parts = [part.reshape(len(series), -1, PATCH) for part in (times, values, known)]
    return np.concatenate(parts, axis=2).astype(np.float32)


def _describe(past: Floats, center: Floats, scale: Floats) -> Singles:
    """Return how large each series is, and how much it varied over the latest shares of its past."""
    floor = np.maximum(scale, _SMALLEST_SCALE)
    features = [
        np.arcsinh(center / floor),
        np.sign(center) * np.log1p(np.abs(center)),
        np.log(floor),
        scale < _SMALLEST_SCALE,
    ]
    for share in _SPREAD_SHARES:
        spreads = np.array([_spread(row, share) for row in past]) / floor
        logs = np.log(np.maximum(spreads, _SMALLEST_SCALE))
        # The standard deviation of the whole past is the scale itself
        features.append(logs[:, 1:] if share == 1 else logs)
    return np.concatenate(features, axis=1).astype(np.float32)


def _spread(row: Floats, share: float) -> tuple[float, float]:
    """Return the standard deviation and interquartile range of the latest share of a series."""
    known = np.isfinite(row)
    length = len(row) - int(known.argmax())
    latest = row[len(row) - int(length * share) :]
    latest = latest[np.isfinite(latest)]
    if len(latest) <= 1:
        return 0.0, 0.0
    low, high = np.percentile(latest, [25, 75])
    return float(latest.std()), float(high - low)


def _encode(weights: Weights, tokens: Singles, seen: NDArray[np.bool_], kept: NDArray[np.bool_], ahead: int) -> Singles:
    """Return what the network makes of the tokens to forecast, of which there are ``ahead``."""
    count = seen.shape[1]
    # The prefix goes just before the first patch with a reading, however much is missing before it
    positions = np.concatenate([np.full(_PREFIX, seen.any(axis=0).argmax() - 1), np.arange(kept.shape[1] - _PREFIX)])
    size = weights["encoder.block.0.layer.0.self_attention.q_norm.weight"].size
    speeds = 1 / _SLOWEST_TURN ** (np.arange(0, size, 2) / size)
    # Every other pair of features tells the time, and the ones between tell series apart
    angles = positions[:, None] * np.where(np.arange(len(speeds)) % 2 == 0, speeds, 0.0)
    time_turn = _turn_by(np.exp(1j * angles)[None, :, None])

    # Attention is sharper with more to look at
    looked_at = kept[:, : kept.shape[1] - ahead].sum(axis=1, keepdims=True)
    time_focus = np.broadcast_to(_focus(looked_at, _USUAL_TOKENS), kept.shape)
    series_focus = np.broadcast_to(_focus(kept.sum(axis=0), _USUAL_SERIES), kept.shape).T

    for block in range(weights.blocks):
        name = f"encoder.block.{block}.layer"
        # The last block only has to work out the tokens to forecast
        final = block == weights.blocks - 1
        wanted = slice(-ahead, None) if final else slice(None)

        normed = weights.norm(f"{name}.0.layer_norm", tokens)
        update = _attend(weights, f"{name}.0", normed, kept, time_focus, wanted, turn=time_turn)
        after = tokens[:, wanted] + update
        phases = _phases(weights, f"{name}.1", (tokens if final else after)[:, _PREFIX : _PREFIX + count], seen, speeds)
        tokens = after

        across = weights.norm(f"{name}.1.layer_norm", tokens.transpose(1, 0, 2))
        series_turn = _turn_by(
            np.broadcast_to(phases, (len(across), *phases.shape)).copy(), still=0 if final else _PREFIX
        )
        every = slice(None)
        update = _attend(weights, f"{name}.1", across, kept.T[wanted], series_focus[wanted], every, turn=series_turn)
        tokens = tokens + update.transpose(1, 0, 2)

        hidden = _silu(weights.linear(f"{name}.2.mlp.wi", weights.norm(f"{name}.2.layer_norm", tokens)))
        tokens = tokens + weights.linear(f"{name}.2.mlp.wo", hidden)
    return weights.norm("encoder.final_layer_norm", tokens)


def _attend(
    weights: Weights,
    name: str,
    tokens: Singles,
    kept: NDArray[np.bool_],
    focus: Singles,
    wanted: slice,
    *,
    turn: Turn,
) -> Singles:
    """Let the wanted tokens in each row look at all the kept ones in it."""
    name = f"{name}.self_attention"
    gain = weights[f"{name}.logn_gain"]

    def heads(part: str, of: Singles) -> Singles:
        return weights.linear(f"{name}.{part}", of).reshape(*of.shape[:2], len(gain), -1)

    cosine, sine = turn
    queries = weights.norm(f"{name}.q_norm", heads("q", tokens[:, wanted]))
    queries = _turned(queries * (focus[:, wanted, None] * gain)[..., None], cosine[:, wanted], sine[:, wanted])
    keys = _turned(weights.norm(f"{name}.k_norm", heads("k", tokens)), cosine, sine)
    queries, keys = queries.transpose(0, 2, 1, 3), keys.transpose(0, 2, 3, 1)
    values = heads("v", tokens).transpose(0, 2, 1, 3)
    # The scores are for every pair of tokens, so with a long past they would take up far more memory all at once
    parts = [
        _shares(queries[:, :, first : first + _QUERIES_AT_ONCE] @ keys, kept) @ values
        for first in range(0, queries.shape[2], _QUERIES_AT_ONCE)
    ]
    found = np.concatenate(parts, axis=2).transpose(0, 2, 1, 3)
    return weights.linear(f"{name}.o", found.reshape(*found.shape[:2], -1))


def _shares(scores: Singles, kept: NDArray[np.bool_]) -> Singles:
    """Turn scores into how much of its attention each query gives to each of the kept tokens."""
    np.copyto(scores, _MASKED, where=~kept[:, None, None])
    scores -= scores.max(axis=-1, keepdims=True)
    np.exp(scores, out=scores)
    scores /= scores.sum(axis=-1, keepdims=True)
    return scores


def _phases(
    weights: Weights, name: str, patches: Singles, seen: NDArray[np.bool_], speeds: Floats
) -> NDArray[np.complex128]:
    """Return a direction for each series, head and pair of features, by which attention tells the series apart."""
    signal = patches @ weights[f"{name}.series_rope.signal"].T * _inverse_size(patches) * seen[..., None]
    clock = np.exp(1j * (seen.shape[1] - np.arange(seen.shape[1]))[:, None] * speeds)
    count = np.maximum(seen.sum(axis=1), 1)[:, None, None]
    phases = 1 + signal.transpose(0, 2, 1) @ clock / count
    phases /= np.maximum(np.abs(phases), 1e-30)
    phases[..., ::2] = 1
    return phases


def _turn_by(directions: NDArray[np.complex128], *, still: int = 0) -> Turn:
    """Return directions as a turn, which leaves out the first tokens."""
    directions[:still] = 1
    both = np.concatenate([directions, directions], axis=-1)
    return both.real.astype(np.float32), both.imag.astype(np.float32)


def _turned(values: Singles, cosine: Singles, sine: Singles) -> Singles:
    """Turn pairs of features, one of which is in each half."""
    half = values.shape[-1] // 2
    crossed = np.concatenate([-values[..., half:], values[..., :half]], axis=-1)
    return values * cosine + crossed * sine


def _focus(count: NDArray[np.int64], usual: int) -> Singles:
    return (1 + np.log(np.maximum(count, 1) / usual) / math.log(usual)).astype(np.float32)


def _inverse_size(values: Singles) -> Singles:
    return 1 / np.sqrt(np.mean(values * values, axis=-1, keepdims=True) + np.float32(_EPSILON))


def _silu(values: Singles) -> Singles:
    return values / (1 + np.exp(np.minimum(-values, 80)))
