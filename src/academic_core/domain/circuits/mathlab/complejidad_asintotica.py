# SPDX-License-Identifier: MIT
"""Tiempo real y comparacion de crecimiento, en el bloque escindido de ``discreta.py`` (§17).

Spec: MATH_LAB ML-17, bloque 8 (§8.2 G) (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``discreta.py``; el código se mueve sin cambios.

Incluye: Definiciones públicas: tiempo_real, compara_crecimiento, ordena_crecimiento.
"""

from __future__ import annotations

import math

from academic_core.domain.circuits.mathlab.discreta_base import _error, _f
from academic_core.domain.circuits.mathlab.trace import Trace


def _mcm(a: int, b: int) -> int:
    return abs(a * b) // math.gcd(a, b)


def tiempo_real(tareas: list, trace: Trace | None = None) -> dict:
    """U, Liu-Layland (suficiente), RTA por punto fijo e hiperperiodo.

    Tareas [{"C", "T", "D"}] periódicas e independientes, D ≤ T,
    prioridades por tasa (periodo corto = prioritario).
    """
    trace = trace if trace is not None else Trace()
    trace.metodo("sen.tiemporeal", "utilización → Liu-Layland (suficiente) → "
                 "si no concluye, RTA exacto por punto fijo",
                 why="Liu-Layland es barato pero no necesario: el RTA decide "
                     "lo que la cota no (§4.8, D12)")
    ts = [{"C": _f(t["C"]), "T": _f(t["T"]), "D": _f(t.get("D", t["T"]))}
          for t in tareas]
    for t in ts:
        if not (t["C"] > 0 and t["T"] > 0 and t["D"] <= t["T"]):
            raise _error("BAD_INPUT", "C, T > 0 y D ≤ T en cada tarea")
    trace.hipotesis("sen.tr_modelo",
                    "periódicas, independientes, D ≤ T, prioridades por tasa",
                    "cumple (la entrada lo declara)")
    n = len(ts)
    U = sum(t["C"] / t["T"] for t in ts)
    cota = n * (2 ** (1 / n) - 1)
    ll = U <= cota
    hp = 1
    for t in ts:
        hp = _mcm(hp, int(t["T"]))
    orden = sorted(range(n), key=lambda i: ts[i]["T"])
    # RTA por punto fijo (solo tareas de mayor prioridad interfieren)
    rtas = {}
    for i in orden:
        R = ts[i]["C"]
        while True:
            Rn = ts[i]["C"] + sum(
                math.ceil(R / ts[j]["T"]) * ts[j]["C"]
                for j in orden if ts[j]["T"] < ts[i]["T"]
                or (ts[j]["T"] == ts[i]["T"] and j < i))
            if Rn <= R:
                break
            R = Rn
            if R > ts[i]["D"] + max(t["C"] for t in ts):
                break
        rtas[i] = Rn
    planificable = all(rtas[i] <= ts[i]["D"] for i in orden)
    cronograma = None
    # segundo camino: cronograma sobre el hiperperiodo (periodos enteros)
    if hp > 200000:
        trace.aviso("sen.tr_simulacion",
                    f"hiperperiodo {hp}: sin cronograma, solo RTA")
    elif all(float(t.get("C", 0)).is_integer() and float(t.get("T", 0)).is_integer()
             and float(t.get("D", t.get("T", 0))).is_integer() for t in tareas):
        Ci = [int(t["C"]) for t in tareas]
        Ti = [int(t["T"]) for t in tareas]
        Di = [int(t.get("D", t["T"])) for t in tareas]
        rem = [0] * n
        ddl = [0] * n
        miss = False
        cronograma = []      # tarea que ocupa la CPU en cada instante (None: libre)
        for tick in range(hp):
            for i in orden:
                if tick % Ti[i] == 0:
                    if rem[i] > 0:
                        miss = True  # llegó el periodo con trabajo pendiente
                    rem[i] += Ci[i]
                    ddl[i] = tick + Di[i]
            corre = None
            for i in orden:
                if rem[i] > 0:
                    rem[i] -= 1
                    corre = i
                    break
            cronograma.append(corre)
            for i in range(n):
                if rem[i] > 0 and tick + 1 > ddl[i]:
                    miss = True
        if miss == planificable:
            raise _error("DISCREPANT", "RTA y cronograma no coinciden")
        trace.verificacion("sen.tr_cronograma",
                           "el cronograma cumple los mismos plazos que el RTA")
    else:
        trace.aviso("sen.tr_simulacion",
                    "periodos no enteros: sin cronograma entero, solo RTA")
    trace.verificacion("sen.tr_rta",
                       f"U = {U:.4g} (cota {cota:.4g}); RTA = "
                       + ", ".join(f"{rtas[i]:.4g}" for i in orden)
                       + f"; hiperperiodo {hp}")
    gantt = None
    if cronograma is not None:
        # diagrama de Gantt: tramos [inicio, fin) consecutivos de cada tarea
        gantt = []
        inicio = 0
        for t_ in range(1, len(cronograma) + 1):
            if t_ == len(cronograma) or cronograma[t_] != cronograma[inicio]:
                if cronograma[inicio] is not None:
                    gantt.append((cronograma[inicio], inicio, t_))
                inicio = t_
        trace.regla("sen.tr_gantt", "Gantt: " + ", ".join(
            f"τ{i + 1} [{a}, {b})" for i, a, b in gantt[:40]))
    return {"U": U, "cota_ll": cota, "liu_layland": ll, "rta": rtas,
            "hiperperiodo": hp, "planificable": planificable, "gantt": gantt}


