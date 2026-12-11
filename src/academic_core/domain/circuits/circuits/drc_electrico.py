# SPDX-License-Identifier: MIT
"""CI-4 §7.8: las reglas eléctricas del DRC que faltaban.

`editor.drc` ya comprobaba tierra, fuente cortocircuitada, valor vacío,
pines sin cablear, fuentes en paralelo, nodos colgando, solapes y buses.
Aquí van las reglas de la tabla de §7.8 que no existían, como funciones
puras sobre el `Circuit` canónico:

| Código | Regla de §7.8 | Gravedad |
|---|---|---|
| `E-FLOTANTE` | nodo sin camino DC a tierra | error |
| `E-CORTE-I` | nodo al que solo llegan fuentes de corriente | error |
| `E-LAZO-V` | lazo de fuentes de tensión ideales (y bobinas, cortos en DC) | error |
| `E-DOS-SALIDAS` | dos salidas ideales (V a tierra u op-amp) en la misma red | error |
| `A-SIN-REALIM` | op-amp sin realimentación negativa (¿comparador?) | aviso |
| `E-VALOR` | valor imposible (R = 0, R/C/L ≤ 0) | error |
| `E-MODELO` | dispositivo sin los parámetros que pide su motor | error |
| `I-AC-SIN-ANALISIS` | fuente con `AC` y ningún análisis AC | info |

Las comprobaciones son **topológicas** (grafo de conducción en DC) y no
resuelven nada: la prueba las contrasta con el MNA, que sí resuelve, y que
tiene que fallar por matriz singular justo cuando aquí sale un error
estructural (y resolver cuando no sale).

Límites: un bloque `X` se trata como si todos sus pines estuvieran unidos
(no se mira dentro: hay que aplanar para verlo); el transformador ideal `T`
une cada devanado consigo mismo, no un devanado con otro; las fuentes
dependientes con salida de tensión (`E`, `H`) cuentan como fuentes de
tensión en los lazos.
"""

from __future__ import annotations

from collections import defaultdict, deque
from itertools import pairwise

from academic_core.domain.circuits.circuit import Circuit

REFERENCIAS = ("0", "GND")

#: pares de pines que conducen en DC, por tipo
_CONDUCE: dict[str, tuple[tuple[str, str], ...]] = {
    "R": (("1", "2"),), "L": (("1", "2"),),
    "V": (("+", "-"),), "E": (("+", "-"),), "H": (("+", "-"),),
    "D": (("A", "K"),),
    "Q": (("C", "B"), ("B", "E")),
    "J": (("D", "G"), ("G", "S")),
    "M": (("D", "S"), ("S", "B")),
    "T": (("1", "2"), ("3", "4")),
}

#: elementos que son fuentes de tensión ideales (o cortos en DC) para los lazos
_TENSION = ("V", "E", "H", "L")
_CORRIENTE = ("I", "G", "F")

#: parámetros que exige cada motor (los nombres de `mna/diode.py`, `bjt.py`…)
REQUERIDOS = {
    "D": {"Is", "n", "Vt"},
    "Q": {"polarity", "Is", "Bf", "Br", "Nf", "Nr", "Vt"},
    "M": {"polarity", "Kp", "Vto", "Lambda", "Phi", "Gamma"},
    "J": {"polarity", "Idss", "Vp", "Lambda"},
}
_DIODO_VARIANTE = {"RECT": set(), "LED": set(), "SCHOTTKY": set(),
                   "ZENER": {"Vz", "nz", "Iz"}, "PHOTO": {"Iph"}}


def _es_tierra(n: str) -> bool:
    return str(n).strip().upper() in REFERENCIAS


def _hallazgo(codigo, severidad, ref, motivo):
    from academic_core.domain.circuits.circuits.editor import Hallazgo
    return Hallazgo(codigo, severidad, ref, motivo)


class _UF:
    def __init__(self):
        self.p: dict = {}

    def find(self, x):
        self.p.setdefault(x, x)
        while self.p[x] != x:
            self.p[x] = self.p[self.p[x]]
            x = self.p[x]
        return x

    def union(self, a, b) -> bool:
        ra, rb = self.find(a), self.find(b)
        if ra == rb:
            return False
        self.p[ra] = rb
        return True


def _tierra(n: str) -> str:
    return "0" if _es_tierra(n) else n


