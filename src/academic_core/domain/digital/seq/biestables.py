# SPDX-License-Identifier: MIT
"""Biestables (§8.1): tablas características y de excitación, y latches de nivel.

Convenio: ``q`` es el estado actual, ``q⁺`` el siguiente tras el flanco activo.

- **D**: q⁺ = D.
- **T**: q⁺ = T ⊕ q.
- **JK**: q⁺ = J·q' + K'·q.
- **SR**: q⁺ = S + R'·q, con S = R = 1 **prohibido** (``caracteristica`` devuelve ``None``).

La tabla de excitación dice qué entradas llevan de q a q⁺; ``None`` = indiferente. Está
escrita a mano (la de los libros); las pruebas la contrastan invirtiendo la característica
por fuerza bruta.

Biestables por flanco con PRE' y CLR' activas a 0 (:func:`paso_asincrono`,
:func:`simular_biestable`) y un D maestro-esclavo de puertas NAND (:func:`maestro_esclavo_d`).

Latches (sensibles a nivel, sin retardos; las carreras y oscilaciones son de DL-5):
SR con NOR (S = R = 1 → Q = Q' = 0, se marca), SR con NAND (entradas activas a 0), SR con
habilitación E de cuatro NAND (:func:`latch_sr_habilitado`) y D con habilitación G.
"""

from __future__ import annotations

from collections.abc import Mapping

from academic_core.domain.digital.mensajes import campo as _campo
from academic_core.domain.digital.mensajes import con_detalle, registrar
from academic_core.domain.digital.mensajes import m as _m
from academic_core.errors import ValidationError

TIPOS = ("D", "T", "JK", "SR")
PINES = {"D": ("D",), "T": ("T",), "JK": ("J", "K"), "SR": ("S", "R")}

#: (q, q⁺) → entradas; None = indiferente.
_EXCITACION = {
    "D": {(0, 0): {"D": 0}, (0, 1): {"D": 1}, (1, 0): {"D": 0}, (1, 1): {"D": 1}},
    "T": {(0, 0): {"T": 0}, (0, 1): {"T": 1}, (1, 0): {"T": 1}, (1, 1): {"T": 0}},
    "JK": {(0, 0): {"J": 0, "K": None}, (0, 1): {"J": 1, "K": None},
           (1, 0): {"J": None, "K": 1}, (1, 1): {"J": None, "K": 0}},
    "SR": {(0, 0): {"S": 0, "R": None}, (0, 1): {"S": 1, "R": 0},
           (1, 0): {"S": 0, "R": 1}, (1, 1): {"S": None, "R": 0}},
}


#: textos de los biestables (DL-13 corte 20)
TEXTOS = {
    "bie.e.bit": "{que} tiene que ser 0 o 1 (es {x})",
    "bie.e.tipo": "biestable desconocido {t}: {lista}",
    "bie.e.faltan": "faltan entradas del biestable {t}: {lista}",
    "bie.e.flanco": "flanco «{f}»: asc o desc",
    "bie.e.sin_clk": "muestra {k}: falta CLK",
    "bie.e.faltan_muestra": "muestra {k}: faltan {lista}",
    "bie.e.latch": "el latch D de puertas no se estabiliza",
    "bie.e.inestable": "el biestable de puertas no se estabiliza",
    "bie.que.q_inicial": "Q inicial",
    "bie.que.clk_anterior": "CLK anterior",
    # añadidas con el convertidor (DL-13 corte 21)
    "bie.a.flanco_prohibido": "flanco prohibido",
}
registrar(TEXTOS)


def _bad(msg: str) -> ValidationError:
    return con_detalle(ValidationError(f"INVALID_FLIPFLOP: {msg}"), msg)


def _inestable(msg) -> ValidationError:
    return con_detalle(ValidationError(f"UNSTABLE_LATCH: {msg}"), msg)


def _bit(x, que: str) -> int:
    if isinstance(x, bool) or x not in (0, 1):
        raise _bad(_m("bie.e.bit", que=que, x=_campo(x, repr)))
    return int(x)


def tipo_valido(tipo: str) -> str:
    t = str(tipo).upper()
    if t not in TIPOS:
        raise _bad(_m("bie.e.tipo", t=_campo(tipo, repr), lista=", ".join(TIPOS)))
    return t


