"""Speed, direction and acceleration features of the 1D CNN-BLSTM (Startsev et al., 2019), after the MATLAB scripts
in feature_extraction/ of the authors' repository: windows of 1, 2, 4, 8 and 16 samples, speed in pixels per second,
direction in radians."""
from __future__ import annotations
import numpy as np

WINDOWS = (1, 2, 4, 8, 16)
MIN_CONFIDENCE = 0.75
ORDER = tuple(f'{k}_{w}' for w in WINDOWS for k in ('speed', 'direction', 'acceleration'))


def _interval(n: int, w: int, conf: np.ndarray):
    step = int(np.ceil(w / 2.0))
    i = np.arange(n)
    start = i - step
    end = i.copy() if step == w else i + step
    good = conf >= MIN_CONFIDENCE
    start = np.where((start >= 0) & good[np.clip(start, 0, n - 1)], start, i)
    end = np.where((end <= n - 1) & good[np.clip(end, 0, n - 1)], end, i)
    return start, end, good & (start != end)


def velocity(t, x, y, conf, w: int):
    n = len(t)
    speed, direction = np.zeros(n), np.zeros(n)
    if n == 0:
        return speed, direction
    start, end, ok = _interval(n, w, conf)
    dx, dy = x[end] - x[start], y[end] - y[start]
    dt = (t[end] - t[start]) / 1_000_000.0
    with np.errstate(divide='ignore', invalid='ignore'):
        sp = np.hypot(dx, dy) / dt
    speed[ok] = sp[ok]
    direction[ok] = np.arctan2(dy, dx)[ok]
    return speed, direction


def acceleration(t, conf, speed, direction):
    n = len(t)
    acc = np.zeros(n)
    if n == 0:
        return acc
    start, end, ok = _interval(n, 1, conf)
    vx0, vy0 = speed[start] * np.cos(direction[start]), speed[start] * np.sin(direction[start])
    vx1, vy1 = speed[end] * np.cos(direction[end]), speed[end] * np.sin(direction[end])
    dt = (t[end] - t[start]) / 1_000_000.0
    with np.errstate(divide='ignore', invalid='ignore'):
        a = np.hypot((vx1 - vx0) / dt, (vy1 - vy0) / dt)
    acc[ok] = a[ok]
    return acc


def compute(t_us, x_px, y_px, conf=None) -> dict:
    t = np.asarray(t_us, dtype=np.float64)
    x = np.asarray(x_px, dtype=np.float64)
    y = np.asarray(y_px, dtype=np.float64)
    conf = np.ones(len(t)) if conf is None else np.asarray(conf, dtype=np.float64)
    out = {}
    for w in WINDOWS:
        sp, di = velocity(t, x, y, conf, w)
        out[f'speed_{w}'] = sp
        out[f'direction_{w}'] = di
        out[f'acceleration_{w}'] = acceleration(t, conf, sp, di)
    return out
