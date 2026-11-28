import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session


def test_manual_reset_revokes_only_target_sessions():
    from recover_account import reset_password, User, SessionToken, ph
    from main import Base

    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        a = User(name="A", email="a@example.com", password=ph.hash("original-password"), admin=True)
        b = User(name="B", email="b@example.com", password=ph.hash("other-password"), admin=False)
        db.add_all([a, b])
        db.flush()
        db.add_all([SessionToken(token="a", user_id=a.id, expires=9999999999),
                    SessionToken(token="b", user_id=b.id, expires=9999999999)])
        db.commit()
        reset_password(db, " A@example.com ", "new-long-password-123")
        assert ph.verify(a.password, "new-long-password-123")
        assert a.admin
        assert not b.admin
        assert db.scalars(select(SessionToken.token)).all() == ["b"]
        with pytest.raises(ValueError):
            reset_password(db, a.email, "short")
        with pytest.raises(ValueError):
            reset_password(db, a.email, "new-long-password-456", True)
        with pytest.raises(ValueError):
            reset_password(db, "missing@example.com", "new-long-password-456")
        assert ph.verify(a.password, "new-long-password-123")
    engine.dispose()
