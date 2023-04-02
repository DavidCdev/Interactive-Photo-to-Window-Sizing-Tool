import math
from window_sizer.core import compute_3d_points


def test_compute_3d_exact():
    img_w = 800
    img_h = 600
    f_mm = 35.0
    sensor_mm = 36.0
    baseline_mm = 100.0
    # define a 1200x1000 rect at Z=2500 mm
    W = 1200.0
    H = 1000.0
    Z = 2500.0
    halfW = W / 2.0
    halfH = H / 2.0
    tl = (-halfW, -halfH, Z)
    tr = (halfW, -halfH, Z)
    br = (halfW, halfH, Z)
    bl = (-halfW, halfH, Z)
    pts3d = [tl, tr, br, bl]
    f_px = f_mm * img_w / sensor_mm
    cx = img_w / 2.0
    cy = img_h / 2.0

    def project(pts, baseline=0.0, right=False):
        proj = []
        for X, Y, Zp in pts:
            Xc = X - (baseline if right else 0.0)
            u = f_px * (Xc / Zp) + cx
            v = f_px * (Y / Zp) + cy
            proj.append((u, v))
        return proj

    L = project(pts3d, baseline=baseline_mm, right=False)
    R = project(pts3d, baseline=baseline_mm, right=True)
    results, summary = compute_3d_points(L, R, f_mm, sensor_mm, baseline_mm, img_w, img_h)
    assert abs(summary['width_mm'] - W) < 1e-6
    assert abs(summary['height_mm'] - H) < 1e-6