def caracteristica(tipo: str, q: int, entradas: Mapping[str, int]) -> int | None:
    """q⁺ del biestable; ``None`` si la combinación está prohibida (SR con S = R = 1)."""
    t = tipo_valido(tipo)
    q = _bit(q, "q")
    faltan = [p for p in PINES[t] if p not in entradas]
    if faltan:
        raise _bad(_m("bie.e.faltan", t=t, lista=", ".join(faltan)))
    v = {p: _bit(entradas[p], p) for p in PINES[t]}
    if t == "D":
        return v["D"]
    if t == "T":
        return v["T"] ^ q
    if t == "JK":
        return (v["J"] & (1 - q)) | ((1 - v["K"]) & q)
    if v["S"] and v["R"]:
        return None
    return v["S"] | ((1 - v["R"]) & q)


def excitacion(tipo: str, q: int, q_sig: int) -> dict[str, int | None]:
    """Entradas que llevan de ``q`` a ``q_sig`` (``None`` = indiferente)."""
    t = tipo_valido(tipo)
    return dict(_EXCITACION[t][(_bit(q, "q"), _bit(q_sig, "q⁺"))])


def tabla_caracteristica(tipo: str) -> list[tuple[dict[str, int], int, int | None]]:
    """Filas (entradas, q, q⁺) en orden binario de (entradas, q)."""
    t = tipo_valido(tipo)
    pines = PINES[t]
    filas = []
    for i in range(1 << len(pines)):
        ent = {p: (i >> (len(pines) - 1 - k)) & 1 for k, p in enumerate(pines)}
        for q in (0, 1):
            filas.append((ent, q, caracteristica(t, q, ent)))
    return filas


def tabla_excitacion(tipo: str) -> list[tuple[int, int, dict[str, int | None]]]:
    t = tipo_valido(tipo)
    return [(q, qs, excitacion(t, q, qs)) for q in (0, 1) for qs in (0, 1)]


def latch_sr_nor(s: int, r: int, q: int) -> tuple[int, int, bool]:
    """(Q, Q', prohibida) estable del latch SR de dos NOR (entradas activas a 1)."""
    s, r, q = _bit(s, "S"), _bit(r, "R"), _bit(q, "Q")
    if s and r:
        return 0, 0, True
    nq = 1 if s else 0 if r else q
    return nq, 1 - nq, False


def latch_sr_nand(s_n: int, r_n: int, q: int) -> tuple[int, int, bool]:
    """(Q, Q', prohibida) del latch S'R' de dos NAND (entradas activas a 0)."""
    s_n, r_n, q = _bit(s_n, "S'"), _bit(r_n, "R'"), _bit(q, "Q")
    if not s_n and not r_n:
        return 1, 1, True
    nq = 1 if not s_n else 0 if not r_n else q
    return nq, 1 - nq, False


def latch_sr_habilitado(e: int, s: int, r: int, q: int) -> tuple[int, int, bool]:
    """Latch SR con habilitación de cuatro NAND (dos de entrada, S·E y R·E negadas, sobre un
    latch S'R'), relajado a punto fijo desde Q = ``q``. Devuelve (Q, Q', prohibida): con
    E = 1 y S = R = 1 las dos salidas quedan a 1 y se marca. Con E = 0 conserva."""
    e, s, r, q = _bit(e, "E"), _bit(s, "S"), _bit(r, "R"), _bit(q, "Q")
    sn, rn = _nand(s, e), _nand(r, e)

    def f(st):
        q2 = _nand(sn, st["Qn"])
        return {"Q": q2, "Qn": _nand(rn, q2)}

    st, _ = _relajar(f, {"Q": q, "Qn": 1 - q})
    return st["Q"], st["Qn"], st["Q"] == st["Qn"]


def latch_d(g: int, d: int, q: int) -> int:
    """Latch D transparente: con G = 1 sigue a D; con G = 0 conserva."""
    g, d, q = _bit(g, "G"), _bit(d, "D"), _bit(q, "Q")
    return d if g else q


# --- biestables por flanco con entradas asíncronas (§8.1) -----------------------------

FLANCOS = ("asc", "desc")


def _flanco(f: str) -> str:
    if f not in FLANCOS:
        raise _bad(_m("bie.e.flanco", f=_campo(f)))
    return f


