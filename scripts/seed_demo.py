import sys
import os

# Add parent directory to path so app modules are resolved
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.db.demo_data import load_demo_data
from app.db.session import SessionLocal


def main():
    with SessionLocal() as db:
        try:
            loaded = load_demo_data(db)
        except RuntimeError as exc:
            sys.exit(str(exc))
    print("Demo data loaded." if loaded else "Demo data is already loaded.")


if __name__ == "__main__":
    main()
