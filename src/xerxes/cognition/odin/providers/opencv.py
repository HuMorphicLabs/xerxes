from typing import Any


class Camera:
    def __init__(self) -> None:
        self.device: Any = None

    def discover(self) -> list[int]:
        import cv2

        devices = []
        for index in range(3):
            cap = cv2.VideoCapture(index)
            if cap.isOpened():
                devices.append(index)
            cap.release()
        return devices

    def start(self, index: int) -> None:
        import cv2

        self.stop()
        self.device = cv2.VideoCapture(index)
        if not self.device.isOpened():
            self.stop()
            raise ValueError("Camera unavailable")

    def stop(self) -> None:
        if self.device is not None:
            self.device.release()
            self.device = None

    def frame(self) -> bytes:
        import cv2

        if self.device is None:
            raise ValueError("Start camera first")
        ok, img = self.device.read()
        if not ok:
            raise ValueError("Frame unavailable")
        return bytes(cv2.imencode(".jpg", img)[1])


class Encoder:
    def __init__(self, detector: str, model: str, version: str):
        import cv2

        self.detector = cv2.FaceDetectorYN.create(detector, "", (320, 320))
        self.rec = cv2.FaceRecognizerSF.create(model, "")
        self.model = "SFace"
        self.version = version

    def embed(self, image: bytes) -> list[float]:
        import cv2
        import numpy

        img = cv2.imdecode(numpy.frombuffer(image, numpy.uint8), 1)
        if img is None:
            raise ValueError("Invalid image")
        self.detector.setInputSize((img.shape[1], img.shape[0]))
        faces = self.detector.detect(img)[1]
        if faces is None or len(faces) != 1:
            raise ValueError("Exactly one face required")
        return [float(x) for x in self.rec.feature(self.rec.alignCrop(img, faces[0])).flatten()]
