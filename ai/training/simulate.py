"""Makes pretend IR night pictures from ordinary photos. Only a stand-in for real IR footage."""
import cv2, numpy as np

def night(img, rng, level=None):
    """level 0 = well lit by the torch, 1 = nearly black."""
    level = rng.uniform(0, 1) if level is None else level
    b, g, r = [c.astype(np.float32) / 255 for c in cv2.split(img)]
    w = np.clip(rng.normal([.15, .2, .65], .08), 0, 1); w /= w.sum()     # near-IR looks most like red
    ir = (b * w[0] + g * w[1] + r * w[2]) ** rng.uniform(.8, 1.2)
    ir = ir * .75 + .15                                                    # dyes fade in IR: less contrast
    h, k = ir.shape
    y, x = np.mgrid[0:h, 0:k].astype(np.float32)                            # torch beam: bright middle, dark edge
    cx, cy = k * rng.uniform(.35, .65), h * rng.uniform(.35, .65)
    beam = np.exp(-((x - cx) ** 2 + (y - cy) ** 2) / (2 * (max(h, k) * rng.uniform(.3, .7)) ** 2))
    ir *= (.25 + .75 * beam) * (1 - .92 * level)
    noise = .012 + .05 * level
    ir = cv2.GaussianBlur(ir, (0, 0), rng.uniform(.3, 1.2))
    ir = ir + rng.normal(0, 1, ir.shape).astype(np.float32) * np.sqrt(noise ** 2 + .0015 * ir)
    gain = min(4, .45 / max(ir.mean(), .02))                                # camera turns itself up
    out = np.clip(ir * (1 + (gain - 1) * rng.uniform(.3, 1)) * 255, 0, 255).astype(np.uint8)
    out = cv2.imdecode(cv2.imencode(".jpg", out, [1, int(rng.integers(45, 90))])[1], 0)
    return cv2.cvtColor(out, cv2.COLOR_GRAY2BGR)

def place(img, boxes, back, scale, rng, size=640):
    """Shrink the photo onto another background so people look farther away."""
    h, w = img.shape[:2]; f = size / max(h, w) * scale
    s = cv2.resize(img, (max(1, int(w * f)), max(1, int(h * f))), interpolation=cv2.INTER_AREA)
    canvas = cv2.resize(back, (size, size), interpolation=cv2.INTER_AREA) if back is not None else np.full((size, size, 3), 114, np.uint8)
    X = int(rng.integers(0, size - s.shape[1] + 1)); Y = int(rng.integers(0, size - s.shape[0] + 1))
    canvas[Y:Y + s.shape[0], X:X + s.shape[1]] = s
    return canvas, (boxes * f + [X, Y, X, Y] if len(boxes) else boxes)
