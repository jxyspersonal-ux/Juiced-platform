"""Exercise the JUICED API over real localhost HTTP, not FastAPI TestClient."""
import os
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parents[2]
ADMIN = "ci-admin-token-0123456789-abcdefghijklmnopqrstuvwxyz"
BASE_ENV = os.environ.copy()


def main():
    with tempfile.TemporaryDirectory(prefix="juiced-http-smoke-") as tmp:
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
        env = BASE_ENV.copy()
        env.update({
            "DATABASE_URL": f"sqlite:///{Path(tmp) / 'smoke.db'}",
            "JUICED_ADMIN_TOKEN": ADMIN,
            "JUICED_ALLOW_LEGACY_DEVICE_TOKEN": "false",
            "JUICED_LOCAL_HARDWARE_ENABLED": "false",
            "STRIPE_SECRET_KEY": "",
        })
        process = subprocess.Popen(
            [sys.executable, "-m", "uvicorn", "app.main:app",
             "--app-dir", str(ROOT / "backend"), "--host", "127.0.0.1",
             "--port", str(port), "--log-level", "warning"],
            cwd=ROOT, env=env, stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE, text=True,
        )
        base = f"http://127.0.0.1:{port}"
        admin = {"Authorization": f"Bearer {ADMIN}"}
        try:
            for _ in range(100):
                if process.poll() is not None:
                    raise RuntimeError(f"API process exited: {process.stderr.read()}")
                try:
                    if requests.get(base + "/health", timeout=1).json().get("ok"):
                        break
                except requests.RequestException:
                    time.sleep(0.2)
            else:
                raise RuntimeError("API did not become healthy within 20 seconds")

            machine = requests.post(
                base + "/api/v1/admin/machines", headers=admin, timeout=5,
                json={"id": "ci-http-station", "name": "CI HTTP Station",
                      "station_did": "DID-CI-HTTP-001"},
            )
            assert machine.status_code == 200, machine.text

            provision = requests.post(
                base + "/api/v1/admin/machines/ci-http-station/device-credentials",
                headers=admin, timeout=5, json={"label": "ephemeral CI HTTP test"},
            )
            assert provision.status_code == 200, provision.text
            credential = provision.json()
            device = {"Authorization": f"Bearer {credential['token']}"}

            identity = requests.get(base + "/api/v1/device/identity",
                                    headers=device, timeout=5)
            assert identity.status_code == 200, identity.text
            assert identity.json() == {
                "machine_id": "ci-http-station",
                "station_did": "DID-CI-HTTP-001",
            }

            rental = requests.post(
                base + "/api/v1/admin/rentals", headers=admin, timeout=5,
                json={"id": "ci-http-rental-0001", "machine_id": "ci-http-station",
                      "amount_minor": 600, "duration_minutes": 30},
            )
            assert rental.status_code == 200, rental.text
            status = requests.get(
                base + "/api/v1/rentals/ci-http-rental-0001",
                headers=device, timeout=5,
            )
            assert status.status_code == 200, status.text
            assert status.json()["machine_id"] == "ci-http-station"
            assert status.json()["status"] == "awaiting_payment"

            revoked = requests.post(
                base + f"/api/v1/admin/device-credentials/{credential['credential_id']}/revoke",
                headers=admin, timeout=5,
            )
            assert revoked.status_code == 200, revoked.text
            denied = requests.get(base + "/api/v1/device/identity",
                                  headers=device, timeout=5)
            assert denied.status_code == 401, denied.text

            print("HTTP smoke test passed: health, station provisioning, identity,")
            print("rental retrieval, credential revocation, and revoked-token denial.")
        finally:
            process.terminate()
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(timeout=5)


if __name__ == "__main__":
    main()
