from __future__ import annotations

from tela_agent.actions import websites

from .conftest import sign_in

PASSWORD = "a-long-client-password"


def add_site(client, domain, **extra):
    return client.post("/api/websites", json={"domain": domain, "php_version": "8.3", **extra})


def make_user(client, username, **extra):
    r = client.post("/api/users", json={"username": username, "password": PASSWORD, **extra})
    assert r.status_code == 201, r.text
    return r.json()["id"]


def test_packages_limit_websites_and_databases(host, client, admin):
    client.headers["X-CSRF-Token"] = sign_in(client)
    r = client.post(
        "/api/packages", json={"name": "Small", "limits": {"websites": 1, "databases": 1}}
    )
    assert r.status_code == 201, r.text
    small = r.json()["id"]
    assert r.json()["limits"] == {"websites": 1, "databases": 1, "mailboxes": None, "users": None}
    assert client.post("/api/packages", json={"name": "small"}).status_code == 400  # same name

    r = client.post("/api/users", json={"username": "bob", "package_id": small})
    assert r.status_code == 201 and len(r.json()["password"]) == 20  # generated, shown once
    bob_password = r.json()["password"]

    client.headers["X-CSRF-Token"] = sign_in(client, "bob", bob_password)
    assert add_site(client, "bob.nl").status_code == 201
    r = add_site(client, "second.nl")
    assert r.status_code == 403
    assert r.json()["detail"] == "The package of bob allows 1 website and they're all in use"
    assert client.post("/api/databases", json={"domain": "bob.nl", "name": "wp"}).status_code == 201
    r = client.post("/api/databases", json={"domain": "bob.nl", "name": "shop"})
    assert r.status_code == 403 and "1 database" in r.json()["detail"]

    account = client.get("/api/account").json()
    assert account["package"]["name"] == "Small"
    assert account["usage"] == {"websites": 1, "databases": 1, "mailboxes": 0, "users": 0}
    # Users don't manage accounts or packages.
    assert client.get("/api/users").status_code == 403
    assert client.get("/api/packages").status_code == 403

    # The limit is bob's, also when an administrator adds a site for him.
    client.headers["X-CSRF-Token"] = sign_in(client)
    users = {u["username"]: u for u in client.get("/api/users").json()["users"]}
    assert users["bob"]["usage"]["websites"] == 1 and users["bob"]["package"]["name"] == "Small"
    r = add_site(client, "for-bob.nl", owner_id=users["bob"]["id"])
    assert r.status_code == 403
    # A package in use can't be deleted.
    assert client.delete(f"/api/packages/{small}").status_code == 400


