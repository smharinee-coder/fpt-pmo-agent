"""SQLite storage for the local demo. Seed a fresh database only once."""
import json
import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def read_json(relative_path):
    return json.loads((ROOT / relative_path).read_text(encoding="utf-8"))


SUPPLEMENTARY = """
CREATE TABLE IF NOT EXISTS requirements(
    id TEXT PRIMARY KEY, viewer TEXT REFERENCES users, project TEXT REFERENCES projects,
    period TEXT, payload TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS recommendation_decisions(
    viewer TEXT, project TEXT, period TEXT, topic TEXT, decision TEXT,
    PRIMARY KEY(viewer,project,period,topic)
);
"""

SCHEMA = SUPPLEMENTARY + """
CREATE TABLE IF NOT EXISTS workflows(
    id INTEGER PRIMARY KEY, viewer TEXT REFERENCES users, project TEXT REFERENCES projects,
    instruction TEXT NOT NULL, state TEXT NOT NULL, context TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS steps(
    workflow INTEGER REFERENCES workflows, number INTEGER, created TEXT DEFAULT CURRENT_TIMESTAMP,
    action TEXT, observation TEXT, state TEXT, PRIMARY KEY(workflow, number)
);
CREATE TABLE IF NOT EXISTS users(id TEXT PRIMARY KEY, name TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS projects(id TEXT PRIMARY KEY, name TEXT, currency TEXT);
CREATE TABLE IF NOT EXISTS access(
    viewer TEXT REFERENCES users, project TEXT REFERENCES projects,
    PRIMARY KEY(viewer, project)
);
CREATE TABLE IF NOT EXISTS owners(
    project TEXT REFERENCES projects, field TEXT, owner TEXT REFERENCES users,
    PRIMARY KEY(project, field)
);
CREATE TABLE IF NOT EXISTS routing(
    project TEXT REFERENCES projects, field TEXT, accountable_owner TEXT REFERENCES users,
    acting_contact TEXT REFERENCES users, role TEXT, status TEXT, reason TEXT, assessment_date TEXT,
    PRIMARY KEY(project, field)
);
CREATE TABLE IF NOT EXISTS acting_sources(
    ref TEXT PRIMARY KEY REFERENCES records, project TEXT, field TEXT, contact TEXT,
    request_id INTEGER, version INTEGER, payload TEXT
);
CREATE TABLE IF NOT EXISTS records(
    ref TEXT PRIMARY KEY, project TEXT REFERENCES projects, payload TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS activity(
    id INTEGER PRIMARY KEY, created TEXT DEFAULT CURRENT_TIMESTAMP,
    viewer TEXT REFERENCES users, project TEXT REFERENCES projects,
    period TEXT, action TEXT, detail TEXT
);
"""


def connect(path, fixture):
    db = sqlite3.connect(path)
    db.execute("PRAGMA foreign_keys = ON")
    db.executescript(SCHEMA)
    with db:
        if not db.execute("SELECT 1 FROM projects LIMIT 1").fetchone():
            db.executemany("INSERT INTO users VALUES (?,?)", fixture["users"])
            db.executemany("INSERT INTO projects VALUES (?,?,?)", fixture["projects"])
            db.executemany("INSERT INTO access VALUES (?,?)", fixture["access"])
            db.executemany("INSERT INTO owners VALUES (?,?,?)", fixture["owners"])
            for project, field, route in fixture.get("routes", []):
                db.execute("INSERT INTO routing VALUES (?,?,?,?,?,?,?,?)",
                           (project, field, route["accountable_owner"], route["acting_contact"],
                            route["role"], route["status"], route["reason"], route["assessment_date"]))
            db.executemany("INSERT INTO records VALUES (?,?,?)", [
                (r["ref"], r["project"], json.dumps(r)) for r in fixture["records"]
            ])
    return db


def require_access(db, viewer, project):
    row = db.execute(
        "SELECT name, currency FROM projects JOIN access ON projects.id = access.project "
        "WHERE viewer = ? AND project = ?", (viewer, project)
    ).fetchone()
    if row is None:
        raise PermissionError("Project access denied")
    return row


def history(db, viewer, project):
    require_access(db, viewer, project)
    return db.execute(
        "SELECT id, created, viewer, project, period, action, detail FROM activity "
        "WHERE project = ? ORDER BY id", (project,)
    ).fetchall()
