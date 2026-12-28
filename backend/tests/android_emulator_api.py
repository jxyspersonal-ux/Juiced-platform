"""Start a disposable HTTPS JUICED API for Android-emulator instrumentation tests."""
import base64, os, socket, subprocess, sys, tempfile, time
from pathlib import Path
import requests

ROOT = Path(__file__).resolve().parents[2]
ADMIN = "ci-emulator-admin-token-0123456789-abcdefghijklmnopqrstuvwxyz"
STATION = "DID-ANDROID-REAL-API-001"
TMP = Path(tempfile.mkdtemp(prefix="juiced-android-api-"))
KEY, CERT = TMP / "server.key", TMP / "server.crt"
CONFIG = TMP / "openssl.cnf"
CONFIG.write_text("""[req]
distinguished_name=dn
x509_extensions=v3
prompt=no
[dn]
CN=10.0.2.2
[v3]
subjectAltName=IP:10.0.2.2
keyUsage=digitalSignature,keyEncipherment
extendedKeyUsage=serverAuth
""")
subprocess.run(["openssl","req","-x509","-newkey","rsa:2048","-nodes","-keyout",str(KEY),
                "-out",str(CERT),"-days","1","-config",str(CONFIG)],check=True,
               stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
with socket.socket() as sock:
    sock.bind(("0.0.0.0",0)); PORT=sock.getsockname()[1]
env=os.environ.copy()
env.update({
    "DATABASE_URL": f"sqlite:///{TMP / 'android-emulator.db'}",
    "JUICED_ADMIN_TOKEN": ADMIN,
    "JUICED_ALLOW_LEGACY_DEVICE_TOKEN": "false",
    "JUICED_LOCAL_HARDWARE_ENABLED": "false",
    # Deliberately no Stripe secret: verify the real API fails closed without
    # creating a PaymentIntent or requiring live/sandbox account credentials.
    "STRIPE_SECRET_KEY": "",
    "STRIPE_TERMINAL_LOCATION_ID": "",
})
log=(TMP/"uvicorn.log").open("w")
proc=subprocess.Popen([sys.executable,"-m","uvicorn","app.main:app","--app-dir",str(ROOT/"backend"),
    "--host","0.0.0.0","--port",str(PORT),"--ssl-keyfile",str(KEY),"--ssl-certfile",str(CERT),
    "--log-level","warning"],cwd=ROOT,env=env,stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
base=f"https://127.0.0.1:{PORT}"
for _ in range(100):
    if proc.poll() is not None: raise RuntimeError((TMP/"uvicorn.log").read_text())
    try:
        if requests.get(base+"/health",verify=False,timeout=1).json().get("ok"): break
    except requests.RequestException: time.sleep(.2)
else: raise RuntimeError("Disposable HTTPS JUICED API did not start")
admin={"Authorization":f"Bearer {ADMIN}"}
machine=requests.post(base+"/api/v1/admin/machines",headers=admin,verify=False,timeout=5,
    json={"id":"ci-android-station","name":"Android Emulator CI Station","station_did":STATION})
assert machine.status_code==200,machine.text
provision=requests.post(base+"/api/v1/admin/machines/ci-android-station/device-credentials",
    headers=admin,verify=False,timeout=5,json={"label":"ephemeral Android emulator credential"})
assert provision.status_code==200,provision.text
token=provision.json()["token"]
rental=requests.post(base+"/api/v1/admin/rentals",headers=admin,verify=False,timeout=5,
    json={"id":"ci-android-rental-0001","machine_id":"ci-android-station","amount_minor":600,"duration_minutes":30})
assert rental.status_code==200,rental.text
env_lines = (
    f"JUICED_CI_API_BASE=https://10.0.2.2:{PORT}\n"
    f"JUICED_CI_DEVICE_TOKEN={token}\n"
    f"JUICED_CI_CERT_B64={base64.b64encode(CERT.read_bytes()).decode()}\n"
)
with open(os.environ["GITHUB_ENV"], "a") as out:
    out.write(env_lines)
# Also expose values to a later command in the same emulator-runner step.
Path(os.environ["RUNNER_TEMP"], "juiced-android-api.env").write_text(env_lines)
Path(os.environ["RUNNER_TEMP"], "juiced-android-api.pid").write_text(str(proc.pid))
print("Started disposable HTTPS JUICED API; provisioned one temporary station credential and rental.")
