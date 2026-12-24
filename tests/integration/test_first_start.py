from app.db.init_db import init_db_if_empty
from app.models.master_data import Worker
from app.models.user import User


def test_first_start_creates_the_logins(db):
    assert init_db_if_empty(db) is True
    assert db.query(User).count() == 2


def test_restart_does_not_bring_back_removed_defaults(db):
    init_db_if_empty(db)
    db.query(Worker).filter(Worker.worker_code == "W-001").delete()
    db.commit()

    assert init_db_if_empty(db) is False
    assert db.query(Worker).filter(Worker.worker_code == "W-001").count() == 0
