"""Engineering persistence: projects, circuits (netlist text), calculations."""

from __future__ import annotations

import json
import threading
from contextlib import contextmanager

from academic_core.domain.circuits.circuit import Circuit, EngineeringProject
from academic_core.errors import limite_superado
from academic_core.infrastructure.repositories import IntegrityError


class _ConexionPrestada:
    """La conexión de una lectura coherente: ``commit``/``close`` no hacen nada (la transacción
    de lectura la cierra quien la abrió); lo demás es de la conexión real."""

    def __init__(self, cx):
        self._cx = cx

    def commit(self) -> None:
        pass

    def rollback(self) -> None:
        pass

    def close(self) -> None:
        pass

    def __getattr__(self, nombre):
        return getattr(self._cx, nombre)


class _DbPrestada:
    """Hace que ``repo.db.connect()`` devuelva la conexión prestada **en el hilo que la abrió**;
    cualquier otro hilo sigue abriendo la suya (no ve ni toca la transacción de lectura)."""

    def __init__(self, real, cx, hilo):
        self._real, self._prestada, self._hilo = real, _ConexionPrestada(cx), hilo

    def connect(self):
        if threading.get_ident() == self._hilo:
            return self._prestada
        return self._real.connect()

    def __getattr__(self, nombre):
        return getattr(self._real, nombre)


