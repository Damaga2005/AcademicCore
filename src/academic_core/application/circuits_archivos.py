# SPDX-License-Identifier: MIT
"""CI-15 §18.2: ficheros de intercambio de Circuitos (circuits/1, proyecto, Touchstone).

Todo es **lectura de datos** (§19): se valida con límites antes de escribir nada y se falla
cerrado. Nada se ejecuta ni se resuelve por rutas: el servicio recibe y devuelve texto o
bytes; la interfaz decide dónde se guardan.
"""

from __future__ import annotations

from academic_core.errors import limite_superado

import os
import tempfile
from decimal import Decimal
from pathlib import Path

from academic_core.application.circuits_persistence import VALIDADORES_ADJUNTOS
from academic_core.domain.circuits.circuits import formato as F
from academic_core.domain.circuits.circuits import proyecto_bundle as PB
from academic_core.domain.circuits.circuits import touchstone as T
from academic_core.domain.circuits.circuits.touchstone import RedTouchstone
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida


def escribe_fichero(ruta, contenido, *, sobrescribir: bool = False) -> Path:
    """Escribe ``contenido`` (texto UTF-8 con `\\n`, o bytes) en ``ruta`` de forma atómica.

    §19.1: **no sobrescribe sin que se confirme** (`FileExistsError` salvo
    ``sobrescribir=True``), no escribe a través de un enlace simbólico ni sobre un
    directorio, y deja el fichero anterior intacto si algo falla a mitad (se escribe en un
    temporal de la misma carpeta y se sustituye de golpe). El texto se normaliza a `\\n`.
    """
    ruta = Path(ruta)
    if ruta.is_symlink():
        raise OSError("no se escribe a través de un enlace simbólico")
    if ruta.is_dir():
        raise IsADirectoryError("el destino es una carpeta")
    if ruta.exists() and not sobrescribir:
        raise FileExistsError("el fichero ya existe; confirma para sobrescribirlo")
    datos = contenido if isinstance(contenido, (bytes, bytearray)) else \
        str(contenido).replace("\r\n", "\n").replace("\r", "\n").encode("utf-8")
    ruta.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=".circuits-", suffix=".tmp", dir=str(ruta.parent))
    try:
        with os.fdopen(fd, "wb") as fh:
            fh.write(bytes(datos))
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp, ruta)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise
    return ruta


def lee_fichero_acotado(ruta, max_bytes: int | None = None) -> bytes:
    """Lee un fichero de usuario con **tope de tamaño antes de leer** (§19.1).

    Se comprueba el tamaño con `stat` y, por si el fichero crece entre medias, se lee como
    mucho `max_bytes + 1` y se rehúsa si hay más. Una carpeta o un fichero que no existe
    dan el `OSError` de siempre; el mensaje no lleva la ruta.
    """
    tope = F.MAX_CIRCUIT_FILE_BYTES if max_bytes is None else max_bytes
    ruta = Path(ruta)
    if ruta.stat().st_size > tope:
        raise limite_superado(ValueError(f"el fichero supera {tope} bytes"))
    with open(ruta, "rb") as fh:
        datos = fh.read(tope + 1)
    if len(datos) > tope:
        raise limite_superado(ValueError(f"el fichero supera {tope} bytes"))
    return datos


