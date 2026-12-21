"""Run the ODIN team profile with one local API and optional Studio."""

import argparse
import os
import secrets
import socket
import subprocess
import sys
from pathlib import Path

from dotenv import load_dotenv


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--api-only", action="store_true")
    parser.add_argument("--check", action="store_true", help="Check setup without starting servers")
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    os.chdir(root)
    load_dotenv(root / ".env.odin")
    os.environ.update(XERXES_COGNITION="1", XERXES_ODIN_ONLY="1", XERXES_RUNTIME_PORT="8000")
    os.environ.setdefault("XERXES_ODIN_DB", "sqlite")
    os.environ.setdefault("XERXES_ODIN_ENCODER", "facenet")
    if os.environ["XERXES_ODIN_ENCODER"] not in ("facenet", "off"):
        raise SystemExit("Choose facenet or off for XERXES_ODIN_ENCODER")
    if not os.getenv("XERXES_ADMIN_TOKEN"):
        os.environ["XERXES_ADMIN_TOKEN"] = secrets.token_urlsafe(32)
        if not args.check:
            print("Temporary Studio admin token", os.environ["XERXES_ADMIN_TOKEN"], flush=True)
    if args.check:
        from xerxes.cognition.odin.database.service import Database

        db = Database(os.environ["XERXES_ODIN_DB"])
        try:
            db.run("stats")
            print("Database OK", db.provider)
        finally:
            db.close()
        if os.environ["XERXES_ODIN_ENCODER"] == "facenet":
            from PIL import Image

            from xerxes.cognition.odin.providers.facenet import FaceNet

            model = FaceNet()
            with model.torch.inference_mode():
                model.detector(Image.new("RGB", (160, 160)))
                vector = model.network(model.torch.zeros(1, 3, 160, 160))
                if tuple(vector.shape) != (1, 512) or not model.torch.isfinite(vector).all():
                    raise RuntimeError("Unexpected FaceNet output")
            print("Detector and 512D encoder OK", model.version)
        return 0

    def free_port(first: int) -> int:
        for port in range(first, first + 100):
            with socket.socket() as sock:
                try:
                    sock.bind(("127.0.0.1", port))
                    return port
                except OSError:
                    continue
        raise SystemExit("No free local ports")

    backend = str(free_port(8000))
    print(f"ODIN API http://127.0.0.1:{backend}", flush=True)
    frontend = None
    if not args.api_only:
        public = {k: v for k, v in os.environ.items() if not k.startswith(("XERXES_", "ODIN_"))}
        public["XERXES_RUNTIME_PORT"] = backend
        if free_port(3201) != 3201:
            print("Port 3201 is occupied. Stop Studio before launching the ODIN mock profile.")
            return 1
        public["PORT"] = "3201"
        server = root.parent / "Simulation-Xerxes" / "web" / "server.mjs"
        if not server.is_file():
            print(f"Missing Studio server at {server}")
            return 1
        frontend = subprocess.Popen(
            ["node", str(server)],
            cwd=server.parent,
            env=public,
        )
        print(
            "Open http://127.0.0.1:3201/operator/cognition/vision-database when the API is ready.",
            flush=True,
        )
    try:
        return subprocess.call(
            [sys.executable, "-m", "xerxes", "start", "--profile", "mock", "--port", backend]
        )
    except KeyboardInterrupt:
        return 0
    finally:
        if frontend:
            frontend.terminate()
            frontend.wait()


if __name__ == "__main__":
    sys.exit(main())