class EngineeringRepository:
    def __init__(self, db):
        self.db = db

    @contextmanager
    def lectura_coherente(self):
        """Todas las lecturas del bloque ven **la misma instantánea** de la base, aunque otro
        proceso escriba entre medias (transacción de lectura de SQLite, WAL). Es solo para leer:
        las escrituras dentro del bloque no están soportadas (``commit`` no hace nada)."""
        real = self.db
        cx = real.connect()
        cx.execute("BEGIN")
        cx.execute("SELECT COUNT(*) FROM sqlite_master").fetchone()     # toma la instantánea
        self.db = _DbPrestada(real, cx, threading.get_ident())
        try:
            yield
        finally:
            self.db = real
            try:
                cx.execute("ROLLBACK")
            finally:
                cx.close()

    # -- projects ------------------------------------------------------------
    def save_project(self, p: EngineeringProject) -> None:
        cx = self.db.connect()
        cx.execute("INSERT OR REPLACE INTO engineering_projects(name, subject_id, topic_id,"
                   " description) VALUES (?,?,?,?)",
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
        a = cx.execute("SELECT COUNT(*) FROM circuit_project_items WHERE project=?",
                       (name,)).fetchone()[0]
        if n or m or a:
            cx.close()
            raise IntegrityError(f"cannot delete project {name}: circuits({n}) "
                                 f"calculations({m}) attachments({a})")
        cx.execute("DELETE FROM engineering_projects WHERE name=?", (name,))
        cx.execute("DELETE FROM project_labs WHERE lab='circuits' AND name=?", (name,))
        cx.commit(); cx.close()

    def delete_project_cascade(self, name: str) -> bool:
        """Borra un proyecto **con** todo su contenido, en una transacción (sincronización de
        borrados, CI-15 3.ª pasada). Solo proyectos de Circuitos; ``False`` si no existe."""
        cx = self.db.connect()
        try:
            cx.execute("BEGIN IMMEDIATE")
            fila = cx.execute("SELECT lab FROM engineering_projects WHERE name=?",
                              (name,)).fetchone()
            if fila is None:
                cx.rollback()
                return False
            if fila["lab"] != "circuits":
                raise IntegrityError(f"project {name} is not a circuits project")
            for tabla in ("circuits", "circuit_versions", "calculations", "circuit_results",
                          "project_bloques", "project_componentes", "circuit_project_items"):
                cx.execute(f"DELETE FROM {tabla} WHERE project=?", (name,))
            cx.execute("DELETE FROM engineering_projects WHERE name=?", (name,))
            cx.execute("DELETE FROM project_labs WHERE lab='circuits' AND name=?", (name,))
            cx.commit()
            return True
        except BaseException:
            cx.rollback()
            raise
        finally:
            cx.close()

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

        CI-16 E1 (§19.2): a schematic with more than ``MAX_COMPONENTES_ESQUEMA`` components is
        refused with a clear message, before anything is written.
        """
        from academic_core.domain.circuits.circuits.formato import (
            MAX_COMPONENTES_ESQUEMA,
        )
        if len(circuit.components) > MAX_COMPONENTES_ESQUEMA:
            raise limite_superado(ValueError(
                f"el esquema tendría {len(circuit.components)} componentes y el límite del "
                f"editor es {MAX_COMPONENTES_ESQUEMA}: divídelo en bloques (hojas) más pequeños"))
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
        try:
            # el número es MAX+1: leer y escribir en **una** transacción con el bloqueo de
            # escritura desde el principio, o dos procesos que guardan a la vez calcularían el
            # mismo número y uno fallaría por clave duplicada
            cx.execute("BEGIN IMMEDIATE")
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
            cx.commit()
        except BaseException:
            if cx.in_transaction:
                cx.rollback()
            raise
        finally:
            cx.close()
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

    # -- CI-15 §18.1: nombres, copias, traslados y resultados con digest -------------------
    def circuit_exists(self, project: str, name: str) -> bool:
        cx = self.db.connect()
        r = cx.execute("SELECT 1 FROM circuits WHERE project=? AND name=?",
                       (project, name)).fetchone()
        cx.close()
        return r is not None

    def get_circuit_row(self, project: str, name: str) -> dict | None:
        """The stored row (netlist, notes, bloques) of a circuit, or None."""
        cx = self.db.connect()
        r = cx.execute("SELECT name, netlist, notes, bloques FROM circuits"
                       " WHERE project=? AND name=?", (project, name)).fetchone()
        cx.close()
        return dict(r) if r else None

    def put_circuit_row(self, project: str, name: str, netlist: str, notes: str,
                        bloques: str) -> None:
        """Insert a circuit row verbatim (no re-serialisation: a copy stays byte-identical)."""
        cx = self.db.connect()
        cx.execute("INSERT INTO circuits(project, name, netlist, notes, bloques)"
                   " VALUES (?,?,?,?,?) ON CONFLICT(project, name) DO UPDATE SET"
                   " netlist=excluded.netlist, notes=excluded.notes, bloques=excluded.bloques",
                   (project, name, netlist, notes, bloques))
        cx.commit(); cx.close()

    def relocate_circuit(self, project: str, name: str, to_project: str, to_name: str) -> None:
        """Rename/move a circuit and everything keyed by it, in ONE transaction.

        Moves the circuit row, its versions, its calculations and its simulation links.
        The caller has already checked that the target does not exist; a clash anyway
        (``UNIQUE``) rolls everything back.
        """
        cx = self.db.connect()
        try:
            cx.execute("BEGIN IMMEDIATE")      # la conexión es de autocommit: sin BEGIN no habría atomicidad
            cx.execute("UPDATE circuits SET project=?, name=? WHERE project=? AND name=?",
                       (to_project, to_name, project, name))
            cx.execute("UPDATE circuit_versions SET project=?, name=? WHERE project=? AND name=?",
                       (to_project, to_name, project, name))
            cx.execute("UPDATE calculations SET project=?, circuit=? WHERE project=? AND circuit=?",
                       (to_project, to_name, project, name))
            cx.execute("UPDATE simulation_links SET project=?, circuit=?"
                       " WHERE project=? AND circuit=?", (to_project, to_name, project, name))
            cx.execute("UPDATE circuit_results SET project=?, circuit=?"
                       " WHERE project=? AND circuit=?", (to_project, to_name, project, name))
            cx.commit()
        except Exception:
            cx.rollback()
            raise
        finally:
            cx.close()

    def rename_project(self, old: str, new: str) -> None:
        """Rename a project and every table keyed by its name, atomically."""
        cx = self.db.connect()
        try:
            cx.execute("BEGIN IMMEDIATE")
            cx.execute("UPDATE engineering_projects SET name=? WHERE name=?", (new, old))
            for tabla in ("circuits", "circuit_versions", "calculations", "simulation_links",
                          "circuit_results", "project_bloques", "project_componentes",
                          "circuit_project_items"):
                cx.execute(f"UPDATE {tabla} SET project=? WHERE project=?", (new, old))
            cx.execute("UPDATE OR REPLACE project_labs SET name=? WHERE lab='circuits' AND name=?", (new, old))
            cx.commit()
        except Exception:
            cx.rollback()
            raise
        finally:
            cx.close()

    def deleted_with_versions(self, project: str) -> list[str]:
        """Names that have versions but no longer a circuit (deleted: recoverable)."""
        cx = self.db.connect()
        rows = cx.execute("SELECT DISTINCT v.name FROM circuit_versions v WHERE v.project=?"
                          " AND NOT EXISTS (SELECT 1 FROM circuits c WHERE c.project=v.project"
                          " AND c.name=v.name) ORDER BY v.name", (project,)).fetchall()
        cx.close()
        return [r["name"] for r in rows]

    def prune_versions_by_label(self, project: str, name: str, label: str, keep: int) -> int:
        """Keep only the newest ``keep`` versions whose label is exactly ``label``."""
        cx = self.db.connect()
        rows = cx.execute("SELECT version FROM circuit_versions WHERE project=? AND name=?"
                          " AND label=? ORDER BY version DESC", (project, name, label)).fetchall()
        viejas = [r["version"] for r in rows[max(keep, 0):]]
        for v in viejas:
            cx.execute("DELETE FROM circuit_versions WHERE project=? AND name=? AND version=?",
                       (project, name, v))
        cx.commit(); cx.close()
        return len(viejas)

    def save_result(self, fila: dict) -> None:
        """Store a result row (see migration 030); the same digest again keeps the first."""
        cx = self.db.connect()
        cx.execute("INSERT OR IGNORE INTO circuit_results(digest, project, circuit, analisis,"
                   " circuit_hash, payload, payload_sha, creado) VALUES (?,?,?,?,?,?,?,?)",
                   (fila["digest"], fila["project"], fila["circuit"], fila["analisis"],
                    fila["circuit_hash"], fila["payload"], fila["payload_sha"], fila["creado"]))
        cx.commit(); cx.close()

    def results_of(self, project: str, circuit: str | None = None) -> list[dict]:
        cx = self.db.connect()
        sql, args = "SELECT * FROM circuit_results WHERE project=?", [project]
        if circuit is not None:
            sql += " AND circuit=?"; args.append(circuit)
        rows = cx.execute(sql + " ORDER BY creado, digest", args).fetchall()
        cx.close()
        return [dict(r) for r in rows]

    def get_result(self, digest: str) -> dict | None:
        cx = self.db.connect()
        r = cx.execute("SELECT * FROM circuit_results WHERE digest=?", (digest,)).fetchone()
        cx.close()
        return dict(r) if r else None

    # -- CI-15 §18.1: etiqueta de laboratorio y adjuntos (migration 031) ----------------
    def lab_of(self, project: str) -> str | None:
        cx = self.db.connect()
        r = cx.execute("SELECT lab FROM engineering_projects WHERE name=?", (project,)).fetchone()
        cx.close()
        return str(r["lab"]) if r else None

    def projects_of_lab(self, lab: str) -> list[str]:
        cx = self.db.connect()
        rows = cx.execute("SELECT name FROM engineering_projects WHERE lab=? ORDER BY name",
                          (lab,)).fetchall()
        cx.close()
        return [r["name"] for r in rows]

    def put_item(self, project: str, item: dict, creado: str) -> bool:
        """Store (or replace) an attachment; True when it is new for ``(kind, ref)``."""
        cx = self.db.connect()
        try:
            cx.execute("BEGIN IMMEDIATE")
            nuevo = cx.execute("SELECT 1 FROM circuit_project_items WHERE project=? AND kind=?"
                               " AND ref=?", (project, item["kind"], item["ref"])).fetchone() is None
            cx.execute("INSERT OR REPLACE INTO circuit_project_items(project, kind, ref, titulo,"
                       " contenido, sha, creado) VALUES (?,?,?,?,?,?,?)",
                       (project, item["kind"], item["ref"], item["titulo"], item["contenido"],
                        item["sha"], creado))
            cx.commit()
            return nuevo
        except Exception:
            cx.rollback()
            raise
        finally:
            cx.close()

    def items_of(self, project: str, kind: str | None = None) -> list[dict]:
        cx = self.db.connect()
        sql, args = "SELECT * FROM circuit_project_items WHERE project=?", [project]
        if kind is not None:
            sql += " AND kind=?"; args.append(kind)
        rows = cx.execute(sql + " ORDER BY kind, ref", args).fetchall()
        cx.close()
        return [{k: r[k] for k in ("kind", "ref", "titulo", "contenido", "sha", "creado")}
                for r in rows]

    def delete_item(self, project: str, kind: str, ref: str) -> bool:
        cx = self.db.connect()
        cur = cx.execute("DELETE FROM circuit_project_items WHERE project=? AND kind=? AND ref=?",
                         (project, kind, ref))
        cx.commit(); cx.close()
        return cur.rowcount == 1

    def cuaderno_guardado(self, student_id: str, id_: str) -> dict | None:
        """The stored notebook row (029): ``{titulo, contenido}`` or None."""
        cx = self.db.connect()
        r = cx.execute("SELECT titulo, contenido FROM circuit_notebooks WHERE student_id=?"
                       " AND id=?", (student_id, id_)).fetchone()
        cx.close()
        return {"titulo": r["titulo"], "contenido": r["contenido"]} if r else None

    def intento_guardado(self, student_id: str, digest: str, correccion_digest: str) -> dict | None:
        """A corrected exercise attempt (028) as the dict an attachment stores, or None."""
        cx = self.db.connect()
        r = cx.execute("SELECT * FROM circuit_exercise_attempts WHERE student_id=? AND digest=?"
                       " AND correccion_digest=?", (student_id, digest, correccion_digest)).fetchone()
        cx.close()
        if r is None:
            return None
        return {"digest": r["digest"], "correccion_digest": r["correccion_digest"],
                "plantilla": r["plantilla"], "nivel": int(r["nivel"]),
                "veredicto": r["veredicto"], "puntos": r["puntos"], "total": r["total"],
                "errores": json.loads(r["errores"]), "pasos_fallados": json.loads(r["pasos_fallados"])}

    def all_versions_asc(self, project: str, name: str) -> list[dict]:
        """Every snapshot, oldest first (the order a bundle replays them in)."""
        return list(reversed(self.list_versions(project, name)))

    def write_project_bundle(self, name: str, proyecto: dict, circuitos: list,
                             block_library: str, component_library: str,
                             calculos: list, resultados: list, items: list | None = None,
                             reemplazar: bool = False) -> dict:
        """Create a whole project (CI-15 bundle import) in ONE transaction.

        ``reemplazar=True`` (sync apply) swaps the content of an EXISTING project in the same
        transaction: its circuits, versions, libraries, calculations, results and attachments
        are replaced; a failure rolls back and leaves the old project untouched.

        Everything is validated by the caller beforehand; here a failure (project exists,
        constraint) rolls the lot back so no half-imported project is left behind.
        Calculations and results are keyed by digest across the whole database: those that
        already exist are left alone and counted (``calculos_omitidos``/``resultados_omitidos``).
        """
        cx = self.db.connect()
        try:
            cx.execute("BEGIN IMMEDIATE")
            existe = cx.execute("SELECT 1 FROM engineering_projects WHERE name=?",
                                (name,)).fetchone()
            if reemplazar:
                if not existe:
                    raise IntegrityError(f"unknown project: {name}")
                for tabla in ("circuits", "circuit_versions", "calculations", "circuit_results",
                              "project_bloques", "project_componentes", "circuit_project_items"):
                    cx.execute(f"DELETE FROM {tabla} WHERE project=?", (name,))
                cx.execute("UPDATE engineering_projects SET subject_id=?, topic_id=?,"
                           " description=? WHERE name=?",
                           (proyecto.get("subject_id", ""), proyecto.get("topic_id", ""),
                            proyecto.get("description", ""), name))
            else:
                if existe:
                    raise IntegrityError(f"project exists: {name}")
                cx.execute("INSERT INTO engineering_projects(name, subject_id, topic_id,"
                           " description) VALUES (?,?,?,?)",
                           (name, proyecto.get("subject_id", ""), proyecto.get("topic_id", ""),
                            proyecto.get("description", "")))
            versiones = 0
            for c in circuitos:
                cx.execute("INSERT INTO circuits(project, name, netlist, notes, bloques)"
                           " VALUES (?,?,?,?,?)", (name, c["name"], c["netlist"],
                                                   c["notes"], c["bloques"]))
                for n, v in enumerate(c["versions"], start=1):
                    cx.execute("INSERT INTO circuit_versions(project, name, version, netlist,"
                               " notes, bloques, label, timestamp) VALUES (?,?,?,?,?,?,?,?)",
                               (name, c["name"], n, v["netlist"], v["notes"], v["bloques"],
                                v["label"], v["timestamp"]))
                    versiones += 1
            if block_library.strip():
                cx.execute("INSERT INTO project_bloques(project, bloques) VALUES (?,?)",
                           (name, block_library))
            if component_library.strip():
                cx.execute("INSERT INTO project_componentes(project, biblioteca) VALUES (?,?)",
                           (name, component_library))
            for it in items or ():
                cx.execute("INSERT INTO circuit_project_items(project, kind, ref, titulo,"
                           " contenido, sha, creado) VALUES (?,?,?,?,?,?,?)",
                           (name, it["kind"], it["ref"], it["titulo"], it["contenido"],
                            it["sha"], it["creado"]))
            omitidos_c = omitidos_r = 0
            for c in calculos:
                cur = cx.execute("INSERT OR IGNORE INTO calculations VALUES (?,?,?,?,?,?,?,?,?,?)",
                                 (c["digest"], name, c["circuit"], c["name"], c["equation"],
                                  c["inputs"], c["value"], c["unit"], c["engine"],
                                  c["timestamp"]))
                omitidos_c += 0 if cur.rowcount else 1
            for r in resultados:
                cur = cx.execute("INSERT OR IGNORE INTO circuit_results(digest, project, circuit,"
                                 " analisis, circuit_hash, payload, payload_sha, creado)"
                                 " VALUES (?,?,?,?,?,?,?,?)",
                                 (r["digest"], name, r["circuit"], r["analisis"],
                                  r["circuit_hash"], r["payload"], r["payload_sha"], r["creado"]))
                omitidos_r += 0 if cur.rowcount else 1
            cx.commit()
        except Exception:
            cx.rollback()
            raise
        finally:
            cx.close()
        return {"circuitos": len(circuitos), "versiones": versiones,
                "adjuntos": len(items or ()),
                "calculos": len(calculos) - omitidos_c, "calculos_omitidos": omitidos_c,
                "resultados": len(resultados) - omitidos_r, "resultados_omitidos": omitidos_r}

