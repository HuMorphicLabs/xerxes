"""CPU SCRFD and ArcFace. No network requests at inference time."""

import hashlib
from pathlib import Path
from typing import Any

import cv2
import numpy as np
import onnxruntime as ort

FILES = {
    "det_500m.onnx": "5e4447f50245bbd7966bd6c0fa52938c61474a04ec7def48753668a9d8b4ea3a",
    "w600k_mbf.onnx": "9cc6e4a75f0e2bf0b1aed94578f144d15175f357bdc05e815e5c4a02b319eb4f",
}
TARGET = np.asarray(
    [
        [38.2946, 51.6963],
        [73.5318, 51.5014],
        [56.0252, 71.7366],
        [41.5493, 92.3655],
        [70.7299, 92.2041],
    ],
    dtype=np.float32,
)


class ArcFace:
    def __init__(self) -> None:
        folder = Path.home() / ".xerxes/odin-models/buffalo_s"
        opts = ort.SessionOptions()
        opts.intra_op_num_threads = 2
        opts.inter_op_num_threads = 1
        models = []
        for name, digest in FILES.items():
            raw = (folder / name).read_bytes()
            if hashlib.sha256(raw).hexdigest() != digest:
                raise ValueError("Incorrect Buffalo S model")
            models.append(ort.InferenceSession(raw, opts, providers=["CPUExecutionProvider"]))
        self.det, self.rec = models

    def detect(
        self, raw: bytes, metrics: list[dict[str, float]] | None = None
    ) -> list[tuple[list[int], Any, float]]:
        im = cv2.imdecode(np.frombuffer(raw, np.uint8), 1)
        if im is None:
            raise ValueError("Invalid image")
        h, w = im.shape[:2]
        scale = 640 / max(h, w)
        frame = np.zeros((640, 640, 3), np.uint8)
        hh, ww = max(1, round(h * scale)), max(1, round(w * scale))
        frame[:hh, :ww] = cv2.resize(im, (ww, hh))
        x = cv2.dnn.blobFromImage(frame, 1 / 128, (640, 640), (127.5,) * 3, swapRB=True)
        out = self.det.run(None, {self.det.get_inputs()[0].name: x})
        boxes, scores, marks = [], [], []
        for i, stride in enumerate((8, 16, 32)):
            for j in np.flatnonzero(out[i].reshape(-1) > 0.65):
                y, x0 = divmod(int(j) // 2, 640 // stride)
                left, t, r, b = out[i + 3][j]
                unit = stride / scale
                boxes.append([round(float(a) * unit) for a in (x0 - left, y - t, left + r, t + b)])
                scores.append(float(out[i][j, 0]))
                marks.append(
                    (out[i + 6][j].reshape(5, 2) + np.asarray([x0, y], dtype=np.float32)) * unit
                )
        faces = []
        for k in cv2.dnn.NMSBoxes(boxes, scores, 0.65, 0.4):
            pts = marks[k]
            aligned = None
            eyes = np.linalg.norm(pts[1] - pts[0])
            if (
                scores[k] >= 0.75
                and eyes >= 14
                and abs(pts[2, 0] - pts[:2, 0].mean()) < 0.42 * eyes
            ):
                mat, _ = cv2.estimateAffinePartial2D(pts, TARGET, method=cv2.LMEDS)
                if mat is not None:
                    crop = cv2.warpAffine(im, mat, (112, 112))
                    if cv2.Laplacian(cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY), cv2.CV_64F).var() > 12:
                        aligned = crop
            if metrics is not None:
                # Normalize distances to eye separation and compensate for camera roll.
                axis = (pts[1] - pts[0]) / max(float(eyes), 1)
                down = np.array([-axis[1], axis[0]])
                mid = pts[:2].mean(axis=0)
                mouth = pts[3:].mean(axis=0)
                norm = max(float(eyes), 1)
                metrics.append(
                    {
                        "yaw": float((pts[2] - mid) @ axis / norm),
                        "pitch": float((pts[2] - mid) @ down / norm),
                        "mouth_width": float(np.linalg.norm(pts[4] - pts[3]) / norm),
                        "mouth_height": float((mouth - mid) @ down / norm),
                    }
                )
            faces.append((boxes[k], aligned, scores[k]))
        return faces

    def vector(self, aligned: Any) -> list[float]:
        if aligned is None:
            raise ValueError("Face quality too low")
        x = cv2.dnn.blobFromImage(aligned, 1 / 127.5, (112, 112), (127.5,) * 3, swapRB=True)
        vec = self.rec.run(None, {self.rec.get_inputs()[0].name: x})[0].reshape(-1)
        norm = np.linalg.norm(vec)
        if len(vec) != 512 or not np.isfinite(norm) or norm <= 0:
            raise ValueError("Invalid embedding")
        return list(map(float, vec / norm))

    def embed(self, raw: bytes) -> list[float]:
        faces = self.detect(raw)
        if len(faces) != 1:
            raise ValueError("Expected one face")
        return self.vector(faces[0][1])
