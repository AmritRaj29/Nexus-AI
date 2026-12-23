"""Synthetic test. Uses only the disposable CI service, never application credentials."""

import os, time
from fastapi.testclient import TestClient
from app.config import settings
from pydantic import SecretStr
from app.main import app
from app.directory import store

if os.environ.get("GITHUB_ACTIONS") != "true":
    raise SystemExit("CI only")
settings.nexus_database_url = SecretStr(
    "postgresql://postgres:testonly@127.0.0.1:5432/nexus_ci"
)
client = TestClient(app)
url = "/api/directory"
start = time.monotonic()
with store() as run:
    run("SET LOCAL statement_timeout = 180000")  # Bulk seed only
    run("""INSERT INTO nexus_people(name,email,status)
    SELECT 'Demo '||n, 'demo'||n||'@example.invalid', CASE WHEN mod(n,10)=0 THEN 'suspended' ELSE 'active' END
    FROM generate_series(1,2000000) AS n""")
    run("ANALYZE nexus_people")
assert client.get(url + "/counts").json() == dict(active=1800000, suspended=200000)
print("SCALE seeded and counted 2000000 in", round(time.monotonic() - start, 2), "s")
start = time.monotonic()
person = client.post(
    url + "/search", json=dict(email="Demo1234567@example.invalid")
).json()["items"][0]
assert person["id"] == 1234567
print("SCALE single lookup ms", round(1000 * (time.monotonic() - start), 2))
assert (
    client.get(url + "?before=50000&status=suspended").json()["items"][0]["id"] == 49990
)
assert client.post(url, json=person).status_code == 409
person["status"] = "suspended"
path = url + "/1234567?revision="
assert client.put(path + "1", json=person).json()["revision"] == 2
assert client.delete(path + "1").status_code == 409
assert client.delete(path + "2").status_code == 200
assert client.get(url + "/counts").json() == dict(active=1799999, suspended=200000)
print("SCALE pagination, uniqueness, update, stale write protection and delete passed")

from concurrent.futures import ThreadPoolExecutor


def lookup(i):
    uid = i * 997 + 1
    result = client.post(url + "/search", json={"email": f"demo{uid}@example.invalid"})
    assert result.status_code == 200 and result.json()["items"][0]["id"] == uid


start = time.monotonic()
with ThreadPoolExecutor(max_workers=16) as workers:
    list(workers.map(lookup, range(256)))
print(
    "SCALE 256 API lookups with 16 workers passed in",
    round(time.monotonic() - start, 2),
    "s",
)
