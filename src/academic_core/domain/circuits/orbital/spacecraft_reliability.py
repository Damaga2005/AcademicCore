"""Fiabilidad de misión, árbol de fallos y FMEA.

Capa 223: módulo extraído de spacecraft_systems.py por tema (ver AGENTS.md, «Module organization»).
"""

from __future__ import annotations

from decimal import Decimal
from dataclasses import dataclass
from academic_core.domain.circuits.math import make_context
from academic_core.domain.circuits.control.errors import ControlStatus
from .spacecraft_common import _dec, _fail, _nonneg


@dataclass(frozen=True)
class MissionReliabilityResult:
    reliability: Decimal
    component_reliabilities: tuple
    mode: str

def mission_reliability(*, failure_rates_per_hour: tuple, duration_h: object,
                        mode: str) -> MissionReliabilityResult:
    """Fiabilidad exponencial: R_i = exp(−λ_i·t); serie = ΠR_i, paralelo =
    1−Π(1−R_i) (redundancia activa perfecta, eventos independientes)."""
    if mode not in ("series", "parallel"):
        raise _fail(ControlStatus.INVALID, "mode: 'series' o 'parallel'")
    rates = [_nonneg(r, "tasa de fallo") for r in failure_rates_per_hour]
    if not rates:
        raise _fail(ControlStatus.INVALID, "se necesita al menos un componente")
    t = _nonneg(duration_h, "duración")
    ctx = make_context()
    comps = []
    for lam in rates:
        comps.append(ctx.exp(ctx.minus(ctx.multiply(lam, t))))
    if mode == "series":
        rel = Decimal(1)
        for c in comps:
            rel = ctx.multiply(rel, c)
    else:
        prod = Decimal(1)
        for c in comps:
            prod = ctx.multiply(prod, ctx.subtract(1, c))
        rel = ctx.subtract(1, prod)
    return MissionReliabilityResult(rel, tuple(comps), mode)

def _tree_events(tree, depth=0):
    if depth > 32:
        raise _fail(ControlStatus.INVALID, "árbol de fallos demasiado profundo")
    if isinstance(tree, str):
        if not tree.strip():
            raise _fail(ControlStatus.INVALID, "evento básico vacío")
        return {tree}
    if isinstance(tree, (tuple, list)) and len(tree) >= 2 and tree[0] in ("AND", "OR"):
        events = set()
        for child in tree[1:]:
            events |= _tree_events(child, depth + 1)
        return events
    raise _fail(ControlStatus.INVALID, "nodo de árbol no válido (hoja o AND/OR)")

def _prune_minimal(sets):
    ordered = sorted(sets, key=lambda s: (len(s), sorted(s)))
    kept = []
    for s in ordered:
        if not any(k <= s for k in kept):
            kept.append(s)
    return kept

def fault_tree_minimal_cut_sets(*, tree: tuple, max_events: int = 20,
                                max_sets: int = 10000) -> tuple:
    """Conjuntos de corte mínimos del árbol de fallos dado como tuplas
    anidadas ("AND"/"OR" + hojas con nombre de evento). Enumeración exacta
    con poda de superconjuntos; topes de trabajo fail-closed."""
    events = _tree_events(tree)
    if len(events) > max_events:
        raise _fail(ControlStatus.UNSUPPORTED, "demasiados eventos básicos para enumerar")
    if isinstance(max_sets, bool) or not isinstance(max_sets, int) or max_sets < 1:
        raise _fail(ControlStatus.INVALID, "max_sets: entero >= 1")

    def cuts(node):
        if isinstance(node, str):
            return [frozenset((node,))]
        child_sets = [cuts(c) for c in node[1:]]
        if node[0] == "OR":
            merged = [s for cs in child_sets for s in cs]
        else:
            merged = [frozenset((s1 | s2)) for s1 in child_sets[0] for s2 in child_sets[1]]
            for cs in child_sets[2:]:
                merged = [frozenset((s1 | s2)) for s1 in merged for s2 in cs]
                if len(merged) > max_sets:
                    raise _fail(ControlStatus.UNSUPPORTED, "explosión combinatoria en el árbol")
        if len(merged) > max_sets:
            raise _fail(ControlStatus.UNSUPPORTED, "explosión combinatoria en el árbol")
        return _prune_minimal(merged)

    result = _prune_minimal(cuts(tree))
    return tuple(tuple(sorted(s)) for s in sorted(result, key=lambda s: (len(s), sorted(s))))

