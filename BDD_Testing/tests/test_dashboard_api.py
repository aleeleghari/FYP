"""Sprint 10 tests — new dashboard API endpoints (traceability / history)."""

from datetime import datetime, timedelta, timezone

import pytest

import app as app_module
from auth import SECRET_KEY
from usage_history import HistoryManager, SessionRecord


def _token(role="user", username="user", uid="user1"):
    import jwt
    payload = {"user_id": uid, "username": username, "role": role,
               "exp": datetime.now(timezone.utc) + timedelta(hours=1),
               "iat": datetime.now(timezone.utc)}
    return jwt.encode(payload, SECRET_KEY, algorithm="HS256")


@pytest.fixture
def client():
    app_module.app.config["TESTING"] = True
    return app_module.app.test_client()


@pytest.fixture
def auth_headers():
    return {"Authorization": f"Bearer {_token()}"}


def _seed(path, project, entries):
    """entries: list of (total_smells, smells_by_type, timestamp)."""
    mgr = HistoryManager(path)
    for total, by_type, ts in entries:
        r = SessionRecord(project_path=project, total_steps=100,
                          total_smells=total, smells_by_type=by_type)
        r.timestamp = ts
        mgr.record_session(r)


# ---------------- auth gating ----------------
def test_traceability_requires_auth(client):
    assert client.get("/api/traceability").status_code == 401


def test_history_requires_auth(client):
    assert client.get("/api/history").status_code == 401


def test_project_file_content_requires_auth(client):
    assert client.get("/api/project-file/content?path=step_impl/example.py").status_code == 401


def test_project_file_content_returns_mapped_source(client, auth_headers, monkeypatch, tmp_path):
    project = tmp_path / "project"
    implementation = project / "step_impl" / "nested" / "steps.py"
    implementation.parent.mkdir(parents=True)
    implementation.write_text("def first():\n    pass\n", encoding="utf-8")
    monkeypatch.setattr(app_module, "PROJECT_ROOT", str(project))

    response = client.get(
        "/api/project-file/content?path=step_impl/nested/steps.py&line=2",
        headers=auth_headers,
    )

    assert response.status_code == 200
    assert response.get_json() == {
        "path": "step_impl/nested/steps.py",
        "content": "def first():\n    pass\n",
        "line": 2,
    }


def test_project_file_content_rejects_paths_outside_implementation_roots(
        client, auth_headers, monkeypatch, tmp_path):
    project = tmp_path / "project"
    project.mkdir()
    (tmp_path / "secret.py").write_text("secret", encoding="utf-8")
    monkeypatch.setattr(app_module, "PROJECT_ROOT", str(project))

    response = client.get(
        "/api/project-file/content?path=../secret.py",
        headers=auth_headers,
    )

    assert response.status_code == 404


def test_dashboard_explains_findings_are_not_execution_results(client):
    response = client.get("/")
    assert response.status_code == 200
    # the introduction and the spec-count tile both say specs are read, not run
    assert b"without running them" in response.data
    assert b"read, not executed" in response.data
    assert b"Clean spec files" in response.data and b"no smells found" in response.data


# ---------------- markdown / html export endpoints ----------------
def test_export_markdown_endpoint(client, auth_headers):
    r = client.get("/api/export-markdown", headers=auth_headers)
    assert r.status_code == 200
    assert "markdown" in r.headers.get("Content-Type", "")
    assert b"Gauge Test-Smell Analysis Report" in r.data


def test_export_html_endpoint(client, auth_headers):
    r = client.get("/api/export-html", headers=auth_headers)
    assert r.status_code == 200
    assert "html" in r.headers.get("Content-Type", "")
    assert b"<table" in r.data


# ---------------- traceability endpoint ----------------
def test_traceability_returns_matrix_and_records_session(client, auth_headers,
                                                         monkeypatch, tmp_path):
    hist = str(tmp_path / "history.json")
    monkeypatch.setattr(app_module, "HISTORY_FILE", hist)

    resp = client.get("/api/traceability", headers=auth_headers)
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["status"] == "completed"
    assert data["links"], "expected traceability links"
    assert data["summary"]["total_steps"] > 0
    assert set(data["segment_counts"]) == {"User Action", "System Action",
                                           "System Response", "Not Identified"}
    assert "coverage" in data and "unmapped_impls" in data
    # a link row exposes the mapping columns
    row = data["links"][0]
    for key in ("spec_file", "step_text", "segment", "similarity", "status"):
        assert key in row
    mapped_rows = [link for link in data["links"] if link["status"] == "MAPPED"]
    assert mapped_rows
    assert all(link["impl_path"] and link["impl_line"] > 0 for link in mapped_rows)
    # the run was recorded as a usage-history session (FR-008)
    assert len(HistoryManager(hist).load_sessions()) == 1


# ---------------- history endpoints ----------------
def test_history_lists_sessions(client, auth_headers, monkeypatch, tmp_path):
    hist = str(tmp_path / "history.json")
    _seed(hist, "projX", [(5, {"Orphaned Step": 5}, "2026-01-01T10:00:00"),
                          (3, {"Ambiguous Step": 3}, "2026-01-02T10:00:00")])
    monkeypatch.setattr(app_module, "HISTORY_FILE", hist)

    resp = client.get("/api/history?project=projX", headers=auth_headers)
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["count"] == 2
    # newest first
    assert data["sessions"][0]["timestamp"] == "2026-01-02T10:00:00"


def test_history_filter_by_smell(client, auth_headers, monkeypatch, tmp_path):
    hist = str(tmp_path / "history.json")
    _seed(hist, "projX", [(5, {"Orphaned Step": 5}, "2026-01-01T10:00:00"),
                          (3, {"Ambiguous Step": 3}, "2026-01-02T10:00:00")])
    monkeypatch.setattr(app_module, "HISTORY_FILE", hist)

    resp = client.get("/api/history?project=projX&smell=Orphaned Step",
                      headers=auth_headers)
    assert resp.get_json()["count"] == 1


def test_history_trend(client, auth_headers, monkeypatch, tmp_path):
    hist = str(tmp_path / "history.json")
    monkeypatch.setattr(app_module, "HISTORY_FILE", hist)

    # one session -> insufficient
    _seed(hist, "projX", [(10, {}, "2026-01-01T10:00:00")])
    r1 = client.get("/api/history/trend?project=projX", headers=auth_headers)
    assert r1.get_json()["status"] == "insufficient_data"

    # two sessions -> delta
    _seed(hist, "projX", [(7, {}, "2026-01-02T10:00:00")])
    r2 = client.get("/api/history/trend?project=projX", headers=auth_headers).get_json()
    assert r2["delta"] == -3
    assert r2["direction"] == "decreased"
