"""Synthetic test for compute_3d_points.

Generates a simple rectangular 'window' in 3D, projects to two cameras
with known baseline and focal length, runs the computation, and prints errors.
"""
import os
import numpy as np
import cv2
from window_sizer.core import compute_3d_points


def project_points(pts3d, f_px, cx, cy, baseline=0.0, right=False):
    # if right=True, camera is shifted by +baseline in X (i.e., point X' = X - baseline)
    proj = []
    for X, Y, Z in pts3d:
        Xc = X - (baseline if right else 0.0)
        u = f_px * (Xc / Z) + cx
        v = f_px * (Y / Z) + cy
        proj.append((u, v))
    return proj


def run():
    img_w = 800
    img_h = 600
    f_mm = 35.0
    sensor_mm = 36.0
    baseline_mm = 100.0
    f_px = f_mm * img_w / sensor_mm
    cx = img_w / 2.0
    cy = img_h / 2.0

    # ground-truth rectangle in mm (width x height)
    W = 1200.0
    H = 1000.0
    Z = 2500.0
    # rectangle centered at X=0, Y=0 in camera coords
    halfW = W / 2.0
    halfH = H / 2.0
    tl = (-halfW, -halfH, Z)
    tr = (halfW, -halfH, Z)
    br = (halfW, halfH, Z)
    bl = (-halfW, halfH, Z)
    pts3d = [tl, tr, br, bl]

    left_pts = project_points(pts3d, f_px, cx, cy, baseline=baseline_mm, right=False)
    right_pts = project_points(pts3d, f_px, cx, cy, baseline=baseline_mm, right=True)

    results, summary = compute_3d_points(left_pts, right_pts, f_mm, sensor_mm, baseline_mm, img_w, img_h)

    print('GT W H (mm):', W, H)
    print('Computed summary:', summary)
    print('\nPer-point results:')
    for r in results:
        print(r)

    w_err = abs(summary['width_mm'] - W)
    h_err = abs(summary['height_mm'] - H)
    print(f'Width error (mm): {w_err:.3f}, Height error (mm): {h_err:.3f}')

    # optional visualize projections
    visL = 255 * np.ones((img_h, img_w, 3), dtype=np.uint8)
    visR = visL.copy()
    for i, ((u1, v1), (u2, v2)) in enumerate(zip(left_pts, right_pts)):
        cv2.circle(visL, (int(u1), int(v1)), 6, (0, 0, 255), -1)
        cv2.putText(visL, str(i + 1), (int(u1) + 6, int(v1) - 6), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 255), 2)
        cv2.circle(visR, (int(u2), int(v2)), 6, (0, 0, 255), -1)
        cv2.putText(visR, str(i + 1), (int(u2) + 6, int(v2) - 6), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 255), 2)

    outdir = os.path.dirname(__file__)
    cv2.imwrite(os.path.join(outdir, 'synthetic_left.png'), visL)
    cv2.imwrite(os.path.join(outdir, 'synthetic_right.png'), visR)
    print('Wrote synthetic_left.png and synthetic_right.png')


if __name__ == '__main__':
    run()



