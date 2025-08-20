import sys
import os
import math
import numpy as np
import json
import cv2
import pandas as pd
from PyQt5.QtCore import Qt, QPoint
from PyQt5.QtGui import QImage, QPixmap, QPainter, QPen
from PyQt5.QtWidgets import (
    QApplication,
    QMainWindow,
    QWidget,
    QLabel,
    QPushButton,
    QFileDialog,
    QHBoxLayout,
    QVBoxLayout,
    QLineEdit,
    QMessageBox,
    QGroupBox,
)


def cv2_to_qpixmap(img):
    h, w = img.shape[:2]
    rgb = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
    qimg = QImage(rgb.data, w, h, 3 * w, QImage.Format_RGB888)
    return QPixmap.fromImage(qimg)


from window_sizer.core import compute_3d_points


class ClickableLabel(QLabel):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.points = []
        self.click_callback = None

    def set_click_callback(self, cb):
        self.click_callback = cb

    def mousePressEvent(self, event):
        if event.button() != Qt.LeftButton or self.pixmap() is None:
            return
        # map click from label coordinates to image pixel coordinates
        pm = self.pixmap()
        if pm is None:
            return
        lw = self.width()
        lh = self.height()
        pw = pm.width()
        ph = pm.height()
        # compute scale used when setting the pixmap (KeepAspectRatio)
        ratio = min(lw / pw, lh / ph)
        disp_w = pw * ratio
        disp_h = ph * ratio
        offset_x = (lw - disp_w) / 2.0
        offset_y = (lh - disp_h) / 2.0
        lx = event.pos().x()
        ly = event.pos().y()
        # check if inside displayed image area
        if lx < offset_x or lx > offset_x + disp_w or ly < offset_y or ly > offset_y + disp_h:
            return
        # map to image pixels
        img_x = (lx - offset_x) / ratio
        img_y = (ly - offset_y) / ratio
        x = int(round(img_x))
        y = int(round(img_y))
        self.points.append((x, y))
        if self.click_callback:
            try:
                self.click_callback(self)
            except Exception:
                pass
        self.update()

    def paintEvent(self, event):
        super().paintEvent(event)
        if not self.points:
            return
        pm = self.pixmap()
        if pm is None:
            return
        lw = self.width()
        lh = self.height()
        pw = pm.width()
        ph = pm.height()
        ratio = min(lw / pw, lh / ph)
        disp_w = pw * ratio
        disp_h = ph * ratio
        offset_x = (lw - disp_w) / 2.0
        offset_y = (lh - disp_h) / 2.0
        painter = QPainter(self)
        pen = QPen(Qt.red)
        pen.setWidth(6)
        painter.setPen(pen)
        for i, (x_img, y_img) in enumerate(self.points):
            x = int(x_img * ratio + offset_x)
            y = int(y_img * ratio + offset_y)
            painter.drawPoint(QPoint(x, y))
            painter.drawText(x + 6, y - 6, str(i + 1))


