"""Typed boundary for native valuation and sensitivity calculations."""

import ctypes as ct
import sys
from functools import lru_cache
from operator import index

import numpy as np
import pandas as pd

from research import BUILD

LIBRARY = BUILD / (
    "libbarrier_native.dylib" if sys.platform == "darwin" else "libbarrier_native.so"
)
_COLUMNS = """obs right side level leg mc se positive hits vanilla vanilla_se
loss loss_se loss_positive parity negative zero strike mean_first_touch
conditional_pv difference difference_se half95 strike_index""".split()


@lru_cache(maxsize=1)
def _load(path):
    lib = ct.CDLL(str(path))
    vector = np.ctypeslib.ndpointer(np.float64, ndim=1, flags="C_CONTIGUOUS, ALIGNED")
    counts = np.ctypeslib.ndpointer(np.uint32, ndim=1, flags="C_CONTIGUOUS, ALIGNED")
    size = ct.c_size_t
    lib.barrier_batch_v1.argtypes = [
        vector,
        ct.c_int,
        ct.c_int,
        ct.c_uint,
        ct.c_uint64,
        ct.c_uint64,
        vector,
        size,
        vector,
        size,
        counts,
        size,
        vector,
        size,
        ct.POINTER(ct.c_char),
        size,
    ]
    lib.barrier_batch_v1.restype = ct.c_int
    lib.scenario_v1.argtypes = [
        vector,
        ct.c_int,
        ct.c_uint,
        ct.c_uint,
        ct.c_uint64,
        counts,
        size,
        vector,
        size,
        ct.c_double,
        ct.c_double,
        ct.c_int,
        ct.c_int,
        vector,
        size,
        vector,
        size,
        ct.POINTER(ct.c_char),
        size,
    ]
    lib.scenario_v1.restype = ct.c_int
    lib.central_weights_v1.argtypes = [
        ct.c_uint,
        ct.c_double,
        ct.c_double,
        vector,
        size,
    ]
    lib.central_weights_v1.restype = ct.c_int
    lib.pool_streams_v1.argtypes = [vector, vector, size, size, vector]
    lib.pool_streams_v1.restype = ct.c_int
    lib.attribution_v1.argtypes = [vector, size, vector]
    lib.attribution_v1.restype = ct.c_int
    lib.half_widths_v1.argtypes = [vector, vector, size, ct.c_double, vector]
    lib.half_widths_v1.restype = ct.c_int
    return lib


def verify_library():
    """Resolve the complete interface before scheduling expensive experiments."""
    _load(LIBRARY.resolve())


def weights(order, h, k=None):
    """First, second or mixed central derivative in the supplied bump units."""
    if order not in (1, 2) or (order == 1 and k is not None):
        raise ValueError("Invalid derivative order")
    result = np.empty(order + 1 if k is None else 4)
    if _load(LIBRARY.resolve()).central_weights_v1(
        order, h, 0 if k is None else k, result, result.size
    ):
        raise ValueError("Invalid finite difference bump")
    return result.tolist()


def _integer(value, minimum, maximum):
    value = index(value)
    if not minimum <= value <= maximum:
        raise ValueError("Simulation count or seed outside native range")
    return value


def barrier_batch(
    model,
    scheme,
    steps,
    paths,
    seed,
    strikes,
    distances,
    schedules,
    *,
    first_touch=True,
):
    """Price strikes on common paths. Differences use strike index zero as baseline."""
    if scheme not in ("qem", "fte"):
        raise ValueError("Expected qem or fte")
    model, strikes, distances = (
        np.array(v, dtype=np.float64, order="C") for v in (model, strikes, distances)
    )
    if model.shape != (9,) or strikes.ndim != 1 or distances.ndim != 1:
        raise ValueError("Expected nine model fields and flat contract vectors")
    if not isinstance(first_touch, bool):
        raise ValueError("Expected a boolean first_touch flag")
    steps = _integer(steps, 1, 2**32 - 1)
    paths = _integer(paths, 2, 2**53)
    seed = _integer(seed, 0, 2**64 - 1)
    obs = np.array([_integer(n, 1, steps) for n in schedules], dtype=np.uint32)
    rows = 8 * strikes.size * distances.size * obs.size
    if not 0 < rows <= 1_000_000:
        raise ValueError("Expected 1 to 1,000,000 leg rows")
    output = np.empty(rows * len(_COLUMNS))
    error = ct.create_string_buffer(256)
    status = _load(LIBRARY.resolve()).barrier_batch_v1(
        model,
        scheme == "fte",
        first_touch,
        steps,
        paths,
        seed,
        strikes,
        strikes.size,
        distances,
        distances.size,
        obs,
        obs.size,
        output,
        output.size,
        error,
        len(error),
    )
    if status:
        raise ValueError(error.value.decode() or "Native valuation failed")
    frame = pd.DataFrame(output.reshape(rows, -1), columns=_COLUMNS)
    for name, labels in (
        ("right", ("call", "put")),
        ("side", ("down", "up")),
        ("leg", ("in", "out")),
    ):
        frame[name] = np.take(labels, frame[name].to_numpy(dtype=int))
    for name in ("obs", "positive", "hits", "loss_positive", "strike_index"):
        frame[name] = frame[name].astype("int64")
    return frame


