import csv
import io

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event, select
from sqlalchemy.orm import Session


def test_activity_capacity_and_real_indicators_use_grouped_counts(monkeypatch, tmp_path):
    import main

    engine = create_engine(
        f"sqlite:///{tmp_path / 'grouped-counts.db'}",
        connect_args={"check_same_thread": False},
    )
    monkeypatch.setattr(main, "engine", engine)
    monkeypatch.setattr(main, "SUPA", False)
    statements = []

    @event.listens_for(engine, "before_cursor_execute")
    def remember_count(conn, cursor, statement, parameters, context, executemany):
        normalized = " ".join(statement.lower().split())
        if normalized.startswith("select") and "from entries" in normalized:
            statements.append(normalized)

    try:
        with TestClient(main.app) as client:
            assert client.post("/api/register", json={
                "name": "Gestão Teste",
                "email": "agenda-capacidade@example.com",
                "password": "apenas-para-teste",
            }).status_code == 200

            with Session(engine) as db:
                manager = db.scalar(select(main.User).where(
                    main.User.email == "agenda-capacidade@example.com",
                ))
                manager.admin = True
                for activity_id in (1, 2, 3):
                    activity = db.get(main.Activity, activity_id)
                    activity.data = {
                        **activity.data,
                        "capacity": None if activity_id == 2 else 1,
                        "active": activity_id != 3,
                    }
                for user_id, status, kind, activity_id in [
                    (1001, "approved", "interest", 1),
                    (1002, "approved", "interest", 1),
                    (1003, "pending", "interest", 1),
                    (1004, "rejected", "interest", 1),
                    (1005, "approved", "comment", 1),
                    (1006, "approved", "interest", 2),
                ]:
                    db.add(main.Entry(
                        kind=kind, activity_id=activity_id, user_id=user_id,
                        data={}, status=status, created="2026-01-01T00:00:00+00:00",
                    ))
                db.commit()

            response = client.get("/api/activities")
            assert response.status_code == 200
            public = {row["id"]: row["available"] for row in response.json()}
            assert public[1] == 0
            assert public[2] is None
            assert 3 not in public
            assert len(statements) == 1 and "group by" in statements[0]

            statements.clear()
            response = client.get("/api/admin/activities")
            assert response.status_code == 200
            administrative = {row["id"]: row["available"] for row in response.json()}
            assert administrative[3] == 1
            assert len(statements) == 1 and "group by" in statements[0]

            statements.clear()
            response = client.get("/api/admin/analytics.csv")
            assert response.status_code == 200
            rows = {
                row["atividade_id"]: row for row in
                csv.DictReader(io.StringIO(response.content.decode("utf-8-sig")))
            }
            assert rows["1"]["interesses_aprovados"] == "2"
            assert rows["1"]["interesses_pendentes"] == "1"
            assert rows["1"]["interesses_recusados"] == "1"
            assert rows["2"]["capacidade"] == ""
            assert rows["3"]["interesses_aprovados"] == "0"
            assert "origem" not in rows["1"]
            assert len(statements) == 1 and "group by" in statements[0]
    finally:
        engine.dispose()
