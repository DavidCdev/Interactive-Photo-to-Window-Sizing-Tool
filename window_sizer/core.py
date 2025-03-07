"""Core stereo triangulation and measurement functions."""
import numpy as np


def compute_3d_points(pts1, pts2, f_mm, sensor_mm, baseline_mm, img_w, img_h):
    """Compute 3D points and window dimensions from matching image points.

    pts1, pts2: lists of (u,v) in pixels
    returns: (results_list, summary_dict)
    """
    f_px = f_mm * img_w / sensor_mm
    cx = img_w / 2.0
    cy = img_h / 2.0
    results = []
    for i, ((u1, v1), (u2, v2)) in enumerate(zip(pts1, pts2)):
        disp_px = float(u1 - u2)
        if abs(disp_px) < 1e-6:
            raise ValueError(f'Point {i+1} has zero horizontal disparity; cannot triangulate.')
        disp_mm = disp_px * sensor_mm / img_w
        Z = f_mm * baseline_mm / disp_mm
        X = (u1 - cx) * Z / f_px
        Y = (v1 - cy) * Z / f_px
        results.append({'idx': i + 1, 'u1': u1, 'v1': v1, 'u2': u2, 'v2': v2, 'Z_mm': Z, 'X_mm': X, 'Y_mm': Y})

    if len(results) >= 4:
        tl = np.array([results[0]['X_mm'], results[0]['Y_mm'], results[0]['Z_mm']])
        tr = np.array([results[1]['X_mm'], results[1]['Y_mm'], results[1]['Z_mm']])
        br = np.array([results[2]['X_mm'], results[2]['Y_mm'], results[2]['Z_mm']])
        bl = np.array([results[3]['X_mm'], results[3]['Y_mm'], results[3]['Z_mm']])
        width_top = np.linalg.norm(tl - tr)
        width_bot = np.linalg.norm(bl - br)
        height_left = np.linalg.norm(tl - bl)
        height_right = np.linalg.norm(tr - br)
        width_mm = 0.5 * (width_top + width_bot)
        height_mm = 0.5 * (height_left + height_right)
    else:
        width_mm = height_mm = float('nan')

    summary = {'width_mm': width_mm, 'height_mm': height_mm}
    return results, summary