# ---------------------------------------------------------------------------
# complejidad asintótica (§15.6 G, auditoría 2026-10-17)
# ---------------------------------------------------------------------------


def _logaritmo(e, var: str):
    """ln f con los productos y las potencias abiertos; ln(u!) por Stirling, que falla menos que cualquier cosa que aquí importe (tiende a 0)."""
    from academic_core.domain.circuits.mathlab import mvexpr as mx

    if isinstance(e, mx.Mul):
        return mx.Add(_logaritmo(e.left, var), _logaritmo(e.right, var))
    if isinstance(e, mx.Div):
        return mx.Sub(_logaritmo(e.left, var), _logaritmo(e.right, var))
    if isinstance(e, mx.Pow) and (mx.depends(e.base, var) or (mx.exact_value(e.base) or 0) > 0):
        return mx.Mul(e.exponent, _logaritmo(e.base, var))
    if isinstance(e, mx.Call) and e.name == "exp":
        return e.args[0]
    if isinstance(e, mx.Call) and e.name == "factorial":
        u = e.args[0]
        media = mx.Div(mx.Call("ln", (mx.Mul(mx.Mul(mx.Num(2), mx.Const("pi")), u),)), mx.Num(2))
        return mx.Add(mx.Sub(mx.Mul(u, mx.Call("ln", (u,))), u), media)
    return mx.Call("ln", (e,))


def _por_logaritmos(f: str, g: str, var: str, trace: Trace) -> dict | None:
    """Con factoriales, exponenciales o potencias enormes se compara ln f − ln g: si va a −∞, f/g → 0; si va a +∞, f/g → ∞."""
    from academic_core.domain.circuits.mathlab import mvexpr as mx
    from academic_core.domain.circuits.mathlab import mvexpr_evaluacion_especiales as EV
    from academic_core.domain.circuits.mathlab import mvexpr_parser
    from academic_core.errors import AcademicCoreError

    a, b = mvexpr_parser.parse(f), mvexpr_parser.parse(g)

    def rapida(e) -> bool:
        return any(isinstance(n, mx.Call) and n.name in ("factorial", "exp") and mx.depends(n, var) or
                   isinstance(n, mx.Pow) and (mx.depends(n.exponent, var) or (mx.exact_value(n.exponent) or 0) > 12) for n in mx._walk(e))
    if not rapida(a) and not rapida(b):
        return None
    la, lb = _logaritmo(a, var), _logaritmo(b, var)
    try:
        valores = [EV.valor_real(la, {var: x}) - EV.valor_real(lb, {var: x}) for x in (1e8, 1e10, 1e12)]
        razon = [EV.valor_real(la, {var: x}) / EV.valor_real(lb, {var: x}) for x in (1e8, 1e12)]
    except (AcademicCoreError, ArithmeticError, TypeError, ValueError):
        return None
    from academic_core.domain.circuits.mathlab import contrato as C

    def limite(e: str) -> str:
        try:
            return str(C.calcular(C.Peticion("limite", {"expr": e, "var": var, "punto": "oo"})).exacto)
        except AcademicCoreError:
            return ""
    L = limite(f"({mx.text(la)}) - ({mx.text(lb)})")
    if L not in ("+∞", "−∞", "-∞"):                             # si no sale restando: con ln g → ∞ y ln f/ln g → r ≠ 1 basta
        r = limite(f"({mx.text(la)})/({mx.text(lb)})")
        if limite(mx.text(lb)) != "+∞" or limite(mx.text(la)) != "+∞":
            return None
        if r == "+∞":
            L = "+∞"
        else:
            try:
                q = mx.valor_real(mvexpr_parser.parse(r), {})
            except (AcademicCoreError, ValueError):
                return None
            if q is None or abs(q - 1) < 1e-9:
                return None
            L = "+∞" if q > 1 else "−∞"
    sube = L == "+∞"
    if (valores[-1] > valores[0]) != sube or not all(map(math.isfinite, razon)):
        return None
    clase, rel = ("ω", f"{f} ∈ ω({g}) ⊂ Ω({g}): crece estrictamente más rápido") if sube else ("o", f"{f} ∈ o({g}) ⊂ O({g}): crece estrictamente más despacio")
    trace.regla("complejidad.logaritmos", f"ln({f}) − ln({g}) → {L}", why="se comparan los logaritmos, porque las cantidades son demasiado grandes; si la resta va a −∞, el cociente va a 0")
    return {"limite": "+∞" if sube else "0", "clase": clase, "relacion": rel}