def _aristas_dc(circuito: Circuit):
    """(red_a, red_b, ref) de cada camino de conducción en DC."""
    for c in circuito.components:
        t = c.type.upper()
        if t == "X":
            redes = [_tierra(n) for n in c.pins.values()]
            for a, b in pairwise(redes):
                yield a, b, c.ref
            continue
        if t == "O":
            yield _tierra(c.pins["o"]), "0", c.ref     # salida ideal referida a tierra
            continue
        for pa, pb in _CONDUCE.get(t, ()):
            yield _tierra(c.pins[pa]), _tierra(c.pins[pb]), c.ref


def flotantes(circuito: Circuit) -> list:
    """`E-FLOTANTE` / `E-CORTE-I`: grupos de nodos sin camino DC a tierra."""
    uf = _UF()
    redes = {_tierra(n) for n in circuito.nets}
    if "0" not in redes:
        return []                     # sin tierra: ya lo dice E-SIN-REF
    for n in redes:
        uf.find(n)
    for a, b, _ref in _aristas_dc(circuito):
        uf.union(a, b)
    grupos: dict = defaultdict(set)
    for n in redes:
        if uf.find(n) != uf.find("0"):
            grupos[uf.find(n)].add(n)
    out = []
    for nudos in sorted(grupos.values(), key=lambda g: sorted(g)):
        toca = sorted({(c.ref, c.type.upper()) for c in circuito.components
                       for n in c.pins.values() if _tierra(n) in nudos})
        tipos = {t for _r, t in toca}
        lista = ", ".join(sorted(nudos))
        refs = ", ".join(r for r, _t in toca)
        if tipos and tipos <= set(_CORRIENTE):
            out.append(_hallazgo(
                "E-CORTE-I", "error", min(nudos),
                f"a {lista} solo llegan fuentes de corriente ({refs}): su tensión "
                "queda indeterminada (y la KCL obliga a que sumen cero); pon una "
                "R en paralelo"))
        else:
            abiertos = [r for r, t in toca if t == "C"]
            porque = (f"solo llega por {', '.join(abiertos)}, abierto en DC"
                      if abiertos else f"lo que llega ({refs}) no conduce en DC")
            out.append(_hallazgo(
                "E-FLOTANTE", "error", min(nudos),
                f"{lista} sin camino DC a tierra: {porque}; pon una R grande a "
                "tierra o une el nodo"))
    return out


def lazos_de_tension(circuito: Circuit) -> list:
    """`E-LAZO-V`: lazos formados solo por fuentes de tensión y bobinas.

    El par de fuentes en paralelo ya lo dice `E-V-PARALELO` y la fuente
    con los dos pines en la misma red, `E-V-CORTO`: no se repiten.
    """
    adj: dict = defaultdict(list)
    uf = _UF()
    out = []
    for c in sorted(circuito.components, key=lambda x: x.ref):
        t = c.type.upper()
        if t not in _TENSION:
            continue
        a, b = (_tierra(c.pins["1"]), _tierra(c.pins["2"])) if t == "L" else \
            (_tierra(c.pins["+"]), _tierra(c.pins["-"]))
        if a == b:
            if t == "L":                # la V/E en corto ya la dice E-V-CORTO
                out.append(_hallazgo(
                    "E-LAZO-V", "error", c.ref,
                    "bobina con los dos pines en la misma red: en DC es un corto "
                    "sobre sí mismo y su corriente queda indeterminada"))
            continue
        if not uf.union(a, b):
            lazo = _camino(adj, a, b) + [(c.ref, t)]
            fuentes = [r for r, tt in lazo if tt != "L"]
            if len(lazo) == 2 and all(tt in ("V", "E") for _r, tt in lazo):
                pass                    # E-V-PARALELO
            else:
                que = ("fuentes de tensión ideales" if len(fuentes) == len(lazo)
                       else "fuentes de tensión y bobinas (cortos en DC)" if fuentes
                       else "bobinas solas (cortos en DC)")
                out.append(_hallazgo(
                    "E-LAZO-V", "error", c.ref,
                    f"lazo de {que}: {' → '.join(r for r, _t in lazo)}; la corriente "
                    "del lazo queda indeterminada (matriz singular): mete una R "
                    "pequeña en serie"))
        adj[a].append((b, c.ref, t))
        adj[b].append((a, c.ref, t))
    return out


