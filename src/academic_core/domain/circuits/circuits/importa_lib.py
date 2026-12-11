# SPDX-License-Identifier: MIT
"""CI-4 §7.3: importación de un `.lib` / `.mod` de fabricante a `circuit-library/1`.

El laboratorio **no trae** piezas comerciales (no hay hojas de datos
verificadas en el repositorio y la regla de §7.3 prohíbe inventarlas). Lo que
sí hace es leer el fichero de modelos **que trae el alumno o el profesor**,
descargado del fabricante, y convertir cada tarjeta `.MODEL` de un
semiconductor que el motor sabe simular (D, NPN/PNP, NMOS/PMOS nivel 1,
NJF/PJF) en una `LibItem` de procedencia «modelo de fabricante» con:

* `datasheet_ref`: el origen que declara quien importa (obligatorio), el
  nombre del fichero y su **SHA-256** (trazable: se puede comprobar que el
  fichero es el mismo);
* los parámetros del motor que salen de la tarjeta con la misma
  correspondencia que la importación de netlists (`spice_modelos.aplica`);
* `aproximado=True` si la tarjeta lleva algo que cambia el punto de trabajo
  y el motor no modela (BV, IRB/RBM —la pieza no lleva la R de base en serie que la importación de netlists sí crea y modula desde 2026-12-11—…; desde 2026-12-10 VAF, VAR, IKF, IKR, ISE/NE e ISC/NC sí entran: Gummel-Poon de continua), con la
  lista en `notes`. **No** se presenta como el dispositivo completo.

Falla cerrado: un fichero cifrado (PSpice `$CDNENCSTART`, LTspice
«Encrypted»), con `.include`/`.lib` anidados (leería otros ficheros) o sin
origen declarado se rechaza entero. Los `.SUBCKT` (macromodelos de op-amps,
reguladores…) no se convierten: el op-amp del motor es ideal y un macromodelo
no es una pieza del registro. Se listan con su motivo.
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field

from academic_core.domain.circuits.circuits.biblioteca_componentes import (
    ComponentLibrary,
    LibItem,
)
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida

from academic_core.domain.circuits.circuits.formato import MAX_CIRCUIT_FILE_BYTES as MAX_BYTES  # noqa: E402
#: datos de hoja de datos que algunas bibliotecas (LTspice) escriben en la tarjeta:
#: clave → límite de §7.8 y su unidad. Se copian como límites de la pieza.
_LIMITES_TARJETA = {"D": {"VPK": ("Vmax", "V"), "IAVE": ("Imax", "A")},
                    "Q": {"VCEO": ("Vmax", "V"), "ICRATING": ("Imax", "A")}}
PROCEDENCIA = "modelo de fabricante"
_CATEGORIA = {"D": "Diodos", "Q": "BJT", "M": "MOSFET", "J": "JFET"}
_CIFRADO = re.compile(r"\$CDNENCSTART|\bencrypted\b|\.protect\b", re.IGNORECASE)


@dataclass
class InformeLib:
    """Lo que se ha convertido y lo que no, con su motivo (nada se calla)."""

    fichero: str
    sha256: str
    convertidas: list = field(default_factory=list)      # ids
    ignoradas: list = field(default_factory=list)        # (línea o nombre, motivo)
    avisos: list = field(default_factory=list)


def _lineas(texto: str) -> list[str]:
    juntas: list[str] = []
    for l in texto.replace("\r\n", "\n").replace("\r", "\n").split("\n"):
        s = l.strip()
        if s.startswith("+") and juntas:
            juntas[-1] += " " + s[1:]
        else:
            juntas.append(s)
    out = []
    for s in juntas:
        s = s.split(";", 1)[0].strip()
        if s and not s.startswith("*"):
            out.append(s)
    return out


def decodifica(datos: bytes) -> str:
    """Los bytes de un fichero de modelos como texto.

    Hay bibliotecas en UTF-16 (las de LTspice: `standard.bjt` lleva un byte
    nulo tras cada carácter) y otras en Latin-1 (el © de las cabeceras). Se
    prueba UTF-16 si hay BOM o bytes nulos, luego UTF-8 y por último Latin-1,
    que nunca falla (un carácter raro en un comentario no tumba el fichero).
    """
    if datos.startswith((b"\xff\xfe", b"\xfe\xff")):
        return datos.decode("utf-16")
    if b"\x00" in datos[:4096]:
        par, impar = datos[0:4096:2].count(0), datos[1:4096:2].count(0)
        return datos.decode("utf-16-le" if impar > par else "utf-16-be", errors="replace")
    try:
        return datos.decode("utf-8")
    except UnicodeDecodeError:
        return datos.decode("latin-1")


def _limites(letra: str, crudos: dict) -> dict:
    from academic_core.domain.circuits.circuits.spice_expr import evalua
    out = {}
    for clave, (limite, unidad) in _LIMITES_TARJETA.get(letra, {}).items():
        if clave in crudos:
            try:
                v = abs(evalua(crudos[clave], {}))
            except EntradaInvalida:
                continue
            if v > 0:
                out[limite] = f"{format(v.normalize(), 'f')} {unidad}"
    return out


def _slug(texto: str) -> str:
    return re.sub(r"[^A-Za-z0-9_.-]+", "_", texto).strip("_") or "lib"


def importa_lib(texto: str | bytes, fichero: str, origen: str
                ) -> tuple[ComponentLibrary, InformeLib]:
    """El `.lib` de fabricante como biblioteca validada + informe; falla cerrado.

    Con `bytes` la huella SHA-256 es la del fichero tal cual y el texto se
    decodifica con `decodifica`; con `str`, la de su UTF-8.
    """
    from academic_core.domain.circuits.circuits import spice as SP
    from academic_core.domain.circuits.circuits import spice_modelos as SM
    from academic_core.domain.circuits.circuits.schematic import param_a_texto
    from academic_core.domain.circuits.circuits.spice_expr import (
        asignaciones,
        resuelve_parametros,
    )
    if not str(origen or "").strip():
        raise EntradaInvalida("di de dónde sale el fichero (fabricante, página, fecha): §7.3 no "
                              "acepta modelos de fabricante sin su fuente")
    if isinstance(texto, (bytes, bytearray)):
        datos = bytes(texto)
        if len(datos) > MAX_BYTES:
            raise EntradaInvalida(f"fichero de más de {MAX_BYTES // (1024 * 1024)} MB: rechazado")
        texto = decodifica(datos)
    else:
        datos = (texto or "").encode("utf-8", errors="replace")
    if len(datos) > MAX_BYTES:
        raise EntradaInvalida(f"fichero de más de {MAX_BYTES // (1024 * 1024)} MB: rechazado")
    if _CIFRADO.search(texto or ""):
        raise EntradaInvalida("modelo cifrado: no se puede leer ni comprobar lo que simula")
    sha = hashlib.sha256(datos).hexdigest()
    inf = InformeLib(fichero, sha)
    tarjetas: dict[str, str] = {}
    pares_param = []
    en_sub = None
    for s in _lineas(texto or ""):
        palabra = s.split()[0].upper()
        if palabra in (".INCLUDE", ".INC", ".LIB", ".ENDL"):
            raise EntradaInvalida(f"«{s}»: lee otros ficheros; impórtalos uno a uno")
        if palabra == ".SUBCKT":
            en_sub = s.split()[1] if len(s.split()) > 1 else "?"
            inf.ignoradas.append((en_sub, ("macromodelo .SUBCKT: no es una pieza del motor (el "
                                           "op-amp del laboratorio es ideal); no se convierte")))
            continue
        if palabra == ".ENDS":
            en_sub = None
            continue
        if en_sub is not None:
            continue
        if palabra == ".MODEL":
            partes = s.split(None, 2)
            if len(partes) < 3:
                inf.ignoradas.append((s, ".MODEL incompleto"))
                continue
            if partes[1].upper() in tarjetas:
                inf.avisos.append(f"{partes[1]}: tarjeta repetida; vale la última")
            tarjetas[partes[1].upper()] = s
        elif palabra == ".PARAM":
            pares_param.extend(asignaciones(s))
        else:
            inf.ignoradas.append((s, "fuera de una biblioteca de modelos"))
    entorno, errores = resuelve_parametros(pares_param)
    for n, m in errores:
        inf.avisos.append(f".param {n}: {m}")
    raiz = _slug(re.sub(r"\.(lib|mod|txt|cir|sp)$", "", fichero or "lib", flags=re.IGNORECASE))
    items = []
    for nombre, s in tarjetas.items():
        lector = SP.InformeSpice()
        SP._lee_model(s, lector)
        if nombre not in lector.modelos:
            inf.ignoradas.extend(lector.ignoradas or [(s, "tarjeta ilegible")])
            continue
        modelo = lector.modelos[nombre]
        tipo = modelo["tipo"]
        if tipo not in SM.TIPOS:
            inf.ignoradas.append((nombre, f"tipo {tipo} fuera de B.6 (el motor no lo simula)"))
            continue
        letra, _pol = SM.TIPOS[tipo]
        try:
            params, series, avisos = SM.aplica(letra, nombre, modelo, {}, entorno)
        except EntradaInvalida as exc:
            inf.ignoradas.append((nombre, str(exc)))
            continue
        no_modelado = [a.split(": ", 1)[1] for a in avisos if ": " in a]
        if series:
            no_modelado.append("resistencias parásitas " + ", ".join(
                f"{p}={r} Ω" for p, r in sorted(series.items()))
                + " (al colocar la pieza no se añaden: ponlas en serie si importan)")
        crudos = {k.upper(): v for k, v in modelo["params"].items()}
        limites = _limites(letra, crudos)
        notas = f"Tarjeta original: {s}"
        if crudos.get("MFG"):
            notas += f" · Fabricante según la tarjeta: {crudos['MFG']}"
        if limites:
            notas += " · Límites tomados de la tarjeta: " + ", ".join(
                f"{k} = {v}" for k, v in limites.items())
        if no_modelado:
            notas += " · No modelado en el punto de trabajo: " + " · ".join(no_modelado)
        item = LibItem(
            id=f"fab.{raiz}.{_slug(nombre)}", kind=letra, name=nombre,
            category=_CATEGORIA[letra], provenance=PROCEDENCIA,
            params_default={k: param_a_texto(v) for k, v in params.items()}, limits=limites,
            datasheet_ref=f"{origen.strip()} · fichero {fichero} · sha256 {sha}",
            notes=notas, tags=("fabricante", raiz),
            licence="la del fabricante (no se redistribuye con el laboratorio)",
            aproximado=bool(series) or any("cambia el punto de trabajo" in a
                                           or "desconocidos" in a for a in avisos))
        fallos = item.valida()
        if fallos:
            inf.ignoradas.append((nombre, "; ".join(fallos)))
            continue
        items.append(item)
        inf.convertidas.append(item.id)
    lib = ComponentLibrary(f"{fichero} ({origen.strip()})", items)
    return lib, inf


__all__ = ["MAX_BYTES", "PROCEDENCIA", "InformeLib", "decodifica", "importa_lib"]