def test_resellers_manage_their_clients(host, client, admin):
    _fake, paths = host
    client.headers["X-CSRF-Token"] = sign_in(client)
    resellers = client.post(
        "/api/packages", json={"name": "Reseller", "limits": {"websites": 2, "users": 2}}
    ).json()
    rid = make_user(client, "ria", role="reseller", package_id=resellers["id"])
    other = make_user(client, "other")
    assert add_site(client, "admins.nl").status_code == 201

    client.headers["X-CSRF-Token"] = sign_in(client, "ria", PASSWORD)
    pkg = client.post("/api/packages", json={"name": "Client", "limits": {"websites": 5}}).json()
    # Admin packages aren't offered to a reseller's clients.
    assert [p["name"] for p in client.get("/api/packages").json()["packages"]] == ["Client"]
    r = client.post("/api/users", json={"username": "c1", "password": PASSWORD, "role": "admin"})
    assert r.status_code == 403
    c1 = make_user(client, "c1", package_id=pkg["id"])
    make_user(client, "c2")
    r = client.post("/api/users", json={"username": "c3", "password": PASSWORD})
    assert r.status_code == 403 and "2 client accounts" in r.json()["detail"]
    assert {u["username"] for u in client.get("/api/users").json()["users"]} == {"c1", "c2"}
    assert client.patch(f"/api/users/{other}", json={"email": "x@y.nl"}).status_code == 404

    # The reseller's own limit (2 websites) counts its clients' sites too.
    assert add_site(client, "ria.nl").status_code == 201
    assert add_site(client, "c1.nl", owner_id=c1).status_code == 201
    r = add_site(client, "c1-two.nl", owner_id=c1)
    assert r.status_code == 403 and "reseller package of ria" in r.json()["detail"]
    assert add_site(client, "x.nl", owner_id=other).status_code == 403  # not their client
    sites = [s["domain"] for s in client.get("/api/websites").json()["websites"]]
    assert sorted(sites) == ["c1.nl", "ria.nl"]

    # Suspend a client: their sites go offline and they can't sign in.
    assert client.post(f"/api/users/{c1}/suspend", json={"suspended": True}).status_code == 200
    assert websites._load_site(paths, "c1.nl").suspended is True
    assert websites._load_site(paths, "ria.nl").suspended is False
    login = client.post("/api/auth/login", json={"username": "c1", "password": PASSWORD})
    assert login.status_code == 401

    # Suspending the reseller takes its clients offline too; unsuspending brings back
    # only those not suspended themselves.
    client.headers["X-CSRF-Token"] = sign_in(client)
    client.post(f"/api/users/{c1}/suspend", json={"suspended": False})
    client.post(f"/api/users/{rid}/suspend", json={"suspended": True})
    assert websites._load_site(paths, "c1.nl").suspended is True
    assert websites._load_site(paths, "ria.nl").suspended is True
    login = client.post("/api/auth/login", json={"username": "c1", "password": PASSWORD})
    assert login.status_code == 401  # their reseller is suspended
    client.post(f"/api/users/{rid}/suspend", json={"suspended": False})
    assert websites._load_site(paths, "c1.nl").suspended is False
    assert websites._load_site(paths, "admins.nl").suspended is False

    # Deleting needs an empty account.
    r = client.delete(f"/api/users/{rid}")
    assert r.status_code == 400 and "1 websites" in r.json()["detail"]


def test_impersonate_and_back(host, client, admin):
    client.headers["X-CSRF-Token"] = sign_in(client)
    bob = make_user(client, "bob")
    add_site(client, "admins.nl")
    r = client.post(f"/api/users/{bob}/impersonate")
    assert r.status_code == 200 and r.json()["user"]["username"] == "bob"
    client.headers["X-CSRF-Token"] = r.json()["csrf"]
    me = client.get("/api/auth/me").json()
    assert me["user"]["username"] == "bob" and me["impersonator"]["username"] == "admin"
    assert client.get("/api/websites").json()["websites"] == []
    assert (
        client.post(
            "/api/account/password", json={"current_password": PASSWORD, "new_password": "x" * 20}
        ).status_code
        == 403
    )
    r = client.post("/api/auth/back")
    assert r.status_code == 200 and r.json()["user"]["username"] == "admin"
    client.headers["X-CSRF-Token"] = r.json()["csrf"]
    assert client.get("/api/auth/me").json()["impersonator"] is None
    assert len(client.get("/api/websites").json()["websites"]) == 1
    # Administrators can't be impersonated.
    other_admin = make_user(client, "root2", role="admin")
    assert client.post(f"/api/users/{other_admin}/impersonate").status_code == 400


def test_change_own_password(host, client, admin):
    client.headers["X-CSRF-Token"] = sign_in(client)
    make_user(client, "bob")
    client.headers["X-CSRF-Token"] = sign_in(client, "bob", PASSWORD)
    r = client.post(
        "/api/account/password",
        json={"current_password": "wrong", "new_password": "another-long-password"},
    )
    assert r.status_code == 400
    r = client.post(
        "/api/account/password",
        json={"current_password": PASSWORD, "new_password": "another-long-password"},
    )
    assert r.status_code == 200
    assert client.get("/api/auth/me").status_code == 401  # signed out everywhere
    sign_in(client, "bob", "another-long-password")


def test_last_admin_and_self(host, client, admin):
    client.headers["X-CSRF-Token"] = sign_in(client)
    assert client.delete(f"/api/users/{admin.id}").status_code == 400
    assert (
        client.post(f"/api/users/{admin.id}/suspend", json={"suspended": True}).status_code == 400
    )