def _camino(adj, a, b) -> list:
    """Elementos del camino a → b en el bosque (BFS)."""
    previo = {a: None}
    cola = deque([a])
    while cola:
        n = cola.popleft()
        if n == b:
            break
        for m, ref, t in adj[n]:
            if m not in previo:
                previo[m] = (n, ref, t)
                cola.append(m)
    camino = []
    n = b
    while previo.get(n):
        n, ref, t = previo[n]
        camino.append((ref, t))
    return list(reversed(camino))


def dos_salidas(circuito: Circuit) -> list:
    """`E-DOS-SALIDAS`: dos salidas ideales imponiendo la tensión de una red."""
    impone: dict = defaultdict(list)
    for c in circuito.components:
        t = c.type.upper()
        if t == "O":
            impone[_tierra(c.pins["o"])].append(c.ref)
        elif t in ("V", "E", "H"):
            a, b = _tierra(c.pins["+"]), _tierra(c.pins["-"])
            if a != b and "0" in (a, b):
                impone[b if a == "0" else a].append(c.ref)
    out = []
    for red, refs in sorted(impone.items()):
        if red == "0" or len(refs) < 2:
            continue
        if not any(circuito_tipo(circuito, r) == "O" for r in refs):
            continue                    # dos V a tierra: es E-V-PARALELO
        out.append(_hallazgo(
            "E-DOS-SALIDAS", "error", refs[1],
            f"la red {red} la imponen a la vez {', '.join(refs)}: dos salidas "
            "ideales no pueden fijar la misma tensión"))
    return out


def circuito_tipo(circuito: Circuit, ref: str) -> str:
    return next((c.type.upper() for c in circuito.components if c.ref == ref), "")


def realimentacion(circuito: Circuit) -> list:
    """`A-SIN-REALIM`: op-amp sin camino de su salida a la entrada `−`.

    El camino no puede pasar por tierra ni por el propio op-amp; cualquier
    otro elemento cuenta (R, C, L, diodos, fuentes…). Sin él, el op-amp no
    está en zona lineal: comparador, o Schmitt si el camino va a `+`.
    """
    adj: dict = defaultdict(set)
    for c in circuito.components:
        redes = [_tierra(n) for n in c.pins.values()]
        for a in redes:
            for b in redes:
                if a != b:
                    adj[a].add((b, c.ref))
    out = []
    for c in circuito.components:
        if c.type.upper() != "O":
            continue
        o, menos, mas = (_tierra(c.pins[k]) for k in ("o", "-", "+"))
        if _alcanza(adj, o, menos, c.ref):
            continue
        extra = (" (la salida vuelve a la entrada +: ¿Schmitt?)"
                 if _alcanza(adj, o, mas, c.ref) else "")
        out.append(_hallazgo(
            "A-SIN-REALIM", "aviso", c.ref,
            f"sin realimentación negativa: la salida {o} no vuelve a la entrada "
            f"− ({menos}){extra}; si es un comparador, márcalo como tal"))
    return out


def _alcanza(adj, origen, destino, excluido) -> bool:
    if origen == destino:
        return True
    if "0" in (origen, destino):
        return False
    vistos = {origen}
    cola = deque([origen])
    while cola:
        n = cola.popleft()
        for m, ref in adj[n]:
            if ref == excluido or m in vistos or m == "0":
                continue
            if m == destino:
                return True
            vistos.add(m)
            cola.append(m)
    return False


def valores(circuito: Circuit) -> list:
    """`E-VALOR`: R = 0 (es un cable), R, C o L negativas o nulas."""
    out = []
    for c in circuito.components:
        t = c.type.upper()
        if t not in ("R", "C", "L") or c.value is None:
            continue
        v = c.value.to_base()
        if not v.is_finite():
            out.append(_hallazgo("E-VALOR", "error", c.ref, f"{t} con valor no finito"))
        elif t == "R" and v == 0:
            out.append(_hallazgo("E-VALOR", "error", c.ref,
                                 "R = 0 es un cable: dibuja un cable o une los nodos"))
        elif v <= 0:
            nombre = {"R": "resistencia", "C": "capacidad", "L": "inductancia"}[t]
            out.append(_hallazgo("E-VALOR", "error", c.ref,
                                 f"{nombre} {'nula' if v == 0 else 'negativa'} "
                                 f"({c.value.format()}): no es un componente pasivo"))
    return out


