"""ODIN FaceNet pipeline adapted from the original facenet.py."""

from io import BytesIO
from threading import Lock
from typing import Any


class FaceNet:
    model = "FaceNet"
    version = "vggface2-160-m20"

    def __init__(self) -> None:
        from importlib import import_module

        torch = import_module("torch")
        from facenet_pytorch import MTCNN, InceptionResnetV1

        self.lock = Lock()
        self.torch: Any = torch
        self.detector = MTCNN(image_size=160, margin=20, keep_all=True, post_process=True)
        self.network = InceptionResnetV1(pretrained="vggface2").eval()

    def embed(self, image: bytes) -> list[float]:
        from PIL import Image

        with self.lock, self.torch.inference_mode(), Image.open(BytesIO(image)) as photo:
            faces = self.detector(photo.convert("RGB"))
            if faces is None or len(faces) != 1:
                raise ValueError("Use a clear photo with exactly one face")
            vector = self.torch.nn.functional.normalize(self.network(faces), p=2, dim=1)[0]
            if tuple(vector.shape) != (512,) or not 0.999 < float(vector.norm()) < 1.001:
                raise ValueError("Invalid FaceNet output")
            return list(vector.cpu().tolist())
