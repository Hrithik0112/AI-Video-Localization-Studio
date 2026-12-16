"""Run the upstream Wav2Lip CLI in its optional environment."""

import runpy
import sys
from math import ceil, floor
from pathlib import Path


def detect_at_reduced_resolution(detect, images):
    import cv2
    import numpy as np

    height, width = images.shape[1:3]
    scale = min(1, 480 / max(width, height), 270 / min(width, height))
    if scale == 1:
        return detect(images)

    small_width = max(1, round(width * scale))
    small_height = max(1, round(height * scale))
    smaller = np.stack([
        cv2.resize(frame, (small_width, small_height), interpolation=cv2.INTER_AREA)
        for frame in images
    ])
    boxes = []
    for box in detect(smaller):
        if box is None:
            boxes.append(None)
            continue
        x1, y1, x2, y2 = box
        left = floor(x1 * width / small_width)
        top = floor(y1 * height / small_height)
        right = min(width, ceil(x2 * width / small_width))
        bottom = min(height, ceil(y2 * height / small_height))
        boxes.append((left, top, right, bottom) if left < right and top < bottom else None)

    # Keep the upstream detector's full-resolution behavior for frames with no usable box.
    missed = [index for index, box in enumerate(boxes) if box is None]
    if missed:
        for index, box in zip(missed, detect(images[missed]), strict=True):
            boxes[index] = box
    return boxes


def main() -> None:
    import librosa.filters
    import torch

    upstream = Path(sys.argv[1])
    sys.path.insert(0, str(upstream.parent))
    sys.argv = [str(upstream), *sys.argv[2:]]
    torch.set_num_threads(4)

    from face_detection import FaceAlignment

    detect_batch = FaceAlignment.get_detections_for_batch

    def detect_faces(self, images):
        if self.device == "cpu":
            return detect_at_reduced_resolution(lambda frames: detect_batch(self, frames), images)
        return detect_batch(self, images)

    # Upstream predates the keyword-only librosa mel filter signature.
    mel_filter = librosa.filters.mel

    def compatible_mel(sr, n_fft, **kwargs):
        return mel_filter(sr=sr, n_fft=n_fft, **kwargs)

    librosa.filters.mel = compatible_mel
    FaceAlignment.get_detections_for_batch = detect_faces
    runpy.run_path(str(upstream), run_name="__main__")


if __name__ == "__main__":
    main()
