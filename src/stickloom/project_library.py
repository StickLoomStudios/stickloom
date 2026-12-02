"""Project snapshots and preferences for one Studio workspace."""

from contextlib import closing, contextmanager
from datetime import datetime, timezone
from pathlib import Path
import json
import re
import secrets
import sqlite3

from . import twod, voice

IDENTIFIER = re.compile(r"[0-9a-f]{24}")
SCHEMA = """
CREATE TABLE IF NOT EXISTS projects (
    id TEXT PRIMARY KEY,
    head TEXT NOT NULL,
    removed INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS versions (
    id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL REFERENCES projects(id),
    parent TEXT,
    document TEXT NOT NULL,
    title TEXT NOT NULL,
    engine TEXT NOT NULL,
    duration REAL NOT NULL,
    edited TEXT NOT NULL,
    thumbnail TEXT
);
CREATE TABLE IF NOT EXISTS preferences (
    name TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
"""
SUMMARY = """SELECT p.id, v.id AS version, v.parent AS previous, v.title, v.engine, v.duration, v.edited,
                    v.thumbnail IS NOT NULL AS thumbnail
             FROM projects p JOIN versions v ON v.id = p.head"""


class LibraryConflict(ValueError):
    """A newer version was saved in another Studio tab."""


def now():
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


class WorkspaceLibrary:
    def __init__(self, workspace, inspect):
        self.path = workspace / "project-library.sqlite3"
        self.inspect = inspect
        with self.connect() as database:
            database.executescript(SCHEMA)

    @contextmanager
    def connect(self):
        if self.path.is_symlink() or self.path.is_junction():
            raise ValueError("Studio's project library must stay inside its workspace.")
        with closing(sqlite3.connect(self.path, timeout=5)) as database, database:
            database.row_factory = sqlite3.Row
            database.execute("PRAGMA foreign_keys = ON")
            yield database

    def home(self):
        with self.connect() as database:
            rows = database.execute(SUMMARY + " WHERE p.removed=0 ORDER BY v.edited DESC, p.id")
            projects = [dict(row) for row in rows]
            row = database.execute("SELECT value FROM preferences WHERE name='examples'").fetchone()
            preferences = json.loads(row["value"]) if row else {}
        return {"projects":projects, "preferences":preferences}

    def current(self, project):
        with self.connect() as database:
            return self._current(database, project)

    @staticmethod
    def _current(database, project):
        row = database.execute(SUMMARY + " WHERE p.id=? AND p.removed=0", (project,)).fetchone()
        if row is None:
            raise ValueError("This project is no longer in Your Projects.")
        return dict(row)

    def open(self, project):
        with self.connect() as database:
            item = self._current(database, project)
            source = database.execute("SELECT document FROM versions WHERE id=?", (item["version"],)).fetchone()[0]
        return {"entry":item, "document":source}

    def thumbnail(self, version):
        with self.connect() as database:
            row = database.execute(
                "SELECT v.thumbnail FROM versions v JOIN projects p ON p.id=v.project_id "
                "WHERE v.id=? AND p.removed=0", (version,),
            ).fetchone()
        return row[0] if row else None

    def save(self, text, project=None, expected=None):
        engine, data = self.inspect(text)
        if engine == "2d":
            duration = sum(voice.schedule(data, None, None)[0]) / voice.FPS
            sample = data["scenes"][0]
            artwork = sample.get("artwork")
            orientation = "horizontal" if artwork is None or "horizontal" in artwork else "vertical"
            compose = twod.full_canvas_composer if data.get("composition") == "full_canvas" else twod.diagram_composer
            thumbnail = compose(sample, orientation)(.5)
        else:
            duration = data["timeline"]["frames"] / data["timeline"]["fps"]
            thumbnail = None
        version = secrets.token_hex(12)
        with self.connect() as database:
            database.execute("BEGIN IMMEDIATE")
            if project is None:
                project = secrets.token_hex(12)
                database.execute("INSERT INTO projects(id, head) VALUES (?, ?)", (project, version))
            else:
                current = self._current(database, project)
                if expected != current["version"]:
                    raise LibraryConflict("A newer version is already saved. Reopen the project before editing it.")
                prior = database.execute("SELECT document FROM versions WHERE id=?", (expected,)).fetchone()[0]
                if text == prior:
                    return current
            database.execute(
                """INSERT INTO versions(id, project_id, parent, document, title, engine, duration, edited, thumbnail)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (version, project, expected, text, data["title"], engine, duration, now(), thumbnail),
            )
            database.execute("UPDATE projects SET head=? WHERE id=?", (version, project))
            return self._current(database, project)

    def restore(self, project, expected):
        with self.connect() as database:
            current = self._current(database, project)
            if current["version"] != expected:
                raise LibraryConflict("A newer version is already saved. Reopen the project before restoring it.")
            previous = database.execute("SELECT document FROM versions WHERE id=? AND project_id=?",
                                        (current["previous"], project)).fetchone()
        if previous is None:
            raise ValueError("There is no previous version to restore.")
        document = previous[0]
        return {"entry":self.save(document, project, expected), "document":document}

    def remove(self, project):
        with self.connect() as database:
            database.execute("UPDATE projects SET removed=1 WHERE id=?", (project,))

    def change_preferences(self, payload, examples):
        hidden = payload.get("hidden")
        enabled = payload.get("enabled")
        expanded = payload.get("expanded")
        if (not isinstance(hidden, list) or any(not isinstance(key, str) or key not in examples for key in hidden)
                or type(enabled) is not bool or type(expanded) is not bool):
            raise ValueError("Choose valid example preferences.")
        preferences = {"hidden": sorted(set(hidden)), "enabled":enabled, "expanded":expanded}
        with self.connect() as database:
            database.execute("INSERT OR REPLACE INTO preferences VALUES ('examples', ?)",
                             (json.dumps(preferences),))
        return preferences

    def change(self, payload, examples):
        action = payload.get("action")
        if action == "preferences":
            return self.change_preferences(payload, examples)
        project = payload.get("id")
        expected = payload.get("version")
        if project is not None and (not isinstance(project, str) or not IDENTIFIER.fullmatch(project)):
            raise ValueError("Choose a project from Your Projects.")
        if expected is not None and (not isinstance(expected, str) or not IDENTIFIER.fullmatch(expected)):
            raise ValueError("Choose a saved project version.")
        if action == "save" and (project is not None or expected is None):
            return {"entry":self.save(payload.get("document"), project, expected)}
        if action == "open":
            return self.open(project)
        if action == "restore":
            return self.restore(project, expected)
        if action == "remove":
            self.remove(project)
            return {"removed":True}
        raise ValueError("Choose a supported project library action.")
