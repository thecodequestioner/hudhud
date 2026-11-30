"""Create the SQLite files expected by Hudhud, without overwriting existing rows."""
import argparse
import sqlite3
from pathlib import Path

from sql_statements import command_create_table_feedback, ddl_commnad_list


def initialize(path, statements):
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(path))
    try:
        conn.execute("PRAGMA foreign_keys = ON")
        for statement in statements:
            conn.execute(statement)
        conn.execute(command_create_table_feedback) if path.name == "feedback.db" else None
        conn.commit()
        result = conn.execute("PRAGMA integrity_check").fetchone()[0]
        if result != "ok":
            raise RuntimeError(f"Integrity check failed for {path.name}: {result}")
    finally:
        conn.close()


def main():
    parser = argparse.ArgumentParser(description="Create or check Hudhud SQLite database files.")
    parser.add_argument("--directory", default=".", help="Folder where database files should be created")
    args = parser.parse_args()
    root = Path(args.directory).resolve()
    initialize(root / "programs.db", ddl_commnad_list)
    initialize(root / "submissions.db", ddl_commnad_list)
    initialize(root / "feedback.db", [])
    print("Database files initialized in", root)


if __name__ == "__main__":
    main()
