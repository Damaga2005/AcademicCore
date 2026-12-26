# SPDX-License-Identifier: MIT
"""CI-15 §18.1: nombres, copias, traslados, autoguardado, borrados recuperables y resultados
con digest, sobre el almacén de proyectos de Circuitos.

Qué hay detrás de «autoguardado»
--------------------------------
La interfaz escribe cada edición en la base de datos al momento (`ui/circuits._save_view`):
no hay un borrador sin guardar que perder, y SQLite hace atómica cada escritura. Lo que
aporta esta capa es **historial automático y recuperación**:

* `autoguarda`: instantánea con la etiqueta reservada ``autoguardado`` cuando el circuito
  difiere de la última versión y ha pasado el intervalo; solo se conservan las últimas
  ``keep`` de esas (las versiones con nota del usuario no se tocan).
* `delete_circuit` guarda antes una versión ``antes de borrar``; `borrados_recuperables` /
  `recupera_borrado` devuelven un circuito borrado desde su última versión.

Resultados con digest (§18.1)
-----------------------------
`guarda_resultado` guarda el análisis (tipo y parámetros) con el `ResultadoSim.digest`, la
huella del circuito y los puntos; `verifica_resultado` reejecuta y **falla cerrado**: solo
``COINCIDE`` prueba que el digest se reproduce (para ese circuito y ese análisis); un
circuito cambiado, una excepción o una fila alterada nunca salen como ``COINCIDE``.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal
from fractions import Fraction

from academic_core.domain.circuits.circuit import Circuit, EngineeringProject
from academic_core.domain.circuits.circuits import proyecto_items as PI
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from academic_core.domain.circuits.circuits.formato import MAX_NOMBRE, valida_nombre

AUTO_LABEL = "autoguardado"
BORRADO_LABEL = "antes de borrar"
RESULTADO_COINCIDE = "COINCIDE"
RESULTADO_DIFIERE = "DIFIERE"
RESULTADO_CIRCUITO_CAMBIADO = "CIRCUITO_CAMBIADO"
RESULTADO_NO_VERIFICADO = "NO_VERIFICADO"
RESULTADO_ALTERADO = "ALTERADO"


def _ahora() -> datetime:
    return datetime.now(timezone.utc).replace(microsecond=0)


def _huella_contenido(netlist: str, notes: str, bloques: str) -> str:
    return "sha256:" + hashlib.sha256(json.dumps(
        [netlist, notes or "", bloques or "[]"], ensure_ascii=False).encode()).hexdigest()


# -- parámetros del análisis, en JSON que conserva los tipos ------------------------------
def _enc(v):
    if v is None or isinstance(v, (bool, int, str)):
        return v
    if isinstance(v, float):
        if v != v or v in (float("inf"), float("-inf")):
            raise ValueError("parámetro no finito: no se puede guardar")
        return v
    if isinstance(v, Decimal):
        return {"$d": str(v)}
    if isinstance(v, Fraction):
        return {"$f": [v.numerator, v.denominator]}
    if isinstance(v, tuple):
        return {"$t": [_enc(x) for x in v]}
    if isinstance(v, list):
        return [_enc(x) for x in v]
    if isinstance(v, dict):
        if any(not isinstance(k, str) or k.startswith("$") for k in v):
            raise ValueError("parámetro con claves que no son texto: no se puede guardar")
        return {k: _enc(x) for k, x in v.items()}
    raise ValueError(f"parámetro de tipo {type(v).__name__}: no se puede guardar")


def _dec(v):
    if isinstance(v, list):
        return [_dec(x) for x in v]
    if isinstance(v, dict):
        if set(v) == {"$d"}:
            return Decimal(v["$d"])
        if set(v) == {"$f"}:
            return Fraction(*v["$f"])
        if set(v) == {"$t"}:
            return tuple(_dec(x) for x in v["$t"])
        return {k: _dec(x) for k, x in v.items()}
    return v


def analisis_a_json(analisis) -> str:
    return json.dumps({"tipo": analisis.tipo, "params": _enc(dict(analisis.params))},
                      ensure_ascii=False, separators=(",", ":"))


def analisis_de_json(texto: str):
    from academic_core.domain.circuits.circuits.simulacion import Analisis
    doc = json.loads(texto)
    return Analisis(doc["tipo"], _dec(doc["params"]))


def _valida_banco(contenido: str) -> None:
    """El lector del banco de medida: una sesión `f8n-lab/1` que carga con el cargador del
    laboratorio virtual (el dominio de Circuitos no puede importarlo: lo inyecta esta capa)."""
    from academic_core.domain.circuits.lab.serialize import loads_document
    r = loads_document(contenido)
    if r.status != "OK":
        raise EntradaInvalida(f"banco de medida: {r.status.lower()}")


def _valida_dibujo(contenido: str) -> None:
    from academic_core.application.circuit_files import read_drawing
    try:
        read_drawing(contenido)
    except (ValueError, KeyError, TypeError, IndexError, AttributeError) as exc:
        raise EntradaInvalida(f"dibujo: {str(exc)[:80] or 'mal formado'}") from exc


#: lectores que no están en el dominio; ``dibujo`` es el esquema de un circuito tal como se dibujó en Resolver
VALIDADORES_ADJUNTOS = {"banco_medida": _valida_banco, "dibujo": _valida_dibujo}


@dataclass(frozen=True)
class ResultadoGuardado:
    """Un resultado guardado, ya comprobado contra su `payload_sha`."""

    digest: str
    project: str
    circuit: str
    analisis: str          # JSON del análisis
    circuit_hash: str
    tipo: str
    puntos_csv: str
    segundo: str
    creado: str


@dataclass(frozen=True)
class Verificacion:
    estado: str            # COINCIDE | DIFIERE | CIRCUITO_CAMBIADO | NO_VERIFICADO | ALTERADO
    digest_guardado: str
    digest_nuevo: str = ""
    motivo: str = ""

    @property
    def coincide(self) -> bool:
        return self.estado == RESULTADO_COINCIDE


class CircuitsPersistence:
    """Mezcla para `CircuitsService`; usa `self.repo`."""

    # -- huellas --------------------------------------------------------------------------
    def circuit_digest(self, project: str, circuit_name: str) -> str:
        """sha256 del contenido guardado (netlist canónica, notas y bloques)."""
        fila = self.repo.get_circuit_row(project, circuit_name)
        if fila is None:
            raise ValueError(f"unknown circuit: {circuit_name}")
        return _huella_contenido(fila["netlist"], fila["notes"], fila["bloques"])

    # -- autoguardado y recuperación --------------------------------------------------------
    def autoguarda(self, project: str, circuit_name: str, *, ahora: datetime | None = None,
                   intervalo_s: int = 60, keep: int = 20) -> int | None:
        """Instantánea automática si hay cambios y ha pasado ``intervalo_s``; la versión o None."""
        fila = self.repo.get_circuit_row(project, circuit_name)
        if fila is None:
            raise ValueError(f"unknown circuit: {circuit_name}")
        ahora = ahora or _ahora()
        versiones = self.repo.list_versions(project, circuit_name)     # la más nueva primero
        if versiones:
            ultima = versiones[0]
            if _huella_contenido(ultima["netlist"], ultima["notes"], ultima["bloques"]) == \
                    _huella_contenido(fila["netlist"], fila["notes"], fila["bloques"]):
                return None                                           # nada que guardar
            autos = [v for v in versiones if v["label"] == AUTO_LABEL]
            if autos:
                try:
                    previa = datetime.fromisoformat(autos[0]["timestamp"])
                    if previa.tzinfo is None:
                        previa = previa.replace(tzinfo=timezone.utc)
                    if (ahora - previa).total_seconds() < intervalo_s:
                        return None
                except ValueError:
                    pass                                              # marca rota: se guarda
        v = self.repo.save_version(project, circuit_name, fila["netlist"], fila["notes"] or "",
                                   fila["bloques"] or "[]", AUTO_LABEL, ahora.isoformat(), keep=0)
        self.repo.prune_versions_by_label(project, circuit_name, AUTO_LABEL, keep)
        return v

    def delete_circuit(self, project: str, circuit_name: str) -> None:
        """Borra un circuito dejando antes una versión desde la que se puede recuperar."""
        fila = self.repo.get_circuit_row(project, circuit_name)
        if fila is None:
            raise ValueError(f"unknown circuit: {circuit_name}")
        self.repo.save_version(project, circuit_name, fila["netlist"], fila["notes"] or "",
                               fila["bloques"] or "[]", BORRADO_LABEL, _ahora().isoformat(),
                               keep=0)
        self.repo.delete_circuit(project, circuit_name)

    def borrados_recuperables(self, project: str) -> list[str]:
        return self.repo.deleted_with_versions(project)

    def recupera_borrado(self, project: str, circuit_name: str) -> Circuit:
        """Vuelve a crear un circuito borrado desde su última versión (nunca pisa uno vivo)."""
        if self.repo.circuit_exists(project, circuit_name):
            raise ValueError(f"el circuito ya existe: {circuit_name}")
        versiones = self.repo.list_versions(project, circuit_name)
        if not versiones:
            raise ValueError(f"no hay versiones de {circuit_name}")
        ultima = versiones[0]
        self.repo.put_circuit_row(project, circuit_name, ultima["netlist"],
                                  ultima["notes"] or "", ultima["bloques"] or "[]")
        return Circuit.from_storage(ultima["netlist"], circuit_name)

    # -- duplicar, renombrar, mover -----------------------------------------------------------
    def duplicate_circuit(self, project: str, circuit_name: str, new_name: str,
                          to_project: str | None = None) -> str:
        """Copia el circuito (netlist, notas y bloques, byte a byte) con otro nombre."""
        new_name = valida_nombre(new_name, "nombre del circuito")
        destino = to_project if to_project is not None else project
        fila = self.repo.get_circuit_row(project, circuit_name)
        if fila is None:
            raise ValueError(f"unknown circuit: {circuit_name}")
        if self.repo.get_project(destino) is None:
            raise ValueError(f"unknown project: {destino}")
        if self.repo.circuit_exists(destino, new_name):
            raise ValueError(f"el circuito ya existe: {new_name}")
        # El nombre va dentro de la netlist (`.title`/cabecera): se relee con el nombre nuevo.
        circuito = Circuit.from_storage(fila["netlist"], new_name)
        self.repo.put_circuit_row(destino, new_name, circuito.to_storage(),
                                  fila["notes"] or "", fila["bloques"] or "[]")
        return new_name

    def rename_circuit(self, project: str, circuit_name: str, new_name: str) -> str:
        """Cambia el nombre; las versiones, cálculos, enlaces y resultados lo siguen."""
        new_name = valida_nombre(new_name, "nombre del circuito")
        if new_name == circuit_name:
            return new_name
        if not self.repo.circuit_exists(project, circuit_name):
            raise ValueError(f"unknown circuit: {circuit_name}")
        if self.repo.circuit_exists(project, new_name):
            raise ValueError(f"el circuito ya existe: {new_name}")
        self.repo.relocate_circuit(project, circuit_name, project, new_name)
        return new_name

    def move_circuit(self, project: str, circuit_name: str, to_project: str) -> None:
        """Mueve el circuito a otro proyecto con todo lo suyo; no pisa ninguno."""
        if to_project == project:
            return
        if self.repo.get_project(to_project) is None:
            raise ValueError(f"unknown project: {to_project}")
        if not self.repo.circuit_exists(project, circuit_name):
            raise ValueError(f"unknown circuit: {circuit_name}")
        if self.repo.circuit_exists(to_project, circuit_name):
            raise ValueError(f"el circuito ya existe en {to_project}: {circuit_name}")
        self.repo.relocate_circuit(project, circuit_name, to_project, circuit_name)

    def rename_project(self, project: str, new_name: str) -> str:
        new_name = valida_nombre(new_name, "nombre del proyecto")
        if new_name == project:
            return new_name
        if self.repo.get_project(project) is None:
            raise ValueError(f"unknown project: {project}")
        if self.repo.get_project(new_name) is not None:
            raise ValueError(f"project exists: {new_name}")
        self.repo.rename_project(project, new_name)
        return new_name

    def duplicate_project(self, project: str, new_name: str) -> str:
        """Copia circuitos, versiones y bibliotecas del proyecto (no los cálculos, que son
        por digest y se identifican con su proyecto original)."""
        new_name = valida_nombre(new_name, "nombre del proyecto")
        origen = self.repo.get_project(project)
        if origen is None:
            raise ValueError(f"unknown project: {project}")
        if self.repo.get_project(new_name) is not None:
            raise ValueError(f"project exists: {new_name}")
        self.repo.save_project(EngineeringProject(new_name, origen.subject_id, origen.topic_id,
                                                  origen.description))
        for nombre in self.repo.circuits_of(project):
            fila = self.repo.get_circuit_row(project, nombre)
            self.repo.put_circuit_row(new_name, nombre, fila["netlist"], fila["notes"] or "",
                                      fila["bloques"] or "[]")
            for v in self.repo.all_versions_asc(project, nombre):
                self.repo.save_version(new_name, nombre, v["netlist"], v["notes"] or "",
                                       v["bloques"] or "[]", v["label"], v["timestamp"], keep=0)
        self.repo.save_project_bloques(new_name, self.repo.load_project_bloques(project))
        lib = self.repo.load_project_componentes(project)
        if lib:
            self.repo.save_project_componentes(new_name, lib)
        for it in self.repo.items_of(project):
            self.repo.put_item(new_name, it, it["creado"])
        return new_name

    # -- resultados con digest (reproducibilidad) -------------------------------------------------
    def guarda_resultado(self, project: str, circuit_name: str, analisis) -> ResultadoGuardado:
        """Corre el análisis sobre el circuito guardado y guarda resultado y digest."""
        from academic_core.domain.circuits.circuits import sim_csv
        from academic_core.domain.circuits.circuits.simulacion import corre
        from academic_core.domain.circuits.mna.analysis import circuit_digest
        circuito = self.repo.load_circuit(project, circuit_name)
        if circuito is None:
            raise ValueError(f"unknown circuit: {circuit_name}")
        analisis_json = analisis_a_json(analisis)         # falla antes de correr si no se guarda
        r = corre(circuito, analisis)
        if not r.digest:
            raise ValueError("el resultado no tiene digest: no se guarda")
        payload = json.dumps({"tipo": r.tipo, "puntos_csv": sim_csv.exporta_csv(r),
                              "segundo": r.segundo}, ensure_ascii=False, sort_keys=True)
        fila = {"digest": r.digest, "project": project, "circuit": circuit_name,
                "analisis": analisis_json, "circuit_hash": circuit_digest(circuito),
                "payload": payload,
                "payload_sha": hashlib.sha256(payload.encode()).hexdigest(),
                "creado": _ahora().isoformat()}
        self.repo.save_result(fila)
        return self._resultado_de_fila(fila)

    @staticmethod
    def _resultado_de_fila(fila: dict) -> ResultadoGuardado:
        if hashlib.sha256(fila["payload"].encode()).hexdigest() != fila["payload_sha"]:
            raise ValueError("el resultado guardado no casa con su huella: no se enseña")
        p = json.loads(fila["payload"])
        return ResultadoGuardado(fila["digest"], fila["project"], fila["circuit"],
                                 fila["analisis"], fila["circuit_hash"], p["tipo"],
                                 p["puntos_csv"], p["segundo"], fila["creado"])

    def resultados(self, project: str, circuit_name: str | None = None) -> list[ResultadoGuardado]:
        """Los resultados guardados; una fila alterada se rehúsa entera (`ValueError`)."""
        return [self._resultado_de_fila(f) for f in self.repo.results_of(project, circuit_name)]

    def verifica_resultado(self, digest: str) -> Verificacion:
        """Reejecuta y compara el digest. Solo ``COINCIDE`` prueba reproducibilidad."""
        from academic_core.domain.circuits.circuits import sim_csv
        from academic_core.domain.circuits.circuits.simulacion import corre
        from academic_core.domain.circuits.mna.analysis import circuit_digest
        fila = self.repo.get_result(digest)
        if fila is None:
            return Verificacion(RESULTADO_NO_VERIFICADO, digest, motivo="no hay tal resultado")
        try:
            guardado = self._resultado_de_fila(fila)
        except ValueError as exc:
            return Verificacion(RESULTADO_ALTERADO, digest, motivo=str(exc))
        circuito = self.repo.load_circuit(fila["project"], fila["circuit"])
        if circuito is None:
            return Verificacion(RESULTADO_NO_VERIFICADO, digest,
                                motivo="el circuito ya no existe")
        if circuit_digest(circuito) != fila["circuit_hash"]:
            return Verificacion(RESULTADO_CIRCUITO_CAMBIADO, digest,
                                motivo="el circuito ha cambiado desde que se guardó: no hay "
                                       "nada con lo que comparar")
        try:
            r = corre(circuito, analisis_de_json(fila["analisis"]))
        except Exception as exc:  # noqa: BLE001 — una excepción no es una prueba
            return Verificacion(RESULTADO_NO_VERIFICADO, digest,
                                motivo=f"no se pudo reejecutar: {type(exc).__name__}")
        if r.digest != digest:
            return Verificacion(RESULTADO_DIFIERE, digest, r.digest,
                                "el mismo circuito y análisis dan otro digest")
        if sim_csv.exporta_csv(r) != guardado.puntos_csv:
            return Verificacion(RESULTADO_DIFIERE, digest, r.digest,
                                "el digest coincide pero los puntos guardados no")
        return Verificacion(RESULTADO_COINCIDE, digest, r.digest)

    def verifica_proyecto(self, project: str) -> dict:
        """El estado de todos los resultados del proyecto: ``{digest: Verificacion}``."""
        return {f["digest"]: self.verifica_resultado(f["digest"])
                for f in self.repo.results_of(project)}

    # -- etiqueta de laboratorio y adjuntos (§18.1) -----------------------------------------
    def etiqueta_de(self, project: str) -> str:
        """La etiqueta de laboratorio del proyecto (`circuits`)."""
        e = self.repo.lab_of(project)
        if e is None:
            raise ValueError(f"unknown project: {project}")
        return e

    def adjunta(self, project: str, kind: str, ref: str, titulo: str, contenido: str) -> bool:
        """Copia un cuaderno, ejercicio, informe o banco de medida al proyecto (valida antes).

        El mismo `(kind, ref)` otra vez **reemplaza** el adjunto. `True` si es nuevo.
        """
        if self.repo.get_project(project) is None:
            raise ValueError(f"unknown project: {project}")
        item = PI.valida(kind, ref, titulo, contenido, VALIDADORES_ADJUNTOS)   # EntradaInvalida si no vale
        return self.repo.put_item(project, item, _ahora().isoformat())

    def adjunta_cuaderno_guardado(self, project: str, student_id: str, id_: str) -> bool:
        fila = self.repo.cuaderno_guardado(student_id, id_)
        if fila is None:
            raise ValueError(f"no hay cuaderno {id_!r} de este alumno")
        return self.adjunta(project, "cuaderno", id_, fila["titulo"], fila["contenido"])

    def adjunta_intento_guardado(self, project: str, student_id: str, digest: str,
                                 correccion_digest: str) -> bool:
        d = self.repo.intento_guardado(student_id, digest, correccion_digest)
        if d is None:
            raise ValueError("no hay ese intento corregido de este alumno")
        contenido = json.dumps(d, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
        return self.adjunta(project, "ejercicio", f"{digest}:{correccion_digest}",
                            d["plantilla"], contenido)

    def adjuntos(self, project: str, kind: str | None = None) -> list[dict]:
        if kind is not None and kind not in PI.CLASES:
            raise ValueError(f"clase de adjunto desconocida: {kind!r}")
        return self.repo.items_of(project, kind)

    def quita_adjunto(self, project: str, kind: str, ref: str) -> bool:
        return self.repo.delete_item(project, kind, ref)

    def verifica_adjuntos(self, project: str) -> dict:
        """`{(kind, ref): "OK" | "ALTERADO: motivo"}`: el sha y el lector estricto de cada uno."""
        salida = {}
        for it in self.repo.items_of(project):
            clave = (it["kind"], it["ref"])
            try:
                ok = PI.valida(it["kind"], it["ref"], it["titulo"], it["contenido"],
                               VALIDADORES_ADJUNTOS)
                salida[clave] = "OK" if ok["sha"] == it["sha"] else "ALTERADO: no casa con su huella"
            except EntradaInvalida as exc:
                salida[clave] = f"ALTERADO: {str(exc)[:80]}"
        return salida

    def abre_proyecto(self, project: str) -> dict:
        """Abrir un proyecto verifica sus huellas (§18.1, reproducibilidad).

        Reejecuta cada resultado guardado y comprueba cada adjunto. `limpio` solo es `True`
        si **todos** los resultados dan `COINCIDE` y ningún adjunto está alterado; un
        resultado `NO_VERIFICADO` o `CIRCUITO_CAMBIADO` no es una prueba y deja `limpio` en
        `False` (falla cerrado), pero se cuenta aparte de `DIFIERE`/`ALTERADO`.
        """
        etiqueta = self.etiqueta_de(project)
        res = self.verifica_proyecto(project)
        cuentas: dict[str, int] = {}
        for v in res.values():
            cuentas[v.estado] = cuentas.get(v.estado, 0) + 1
        adj = self.verifica_adjuntos(project)
        alterados = sorted(k for k, v in adj.items() if v != "OK")
        limpio = all(v.coincide for v in res.values()) and not alterados
        if limpio:
            texto = (f"Proyecto verificado: {len(res)} resultado(s) reproducido(s) y "
                     f"{len(adj)} adjunto(s) íntegro(s).")
        else:
            malos = [f"{k} {n}" for k, n in sorted(cuentas.items()) if k != RESULTADO_COINCIDE]
            if alterados:
                malos.append(f"adjuntos alterados {len(alterados)}")
            texto = "⚠ Sin verificar por completo: " + ", ".join(malos) + "."
        return {"proyecto": project, "etiqueta": etiqueta, "resultados": cuentas,
                "detalle": res, "adjuntos": len(adj), "adjuntos_alterados": alterados,
                "limpio": limpio, "texto": texto}


__all__ = ["MAX_NOMBRE", "AUTO_LABEL", "BORRADO_LABEL", "CircuitsPersistence", "ResultadoGuardado",
           "Verificacion", "valida_nombre", "analisis_a_json", "analisis_de_json"]
