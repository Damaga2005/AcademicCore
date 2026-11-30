# SPDX-License-Identifier: MIT
"""El circuito a partir de la figura de un ejercicio (2026-11-30).

En la mayoría de ejercicios el circuito viene **dibujado**. Un modelo con visión (fuera del dominio:
``application.circuits_tutor.CircuitTutorService.detectar_circuito``) transcribe la figura a netlist
SPICE; este módulo contiene lo determinista de ese flujo:

* ``POLITICA_FIGURA``: lo que se le pide al modelo (solo transcribir, nunca resolver);
* ``lee_respuesta``: saca la netlist y las dudas de su respuesta (JSON o texto);
* ``revisa_netlist``: la importa con ``parse_spice`` y la contrasta con los datos del enunciado.

Lo que **no** hace: comprobar que la netlist es el circuito del dibujo. Una netlist que importa sin
avisos y cuyos valores coinciden con el enunciado puede tener una conexión mal leída; por eso el
resultado es siempre un **borrador** que el alumno revisa antes de resolver.
"""

from __future__ import annotations

import json
import re
from decimal import Decimal

POLITICA_FIGURA = (
    "Eres un transcriptor de esquemas eléctricos. Miras la figura de un ejercicio de circuitos y escribes la "
    "netlist SPICE del circuito dibujado, sin resolver nada ni calcular ningún valor. Reglas: el nodo de masa "
    "(tierra, el símbolo de masa o el terminal común inferior si no hay símbolo) es 0; los demás nodos con la "
    "etiqueta del dibujo si la tiene (a, b, out, Vo…) o n1, n2…; cada componente con su nombre tal como aparece "
    "(R1, C2, L1, V1, I1, D1, Q1, M1, E1 para fuentes dependientes de tensión, G1, F1, H1); una línea por "
    "componente: «R1 n1 n2 2k», fuentes «V1 nodo+ nodo- 12» o en alterna «V1 a 0 AC 10 0», fuente de corriente "
    "«I1 nodo_de_la_cola_de_la_flecha nodo_de_la_punta 2m» (la flecha apunta al segundo nodo), diodo «D1 ánodo cátodo D», BJT «Q1 colector base emisor NPN|PNP», MOSFET "
    "«M1 drenador puerta fuente fuente NMOS|PMOS», amplificador operacional ideal como «E1 salida 0 no_inv inv 1e6». "
    "Si un valor está en la figura, escríbelo con prefijo SPICE (k, meg, m, u, n, p); si es simbólico o no se ve, "
    "usa el valor del enunciado de contexto; si tampoco está, pon {nombre} y añade una duda. No inventes "
    "componentes. Si un interruptor cambia en t=0, transcribe la posición para t>0 y anótalo en dudas. Responde "
    "con un objeto JSON {\"netlist\": \"línea1\\nlínea2…\", \"dudas\": [\"…\"]} y nada más.")

_LINEA = re.compile(r"^[A-Za-z][A-Za-z0-9_]*\s+\S+\s+\S+")


def lee_respuesta(raw: str) -> tuple[str, list[str]]:
    """Respuesta del modelo → ``(netlist, dudas)``. Acepta ``{"netlist": …, "dudas": […]}`` (con o sin
    bloque ```), o un texto con líneas de netlist. Las líneas que no parecen de netlist se descartan."""
    t = (raw or "").strip()
    m = re.search(r"```(?:json|spice|cir)?\s*(.*?)```", t, re.S)
    if m:
        t = m.group(1).strip()
    dudas: list[str] = []
    netlist = None
    if t.startswith("{"):
        try:
            d = json.loads(t)
        except ValueError:
            d = None
        if isinstance(d, dict):
            n = d.get("netlist")
            if isinstance(n, list):
                n = "\n".join(str(x) for x in n)
            if isinstance(n, str):
                netlist = n
            du = d.get("dudas", [])
            if isinstance(du, str):
                du = [du]
            if isinstance(du, list):
                dudas = [str(x).strip() for x in du if str(x).strip()]
    if netlist is None:
        netlist = t
    lineas = []
    for ln in netlist.replace("\r", "").split("\n"):
        ln = ln.strip()
        if not ln or ln.startswith("*"):
            continue
        if ln.startswith(".") or _LINEA.match(ln):
            if ln.lower() not in (".end", ".op"):
                lineas.append(ln)
    return "\n".join(lineas), dudas


