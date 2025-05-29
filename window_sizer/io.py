"""Project save/load helpers."""
import json
import os


def save_project(path, image_paths, label1_points, label2_points, camera_params, left_idx, right_idx):
    data = {
        'image_paths': image_paths,
        'label1_points': label1_points,
        'label2_points': label2_points,
        'camera_params': camera_params,
        'left_idx': left_idx,
        'right_idx': right_idx,
    }
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(data, f, indent=2)


def load_project(path):
    with open(path, 'r', encoding='utf-8') as f:
        data = json.load(f)
    return data