def paso_asincrono(tipo: str, q: int, clk_antes: int, clk: int, entradas: Mapping[str, int],
                   pre_n: int = 1, clr_n: int = 1, flanco: str = "asc") -> tuple[int, int, str]:
    """Un instante de un biestable con PRE' y CLR' **activas a 0** (las del 7474/74112).

    Prioridad: las asíncronas mandan sobre el reloj. Devuelve (Q, Q', motivo) con motivo
    ``"preset"``, ``"clear"``, ``"prohibida"`` (PRE' = CLR' = 0: Q = Q' = 1, como en el
    circuito de NAND, y se marca), ``"flanco"``, ``"flanco prohibido"`` (SR con S = R = 1 en
    el flanco: Q no cambia y se marca) o ``"conserva"``.
    """
    t = tipo_valido(tipo)
    _flanco(flanco)
    q, ca, c = _bit(q, "Q"), _bit(clk_antes, _m("bie.que.clk_anterior")), _bit(clk, "CLK")
    pre_n, clr_n = _bit(pre_n, "PRE'"), _bit(clr_n, "CLR'")
    if not pre_n and not clr_n:
        return 1, 1, "prohibida"
    if not pre_n:
        return 1, 0, "preset"
    if not clr_n:
        return 0, 1, "clear"
    hay = (ca, c) == ((0, 1) if flanco == "asc" else (1, 0))
    if not hay:
        return q, 1 - q, "conserva"
    qn = caracteristica(t, q, entradas)
    if qn is None:
        return q, 1 - q, _m("bie.a.flanco_prohibido")
    return qn, 1 - qn, "flanco"


def simular_biestable(tipo: str, muestras, q0: int = 0, flanco: str = "asc"
                      ) -> list[tuple[int, str]]:
    """``muestras``: diccionarios con ``CLK``, los pines del tipo y, opcionales, ``PRE'`` y
    ``CLR'`` (1 si faltan). El primer CLK hace de valor anterior del segundo (en la primera
    muestra no hay flanco). Devuelve (Q, motivo) por muestra."""
    t = tipo_valido(tipo)
    q, ca, out = _bit(q0, _m("bie.que.q_inicial")), None, []
    for k, m in enumerate(muestras):
        if "CLK" not in m:
            raise _bad(_m("bie.e.sin_clk", k=k))
        c = _bit(m["CLK"], "CLK")
        faltan = [p for p in PINES[t] if p not in m]
        if faltan:
            raise _bad(_m("bie.e.faltan_muestra", k=k, lista=", ".join(faltan)))
        q2, _, mot = paso_asincrono(t, q, c if ca is None else ca, c, {p: m[p] for p in PINES[t]},
                                    m.get("PRE'", 1), m.get("CLR'", 1), flanco)
        # Con PRE' = CLR' = 0 la salida es Q = Q' = 1; lo que queda al soltar depende de cuál
        # se suelte antes (carrera): se conserva Q = 1 y se marca, no se predice.
        q = q2
        out.append((q2, mot))
        ca = c
    return out


# --- maestro-esclavo desde puertas (§8.1) ----------------------------------------------

def _nand(*xs: int) -> int:
    return 0 if all(xs) else 1


def _latch_d_puertas(d: int, g: int, q: int, qn: int) -> tuple[int, int, int]:
    """Latch D de cuatro NAND, relajado hasta un punto fijo (retardo nulo). Devuelve (Q, Q',
    iteraciones). Si no se estabiliza en 8 rondas lanza (no se da con estas entradas)."""
    for it in range(1, 9):
        s_n = _nand(d, g)
        r_n = _nand(1 - d, g)
        q2 = _nand(s_n, qn)
        qn2 = _nand(r_n, q2)
        if (q2, qn2) == (q, qn):
            return q, qn, it
        q, qn = q2, qn2
    raise _inestable(_m("bie.e.latch"))