def fault_tree_top_probability(*, tree: tuple, event_probabilities: tuple) -> Decimal:
    """Probabilidad exacta del evento tope (eventos independientes) por
    enumeración de los 2^n subconjuntos (n <= 16)."""
    events = sorted(_tree_events(tree))
    if len(events) > 16:
        raise _fail(ControlStatus.UNSUPPORTED, "demasiados eventos para enumerar (máx. 16)")
    probs = {}
    for name, p in event_probabilities:
        if not isinstance(name, str) or name in probs:
            raise _fail(ControlStatus.INVALID, "probabilidades: nombres únicos")
        pv = _dec(p, "probabilidad")
        if not (0 <= pv <= 1):
            raise _fail(ControlStatus.INVALID, "probabilidades en [0, 1]")
        probs[name] = pv
    if set(probs) != set(events):
        raise _fail(ControlStatus.INVALID, "una probabilidad por evento básico del árbol")
    ctx = make_context()

    def evaluate(node, failed):
        if isinstance(node, str):
            return node in failed
        if node[0] == "AND":
            return all(evaluate(c, failed) for c in node[1:])
        return any(evaluate(c, failed) for c in node[1:])

    total = Decimal(0)
    for mask in range(1 << len(events)):
        failed = {events[i] for i in range(len(events)) if mask & (1 << i)}
        if not evaluate(tree, failed):
            continue
        term = Decimal(1)
        for ev in events:
            term = ctx.multiply(term, probs[ev] if ev in failed else ctx.subtract(1, probs[ev]))
        total = ctx.add(total, term)
    return total

@dataclass(frozen=True)
class FmeaRow:
    item: str
    function: str
    failure_mode: str
    effect: str
    severity: int
    occurrence: int
    detection: int
    rpn: int

@dataclass(frozen=True)
class FmeaResult:
    rows: tuple
    max_rpn: int

def _fmea_rating(value: object, label: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        # La UI entrega ints desde literales; Decimal entero también se acepta.
        if isinstance(value, Decimal) and value == value.to_integral_value():
            value = int(value)
        else:
            raise _fail(ControlStatus.INVALID, f"{label}: entero 1..10")
    if not (1 <= value <= 10):
        raise _fail(ControlStatus.INVALID, f"{label}: entero 1..10")
    return value

def fmea_table(*, failure_modes: tuple) -> FmeaResult:
    """FMEA tabular: cada fila (ítem, función, modo de fallo, efecto, S, O, D)
    con escalas 1–10 como datos (juicio de ingeniería del usuario, no campo);
    RPN = S·O·D y ordenación descendente por RPN (empates por ítem/modo)."""
    if not failure_modes:
        raise _fail(ControlStatus.INVALID, "se necesita al menos un modo de fallo")
    rows = []
    seen = set()
    for item, function, mode, effect, sev, occ, det in failure_modes:
        for label, txt in (("ítem", item), ("función", function),
                           ("modo de fallo", mode), ("efecto", effect)):
            if not isinstance(txt, str) or not txt.strip():
                raise _fail(ControlStatus.INVALID, f"{label}: texto no vacío")
        key = (item, mode)
        if key in seen:
            raise _fail(ControlStatus.INVALID, f"fila FMEA duplicada: {item} / {mode}")
        seen.add(key)
        s = _fmea_rating(sev, "severidad")
        o = _fmea_rating(occ, "ocurrencia")
        d = _fmea_rating(det, "detección")
        rows.append(FmeaRow(item, function, mode, effect, s, o, d, s * o * d))
    rows.sort(key=lambda r: (-r.rpn, r.item, r.failure_mode))
    return FmeaResult(tuple(rows), rows[0].rpn)

def fmea_critical_items(*, failure_modes: tuple, rpn_threshold: int) -> tuple:
    """Filas FMEA con RPN >= umbral (orden de la tabla: RPN descendente)."""
    if isinstance(rpn_threshold, bool):
        raise _fail(ControlStatus.INVALID, "umbral RPN: entero >= 1")
    if isinstance(rpn_threshold, Decimal) and rpn_threshold == rpn_threshold.to_integral_value():
        thr = int(rpn_threshold)
    elif isinstance(rpn_threshold, int):
        thr = rpn_threshold
    else:
        raise _fail(ControlStatus.INVALID, "umbral RPN: entero >= 1")
    if thr < 1:
        raise _fail(ControlStatus.INVALID, "umbral RPN: entero >= 1")
    return tuple(r for r in fmea_table(failure_modes=failure_modes).rows
                 if r.rpn >= thr)
