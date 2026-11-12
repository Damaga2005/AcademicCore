"""Engineering persistence: projects, circuits (netlist text), calculations."""

from __future__ import annotations

import json

from academic_core.domain.circuits.circuit import Circuit, EngineeringProject
from academic_core.infrastructure.repositories import IntegrityError


class EngineeringRepository:
    def __init__(self, db):
        self.db = db

    # -- projects ------------------------------------------------------------
    def save_project(self, p: EngineeringProject) -> None:
        cx = self.db.connect()
        cx.execute("INSERT OR REPLACE INTO engineering_projects VALUES (?,?,?,?)",
                   (p.name, p.subject_id, p.topic_id, p.description))
        cx.commit(); cx.close()

    def get_project(self, name: str) -> EngineeringProject | None:
        cx = self.db.connect()
        r = cx.execute("SELECT * FROM engineering_projects WHERE name=?", (name,)).fetchone()
        cx.close()
        if not r:
            return None
        return EngineeringProject(r["name"], r["subject_id"], r["topic_id"], r["description"])

    def list_projects(self) -> list[EngineeringProject]:
        cx = self.db.connect()
        rows = cx.execute("SELECT * FROM engineering_projects ORDER BY name").fetchall()
        cx.close()
        return [EngineeringProject(r["name"], r["subject_id"], r["topic_id"],
                                   r["description"]) for r in rows]

    def delete_project(self, name: str) -> None:
        cx = self.db.connect()
        n = cx.execute("SELECT COUNT(*) FROM circuits WHERE project=?", (name,)).fetchone()[0]
        m = cx.execute("SELECT COUNT(*) FROM calculations WHERE project=?", (name,)).fetchone()[0]
        if n or m:
            cx.close()
            raise IntegrityError(f"cannot delete project {name}: circuits({n}) calculations({m})")
        cx.execute("DELETE FROM engineering_projects WHERE name=?", (name,))
        cx.commit(); cx.close()

    # -- CI-6 §8.11: informes de simulación enlazados con un ejercicio --------
    def save_simulation_link(self, fila: dict) -> None:
        """Guarda un enlace (las columnas de `simulation_links`); el mismo
        `digest` otra vez no duplica (se conserva el primero)."""
        cx = self.db.connect()
        cx.execute("INSERT OR IGNORE INTO simulation_links(digest, informe_digest, circuit_hash,"
                   " analisis, ejercicio, tema, conceptos, project, circuit, creado, evidencia)"
                   " VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                   (fila["digest"], fila["informe_digest"], fila["circuit_hash"],
                    fila["analisis"], fila["ejercicio"], fila["tema"],
                    json.dumps(list(fila["conceptos"])), fila.get("project", ""),
                    fila.get("circuit", ""), fila["creado"], fila.get("evidencia", "")))
        cx.commit(); cx.close()

    def simulation_links(self, project: str | None = None,
                         circuit: str | None = None) -> list[dict]:
        cx = self.db.connect()
        sql, args = "SELECT * FROM simulation_links", []
        conds = []
        if project is not None:
            conds.append("project=?"); args.append(project)
        if circuit is not None:
            conds.append("circuit=?"); args.append(circuit)
        if conds:
            sql += " WHERE " + " AND ".join(conds)
        rows = cx.execute(sql + " ORDER BY creado, digest", args).fetchall()
        cx.close()
        return [{**dict(r), "conceptos": tuple(json.loads(r["conceptos"]))} for r in rows]

    # -- circuits --------------------------------------------------------------
    def save_circuit(self, project: str, circuit: Circuit, notes: str = "",
                     bloques: str | None = None) -> None:
        """Save a circuit; ``bloques`` (JSON) only touches that column when given.

        The upsert keeps the block library when a save does not mention it
        (adding a component, an undo step…), so the hierarchy is not wiped by
        an unrelated write.
        """
        cx = self.db.connect()
        if bloques is None:
            cx.execute(
                "INSERT INTO circuits(project, name, netlist, notes) VALUES (?,?,?,?)"
                " ON CONFLICT(project, name) DO UPDATE SET"
                " netlist=excluded.netlist, notes=excluded.notes",
                (project, circuit.name, circuit.to_storage(), notes))
        else:
            cx.execute(
                "INSERT INTO circuits(project, name, netlist, notes, bloques)"
                " VALUES (?,?,?,?,?) ON CONFLICT(project, name) DO UPDATE SET"
                " netlist=excluded.netlist, notes=excluded.notes,"
                " bloques=excluded.bloques",
                (project, circuit.name, circuit.to_storage(), notes, bloques))
        cx.commit(); cx.close()

    def load_circuit(self, project: str, name: str) -> Circuit | None:
        cx = self.db.connect()
        r = cx.execute("SELECT netlist FROM circuits WHERE project=? AND name=?",
                       (project, name)).fetchone()
        cx.close()
        if not r:
            return None
        return Circuit.from_storage(r["netlist"], name)

    def load_bloques(self, project: str, name: str) -> str:
        """The block library of a circuit as the stored JSON (``'[]'`` if none)."""
        cx = self.db.connect()
        r = cx.execute("SELECT bloques FROM circuits WHERE project=? AND name=?",
                       (project, name)).fetchone()
        cx.close()
        return (r["bloques"] if r and r["bloques"] else "[]")

    # -- shared block library of a project (§7.7) --------------------------------
    def save_project_bloques(self, project: str, bloques: str) -> None:
        """Upsert the project-shared block library (JSON list of sheets)."""
        cx = self.db.connect()
        cx.execute("INSERT INTO project_bloques(project, bloques) VALUES (?,?)"
                   " ON CONFLICT(project) DO UPDATE SET bloques=excluded.bloques",
                   (project, bloques))
        cx.commit(); cx.close()

    def load_project_bloques(self, project: str) -> str:
        """The project-shared block library as JSON (``'[]'`` if the project has none)."""
        cx = self.db.connect()
        r = cx.execute("SELECT bloques FROM project_bloques WHERE project=?",
                       (project,)).fetchone()
        cx.close()
        return (r["bloques"] if r and r["bloques"] else "[]")

    # -- user component library of a project (§7.3) ------------------------------
    def save_project_componentes(self, project: str, biblioteca: str) -> None:
        """Upsert the project's user component library (`circuit-library/1` JSON)."""
        cx = self.db.connect()
        cx.execute("INSERT INTO project_componentes(project, biblioteca) VALUES (?,?)"
                   " ON CONFLICT(project) DO UPDATE SET biblioteca=excluded.biblioteca",
                   (project, biblioteca))
        cx.commit(); cx.close()

    def load_project_componentes(self, project: str) -> str:
        """The user component library as JSON (``''`` if the project has none)."""
        cx = self.db.connect()
        r = cx.execute("SELECT biblioteca FROM project_componentes WHERE project=?",
                       (project,)).fetchone()
        cx.close()
        return (r["biblioteca"] if r and r["biblioteca"] else "")

    def circuits_of(self, project: str) -> list[str]:
        cx = self.db.connect()
        rows = cx.execute("SELECT name FROM circuits WHERE project=? ORDER BY name",
                          (project,)).fetchall(); cx.close()
        return [r["name"] for r in rows]

    def delete_circuit(self, project: str, name: str) -> None:
        cx = self.db.connect()
        cx.execute("DELETE FROM circuits WHERE project=? AND name=?", (project, name))
        cx.commit(); cx.close()

    # -- circuit versions (lightweight history, §7.12) ---------------------------
    def save_version(self, project: str, name: str, netlist: str, notes: str,
                     bloques: str, label: str, timestamp: str, keep: int = 50) -> int:
        """Append a snapshot; the version number is ``max+1``. Keeps the newest ``keep``.

        ``keep<=0`` disables pruning (tests want an exact count).
        """
        cx = self.db.connect()
        r = cx.execute("SELECT COALESCE(MAX(version), 0) FROM circuit_versions"
                       " WHERE project=? AND name=?", (project, name)).fetchone()
        version = int(r[0]) + 1
        cx.execute("INSERT INTO circuit_versions"
                   "(project, name, version, netlist, notes, bloques, label, timestamp)"
                   " VALUES (?,?,?,?,?,?,?,?)",
                   (project, name, version, netlist, notes, bloques, label, timestamp))
        if keep and keep > 0:
            cx.execute("DELETE FROM circuit_versions WHERE project=? AND name=? AND version <= ?",
                       (project, name, version - keep))
        cx.commit(); cx.close()
        return version

    def list_versions(self, project: str, name: str) -> list[dict]:
        """Snapshots of a circuit, newest first (netlist and blocks included)."""
        cx = self.db.connect()
        rows = cx.execute("SELECT version, label, timestamp, netlist, notes, bloques"
                          " FROM circuit_versions WHERE project=? AND name=?"
                          " ORDER BY version DESC", (project, name)).fetchall()
        cx.close()
        return [dict(r) for r in rows]

    def get_version(self, project: str, name: str, version: int) -> dict | None:
        cx = self.db.connect()
        r = cx.execute("SELECT version, label, timestamp, netlist, notes, bloques"
                       " FROM circuit_versions WHERE project=? AND name=? AND version=?",
                       (project, name, version)).fetchone()
        cx.close()
        return dict(r) if r else None

    # -- calculations ------------------------------------------------------------
    def save_calculation(self, result, project: str = "", circuit: str = "") -> None:
        cx = self.db.connect()
        cx.execute("INSERT OR REPLACE INTO calculations VALUES (?,?,?,?,?,?,?,?,?,?)",
                   (result.digest, project, circuit, result.name,
                    result.equation_source, json.dumps(result.inputs),
                    str(result.value.value), result.value.unit.display,
                    result.engine, result.timestamp))
        cx.commit(); cx.close()

    def calculations_of(self, project: str) -> list[dict]:
        cx = self.db.connect()
        rows = cx.execute("SELECT * FROM calculations WHERE project=? ORDER BY timestamp",
                          (project,)).fetchall(); cx.close()
        return [dict(r) for r in rows]

    def get_calculation(self, digest: str) -> dict | None:
        cx = self.db.connect()
        r = cx.execute("SELECT * FROM calculations WHERE digest=?", (digest,)).fetchone()
        cx.close()
        return dict(r) if r else None