def modelos(circuito: Circuit) -> list:
    """`E-MODELO`: lo que pide el motor de cada dispositivo, comprobado."""
    from academic_core.domain.circuits.mna.bjt import extract_bjt_params
    from academic_core.domain.circuits.mna.diode import (
        extract_diode_params,
        extract_diode_variant_params,
    )
    from academic_core.domain.circuits.mna.errors import InvalidCircuitError
    from academic_core.domain.circuits.mna.jfet import extract_jfet_params
    from academic_core.domain.circuits.mna.mosfet import extract_mosfet_params
    out = []
    for c in circuito.components:
        t = c.type.upper()
        if t not in REQUERIDOS:
            continue
        tiene = set(c.parameters or {})
        pide = set(REQUERIDOS[t])
        extractor = {"D": extract_diode_params, "Q": extract_bjt_params,
                     "M": extract_mosfet_params, "J": extract_jfet_params}[t]
        if t == "Q":  # Gummel-Poon opcional (mna/bjt.py): Vaf, Var, Ikf, Ikr, Ise/Ne, Isc/Nc
            from academic_core.domain.circuits.mna.bjt import OPTIONAL_PARAMS
            pide = pide | (tiene & OPTIONAL_PARAMS)
        if t == "J" and {"B", "Pb"} <= tiene:  # Sydney opcional (mna/jfet.py)
            pide = pide | {"B", "Pb"}
        if t == "J" and {"Is", "N", "Vt"} <= tiene:  # uniones de puerta (mna/jfet.py)
            pide = pide | {"Is", "N", "Vt"}
        if t == "D":  # rodilla y recombinación opcionales (mna/diode.py)
            from academic_core.domain.circuits.mna.diode import OPTIONAL_PARAMS as _DOPC
            pide = pide | (tiene & _DOPC)
        if t == "D" and "kind" in tiene:
            kind = str(c.parameters["kind"]).upper()
            pide = pide | {"kind"} | _DIODO_VARIANTE.get(kind, set())
            extractor = extract_diode_variant_params
        faltan, sobran = sorted(pide - tiene), sorted(tiene - pide)
        if faltan or sobran:
            partes = []
            if faltan:
                partes.append(f"faltan {', '.join(faltan)}")
            if sobran:
                partes.append(f"sobran {', '.join(sobran)}")
            out.append(_hallazgo("E-MODELO", "error", c.ref,
                                 f"el modelo no casa con su motor: {'; '.join(partes)} "
                                 "(abre el editor de modelo)"))
            continue
        try:
            if t == "Q":   # Rbm/Irb (2026-12-11): su R de base en serie se comprueba también
                from academic_core.domain.circuits.mna.bjt import RBB_PARAMS, base_resistor
                extract_bjt_params(c, allow_rbb=True)
                if tiene & RBB_PARAMS:
                    base_resistor(circuito, c)
            else:
                extractor(c)
        except InvalidCircuitError as exc:
            out.append(_hallazgo("E-MODELO", "error", c.ref,
                                 f"parámetro del modelo fuera de su dominio ({exc})"))
    return out


def ac_sin_analisis(circuito: Circuit, analisis) -> list:
    """`I-AC-SIN-ANALISIS`: una fuente con amplitud AC y ningún análisis AC.

    Solo se comprueba si se pasa la lista de análisis (`SchematicDoc.analisis`):
    el `Circuit` canónico no la lleva.
    """
    if analisis is None:
        return []
    tipos = {str((a or {}).get("tipo", "")).lower() if isinstance(a, dict) else str(a).lower()
             for a in analisis}
    if any(t.startswith(("ac", ".ac")) for t in tipos):
        return []
    out = []
    for c in circuito.components:
        p = c.parameters or {}
        if c.type.upper() in ("V", "I") and (p.get("ac_mag") is not None or p.get("ac")):
            out.append(_hallazgo("I-AC-SIN-ANALISIS", "info", c.ref,
                                 "tiene amplitud AC pero no hay análisis AC: no se usará"))
    return out


def reglas(circuito: Circuit, analisis=None) -> list:
    """Todas las reglas de este módulo, en el orden de la tabla de §7.8."""
    out = []
    out += flotantes(circuito)
    out += lazos_de_tension(circuito)
    out += dos_salidas(circuito)
    out += realimentacion(circuito)
    out += valores(circuito)
    out += modelos(circuito)
    out += ac_sin_analisis(circuito, analisis)
    return out


__all__ = ["REQUERIDOS", "ac_sin_analisis", "dos_salidas", "flotantes",
           "lazos_de_tension", "modelos", "realimentacion", "reglas", "valores"]