def _si(q) -> Decimal | None:
    try:
        return Decimal(q.value) * Decimal(q.unit.factor)
    except Exception:  # noqa: BLE001
        return None


def revisa_netlist(netlist: str, enunciado: str = "") -> dict:
    """Importa la netlist y la contrasta con el enunciado.

    Devuelve ``{"valida", "avisos", "componentes", "nodos"}``. ``avisos`` reúne: líneas que el importador
    ignora, la falta de nodo 0, nodos con un solo terminal (``Circuit.validate``), valores pendientes
    ``{x}``, componentes con nombre en el enunciado que faltan en la netlist y valores que no coinciden
    con el enunciado (tolerancia relativa 1e-9: deben ser el mismo dato). ``valida`` = ningún aviso."""
    from academic_core.domain.circuits.circuits.spice import parse_spice
    from academic_core.domain.circuits.units import parse_quantity
    avisos: list[str] = []
    if not netlist.strip():
        return {"valida": False, "avisos": ["El modelo no devolvió ninguna línea de netlist."],
                "componentes": [], "nodos": []}
    pendientes = re.findall(r"\{([^}]+)\}", netlist)
    if pendientes:
        avisos.append("Valores sin leer (pon el número): " + ", ".join(sorted(set(pendientes))))
    try:
        circ, inf = parse_spice("figura\n" + netlist)
    except Exception as e:  # noqa: BLE001 — una transcripción mala es un aviso, no un fallo de la app
        return {"valida": False, "avisos": avisos + [f"La netlist no se puede importar: {e}"],
                "componentes": [], "nodos": []}
    for linea, motivo in inf.ignoradas:
        avisos.append(f"Línea ignorada «{linea}»: {motivo}")
    nodos = sorted(circ.nets)
    if "0" not in circ.nets:
        avisos.append("No hay nodo 0 (masa): marca cuál es la referencia.")
    try:
        avisos.extend(f"Conexión dudosa: {p}" for p in circ.validate())
    except Exception:  # noqa: BLE001
        pass
    comps = {c.ref.upper(): c for c in circ.components}
    if enunciado.strip():
        from academic_core.domain.circuits.exercises.enunciado import analiza
        try:
            datos = analiza(enunciado).datos
        except Exception:  # noqa: BLE001
            datos = ()
        for d in datos:
            nombre = d.nombre.upper()
            if not re.fullmatch(r"[RCLVIDQMEGFHKJ]\w*", nombre):
                continue  # p. ej. «Vo», «f»: datos que no son un componente
            c = comps.get(nombre)
            if c is None:
                if nombre[0] in "RCL" or re.fullmatch(r"[VI]\d+", nombre):
                    avisos.append(f"El enunciado da {d.fragmento} pero {d.nombre} no está en la netlist.")
                continue
            try:
                q_en = _si(parse_quantity(d.texto))
            except Exception:  # noqa: BLE001
                continue
            q_nl = _si(c.value) if getattr(c, "value", None) is not None else None
            if q_en is None or q_nl is None:
                continue
            if abs(q_en - q_nl) > abs(q_en) * Decimal("1e-9"):
                avisos.append(f"{c.ref}: la netlist tiene {q_nl} y el enunciado dice {d.texto}.")
    def _valor(c) -> str:
        v = getattr(c, "value", None)
        if v is None:
            return ""
        si = _si(v)
        return f" = {float(si):g} {v.unit.base}" if si is not None else f" = {v}"
    componentes = [f"{c.ref}: {c.type} {' '.join(c.pins.values())}{_valor(c)}" for c in circ.components]
    return {"valida": not avisos, "avisos": avisos, "componentes": componentes, "nodos": nodos}
