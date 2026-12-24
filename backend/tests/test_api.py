"""P1 — API rules: auth, isolation between users, config versioning, SSRF at registration, validation."""


def test_health(client):
    assert client.get("/api/health").json() == {"status": "ok"}


def test_auth_required(client):
    assert client.get("/api/projects").status_code == 401


def test_project_lifecycle_and_versioning(client, login):
    h = login("alice@test.ma")
    p = client.post("/api/projects", json={"name": "Phones", "status": "draft"}, headers=h).json()
    assert p["status"] == "draft"                                            # R-05 draft
    v1 = client.get(f"/api/projects/{p['id']}/config", headers=h).json()
    assert v1["version"] == 1
    v2 = client.put(f"/api/projects/{p['id']}/config", json={"objective": "Compare prices"}, headers=h).json()
    assert v2["version"] == 2                                                # R-07 new version
    same = client.put(f"/api/projects/{p['id']}/config", json={"objective": "Compare prices"}, headers=h).json()
    assert same["version"] == 2                                              # unchanged -> no new version
    assert len(client.get(f"/api/projects/{p['id']}/configs", headers=h).json()) == 2


def test_users_cannot_see_each_other(client, login):
    a, b = login("owner@test.ma"), login("intruder@test.ma")
    p = client.post("/api/projects", json={"name": "Secret"}, headers=a).json()
    assert client.get(f"/api/projects/{p['id']}", headers=b).status_code == 404   # R-03, R-18
    assert all(x["id"] != p["id"] for x in client.get("/api/projects", headers=b).json())


def test_unsafe_source_refused(client, login):
    h = login("bob@test.ma")
    p = client.post("/api/projects", json={"name": "Unsafe test"}, headers=h).json()
    r = client.post(f"/api/projects/{p['id']}/sources", headers=h,
                    json={"name": "meta", "url": "http://169.254.169.254/latest/meta-data/"})
    assert r.status_code == 422 and "Unsafe URL" in r.json()["detail"]      # R-20


def test_launch_requires_valid_project(client, login):
    h = login("carol@test.ma")
    p = client.post("/api/projects", json={"name": "Empty"}, headers=h).json()
    v = client.post(f"/api/projects/{p['id']}/validate", headers=h).json()
    assert not v["valid"] and v["errors"]
    assert client.post(f"/api/projects/{p['id']}/executions", headers=h).status_code == 422   # R-06
