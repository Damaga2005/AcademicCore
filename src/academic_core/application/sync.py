# SPDX-License-Identifier: MIT
"""F13-ext application service: identidad, adaptadores y orquestación.

- Identidad estable por instalación (UUID hex, nunca hostname/MAC/IP).
- Adaptadores: preferences (f42.*), saved_searches, quick_notes y, si hay servicio de
  Circuitos, los proyectos del laboratorio (CI-15 §18.5; ver `domain.sync.sync_projects`:
  conflicto explícito, nunca «gana el último»).
- SyncService: export -> sync(domain) -> apply -> verify -> log.
Sin Qt. Sin subprocess. Sin red.
"""

from __future__ import annotations

import base64
import hashlib
import json
import secrets
import time
import zlib

from academic_core.domain import planning as PL
from academic_core.domain import sync as S
from academic_core.errors import AcademicCoreError

DEVICE_KEY = "sync.device_id"
SYNCABLE_PREFS = ("f42.theme", "f42.exam_reminder_days",
                  "f42.abandoned_subject_days", "f42.widgets_order",
                  "f42.widgets_hidden", "f42.target_average")


class SyncError(AcademicCoreError):
    code = "AC-SYN-001"
    category = "sync"


def generate_device_id() -> str:
    return secrets.token_hex(16)


def ensure_device_id(personal) -> str:
    """Lee ``sync.device_id`` o lo genera y persiste (estable por instalación)."""
    raw = personal.setting(DEVICE_KEY)
    if raw:
        try:
            return S.validate_device_id(raw.strip())
        except ValueError:
            pass
    nid = generate_device_id()
    personal.set_setting(DEVICE_KEY, nid)
    return nid


PROJECT_RID = "circuitproj:"
MAX_PROYECTO_DESCOMPRIMIDO = 16 * 1024 * 1024
_META_BASE = "circuit_base:"
_META_CONFLICTOS = "circuit_conflicts"   # JSON {rid: {nombre, copia, remoto, copias: [...]}}
_META_COPIA = "circuit_copia:"


def project_rid(name: str) -> str:
    """Identidad estable de un proyecto entre equipos: hash de su nombre (los ids de recurso
    solo admiten `[A-Za-z0-9_.:/#-]`)."""
    return PROJECT_RID + hashlib.sha256(name.encode("utf-8")).hexdigest()[:32]


def _empaqueta_proyecto(name: str, texto: str) -> dict:
    z = base64.b64encode(zlib.compress(texto.encode("utf-8"), 9)).decode("ascii")
    return {"name": name, "bundle_z": z}


def _desempaqueta_proyecto(payload: dict, rid: str) -> tuple:
    """`(nombre, texto)` o `ValueError`: el recurso tiene que casar con su nombre."""
    name, z = payload.get("name"), payload.get("bundle_z")
    if not isinstance(name, str) or not isinstance(z, str) or set(payload) != {"name", "bundle_z"}:
        raise ValueError("payload de proyecto mal formado")
    if project_rid(name) != rid:
        raise ValueError("el recurso no corresponde al nombre del proyecto")
    try:
        d = zlib.decompressobj()
        raw = d.decompress(base64.b64decode(z, validate=True), MAX_PROYECTO_DESCOMPRIMIDO + 1)
    except (ValueError, zlib.error):
        raise ValueError("payload de proyecto ilegible") from None
    if len(raw) > MAX_PROYECTO_DESCOMPRIMIDO or d.unconsumed_tail:
        raise ValueError("proyecto remoto demasiado grande")
    try:
        return name, raw.decode("utf-8")
    except UnicodeDecodeError:
        raise ValueError("payload de proyecto no es UTF-8") from None


def _pref_payload(value) -> dict:
    from decimal import Decimal
    if isinstance(value, Decimal):
        return {"value": str(value)}
    if isinstance(value, (str, int, float, bool)) or value is None:
        return {"value": value}
    if isinstance(value, list):
        return {"value": [str(v) for v in value]}
    return {"value": str(value)}  # pragma: no cover


