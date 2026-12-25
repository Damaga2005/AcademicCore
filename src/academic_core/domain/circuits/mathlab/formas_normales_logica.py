# SPDX-License-Identifier: MIT
"""Escribir una fórmula lógica de otra manera: negarla, y sus formas normales conjuntiva y disyuntiva. También negar «para todo x existe y…»."""

from __future__ import annotations

import re

from academic_core.domain.circuits.mathlab.discreta_base import _error, _no
from academic_core.domain.circuits.mathlab.logica_proposicional import _eval_logica, _parse_logica, _vars_logica
from academic_core.domain.circuits.mathlab.trace import Trace

_FUERZA = {"<->": 0, "->": 1, "o": 2, "y": 3, "no": 4, "var": 5}
_SIGNO = {"<->": "↔", "->": "→", "o": "∨", "y": "∧"}
_CONTRARIO = {"=": "≠", "≠": "=", "<": "≥", "≥": "<", ">": "≤", "≤": ">", "∈": "∉", "∉": "∈"}


def escribe(f) -> str:
    if f[0] == "var":
        return f[1]
    if f[0] == "no":
        dentro = escribe(f[1])
        return f"¬{dentro}" if f[1][0] in ("var", "no") else f"¬({dentro})"
    # la implicación no es asociativa y mezclar ∧ con ∨ sin paréntesis se lee mal: ante la duda, paréntesis
    lados = [escribe(g) if g[0] in ("var", "no") or g[0] == f[0] and f[0] in ("y", "o") else f"({escribe(g)})" for g in f[1:]]
    return f" {_SIGNO[f[0]]} ".join(lados)


def negaciones_dentro(f, negada: bool = False):
    """Sin → ni ↔, y con cada ¬ pegado a su letra (De Morgan)."""
    op = f[0]
    if op == "var":
        return ("no", f) if negada else f
    if op == "no":
        return negaciones_dentro(f[1], not negada)
    a, b = f[1], f[2]
    if op == "->":
        return negaciones_dentro(("o", ("no", a), b), negada)
    if op == "<->":
        return negaciones_dentro(("o", ("y", a, b), ("y", ("no", a), ("no", b))), negada)
    return ("o" if (op == "y") == negada else "y", negaciones_dentro(a, negada), negaciones_dentro(b, negada))


def _iguales(f, g) -> bool:
    vs = sorted(set(_vars_logica(f)) | set(_vars_logica(g)))
    if len(vs) > 12:
        raise _no("más de 12 letras: no se comprueba caso a caso")
    casos = ({v: bool((k >> i) & 1) for i, v in enumerate(vs)} for k in range(2 ** len(vs)))
    return all(_eval_logica(f, env) == _eval_logica(g, env) for env in casos)


def _comprobada(f, g, trace: Trace):
    if not _iguales(f, g):
        raise _error("DISCREPANT", "la fórmula escrita de nuevo no tiene la misma tabla de verdad")
    trace.verificacion("logica.misma_tabla", f"las dos fórmulas valen lo mismo en los {2 ** len(set(_vars_logica(f)))} casos")


def negar(formula: str, trace: Trace) -> str:
    f = _parse_logica(formula)
    trace.metodo("logica.negar", "Se lleva el «no» hasta las letras", why="no (p y q) es no p o no q; no (p o q) es no p y no q; no (p → q) es p y no q")
    g = negaciones_dentro(f, True)
    trace.regla("logica.de_morgan", f"¬({escribe(f)})", after=escribe(g))
    _comprobada(("no", f), g, trace)
    return escribe(g)


def _grupos(f, fuera: str) -> set[frozenset]:
    """La fórmula como grupos de letras: unidos por ``fuera`` y, dentro de cada uno, por el otro signo."""
    if f[0] == "var":
        return {frozenset({(f[1], True)})}
    if f[0] == "no":
        return {frozenset({(f[1][1], False)})}
    a, b = _grupos(f[1], fuera), _grupos(f[2], fuera)
    if f[0] == fuera:
        juntos = a | b
    else:
        if len(a) * len(b) > 5000:
            raise _no("la forma normal sale demasiado larga")
        juntos = {x | y for x in a for y in b}
    juntos = {g for g in juntos if not any((v, not s) in g for v, s in g)}          # p con ¬p en el mismo grupo: no cuenta
    return {g for g in juntos if not any(h < g for h in juntos)}


