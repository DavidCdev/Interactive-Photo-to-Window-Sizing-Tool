# Interactive Photo-to-Window Sizing Tool

Simple PyQt5 utility to measure window dimensions (mm) from two photos taken with a known camera focal length and known camera motion (baseline).

Workflow
- Open the app: run `python app.py`.
- Click "Load Images (2)" and select two images forming a stereo pair (camera translated laterally between shots). The app resizes the second image to match the first.
- Enter camera parameters: `Focal length (mm)`, `Sensor width (mm)`, and `Camera motion / baseline (mm)`.
- Click matching points: select at least 4 corresponding window corner points in the first image (left view) then the second image (right view) in the same order (top-left, top-right, bottom-right, bottom-left recommended).
 - Click matching points: select at least 4 corresponding window corner points in the first image (left view) then the second image (right view) in the same order (top-left, top-right, bottom-right, bottom-left recommended). You can load more than two images and use the "Prev Pair"/"Next Pair" buttons to navigate which two images are shown.
- Click "Compute Window Dimensions". Results (width, height in mm) will be shown and overlays will appear on both images.
- Click "Export Overlays + CSV" to save annotated images and a `measurements.csv` plus `summary.txt`.

How the measurement works (brief)
- The app assumes horizontal baseline motion and uses simple stereo triangulation: Z = f * B / disparity.
- Focal length is converted to image pixels by scaling with the provided sensor width and image pixel width.
- 3D coordinates (X,Y,Z) are computed for each selected corner; window width and height are derived as Euclidean distances between corresponding 3D corner points.

Error handling & tips
- You must load exactly two images; they should be taken with a lateral (horizontal) camera translation and minimal rotation for best results.
- Provide accurate `focal length` (mm), `sensor width` (mm), and `baseline` (mm). If you only have focal length in pixels, compute sensor width appropriately or convert to pixels beforehand.
- Points must be selected in matching order in both images. The app requires at least 4 corresponding points.
- The app will abort if a point produces near-zero horizontal disparity (cannot triangulate).

Undo / UI tips
- After clicking a point in either image, that image becomes the active focus for undo. Use "Undo Last Point" to remove the most recently added point from the focused image.

Automated sanity test
- A small script `synthetic_test.py` creates a synthetic rectangular window, projects it into two views with known focal length and baseline, runs the internal computation, and writes `synthetic_left.png`, `synthetic_right.png` for quick verification. Run it with:

```powershell
python synthetic_test.py
```

Limitations
- This tool uses a simplified stereo model (assumes images are effectively rectified and camera motion is approximately horizontal). For general poses, use calibrated stereo pipelines.
- No scene reference items are needed because the method uses the known baseline and focal length to compute depth.

Files
- `app.py`: launcher that runs the GUI (imports modular code from `window_sizer`).
- `window_sizer/`: package with modular implementation (`core.py`, `io.py`).
- `synthetic_test.py`: small sanity test that writes synthetic images.
- `tests/`: unit tests for core logic (run with `pytest`).
- `requirements.txt`: dependencies.

Quick run
```powershell
python -m pip install -r requirements.txt
python synthetic_test.py        # create synthetic example
pytest -q                       # run unit tests
python run.py                   # launch GUI (uses modular `window_sizer.gui`)
```