def compara_crecimiento(f: str, g: str, var: str = "n", trace: Trace | None = None) -> dict:
    """Relación asintótica de f frente a g por L = lim_{n→∞} f/g.

    L = 0 ⇒ f ∈ o(g) ⊂ O(g); 0 < L < ∞ ⇒ f ∈ Θ(g); L = ∞ ⇒ f ∈ ω(g) ⊂ Ω(g).
    Segundo camino: el cociente evaluado en n = 10³, 10⁶ (o hasta donde sea
    finito) va en la dirección que dice el límite.
    """
    from academic_core.domain.circuits.mathlab import contrato as C
    from academic_core.domain.circuits.mathlab import mvexpr_evaluacion_especiales
    from academic_core.domain.circuits.mathlab import mvexpr_parser

    trace = trace if trace is not None else Trace()
    if (r := _por_logaritmos(f, g, var, trace)) is not None:
        return r
    cociente = f"({f})/({g})"
    L = str(C.calcular(C.Peticion("limite", {"expr": cociente, "var": var,
                                              "punto": "oo"})).exacto)
    if L in ("+∞", "oo", "∞"):
        clase, rel = "ω", f"{f} ∈ ω({g}) ⊂ Ω({g}): crece estrictamente más rápido"
    elif L in ("0",):
        clase, rel = "o", f"{f} ∈ o({g}) ⊂ O({g}): crece estrictamente más despacio"
    elif L.startswith("-") or "no existe" in L:
        raise _error("BAD_INPUT", f"lim f/g = {L}: compara funciones positivas de coste")
    else:
        clase, rel = "Θ", f"{f} ∈ Θ({g}) (lim f/g = {L})"
    trace.regla("complejidad.limite", f"lim_{{{var}→∞}} {cociente} = {L}",
                why="el cociente decide el orden de crecimiento")
    e = mvexpr_parser.parse(cociente)
    vals = []
    for x in (1e2, 1e3, 1e6):
        try:
            v = mvexpr_evaluacion_especiales.valor_real(e, {var: x})
        except (OverflowError, ValueError):
            v = None
        if v is not None and math.isfinite(v):
            vals.append(v)
    if len(vals) >= 2:
        crece = vals[-1] > vals[0]
        if (clase == "ω" and not crece) or (clase == "o" and crece and vals[-1] > 1e-12):
            raise _error("DISCREPANT", "el cociente numérico no va hacia donde dice el límite")
        trace.verificacion("complejidad.numerico",
                           "f/g en n = " + ", ".join(f"{v:.4g}" for v in vals))
    return {"limite": L, "clase": clase, "relacion": rel}


def ordena_crecimiento(funciones: list[str], var: str = "n",
                       trace: Trace | None = None) -> list[list[str]]:
    """Ordena por crecimiento asintótico (de menor a mayor); las Θ-equivalentes
    van juntas en la misma clase. Inserción con comparaciones por límite."""
    trace = trace if trace is not None else Trace()
    clases: list[list[str]] = []
    for f in funciones:
        puesto = False
        for i, cl in enumerate(clases):
            r = compara_crecimiento(f, cl[0], var, trace)["clase"]
            if r == "Θ":
                cl.append(f)
                puesto = True
                break
            if r == "o":
                clases.insert(i, [f])
                puesto = True
                break
        if not puesto:
            clases.append([f])
    trace.verificacion("complejidad.orden", " ≺ ".join(" ~ ".join(c) for c in clases))
    return clases