def forma_normal(formula: str, cual: str, trace: Trace) -> dict[str, str]:
    """``cual``: «conjuntiva» (y de oes) o «disyuntiva» (o de íes)."""
    if cual not in ("conjuntiva", "disyuntiva"):
        raise _error("BAD_INPUT", "la forma normal es conjuntiva o disyuntiva")
    f = _parse_logica(formula)
    letras = _vars_logica(f)
    fuera, dentro = ("y", "o") if cual == "conjuntiva" else ("o", "y")
    trace.metodo("logica.forma_normal", "Se quitan las flechas, se llevan los «no» a las letras y se reparte",
                 why=f"la forma normal {cual} une con {_SIGNO[fuera]} grupos que por dentro solo llevan {_SIGNO[dentro]}")
    llana = negaciones_dentro(f)
    trace.regla("logica.sin_flechas", escribe(f), after=escribe(llana), why="p → q es ¬p ∨ q; luego, De Morgan")
    grupos = sorted(_grupos(llana, fuera), key=lambda g: (len(g), sorted((letras.index(v), not s) for v, s in g)))
    if not grupos:
        siempre = cual == "conjuntiva"
        if any(_eval_logica(f, {v: bool((k >> i) & 1) for i, v in enumerate(letras)}) != siempre for k in range(2 ** len(letras))):
            raise _error("DISCREPANT", "se han ido todos los grupos y la fórmula no es constante")
        return {f"Forma normal {cual}": "siempre verdadera" if siempre else "siempre falsa"}

    def une(partes, op):
        out = partes[0]
        for p in partes[1:]:
            out = (op, out, p)
        return out
    arboles = [une([("var", v) if s else ("no", ("var", v)) for v, s in sorted(g, key=lambda x: letras.index(x[0]))], dentro) for g in grupos]
    _comprobada(f, une(arboles, fuera), trace)
    solo = len(arboles) == 1
    texto = f" {_SIGNO[fuera]} ".join(escribe(a) if solo or a[0] in ("var", "no") else f"({escribe(a)})" for a in arboles)
    trace.regla("logica.reparte", f"se reparte {_SIGNO[dentro]} sobre {_SIGNO[fuera]} y se quita lo repetido", after=texto)
    return {f"Forma normal {cual}": texto, "Sin flechas": escribe(llana)}


# -- cuantificadores
def _niega_afirmacion(t: str) -> str:
    """La negación de lo que va detrás de los cuantificadores: x < y → x ≥ y; con «y», «o» o flechas, De Morgan."""
    t = t.strip()
    while t.startswith("(") and t.endswith(")") and _cierra(t) == len(t) - 1:
        t = t[1:-1].strip()
    corte = _corta(t)
    if corte:
        a, op, b = corte
        if op == "->":
            return f"{_envuelve(a)} ∧ {_envuelve(_niega_afirmacion(b))}"
        if op == "<->":
            return f"({_envuelve(a)} ∧ {_envuelve(_niega_afirmacion(b))}) ∨ ({_envuelve(_niega_afirmacion(a))} ∧ {_envuelve(b)})"
        return f" {'∨' if op == 'y' else '∧'} ".join(_envuelve(_niega_afirmacion(x)) for x in (a, b))
    if m := re.fullmatch(r"(?:¬|~|no\s+)\s*(.+)", t):
        return m[1].strip()
    signos = re.findall(r"<=|>=|!=|[=≠<>≤≥∈∉]", t)
    if len(signos) == 1:
        izq, der = t.split(signos[0])
        s = {"<=": "≤", ">=": "≥", "!=": "≠"}.get(signos[0], signos[0])
        if izq.strip() and der.strip():
            return f"{izq.strip()} {_CONTRARIO[s]} {der.strip()}"
    return f"¬{t}" if re.fullmatch(r"\w+(?:\([^()]*\))?", t) else f"¬({t})"