class CircuitsArchivos:
    """Mezcla para `CircuitsService`; usa `self.repo` y `self.save_circuit`."""

    # -- circuits/1 ------------------------------------------------------------------------
    def exportar_circuits1(self, project: str, circuit_name: str) -> str:
        """El circuito como `circuits/1` (JSON canónico del `SchematicDoc`, con posiciones)."""
        from academic_core.domain.circuits.circuits.bloques import biblioteca_de_json
        from academic_core.domain.circuits.circuits.schematic import SchematicDoc
        fila = self.repo.get_circuit_row(project, circuit_name)
        if fila is None:
            raise ValueError(f"unknown circuit: {circuit_name}")
        circuito = self.repo.load_circuit(project, circuit_name)
        doc = SchematicDoc.from_circuit(circuito, circuit_name)
        doc.notas = fila["notes"] or circuito.notes or ""
        doc.bloques = [h.entrada() for h in biblioteca_de_json(fila["bloques"] or "[]").values()]
        texto = doc.to_json().replace("\r\n", "\n")
        if len(texto.encode("utf-8")) > F.MAX_CIRCUIT_FILE_BYTES:
            raise limite_superado(ValueError(f"el circuito supera {F.MAX_CIRCUIT_FILE_BYTES} bytes"))
        return texto + "\n"

    def importar_circuits1(self, project: str, contenido, nombre: str = "",
                           migraciones: dict | None = None) -> tuple:
        """Trae un `circuits/1` como circuito **nuevo** (desambigua el nombre). `(nombre, avisos)`."""
        if self.repo.get_project(project) is None:
            raise ValueError(f"unknown project: {project}")
        return self.guarda_circuits1(project, self.analiza_circuits1(contenido, nombre, migraciones))

    @staticmethod
    def analiza_circuits1(contenido, nombre: str = "", migraciones: dict | None = None) -> dict:
        """CI-16 E10: la parte de `importar_circuits1` que **no escribe** (leer, migrar, validar
        y construir el circuito); se puede correr en otro hilo. La guarda `guarda_circuits1`."""
        from academic_core.domain.circuits.circuits.bloques import biblioteca_a_json
        from academic_core.domain.circuits.circuits.schematic import FORMATO, SCHEMA, SchematicDoc
        crudo = F.lee_json_limitado(contenido)
        mig = F.migra(crudo, FORMATO, SCHEMA, migraciones)
        import json
        doc = SchematicDoc.from_json(json.dumps(mig.doc))
        # el nombre se valida antes de construir el circuito: un título que solo tiene espacios o
        # saltos de línea es «vacío», no un fallo de control del modelo (CI-16 D4)
        base = F.valida_nombre(nombre or doc.titulo or "importado", "nombre del circuito")
        circuito = doc.to_circuit(con_layout=True)
        bibl = doc.biblioteca()
        return {"base": base, "circuito": circuito, "notas": doc.notas or "",
                "bloques": biblioteca_a_json(bibl) if bibl else None,
                "avisos": [f"migrado del schema {a} al {b}" for a, b in mig.pasos]}

    def guarda_circuits1(self, project: str, analizado: dict) -> tuple:
        """Guarda lo que dio `analiza_circuits1` como circuito nuevo. `(nombre, avisos)`."""
        if self.repo.get_project(project) is None:
            raise ValueError(f"unknown project: {project}")
        base, circuito = analizado["base"], analizado["circuito"]
        existentes = set(self.repo.circuits_of(project))
        final, n = base, 2
        while final in existentes:
            final, n = f"{base} ({n})", n + 1
        circuito.name = final
        self.save_circuit(project, circuito, notes=analizado["notas"], bloques=analizado["bloques"])
        return final, list(analizado["avisos"])

    # -- proyecto -----------------------------------------------------------------------------
    def exportar_proyecto(self, project: str) -> str:
        """El proyecto entero como `circuits-project/1` (con su digest), **coherente**.

        La lectura son varias consultas; si **otro proceso o ventana** escribe entre medias
        (p. ej. aplica un proyecto remoto, que borra y vuelve a insertar) se vería una mezcla
        —hasta un proyecto sin circuitos— y la sincronización lo publicaría. Todas las consultas
        se hacen dentro de **una transacción de lectura** (una instantánea de la base).
        """
        with self.repo.lectura_coherente():
            return self._exporta_proyecto_una_vez(project)

    def _exporta_proyecto_una_vez(self, project: str) -> str:
        p = self.repo.get_project(project)
        if p is None:
            raise ValueError(f"unknown project: {project}")
        circuitos = []
        for nombre in self.repo.circuits_of(project):
            fila = self.repo.get_circuit_row(project, nombre)
            circuitos.append({**fila, "versions": self.repo.all_versions_asc(project, nombre)})
        texto = PB.construye(
            {"name": p.name, "subject_id": p.subject_id, "topic_id": p.topic_id,
             "description": p.description},
            circuitos, self.repo.load_project_bloques(project),
            self.repo.load_project_componentes(project),
            self.repo.calculations_of(project), self.repo.results_of(project),
            self.repo.items_of(project))
        if len(texto.encode("utf-8")) > F.MAX_CIRCUIT_FILE_BYTES:
            raise limite_superado(ValueError(f"el proyecto supera {F.MAX_CIRCUIT_FILE_BYTES} bytes"))
        return texto

    def importar_proyecto(self, contenido, nombre: str | None = None,
                          migraciones: dict | None = None) -> dict:
        """Crea un proyecto **nuevo** desde un `circuits-project/1`; todo o nada.

        Devuelve el resumen: nombre, circuitos, versiones y cuántos cálculos y resultados
        entraron u omitieron (por digest ya existente).
        """
        return self.guarda_proyecto(self.lee_proyecto(contenido, nombre, migraciones))

    @staticmethod
    def lee_proyecto(contenido, nombre: str | None = None,
                     migraciones: dict | None = None) -> dict:
        """CI-16 E10: la parte de `importar_proyecto` que **no escribe** (leer, migrar y validar
        el `circuits-project/1` entero, digest incluido); se puede correr en otro hilo."""
        doc = PB.lee(contenido, migraciones, VALIDADORES_ADJUNTOS)
        destino = F.valida_nombre(nombre if nombre is not None else doc["project"]["name"],
                                  "nombre del proyecto")
        return {"destino": destino, "doc": doc}

    def guarda_proyecto(self, leido: dict) -> dict:
        """Escribe lo que dio `lee_proyecto` como proyecto **nuevo**; todo o nada."""
        destino, doc = leido["destino"], leido["doc"]
        if self.repo.get_project(destino) is not None:
            raise ValueError(f"project exists: {destino}")
        resumen = self.repo.write_project_bundle(
            destino, doc["project"], doc["circuits"], doc["block_library"],
            doc["component_library"], doc["calculations"], doc["results"], doc["items"])
        return {"proyecto": destino, **resumen}

    # -- sincronización (§18.5): lo que el motor F13 necesita del laboratorio ---------------
    def sync_proyectos(self) -> tuple:
        """`([(nombre, texto_del_proyecto)], [(nombre, motivo)])` de los proyectos de Circuitos.

        Los que no se pueden exportar (por ejemplo, más del tope de tamaño) van en la segunda
        lista con su motivo: **no se sincronizan en silencio**.
        """
        listos, omitidos = [], []
        for nombre in self.repo.projects_of_lab("circuits"):
            try:
                listos.append((nombre, self.exportar_proyecto(nombre)))
            except ValueError as exc:
                omitidos.append((nombre, str(exc)[:120]))
        return listos, omitidos

    def sync_aplica(self, nombre: str, contenido: str) -> dict:
        """Aplica la versión remota de un proyecto: lo crea o **reemplaza** el existente.

        Valida todo antes de escribir y es una sola transacción: un fichero malo no deja el
        proyecto a medias. El nombre del fichero tiene que ser el del recurso.
        """
        doc = PB.lee(contenido, None, VALIDADORES_ADJUNTOS)
        if doc["project"]["name"] != nombre:
            raise ValueError("el proyecto remoto no lleva el nombre del recurso")
        existe = self.repo.get_project(nombre) is not None
        resumen = self.repo.write_project_bundle(
            nombre, doc["project"], doc["circuits"], doc["block_library"],
            doc["component_library"], doc["calculations"], doc["results"], doc["items"],
            reemplazar=existe)
        return {"proyecto": nombre, "reemplazado": existe, **resumen}

    def sync_borra(self, nombre: str) -> bool:
        """Borra un proyecto de Circuitos con todo su contenido (un borrado remoto aceptado).
        ``False`` si no existe. Lo llama la sincronización, que antes lo guarda en la papelera."""
        return self.repo.delete_project_cascade(nombre)

    def sync_copia_conflicto(self, nombre: str, contenido: str, digest: str) -> str:
        """Guarda la versión remota de un proyecto en conflicto como un proyecto aparte.

        Nombre `<nombre> (conflicto <8 del digest>)`; si ya existe no se repite. Devuelve el
        nombre de la copia.
        """
        doc = PB.lee(contenido, None, VALIDADORES_ADJUNTOS)
        corto = f"(conflicto {digest[:8]})"
        base = nombre[: F.MAX_NOMBRE - len(corto) - 1].rstrip()
        copia = F.valida_nombre(f"{base} {corto}", "nombre del proyecto")
        if self.repo.get_project(copia) is None:
            self.repo.write_project_bundle(
                copia, doc["project"], doc["circuits"], doc["block_library"],
                doc["component_library"], doc["calculations"], doc["results"], doc["items"])
        return copia

    def sync_reemplaza_con(self, nombre: str, copia: str) -> dict:
        """Reemplaza el contenido de `nombre` por el de `copia` (resolver un conflicto a favor
        del remoto). Todo o nada; la copia no se toca."""
        if self.repo.get_project(copia) is None:
            raise ValueError("no existe la copia de conflicto")
        doc = PB.lee(self.exportar_proyecto(copia), None, VALIDADORES_ADJUNTOS)
        existe = self.repo.get_project(nombre) is not None    # si se borró aquí, se vuelve a crear
        resumen = self.repo.write_project_bundle(
            nombre, doc["project"], doc["circuits"], doc["block_library"],
            doc["component_library"], doc["calculations"], doc["results"], doc["items"],
            reemplazar=existe)
        return {"proyecto": nombre, **resumen}

    # -- .raw de ngspice o de LTspice -------------------------------------------------------
    def importar_raw(self, contenido) -> tuple:
        """Los gráficos de un `.raw` de ngspice o de LTspice (ASCII o binario); lectura de datos."""
        from academic_core.domain.circuits.circuits.importa_raw import lee_raw
        return lee_raw(contenido)

    # -- Touchstone ------------------------------------------------------------------------------
    def touchstone_de_circuito(self, project: str, circuit_name: str, puerta1: tuple,
                               puerta2: tuple, f_inicio: str, puntos_por_decada: int,
                               n_puntos: int, z0: str = "50 ohm", *, unidad: str = "GHz",
                               formato: str = "RI", version: int = 1) -> str:
        """Los S del circuito entre dos puertas como fichero `.s2p` (texto)."""
        from academic_core.domain.circuits.ac.bode import log_frequencies
        from academic_core.domain.circuits.circuits.parametros_s import parametros_s
        from academic_core.domain.circuits.units import parse_quantity
        circuito, _ = self._circuito_y_biblioteca(project, circuit_name)
        frecuencias = [f.to_base() if hasattr(f, "to_base") else f
                       for f in log_frequencies(f_inicio, int(puntos_por_decada), int(n_puntos))]
        ps = parametros_s(circuito, tuple(puerta1), tuple(puerta2), frecuencias,
                          parse_quantity(z0).to_base())
        if ps.puntos_fallidos:
            raise EntradaInvalida(
                f"{len(ps.puntos_fallidos)} frecuencias sin resultado: no se escribe un "
                "fichero con huecos")
        red = T.desde_parametros_s(ps, comentarios=(
            f"circuito: {circuit_name}", f"puertas: {tuple(puerta1)} / {tuple(puerta2)}"))
        return T.escribe_touchstone(red, unidad=unidad, formato=formato, version=version)

    def importar_touchstone(self, contenido, nombre_fichero: str = "") -> RedTouchstone:
        """Lee un Touchstone (texto o bytes UTF-8); las puertas salen de la extensión en v1."""
        if isinstance(contenido, (bytes, bytearray)):
            if len(contenido) > F.MAX_CIRCUIT_FILE_BYTES:
                raise limite_superado(EntradaInvalida(f"el fichero supera {F.MAX_CIRCUIT_FILE_BYTES} bytes"))
            try:
                contenido = bytes(contenido).decode("utf-8-sig")
            except UnicodeDecodeError:
                try:
                    contenido = bytes(contenido).decode("latin-1")    # comentarios de otras herramientas
                except UnicodeDecodeError:
                    raise EntradaInvalida("el fichero no es texto") from None
        return T.lee_touchstone(contenido, T.puertos_de_extension(nombre_fichero))

    def vista_de_touchstone(self, red: RedTouchstone):
        """Una red de 2 puertas `S` como la vista de parámetros S de la interfaz."""
        from academic_core.application.circuits import ParametrosSView
        if red.puertos != 2 or red.parametro != "S":
            raise EntradaInvalida("la vista de parámetros S es de 2 puertas y parámetro S")
        puntos = tuple((f, m[0][0], m[0][1], m[1][0], m[1][1], "", None)
                       for f, m in zip(red.frecuencias, red.matrices))
        tol = Decimal("1e-9")
        reciproca = all(abs(m[0][1].re - m[1][0].re) <= tol * max(Decimal(1), abs(m[1][0].re))
                        and abs(m[0][1].im - m[1][0].im) <= tol * max(Decimal(1), abs(m[1][0].im))
                        for m in red.matrices)
        return ParametrosSView(
            "UNVERIFIED", z0=red.z0[0], puntos=puntos, fallidos=(), reciproca=reciproca,
            avisos=("importado de Touchstone: sin segundo camino (medida o simulación ajena)",)
            + tuple(red.avisos),
            convencion="S del fichero, con la referencia R de su línea de opciones")


__all__ = ["CircuitsArchivos", "escribe_fichero"]