def monitored(model, scheme, steps, paths, seed, strike, distances, schedules):
    """Preserve the original single-strike research table."""
    return barrier_batch(
        model,
        scheme,
        steps,
        paths,
        seed,
        [strike],
        distances,
        schedules,
        first_touch=False,
    ).loc[:, :"zero"]


def pool_streams(values, errors):
    """Return pooled mean, empirical SE and propagated SE per equal-budget group."""
    means, se = (np.asarray(v, dtype=np.float64, order="C") for v in (values, errors))
    if means.ndim != 2 or means.shape != se.shape or means.shape[1] < 2:
        raise ValueError("Expected matching matrices of independent streams")
    result = np.empty((means.shape[0], 3))
    if _load(LIBRARY.resolve()).pool_streams_v1(
        means.ravel(), se.ravel(), *means.shape, result.ravel()
    ):
        raise ValueError("Invalid stream estimates")
    return result


def half_widths(errors, support, critical=1.95996398454):
    se, counts = (np.asarray(v, dtype=np.float64, order="C") for v in (errors, support))
    if se.ndim != 1 or se.shape != counts.shape:
        raise ValueError("Expected one support count per standard error")
    out = np.empty(se.size)
    if _load(LIBRARY.resolve()).half_widths_v1(se, counts, se.size, critical, out):
        raise ValueError("Invalid sampling uncertainty")
    return out


def attribution(data):
    """Keep input row order, including repeated DataFrame indices."""
    fields = [
        "Heston",
        "BS",
        "spot",
        "paths",
        "positive",
        "days",
        "rate",
        "heston",
        "bs",
    ]
    inputs = np.empty((len(data), 10))
    inputs[:, 0] = data.leg.map({"in": 0, "out": 1})
    inputs[:, 1:] = data[fields].to_numpy()
    result = np.empty((len(data), 7))
    if _load(LIBRARY.resolve()).attribution_v1(
        inputs.ravel(), len(data), result.ravel()
    ):
        raise ValueError("Invalid conditional payoff inputs")
    return result


def scenario_paths(
    model, scheme, steps, paths, seed, closes, spots, strike, level, side, right
):
    """Return path × spot × (hit, vanilla PV, discounted spot) and first trajectory."""
    if (
        scheme not in ("fte", "qem")
        or side not in ("up", "down")
        or right not in ("call", "put")
    ):
        raise ValueError("Invalid scheme, barrier direction or option right")
    model, spots = (np.ascontiguousarray(x, dtype=float) for x in (model, spots))
    if model.shape != (9,) or spots.ndim != 1 or not 1 <= spots.size <= 256:
        raise ValueError("Expected nine model fields and a flat spot grid")
    steps = _integer(steps, 1, 100000)
    paths = _integer(paths, 2, min(1000000, 4000000 // spots.size))
    seed = _integer(seed, 0, 2**64 - 1)
    obs = np.array([_integer(x, 1, steps) for x in closes], dtype=np.uint32)
    data = np.empty((paths, spots.size, 3))
    trace = np.empty((steps + 1, 2))
    error = ct.create_string_buffer(256)
    status = _load(LIBRARY.resolve()).scenario_v1(
        model,
        scheme == "fte",
        steps,
        paths,
        seed,
        obs,
        obs.size,
        spots,
        spots.size,
        strike,
        level,
        side == "up",
        right == "put",
        data.ravel(),
        data.size,
        trace.ravel(),
        trace.size,
        error,
        len(error),
    )
    if status or not np.isfinite(data).all() or not np.isfinite(trace).all():
        raise ValueError(error.value.decode() or "Nonfinite scenario output")
    return data, trace
