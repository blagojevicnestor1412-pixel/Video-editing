"""Vector reconstruction of the Smoothcomp mark, fitted to the supplied icon.

Both rings are stroked rounded squares, defined by their centreline half-size,
centreline corner radius and stroke width (all in source-image pixels, where the
outer frame is ~115.6 px wide). The signed distance is exact, so the mark can
be drawn crisply at any scale.
"""
import numpy as np

# Fitted parameters (see fit_geometry.py). Units: source px.
OUTER = dict(h=52.503, r=25.122, t=10.408)  # centreline half-size, radius, stroke
INNER = dict(h=25.345, r=1.930, t=10.524)
EXTENT = OUTER["h"] + OUTER["t"] / 2        # half-width of the whole mark


def sd_round_box(px, py, h, r):
    qx = np.abs(px) - (h - r)
    qy = np.abs(py) - (h - r)
    ox = np.maximum(qx, 0.0)
    oy = np.maximum(qy, 0.0)
    return np.sqrt(ox * ox + oy * oy) + np.minimum(np.maximum(qx, qy), 0.0) - r


def sd_ring(px, py, h, r, t):
    return np.abs(sd_round_box(px, py, h, r)) - t / 2


def sd_mark(px, py, outer=OUTER, inner=INNER):
    """Signed distance to the mark (negative inside), in source units."""
    a = sd_ring(px, py, **outer)
    b = sd_ring(px, py, **inner)
    return np.minimum(a, b)
