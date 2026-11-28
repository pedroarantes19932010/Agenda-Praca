import csv
import io

import pytest
from fastapi import HTTPException, Request


def test_demo_export_is_separate_and_labelled(monkeypatch):
    import main
    seen = []
    fake_db = object()
    fake_req = object()
    monkeypatch.setattr(main, "admin", lambda req, db: seen.append((req, db)))
    response = main.analytics_demo(fake_req, fake_db)
    assert seen == [(fake_req, fake_db)]
    assert response.headers["Cache-Control"] == "no-store"
    assert "indicadores_demonstracao.csv" in response.headers["Content-Disposition"]
    rows = list(csv.DictReader(io.StringIO(response.body.decode("utf-8-sig"))))
    assert len(rows) == 7
    assert {row["origem"] for row in rows} == {"SIMULADO"}
    assert sum(int(row["interesses_aprovados"]) for row in rows) == 144
    assert sum(int(row["interesses_pendentes"]) for row in rows) == 53
    assert sum(int(row["interesses_recusados"]) for row in rows) == 19
    assert rows[-1]["capacidade"] == ""


def test_demo_requires_admin(monkeypatch):
    import main
    request = Request({"type": "http", "headers": []})
    with pytest.raises(HTTPException) as exc:
        main.analytics_demo(request, object())
    assert exc.value.status_code == 401

    class Resident:
        admin = False

    monkeypatch.setattr(main, "current", lambda req, db: Resident())
    with pytest.raises(HTTPException) as exc:
        main.analytics_demo(request, object())
    assert exc.value.status_code == 403