def maestro_esclavo_d(muestras, q0: int = 0) -> list[dict]:
    """Biestable D maestro-esclavo de flanco **ascendente** con dos latches D de NAND: el
    maestro es transparente con CLK = 0 (G = CLK') y el esclavo con CLK = 1 (G = CLK).

    ``muestras``: (D, CLK) por instante. En cada instante cambia primero D y luego CLK (dos
    subpasos; así un D que cambia a la vez que el flanco se captura con su valor nuevo, como
    en :func:`simular_biestable`). Devuelve por muestra Qm, Q' del maestro, Q, Q' y las
    iteraciones de las puertas. El oráculo es el biestable D de :func:`simular_biestable`.
    """
    q0 = _bit(q0, _m("bie.que.q_inicial"))
    qm, qmn, q, qn = q0, 1 - q0, q0, 1 - q0
    clk = None
    out = []
    for k, (d, c) in enumerate(muestras):
        d, c = _bit(d, f"D[{k}]"), _bit(c, f"CLK[{k}]")
        it = 0
        for cc in ((c if clk is None else clk), c):
            qm, qmn, i1 = _latch_d_puertas(d, 1 - cc, qm, qmn)
            q, qn, i2 = _latch_d_puertas(qm, cc, q, qn)
            it += i1 + i2
        clk = c
        out.append({"Qm": qm, "Qm'": qmn, "Q": q, "Q'": qn, "iteraciones": it})
    return out


def _relajar(f, estado: dict, rondas: int = 16) -> tuple[dict, int]:
    """Evalúa ``f(estado) -> estado`` hasta un punto fijo (puertas con retardo nulo)."""
    for it in range(1, rondas + 1):
        nuevo = f(estado)
        if nuevo == estado:
            return estado, it
        estado = nuevo
    raise _inestable(_m("bie.e.inestable"))


def maestro_esclavo_jk(muestras, q0: int = 0) -> list[dict]:
    """JK maestro-esclavo **disparado por pulso** (el de los libros, p. ej. el 7473 clásico)
    hecho con NAND: el maestro es un latch SR con S = J·CLK·Q' y R = K·CLK·Q (la realimentación
    viene del esclavo) y el esclavo copia al maestro con CLK = 0. La salida cambia en el
    flanco de **bajada**.

    Consecuencia que se ve aquí y no en el JK de flanco: la **captura de unos**. Con CLK = 1
    el esclavo no se mueve, así que el maestro solo puede ir en un sentido: si Q = 0, un pulso
    de J en cualquier momento del nivel alto lo pone a 1 aunque J vuelva a 0 antes de bajar el
    reloj (y lo mismo con K si Q = 1).

    ``muestras``: (J, K, CLK) por instante; primero cambian J y K y luego CLK. Devuelve por
    muestra Qm, Q, Q' e iteraciones. Oráculo de las pruebas: la regla de captura de unos
    escrita aparte (no estas puertas).

    Retardo nulo: las pruebas montan las mismas puertas en el motor de eventos de DL-5 y
    coinciden con retardos iguales (y con el maestro más lento), pero **no** si el inversor
    de CLK tarda más que el camino CLK → a → Qm (dos puertas): el maestro cambia al subir el
    reloj y el esclavo, aún abierto, lo deja pasar (carrera por desfase del reloj). Este
    modelo no ve esa carrera."""
    q0 = _bit(q0, _m("bie.que.q_inicial"))
    st = {"Qm": q0, "Qmn": 1 - q0, "Q": q0, "Qn": 1 - q0}

    def red(j, k, clk):
        def f(e):
            a = _nand(j, clk, e["Qn"])
            b = _nand(k, clk, e["Q"])
            qm = _nand(a, e["Qmn"])
            qmn = _nand(b, qm)
            c = _nand(qm, 1 - clk)
            d = _nand(qmn, 1 - clk)
            q = _nand(c, e["Qn"])
            qn = _nand(d, q)
            return {"Qm": qm, "Qmn": qmn, "Q": q, "Qn": qn}
        return f

    clk_prev = None
    out = []
    for n, (j, k, c) in enumerate(muestras):
        j, k, c = _bit(j, f"J[{n}]"), _bit(k, f"K[{n}]"), _bit(c, f"CLK[{n}]")
        it = 0
        for cc in ((c if clk_prev is None else clk_prev), c):
            st, i = _relajar(red(j, k, cc), st)
            it += i
        clk_prev = c
        out.append({"Qm": st["Qm"], "Q": st["Q"], "Q'": st["Qn"], "iteraciones": it})
    return out