def _pref_value(payload: dict):
    return payload.get("value")


class SyncService:
    """Orquesta la sincronización sobre repositorios reales."""

    def __init__(self, personal, history, sync_store, device_id: str, circuits=None):
        self.personal = personal
        self.history = history
        self.store = sync_store
        self.device_id = S.validate_device_id(device_id)
        self.circuits = circuits
        self.omitidos: list = []      # proyectos que no se pudieron exportar: (nombre, motivo)
        self.rechazados: list = []    # recursos remotos que no se aplicaron: (rid, motivo)

    # -- export ---------------------------------------------------------
    def export_local(self, now_ms: int) -> dict:
        state: dict[str, S.SyncRecord] = {}
        # preferences
        try:
            settings = self.personal.settings()
        except AttributeError:  # pragma: no cover - dict-like fake in tests
            settings = dict(self.personal)
        for key in SYNCABLE_PREFS:
            if key not in settings:
                continue
            rid = f"pref:{key}"
            payload = _pref_payload(settings[key])
            state[rid] = self._versioned(rid, "preference", payload, now_ms)
        # favourites
        for fav in self.history.favourites():
            rid = f"saved:{fav.kind}:{fav.ref}"
            payload = {"created": fav.created, "title": fav.title}
            state[rid] = self._versioned(rid, "saved_search", payload, now_ms)
        # quick notes
        notes = self.personal.notes() if hasattr(self.personal, "notes") else []
        for n in notes:
            payload = {"created": n.created, "text": n.text}
            state[n.stable_id] = self._versioned(n.stable_id, "quick_note", payload, now_ms)
        # circuit projects (CI-15 §18.5)
        self.omitidos = []
        if self.circuits is not None:
            listos, self.omitidos = self.circuits.sync_proyectos()
            for name, texto in listos:
                rid = project_rid(name)
                if self._meta(_META_COPIA + rid):
                    continue          # copia de conflicto: no viaja hasta que se adopte
                payload = _empaqueta_proyecto(name, texto)
                try:
                    state[rid] = self._versioned(rid, S.PROJECT_KIND, payload, now_ms)
                except ValueError as exc:     # payload mayor que el tope del motor
                    self.omitidos.append((name, str(exc)[:120]))
            for name, motivo in self.omitidos:
                if self.store is not None:
                    self.store.set_status(project_rid(name), "error", now_ms, motivo[:120])
        return state

    # -- meta de proyectos (base de la última sincronización y conflictos) ---------------
    def _meta(self, key: str) -> str | None:
        get = getattr(self.store, "get_meta", None)
        v = get(key) if get is not None else None
        return v or None

    def _set_meta(self, key: str, value: str) -> None:
        if self.store is not None:
            self.store.set_meta(key, value)

    def _versioned(self, rid: str, kind: str, payload: dict, now_ms: int) -> S.SyncRecord:
        digest = S.canonical_digest(kind, rid, payload, False)
        prev = self.store.get_state(rid) if self.store is not None else None
        if prev is not None and prev.get("digest") == digest:
            return S.SyncRecord(rid, kind, dict(payload), int(prev["version_ms"]),
                                str(prev["version_device"]), self.device_id,
                                int(prev.get("updated_ms", prev["version_ms"])),
                                digest, False)
        return S.make_record(rid, kind, payload, int(now_ms), self.device_id,
                             self.device_id)

    # -- apply ----------------------------------------------------------
    def synchronize(self, remote_snapshot: dict, now_ms: int | None = None) -> dict:
        now = int(now_ms if now_ms is not None else time.time() * 1000)
        try:
            _, remote = S.import_snapshot(remote_snapshot)
        except ValueError as e:
            raise SyncError(str(e)) from e
        local = self.export_local(now)
        self.rechazados = []
        part = lambda st, proy: {k: v for k, v in st.items()  # noqa: E731
                                 if (v.kind == S.PROJECT_KIND) == proy}
        base = self._bases(set(part(local, True)) | set(part(remote, True)))
        out_r, ev_r = S.sync(part(local, False), part(remote, False), self.device_id, now_ms=now)
        out_p, ev_p = S.sync_projects(part(local, True), part(remote, True), base,
                                      self.device_id, now_ms=now)
        out = {**out_r, **out_p}
        events = sorted(ev_r + ev_p, key=lambda e: e.resource_id)
        self._apply_winners(out, events, remote)
        # verify: re-export must converge (idempotence)
        verify, _ = S.sync(out_r, part(remote, False), self.device_id, now_ms=now)
        assert all(verify[k].digest == out_r[k].digest for k in out_r), "verify failed"
        verify_p, _ = S.sync_projects(out_p, part(remote, True), base, self.device_id, now_ms=now)
        assert all(verify_p[k].digest == out_p[k].digest for k in out_p), "verify failed"
        rechazados = {rid for rid, _ in self.rechazados}
        for e in events:
            kind = out[e.resource_id].kind if e.resource_id in out else ""
            self.store.append(e, kind)
            if e.resource_id in out and e.resource_id not in rechazados:
                self.store.put_state(out[e.resource_id])
        self._actualiza_bases(out_p, part(remote, True), events, rechazados)
        return {"state": out, "events": events, "rechazados": list(self.rechazados),
                "omitidos": list(self.omitidos),
                "snapshot": S.export_snapshot(out, self.device_id, now)}

    # -- proyectos: base, aplicación y conflictos (CI-15 §18.5) ------------------------------
    def _bases(self, rids) -> dict:
        return {rid: v for rid in rids if (v := self._meta(_META_BASE + rid))}

    def _actualiza_bases(self, out_p: dict, remote_p: dict, events: list, rechazados: set) -> None:
        """La base es la última versión que **los dos lados** tuvieron (nunca la local a secas)."""
        for e in events:
            rid = e.resource_id
            if rid not in out_p or rid in rechazados:
                continue
            if e.operation in ("remote-apply", "remote-wins", "same", "unchanged"):
                self._set_meta(_META_BASE + rid, out_p[rid].digest)
            elif e.operation == "local-wins" and rid in remote_p:
                self._set_meta(_META_BASE + rid, remote_p[rid].digest)
            # local-keep (el remoto no lo tiene) y conflict-kept-both: la base no avanza

    def _apply_project(self, rid: str, rec, event, remote_rec) -> None:
        """Escribe la versión remota de un proyecto o guarda la copia de conflicto."""
        if event.operation in ("local-keep", "local-wins", "unchanged", "same"):
            return
        if self.circuits is None:
            self.rechazados.append((rid, "sin servicio de circuitos"))
            return
        remote_rec = remote_rec if remote_rec is not None else rec
        try:
            name, texto = _desempaqueta_proyecto(remote_rec.payload, rid)
            if event.operation == "conflict-kept-both":
                copia = self.circuits.sync_copia_conflicto(name, texto, remote_rec.digest)
                self._set_meta(_META_COPIA + project_rid(copia), name)
                todos = self._conflictos()
                previas = todos.get(rid, {}).get("copias", [])
                if copia not in previas:
                    previas = previas + [copia]       # un conflicto nuevo no olvida los viejos
                todos[rid] = {"nombre": name, "copia": copia, "remoto": remote_rec.digest,
                              "copias": previas}
                self._set_meta(_META_CONFLICTOS, json.dumps(todos, sort_keys=True))
                if self.store is not None:
                    self.store.set_status(rid, "conflict", int(time.time() * 1000), "kept-both")
            else:
                self.circuits.sync_aplica(name, texto)
        except Exception as exc:  # noqa: BLE001 — un proyecto malo no aborta el resto
            self.rechazados.append((rid, f"{type(exc).__name__}: {str(exc)[:100]}"))

    def _conflictos(self) -> dict:
        raw = self._meta(_META_CONFLICTOS)
        try:
            d = json.loads(raw) if raw else {}
        except ValueError:
            return {}
        return d if isinstance(d, dict) else {}

    def conflictos_de_proyectos(self) -> list:
        """Los proyectos en conflicto sin resolver: `{nombre, copia, remoto, copias}`.

        `copia`/`remoto` son los de la versión remota **más reciente**; `copias` lista todas las
        copias de conflicto guardadas (nunca se descarta una).
        """
        return sorted(self._conflictos().values(), key=lambda c: c["nombre"])

    def resuelve_conflicto_proyecto(self, nombre: str, eleccion: str, now_ms: int | None = None) -> str:
        """Resuelve un conflicto a mano: `"local"` conserva el proyecto de este equipo y
        `"remoto"` lo reemplaza por la copia de la versión remota más reciente (todo o nada).
        Después, el siguiente sincronizado ya no ve conflicto. Las copias nunca se borran solas."""
        if eleccion not in ("local", "remoto"):
            raise SyncError(f"elección desconocida: {eleccion!r}")
        now = int(now_ms if now_ms is not None else time.time() * 1000)
        rid = project_rid(nombre)
        todos = self._conflictos()
        c = todos.get(rid)
        if not c:
            raise SyncError(f"el proyecto {nombre!r} no está en conflicto")
        if eleccion == "remoto":
            self.circuits.sync_reemplaza_con(nombre, c["copia"])
        self._set_meta(_META_BASE + rid, c["remoto"])
        todos.pop(rid)
        self._set_meta(_META_CONFLICTOS, json.dumps(todos, sort_keys=True))
        self.store.set_status(rid, "pending", now, f"resuelto-{eleccion}")
        return eleccion

    def _apply_winners(self, out: dict, events: list, remote: dict | None = None) -> None:
        by_id = {e.resource_id: e for e in events}
        for rid, rec in out.items():
            e = by_id[rid]
            if rec.kind == S.PROJECT_KIND or e.operation == "conflict-kept-both":
                self._apply_project(rid, rec, e, (remote or {}).get(rid))
                continue
            if e.operation in ("local-keep", "local-wins", "unchanged", "same"):
                continue  # nada que escribir: el local ya manda o converge
            # remote manda -> escribir en tablas reales
            if rec.kind == "preference":
                key = rid.split("pref:", 1)[1]
                if rec.deleted:
                    self._delete_setting(key)
                else:
                    self.personal.set_setting(key, self._serialize_pref(key, rec.payload))
            elif rec.kind == "saved_search":
                if rec.deleted:
                    _, kind, ref = rid.split(":", 2)
                    self.history.remove_favourite(kind, ref)
                else:
                    # D5 fix: history es el REPOSITORIO (add_favourite toma
                    # SavedSearch, no (kind, ref, title) del servicio).
                    # El TypeError anterior rompía toda aplicación remota
                    # de favoritos. Se preserva `created` remoto.
                    _, kind, ref = rid.split(":", 2)
                    self.history.add_favourite(PL.SavedSearch(
                        kind, ref, str(rec.payload.get("title", "")),
                        str(rec.payload.get("created", ""))))
            elif rec.kind == "quick_note":
                if rec.deleted:
                    if hasattr(self.personal, "delete_note"):
                        self.personal.delete_note(rid)
                else:
                    self.personal.add_note(PL.QuickNote(rid, str(rec.payload.get("text", "")),
                                                       str(rec.payload.get("created", ""))))

    def _delete_setting(self, key: str) -> None:
        try:
            from academic_core.infrastructure.database import Database  # noqa: F401
        except ImportError:  # pragma: no cover
            pass
        if hasattr(self.personal, "db"):
            cx = self.personal.db.connect()
            cx.execute("DELETE FROM app_settings WHERE key=?", (key,))
            cx.commit()
            cx.close()

    @staticmethod
    def _serialize_pref(key: str, payload: dict) -> str:
        import json
        v = _pref_value(payload)
        if isinstance(v, list):
            return json.dumps(v, ensure_ascii=False, separators=(",", ":"))
        return "" if v is None else str(v)
