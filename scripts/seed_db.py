import sys
import os

# Add parent directory to path so app modules are resolved
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.db.session import SessionLocal
from app.db.init_db import init_db, init_db_if_empty


def main():
    db = SessionLocal()
    try:
        if "--if-empty" in sys.argv[1:]:
            print("New database seeded." if init_db_if_empty(db) else "Database already has users, nothing seeded.")
            return
        print("Seeding initial users...")
        init_db(db)
        print("Seeding completed successfully.")
    finally:
        db.close()


if __name__ == "__main__":
    main()
