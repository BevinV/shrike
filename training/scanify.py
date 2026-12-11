"""Turn rendered pages into scan-like images: blur, noise, JPEG, slight rotation, faded contrast, speckles."""
import cv2
import numpy as np


def degrade(img, rnd, return_matrix=False):
    """The degraded image; with return_matrix, also the 2x3 pixel transform applied (identity when not rotated)."""
    h, w = img.shape[:2]
    M = np.array([[1.0, 0.0, 0.0], [0.0, 1.0, 0.0]])
    out = img.astype(np.float32)
    if rnd.random() < 0.5:                                   # faded / uneven exposure
        a = rnd.uniform(0.6, 1.0); b = rnd.uniform(0, 60)
        out = out * a + b
    if rnd.random() < 0.7:
        k = rnd.choice([3, 3, 5])
        out = cv2.GaussianBlur(out, (k, k), rnd.uniform(0.3, 1.2))
    if rnd.random() < 0.6:
        out = out + np.random.default_rng(rnd.randint(0, 10**6)).normal(0, rnd.uniform(3, 14), out.shape)
    out = np.clip(out, 0, 255).astype(np.uint8)
    if rnd.random() < 0.5:                                   # slight skew
        ang = rnd.uniform(-0.8, 0.8)
        M = cv2.getRotationMatrix2D((w / 2, h / 2), ang, 1.0)
        out = cv2.warpAffine(out, M, (w, h), borderValue=(255, 255, 255))
    if rnd.random() < 0.3:                                   # speckles
        rng = np.random.default_rng(rnd.randint(0, 10**6))
        n = int(h * w * rnd.uniform(1e-5, 2e-4))
        ys, xs = rng.integers(0, h, n), rng.integers(0, w, n)
        out[ys, xs] = 0
    if rnd.random() < 0.3:
        out = cv2.cvtColor(cv2.cvtColor(out, cv2.COLOR_RGB2GRAY), cv2.COLOR_GRAY2RGB)
    if rnd.random() < 0.7:
        ok, enc = cv2.imencode(".jpg", out, [cv2.IMWRITE_JPEG_QUALITY, rnd.randint(30, 90)])
        out = cv2.imdecode(enc, cv2.IMREAD_COLOR)
    return (out, M) if return_matrix else out