class WindowSizer(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle('Window Sizing Tool')
        self.images = []
        self.init_ui()

    def init_ui(self):
        central = QWidget()
        self.setCentralWidget(central)

        left = QVBoxLayout()
        right = QVBoxLayout()

        # Image display
        self.label1 = ClickableLabel()
        self.label1.setFixedSize(640, 480)
        self.label1.setStyleSheet('background: #222')
        self.label2 = ClickableLabel()
        self.label2.setFixedSize(640, 480)
        self.label2.setStyleSheet('background: #222')
        # click callbacks so we know which label is focused for undo
        # use label_click_handler so we can push history after a click
        self.label1.set_click_callback(self.label_click_handler)
        self.label2.set_click_callback(self.label_click_handler)
        self.focus_label = self.label1

        # navigation for multiple images (prev/next pair)
        nav_box = QHBoxLayout()
        btn_prev = QPushButton('Prev Pair')
        btn_prev.clicked.connect(self.prev_pair)
        btn_next = QPushButton('Next Pair')
        btn_next.clicked.connect(self.next_pair)
        nav_box.addWidget(btn_prev)
        nav_box.addWidget(btn_next)
        left.addLayout(nav_box)

        imgs_box = QHBoxLayout()
        imgs_box.addWidget(self.label1)
        imgs_box.addWidget(self.label2)
        left.addLayout(imgs_box)

        # Controls
        btn_load = QPushButton('Load Images (2)')
        btn_load.clicked.connect(self.load_images)
        right.addWidget(btn_load)
        btn_save_project = QPushButton('Save Project')
        btn_save_project.clicked.connect(self.save_project)
        right.addWidget(btn_save_project)
        btn_load_project = QPushButton('Load Project')
        btn_load_project.clicked.connect(self.load_project)
        right.addWidget(btn_load_project)

        gb = QGroupBox('Camera / Motion (mm)')
        gbl = QVBoxLayout()
        self.input_f = QLineEdit('35')
        self.input_f.setPlaceholderText('Focal length (mm)')
        self.input_sensor = QLineEdit('36')
        self.input_sensor.setPlaceholderText('Sensor width (mm)')
        self.input_base = QLineEdit('100')
        self.input_base.setPlaceholderText('Camera motion / baseline (mm)')
        gbl.addWidget(self.input_f)
        gbl.addWidget(self.input_sensor)
        gbl.addWidget(self.input_base)
        gb.setLayout(gbl)
        right.addWidget(gb)

        btn_clear = QPushButton('Clear Points')
        btn_clear.clicked.connect(self.clear_points)
        right.addWidget(btn_clear)

        btn_undo = QPushButton('Undo')
        btn_undo.clicked.connect(self.undo_history)
        right.addWidget(btn_undo)

        btn_compute = QPushButton('Compute Window Dimensions')
        btn_compute.clicked.connect(self.compute)
        right.addWidget(btn_compute)

        btn_export = QPushButton('Export Overlays + CSV')
        btn_export.clicked.connect(self.export_all)
        right.addWidget(btn_export)

        left.addLayout(right)
        central.setLayout(left)

    def load_images(self):
        paths, _ = QFileDialog.getOpenFileNames(self, 'Select images', '', 'Images (*.png *.jpg *.jpeg *.bmp)')
        if not paths or len(paths) < 2:
            QMessageBox.warning(self, 'Need 2 images', 'Please select at least two images (stereo sequence).')
            return
        self.images = [cv2.imread(p) for p in paths]
        if any(im is None for im in self.images):
            QMessageBox.critical(self, 'Load error', 'One or more images failed to load.')
            return
        # ensure all images match first size
        h0, w0 = self.images[0].shape[:2]
        for i in range(1, len(self.images)):
            h1, w1 = self.images[i].shape[:2]
            if (h0, w0) != (h1, w1):
                self.images[i] = cv2.resize(self.images[i], (w0, h0), interpolation=cv2.INTER_AREA)
        self.left_idx = 0
        self.right_idx = 1
        self.label1.points = []
        self.label2.points = []
        # store paths
        self.image_paths = paths
        # initialize history
        self.history = []
        self.push_history()
        self.show_images()

    def show_images(self):
        if not self.images:
            return
        p1 = cv2_to_qpixmap(self.images[self.left_idx])
        p2 = cv2_to_qpixmap(self.images[self.right_idx])
        self.label1.setPixmap(p1.scaled(self.label1.size(), Qt.KeepAspectRatio))
        self.label2.setPixmap(p2.scaled(self.label2.size(), Qt.KeepAspectRatio))

    def clear_points(self):
        self.label1.points = []
        self.label2.points = []
        self.show_images()

    def push_history(self):
        # store deep copy of current points and indices
        state = {
            'left_idx': getattr(self, 'left_idx', 0),
            'right_idx': getattr(self, 'right_idx', 1),
            'label1_points': list(self.label1.points),
            'label2_points': list(self.label2.points),
        }
        # if history missing, create
        if not hasattr(self, 'history'):
            self.history = []
        self.history.append(state)

    def undo_history(self):
        if not hasattr(self, 'history') or len(self.history) <= 1:
            QMessageBox.information(self, 'Undo', 'Nothing to undo.')
            return
        # pop current state
        self.history.pop()
        prev = self.history[-1]
        self.left_idx = prev.get('left_idx', 0)
        self.right_idx = prev.get('right_idx', 1)
        self.label1.points = list(prev.get('label1_points', []))
        self.label2.points = list(prev.get('label2_points', []))
        self.show_images()

    def label_click_handler(self, label):
        # called after ClickableLabel appended the new point
        self.focus_label = label
        self.push_history()

    def undo_last_point(self):
        label = getattr(self, 'focus_label', None)
        if label and label.points:
            label.points.pop()
            self.show_images()

    def on_label_clicked(self, label):
        # track which label was clicked so undo works on correct one
        self.focus_label = label

    def prev_pair(self):
        if not hasattr(self, 'left_idx'):
            return
        if self.left_idx > 0:
            self.left_idx -= 1
            self.right_idx -= 1
            # clear any existing points for the displayed labels
            self.label1.points = []
            self.label2.points = []
            self.push_history()
            self.show_images()

    def next_pair(self):
        if not hasattr(self, 'right_idx'):
            return
        if self.right_idx < len(self.images) - 1:
            self.left_idx += 1
            self.right_idx += 1
            self.label1.points = []
            self.label2.points = []
            self.push_history()
            self.show_images()

    def compute(self):
        if not self.images:
            QMessageBox.warning(self, 'No images', 'Load two images first.')
            return
        pts1 = self.label1.points
        pts2 = self.label2.points
        if len(pts1) != len(pts2) or len(pts1) < 4:
            QMessageBox.warning(self, 'Points needed', 'Select at least 4 corresponding points in each image in the same order.')
            return
        try:
            f_mm = float(self.input_f.text())
            sensor_mm = float(self.input_sensor.text())
            baseline_mm = float(self.input_base.text())
        except Exception:
            QMessageBox.critical(self, 'Invalid inputs', 'Focal length, sensor width, and baseline must be numeric.')
            return

        img_w = self.images[self.left_idx].shape[1]
        img_h = self.images[self.left_idx].shape[0]
        try:
            results, summary = compute_3d_points(pts1, pts2, f_mm, sensor_mm, baseline_mm, img_w, img_h)
        except Exception as e:
            QMessageBox.critical(self, 'Computation error', str(e))
            return

        self.results = results
        self.summary = summary
        QMessageBox.information(self, 'Computed', f"Width: {summary['width_mm']:.1f} mm\nHeight: {summary['height_mm']:.1f} mm")
        self.draw_overlays()

    def draw_overlays(self):
        if not hasattr(self, 'results'):
            return
        # annotate copies
        a1 = self.images[self.left_idx].copy()
        a2 = self.images[self.right_idx].copy()
        for r in self.results:
            cv2.circle(a1, (int(r['u1']), int(r['v1'])), 6, (0, 0, 255), -1)
            cv2.putText(a1, str(r['idx']), (int(r['u1']) + 6, int(r['v1']) - 6), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 255), 2)
            cv2.circle(a2, (int(r['u2']), int(r['v2'])), 6, (0, 0, 255), -1)
            cv2.putText(a2, str(r['idx']), (int(r['u2']) + 6, int(r['v2']) - 6), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 255), 2)

        txt = f"W: {self.summary['width_mm']:.1f} mm, H: {self.summary['height_mm']:.1f} mm"
        cv2.putText(a1, txt, (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 1.0, (0, 255, 0), 2)
        cv2.putText(a2, txt, (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 1.0, (0, 255, 0), 2)

        self.annot1 = a1
        self.annot2 = a2
        self.show_images_with_overlays()

    def show_images_with_overlays(self):
        if not hasattr(self, 'annot1'):
            return
        p1 = cv2_to_qpixmap(self.annot1)
        p2 = cv2_to_qpixmap(self.annot2)
        self.label1.setPixmap(p1.scaled(self.label1.size(), Qt.KeepAspectRatio))
        self.label2.setPixmap(p2.scaled(self.label2.size(), Qt.KeepAspectRatio))

    def export_all(self):
        if not hasattr(self, 'results'):
            QMessageBox.warning(self, 'Nothing to export', 'Compute measurements first.')
            return
        outdir = QFileDialog.getExistingDirectory(self, 'Select output directory')
        if not outdir:
            return
        p1 = os.path.join(outdir, 'annotated_image1.png')
        p2 = os.path.join(outdir, 'annotated_image2.png')
        csvp = os.path.join(outdir, 'measurements.csv')
        cv2.imwrite(p1, self.annot1)
        cv2.imwrite(p2, self.annot2)
        df = pd.DataFrame(self.results)
        df.to_csv(csvp, index=False)

        # also export summary
        summaryp = os.path.join(outdir, 'summary.txt')
        with open(summaryp, 'w') as f:
            f.write(f"width_mm,{self.summary['width_mm']:.3f}\n")
            f.write(f"height_mm,{self.summary['height_mm']:.3f}\n")

        QMessageBox.information(self, 'Exported', f'Files saved to {outdir}')

    def save_project(self):
        if not hasattr(self, 'image_paths'):
            QMessageBox.warning(self, 'Save', 'No images loaded to save in project.')
            return
+        # prepare camera params
+        camera_params = {
+            'f_mm': self.input_f.text(),
+            'sensor_mm': self.input_sensor.text(),
+            'baseline_mm': self.input_base.text(),
+        }
+        path, _ = QFileDialog.getSaveFileName(self, 'Save project', '', 'Project JSON (*.json)')
+        if not path:
+            return
+        try:
+            from window_sizer.io import save_project
+            save_project(path, self.image_paths, self.label1.points, self.label2.points, camera_params, self.left_idx, self.right_idx)
+            QMessageBox.information(self, 'Saved', f'Project saved to {path}')
+        except Exception as e:
+            QMessageBox.critical(self, 'Save error', str(e))
+
+    def load_project(self):
+        path, _ = QFileDialog.getOpenFileName(self, 'Load project', '', 'Project JSON (*.json)')
+        if not path:
+            return
+        try:
+            from window_sizer.io import load_project
+            d = load_project(path)
+            # load images (paths must be valid)
+            self.image_paths = d.get('image_paths', [])
+            self.images = [cv2.imread(p) for p in self.image_paths]
+            if any(im is None for im in self.images):
+                QMessageBox.warning(self, 'Load project', 'Some image paths could not be loaded; project may be incomplete.')
+            # set points
+            self.label1.points = d.get('label1_points', [])
+            self.label2.points = d.get('label2_points', [])
+            # camera params
+            cam = d.get('camera_params', {})
+            self.input_f.setText(str(cam.get('f_mm', self.input_f.text())))
+            self.input_sensor.setText(str(cam.get('sensor_mm', self.input_sensor.text())))
+            self.input_base.setText(str(cam.get('baseline_mm', self.input_base.text())))
+            self.left_idx = d.get('left_idx', 0)
+            self.right_idx = d.get('right_idx', 1)
+            self.push_history()
+            self.show_images()
+            QMessageBox.information(self, 'Loaded', f'Project loaded from {path}')
+        except Exception as e:
+            QMessageBox.critical(self, 'Load error', str(e))


def main():
    app = QApplication(sys.argv)
    win = WindowSizer()
    win.show()
    sys.exit(app.exec_())


if __name__ == '__main__':
    main()