def _con_letras(t: str, piezas: dict[str, str]):
    """La afirmación como fórmula: cada comparación es una letra, y su contraria (≥ para <), esa letra negada."""
    t = t.strip()
    while t.startswith("(") and t.endswith(")") and _cierra(t) == len(t) - 1:
        t = t[1:-1].strip()
    if corte := _corta(t):
        a, op, b = corte
        return (op, _con_letras(a, piezas), _con_letras(b, piezas))
    if m := re.fullmatch(r"(?:¬|~|no\s+)\s*(.+)", t):
        return ("no", _con_letras(m[1], piezas))
    s, no = re.sub(r"\s+", "", t).replace("<=", "≤").replace(">=", "≥").replace("!=", "≠"), False
    for signo in "≠≥≤∉":
        if signo in s:
            s, no = s.replace(signo, _CONTRARIO[signo]), True
    letra = ("var", piezas.setdefault(s, f"c{len(piezas)}"))
    return ("no", letra) if no else letra


def _envuelve(t: str) -> str:
    return f"({t.strip()})" if _corta(t.strip()) or re.search(r"[∧∨→↔]", t) and not (t.startswith("(") and _cierra(t) == len(t) - 1) else t.strip()


def _cierra(t: str) -> int:
    hondo = 0
    for i, c in enumerate(t):
        hondo += (c == "(") - (c == ")")
        if hondo == 0:
            return i
    return -1


def _corta(t: str):
    """El signo que manda, fuera de paréntesis: primero ↔, luego →, «o» y por último «y»."""
    fuera, hondo = [], 0
    for c in t:
        hondo += c == "("
        fuera.append(c if hondo == 0 else "·")
        hondo -= c == ")"
    llano = "".join(fuera)
    # en «x + y = 0» la y es una letra: solo une si tiene algo entero a cada lado
    for op, patron in (("<->", r"<->|<=>|↔|⇔"), ("->", r"->|=>|→|⇒|\s+(?:entonces|implica(?: que)?)\s+"), ("o", r"∨|(?<=[\w)·])\s+o\s+(?=[\w(·¬∀∃-])"), ("y", r"∧|(?<=[\w)·])\s+y\s+(?=[\w(·¬∀∃-])")):
        if m := re.search(patron, llano):
            a, b = t[:m.start()].strip(), t[m.end():].strip()
            if op == "->":
                a = re.sub(r"^si\s+", "", a)
            if a and b:
                return a, op, b
    return None


def niega_cuantificadores(cadena: list, afirmacion: str, trace: Trace) -> dict[str, str]:
    """``cadena``: [["∀", "x"], ["∃", "y"]]; cada uno cambia por el otro y al final se niega la afirmación."""
    otro = {"∀": "∃", "∃": "∀"}
    if not cadena or any(len(c) != 2 or c[0] not in otro for c in cadena) or not str(afirmacion).strip():
        raise _error("BAD_INPUT", "hacen falta los cuantificadores (∀ o ∃, con su letra) y lo que se afirma")
    trace.metodo("logica.negar_cuantificadores", "Cada «para todo» pasa a «existe», cada «existe» a «para todo», y se niega lo de dentro",
                 why="que no todos cumplan algo es que hay alguno que no lo cumple; que no haya ninguno es que todos lo incumplen")
    dicho = " ".join(f"{q}{v}" for q, v in cadena) + f": {afirmacion.strip()}"
    actual = f"¬({dicho})"
    for i in range(len(cadena)):
        hecho = " ".join(f"{otro[q]}{v}" for q, v in cadena[: i + 1])
        queda = " ".join(f"{q}{v}" for q, v in cadena[i + 1:])
        nuevo = f"{hecho} ¬({queda + ': ' if queda else ''}{afirmacion.strip()})"
        trace.regla("logica.cruza", actual, after=nuevo)
        actual = nuevo
    negada = _niega_afirmacion(afirmacion)
    piezas: dict[str, str] = {}
    f, g = _con_letras(str(afirmacion), piezas), _con_letras(negada, piezas)
    if len(piezas) <= 12:                                    # cada comparación, una letra: tienen que salir siempre lo contrario
        if not _iguales(("no", f), g):
            raise _error("DISCREPANT", "lo de dentro no ha quedado bien negado")
        trace.verificacion("logica.contrario", "con cada comparación verdadera o falsa, lo de dentro y su negación salen siempre al revés")
    final = " ".join(f"{otro[q]}{v}" for q, v in cadena) + f": {negada}"
    trace.regla("logica.niega_dentro", actual, after=final)
    return {"Negación": final, "Lo que se niega": dicho}


__all__ = ["escribe", "forma_normal", "negaciones_dentro", "negar", "niega_cuantificadores"]
