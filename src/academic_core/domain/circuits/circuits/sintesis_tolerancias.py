# SPDX-License-Identifier: MIT
"""L14 (2026-11-09): sensibilidad de H(jω) a las tolerancias de R, C y L, exacta.

`normaliza` lleva los valores a una serie E; aquí se mide cuánto puede moverse
H(jω) si cada componente cae en `x·(1 ± t)` (su tolerancia de fabricación).

* **Sensibilidad exacta.** A ω fija, H es una función de Möbius de cada R, C o L
  (cada uno estampa con rango 1 en el MNA: el determinante es afín en su
  admitancia), `H(x) = (a + b·x)/(c + d·x)`. Tres evaluaciones exactas de H (MNA
  en s de `laplace_circuito.tension_en_s`, con ω racional) la fijan y dan
  `S = ∂ln H/∂ln x = x·(b·c − a·d)/((a + b·x)(c + d·x))` **sin aproximar**; una
  cuarta evaluación comprueba que de verdad es de Möbius (si no, se rehúsa).
* **Peor caso.** Por frecuencia, la esquina de primer orden (cada x a `1 + t` si
  `Re S > 0`, a `1 − t` si no, para subir |H|; al revés para bajarla) se evalúa
  **exacta**; con `exhaustivo=True` se evalúan las 2^n esquinas y se da el
  máximo y el mínimo de verdad (coste 2^n MNA; sin tope: lo decide quien llama).
  La esquina de primer orden no es siempre la peor (H no es lineal en x): el
  resultado dice cuál de los dos se calculó.

* **Monte Carlo** (desde el 2026-11-09, cuarta tanda; `monte_carlo_tolerancias`):
  cada x uniforme en `x·(1 + t·u)`, u en la rejilla {k/10⁶ : |k| ≤ 10⁶} (valores
  decimales exactos; la rejilla discreta separa la CDF de la uniforme continua en
  ≤ 1/(2·10⁶ + 1) por variable), con `random.Random(semilla)` (reproducible). H de
  cada muestra **exacta**; lo estadístico es solo el muestreo y se rotula así: con
  probabilidad ≥ 1 − α la CDF verdadera de ΔdB en cada ω está a ≤ ε de la empírica
  (Dvoretzky–Kiefer–Wolfowitz con la constante de Massart, ε = √(ln(2/α)/(2n))), y
  el rendimiento (fracción que cumple una especificación en todas las ω) a ≤ ε
  (Hoeffding, misma ε). No es una cota determinista.

Op-amps reales: `opamp=(A0, GBW)` o un dict con `a0`, `gbw`, `polo2`, `rin`, `rout`
(macromodelo de `sintesis_opamp`).
Desde la quinta y sexta tanda: normal truncada en Monte Carlo y tolerancias de
A0, GBW y ω₂ del op-amp (mismo valor en todos los O), exactas en la sensibilidad.
Desde la séptima: tolerancias por op-amp (``"O1:A0"``; H es de Möbius en los
parámetros de un solo O) y op-amps distintos (`por_opamp`).
Fuera: saturación del op-amp; otras distribuciones; correlación entre O.
"""

from __future__ import annotations

import dataclasses
from dataclasses import dataclass, field
from decimal import Decimal
from fractions import Fraction
from itertools import product

from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from academic_core.domain.circuits.circuits.invariantes import InvarianteRota
from academic_core.domain.circuits.math.rational import RationalComplex

__all__ = ["MonteCarlo", "Tolerancias", "monte_carlo_tolerancias", "rejilla_de_forma",
           "sensibilidad_tolerancias"]


@dataclass
class Tolerancias:
    frecuencias: tuple                         # ω (Fraction, rad/s)
    nominal: tuple                             # H(jω) exacta (RationalComplex)
    sensibilidades: dict                       # ref → (S(ω) RationalComplex, ...)
    sube_db: tuple                             # máx 20·log10(|H_esq|/|H|) por ω
    baja_db: tuple                             # mín (≤ 0) por ω
    exhaustivo: bool = False
    esquinas: int = 0                          # MNA evaluados para el peor caso
    comprobaciones: list = field(default_factory=list)

    @property
    def desvio_db(self) -> Decimal:
        """Máximo |ΔdB| en la rejilla."""
        return max(max(self.sube_db), max(-b for b in self.baja_db))


def rejilla_de_forma(forma, por_decada: int = 40) -> tuple:
    """La rejilla de `sintesis._desvio` (ω_min/100 a 100·ω_max) en racionales exactos."""
    from academic_core.domain.circuits.circuits.contrato import con_precision
    ws = [e.w for e in forma.esquinas] or [Fraction(1)]
    lo, hi = min(ws) / 100, max(ws) * 100
    out = []
    with con_precision():
        lo_d = Decimal(lo.numerator) / Decimal(lo.denominator)
        dec = (Decimal(hi.numerator) / Decimal(hi.denominator) / lo_d).log10()
        n = int(dec * por_decada) + 1
        for i in range(n + 1):
            out.append(Fraction(+(lo_d * Decimal(10) ** (dec * i / n))))
    return tuple(out)


def _ev(poli, z: RationalComplex) -> RationalComplex:
    acc = RationalComplex.zero()
    for c in poli:
        acc = acc * z + RationalComplex(Fraction(c), Fraction(0))
    return acc


def _con_valores(circuito, valores: dict):
    from academic_core.domain.circuits.circuit import Circuit
    from academic_core.domain.circuits.circuits.contrato import con_precision
    from academic_core.domain.circuits.units import Quantity
    c = Circuit(circuito.name)
    for comp in circuito.components:
        if comp.ref in valores:
            x = valores[comp.ref]
            with con_precision():
                d = Decimal(x.numerator) / Decimal(x.denominator)
                en_unidad = d / comp.value.unit.factor      # el valor va en la unidad, no en base
            if Fraction(d) != x or Fraction(en_unidad) * Fraction(comp.value.unit.factor) != x:
                raise EntradaInvalida(f"{comp.ref} = {x} no es decimal finito: no entra exacto")
            comp = dataclasses.replace(comp, value=Quantity(en_unidad, comp.value.unit))
        c.add(comp)
    c.nets.update(circuito.nets)
    return c


def _h_en(circuito, salida, valores, ws) -> tuple:
    from academic_core.domain.circuits.circuits import laplace_circuito as LC
    h = LC.tension_en_s(_con_valores(circuito, valores), salida, escalon=False)
    return tuple(_ev(h.num, RationalComplex(Fraction(0), w)) / _ev(h.den, RationalComplex(Fraction(0), w))
                 for w in ws)


def _db(r: RationalComplex) -> Decimal:
    """20·log10|r| = 10·log10|r|² (|r|² exacto; el logaritmo a 50 cifras)."""
    from academic_core.domain.circuits.circuits.contrato import con_precision
    m2 = r.squared_modulus()
    if m2 == 0:
        raise InvarianteRota("|H| = 0 en una esquina: el dB no existe")
    with con_precision():
        return +(10 * (Decimal(m2.numerator) / Decimal(m2.denominator)).log10())


def _resuelve3(m, v):
    """Gauss exacto 3×3 sobre RationalComplex; None si es singular."""
    m = [list(f) + [b] for f, b in zip(m, v)]
    n = 3
    for col in range(n):
        piv = next((r for r in range(col, n) if not m[r][col].is_zero_exact()), None)
        if piv is None:
            return None
        m[col], m[piv] = m[piv], m[col]
        for r in range(n):
            if r != col and not m[r][col].is_zero_exact():
                f = m[r][col] / m[col][col]
                m[r] = [a - f * b for a, b in zip(m[r], m[col])]
    return [m[i][n] / m[i][i] for i in range(n)]


def _resuelve_n(m, v):
    """Gauss exacto n×n sobre RationalComplex; None si es singular."""
    n = len(v)
    m = [list(f) + [b] for f, b in zip(m, v)]
    for col in range(n):
        piv = next((r for r in range(col, n) if not m[r][col].is_zero_exact()), None)
        if piv is None:
            return None
        m[col], m[piv] = m[piv], m[col]
        for r in range(n):
            if r != col and not m[r][col].is_zero_exact():
                f = m[r][col] / m[col][col]
                m[r] = [a - f * b for a, b in zip(m[r], m[col])]
    return [m[i][n] / m[i][i] for i in range(n)]


def _ajuste_racional(xs, ys, grado_max: int):
    """(p, q) con y = P(x)/Q(x), Q(0) = 1, del menor grado m ≤ grado_max que pasa
    por **todos** los puntos (se ajusta con 2m + 1 y se comprueban los demás). Con
    len(xs) ≥ 2·grado_max + 3 y una H racional de grado ≤ grado_max en x, el que pasa
    es H: la diferencia tendría numerador de grado ≤ m + grado_max < len(xs)."""
    uno = RationalComplex.one()
    X = [RationalComplex(Fraction(x), Fraction(0)) for x in xs]

    def pol(c, x):
        r = RationalComplex(Fraction(0), Fraction(0))
        for a in reversed(c):
            r = r * x + a
        return r
    for m in range(grado_max + 1):
        k = 2 * m + 1
        filas, rhs = [], []
        for x, y in zip(X[:k], ys[:k]):
            pot = [uno]
            for _ in range(m):
                pot.append(pot[-1] * x)
            filas.append(pot + [-(y * pot[j]) for j in range(1, m + 1)])
            rhs.append(y)
        sol = _resuelve_n(filas, rhs)
        if sol is None:
            continue
        p, q = sol[:m + 1], [uno] + sol[m + 1:]
        if all(not pol(q, x).is_zero_exact() and pol(p, x) == y * pol(q, x)
               for x, y in zip(X, ys)):
            return p, q
    raise InvarianteRota(f"H no es racional de grado ≤ {grado_max} en el parámetro "
                         f"({len(xs)} evaluaciones exactas)")


def _ajusta_mobius(xs, ys):
    """(a, b, c, d) con y = (a + b·x)/(c + d·x) por tres puntos (c = 1; si no cabe, d = 1)."""
    uno = RationalComplex.one()
    X = [RationalComplex(Fraction(x), Fraction(0)) for x in xs]
    # c = 1: a + b·x − d·x·y = y
    sol = _resuelve3([[uno, X[k], -(X[k] * ys[k])] for k in range(3)], ys)
    if sol is not None:
        a, b, d = sol
        return a, b, uno, d
    # d = 1: a + b·x − c·y = x·y
    sol = _resuelve3([[uno, X[k], -ys[k]] for k in range(3)], [X[k] * ys[k] for k in range(3)])
    if sol is None:
        raise InvarianteRota("tres evaluaciones no fijan una función de Möbius")
    a, b, c = sol
    return a, b, c, uno


_CLAVES_OP = {"A0": "a0", "GBW": "gbw", "POLO2": "polo2"}


def _tol_opamp(tolerancias: dict, opamp, circuito):
    """Separa las tolerancias del op-amp de las de R, C y L.

    Claves: ``"A0"``, ``"GBW"``, ``"POLO2"`` (lote: el mismo valor en todos los O) o
    ``"O1:A0"`` (séptima tanda: solo ese O). Devuelve ``(resto, tol_op, op_nom)``:
    ``tol_op`` (ref, clave) → t, con ref ``""`` para el lote; ``op_nom``, los valores
    nominales en Fraction (``{"comun": {...}, "por": {ref: {...}}}``) o None."""
    refs_o = {c.ref.upper() for c in circuito.components if c.type.upper() == "O"}
    tol_op, resto = {}, {}
    for k, v in tolerancias.items():
        ref, dos, par = str(k).upper().rpartition(":")
        if par in _CLAVES_OP:
            if dos and ref not in refs_o:
                raise EntradaInvalida(f"tolerancia de {k}: {ref} no es un O del circuito")
            t = Fraction(v)
            if not (0 <= t < 1):
                raise EntradaInvalida("cada tolerancia en [0, 1)")
            if t:
                tol_op[(ref, _CLAVES_OP[par])] = t
        elif dos:
            raise EntradaInvalida(f"tolerancia {k!r}: tras «:» va A0, GBW o POLO2")
        else:
            resto[k] = v
    if not tol_op:
        return resto, {}, None
    if opamp is None:
        raise EntradaInvalida("tolerancias de A0/GBW/POLO2 sin `opamp=`: no hay op-amp real")
    op = dict(opamp) if isinstance(opamp, dict) else dict(zip(("a0", "gbw"), opamp))
    por = {str(r).upper(): dict(d) for r, d in (op.pop("por_opamp", None) or {}).items()}
    fr = lambda d: {k: (Fraction(v) if v is not None else None) for k, v in d.items()}
    op_nom = {"comun": fr(op), "por": {r: fr(d) for r, d in por.items()}}
    for ref, k in tol_op:
        if not ref:
            if ("", k) in tol_op and any(r and kk == k for r, kk in tol_op):
                raise EntradaInvalida(f"tolerancia de {k.upper()} de lote y por O a la vez")
            if any(k in d for d in por.values()):
                raise EntradaInvalida(f"tolerancia de lote de {k.upper()} con un {k} propio en "
                                      f"`por_opamp`: da la tolerancia por O (p. ej. O1:{k.upper()})")
            if op.get(k) is None:
                raise EntradaInvalida(f"tolerancia de {k.upper()} sin {k} en `opamp`")
        elif _nominal_op(op_nom, ref, k) is None:
            raise EntradaInvalida(f"tolerancia de {ref}:{k.upper()} sin {k} en `opamp` para {ref}")
    return resto, tol_op, op_nom


def _nominal_op(op_nom, ref: str, k: str):
    d = op_nom["por"].get(ref, {}) if ref else {}
    return d[k] if k in d else op_nom["comun"].get(k)


def _op_con(op_nom, cambios: dict) -> dict:
    """El dict de `aplica_opamp` con ``cambios`` ((ref, clave) → valor) sobre el nominal."""
    op = dict(op_nom["comun"])
    por = {r: dict(d) for r, d in op_nom["por"].items()}
    for (ref, k), v in cambios.items():
        if ref:
            por.setdefault(ref, {})[k] = v
        else:
            op[k] = v
    if por:
        op["por_opamp"] = por
    return op


def _etiqueta(ref: str, k: str) -> str:
    return f"{ref}:{k.upper()}" if ref else k.upper()


def sensibilidad_tolerancias(circuito, salida: str, tolerancias: dict, frecuencias,
                             exhaustivo: bool = False, opamp=None) -> Tolerancias:
    """``tolerancias``: tipo (``"R"``, ``"C"``, ``"L"``) o ref → t (Fraction, p. ej.
    ``Fraction(1, 100)`` para ±1 %); la ref manda sobre el tipo. ``frecuencias``:
    ω en rad/s (convertibles a Fraction, > 0). ``opamp``: ``(A0, GBW)`` (GBW en
    rad/s o None) para analizar con cada O cambiado por el macromodelo de un polo
    de `sintesis_opamp` (sus R y C internas no llevan tolerancia).

    Desde la sexta tanda, con ``opamp``, ``tolerancias`` admite ``"A0"``, ``"GBW"`` y
    ``"POLO2"`` (el mismo valor en todos los O: un lote). Con n op-amps, H es racional
    de grado ≤ n en z = A0, 1/GBW o 1/ω₂ (cada O es una E de ganancia A(s), de
    Möbius en z, que estampa con rango 1); se ajusta **exacta** en 2n + 3 valores
    decimales de z (z₀·(1 + δ), δ en {0, ±t, ±t/2, …}: la C del polo sigue siendo
    decimal) y S = ∂ln H/∂ln p sale de la derivada en z₀ (S_GBW = −S_z). La esquina
    del peor caso de GBW y ω₂ (p·(1 ± t)) da una C no decimal: va a 50 cifras y se
    dice.

    Desde la séptima tanda, ``"O1:A0"`` (o ``GBW``, ``POLO2``) es la tolerancia de un
    solo O: H es de Möbius en ella (grado 1, 5 puntos) y en el peor caso y en Monte
    Carlo cada O lleva su valor. ``opamp`` admite ``por_opamp`` (valores nominales
    distintos por O); una tolerancia de lote de un parámetro que algún O cambia en
    ``por_opamp`` se rehúsa (se da por O)."""
    notas_op, internos = [], set()
    original = circuito
    tolerancias, tol_op, op_nom = _tol_opamp(tolerancias, opamp, circuito)
    if opamp is not None:
        from academic_core.domain.circuits.circuits.sintesis_opamp import aplica_opamp
        circuito, ex, internos = aplica_opamp(circuito, opamp)
        if tol_op and not ex:
            raise EntradaInvalida("con la C nominal del polo redondeada (A0/GBW o 1/ω₂ no "
                                  "decimales) no hay ajuste exacto en A0/GBW/POLO2")
        datos = (opamp if isinstance(opamp, dict)
                 else dict(zip(("a0", "gbw"), opamp)))
        notas_op.append("op-amps reales (" + ", ".join(f"{k} = {v}" for k, v in datos.items())
                        + "), macromodelo de `sintesis_opamp`"
                        + ("" if ex else "; la C de algún polo a 50 cifras"))
    ws = tuple(Fraction(w) for w in frecuencias)
    if not ws or any(w <= 0 for w in ws):
        raise EntradaInvalida("hace falta al menos una ω > 0")
    tol = {str(k).upper(): Fraction(v) for k, v in tolerancias.items()}
    if any(not (0 <= t < 1) for t in tol.values()):
        raise EntradaInvalida("cada tolerancia en [0, 1)")
    comps, pasivos = {}, set()
    for comp in circuito.components:
        if comp.type.upper() in ("R", "C", "L") and comp.ref.upper() not in internos:
            pasivos.add(comp.ref.upper())
            t = tol.get(comp.ref.upper(), tol.get(comp.type.upper(), Fraction(0)))
            if t:
                comps[comp.ref] = (Fraction(Decimal(comp.value.to_base())), t)
    sin_uso = sorted(set(tol) - pasivos - {"R", "C", "L"})
    if sin_uso:
        raise EntradaInvalida(f"tolerancia de {', '.join(sin_uso)}, que no es una R, C o L del circuito")
    nominal = _h_en(circuito, salida, {}, ws)
    if any(h.is_zero_exact() for h in nominal):
        raise EntradaInvalida("H(jω) = 0 en la rejilla: la sensibilidad relativa no existe")
    sens, notas = {}, list(notas_op)
    for ref, (x, t) in comps.items():
        pts = (x * (1 - t), x * (1 + t), x * (1 + t / 2))
        hs = [_h_en(circuito, salida, {ref: p}, ws) for p in pts]
        control = _h_en(circuito, salida, {ref: x * (1 - t / 2)}, ws)
        lista = []
        for i, w in enumerate(ws):
            a, b, c, d = _ajusta_mobius(pts, [h[i] for h in hs])
            X = RationalComplex(x, Fraction(0))
            pred = (a + b * X) / (c + d * X)
            if pred != nominal[i]:
                raise InvarianteRota(f"{ref}: H no es de Möbius en {ref} a ω = {w} (no cuadra el nominal)")
            X2 = RationalComplex(x * (1 - t / 2), Fraction(0))
            if (a + b * X2) / (c + d * X2) != control[i]:
                raise InvarianteRota(f"{ref}: H no es de Möbius en {ref} a ω = {w} (no cuadra el control)")
            lista.append(X * (b * c - a * d) / ((a + b * X) * (c + d * X)))
        sens[ref] = tuple(lista)
    notas.append(f"sensibilidades exactas (Möbius por 3 evaluaciones y 2 de control) de {len(comps)} "
                 f"componentes en {len(ws)} frecuencias")
    if tol_op:
        from academic_core.domain.circuits.circuits.sintesis_opamp import aplica_opamp
        n_op = sum(1 for c in original.components if c.type.upper() == "O")
        for (ro, k), t in sorted(tol_op.items()):
            grado = n_op if not ro else 1      # un solo O: Möbius en su z
            deltas = [Fraction(0)]
            j = 0
            while len(deltas) < 2 * grado + 3:
                d = t / 2 ** j
                deltas += [-d, d]
                j += 1
            hs = []
            x0 = _nominal_op(op_nom, ro, k)
            for d in deltas:
                # z = A0 (a0) o 1/p (gbw, polo2): z₀·(1 + δ)
                op = _op_con(op_nom, {(ro, k): x0 * (1 + d) if k == "a0" else x0 / (1 + d)})
                circ, ex, _ = aplica_opamp(original, op)
                if not ex:     # no debería: la C es decimal en esos puntos
                    raise InvarianteRota(f"{k}: punto δ = {d} con la C redondeada")
                hs.append(_h_en(circ, salida, {}, ws))
            lista = []
            for i in range(len(ws)):
                p_, q_ = _ajuste_racional(deltas, [h[i] for h in hs], grado)
                if p_[0] != nominal[i]:
                    raise InvarianteRota(f"{k}: el ajuste no da el nominal a ω = {ws[i]}")
                sz = ((p_[1] / p_[0]) if len(p_) > 1 else RationalComplex(Fraction(0), Fraction(0))) \
                    - (q_[1] if len(q_) > 1 else RationalComplex(Fraction(0), Fraction(0)))
                lista.append(sz if k == "a0" else -sz)
            sens[_etiqueta(ro, k)] = tuple(lista)
        lote = [_etiqueta(r, k) for r, k in sorted(tol_op) if not r]
        cada = [_etiqueta(r, k) for r, k in sorted(tol_op) if r]
        if lote:
            notas.append(f"op-amps: S de {', '.join(lote)} (lote) exacta (racional de grado "
                         f"≤ {n_op} ajustada en {2 * n_op + 3} puntos decimales)")
        if cada:
            notas.append(f"op-amps: S de {', '.join(cada)} (por O) exacta (Möbius en un O: "
                         "grado 1 ajustado en 5 puntos decimales)")
    claves_op = {_etiqueta(r, k): (r, k) for r, k in sorted(tol_op)}
    refs = list(comps) + list(claves_op)
    sube, baja, cache = [], [], {}
    redondeo = []

    def esquina(signos):
        if signos not in cache:
            vals, cambios = {}, {}
            for r, s in zip(refs, signos):
                if r in comps:
                    vals[r] = comps[r][0] * (1 + s * comps[r][1])
                else:
                    ro, k = claves_op[r]
                    cambios[(ro, k)] = _nominal_op(op_nom, ro, k) * (1 + s * tol_op[(ro, k)])
            circ = circuito
            if cambios:
                op = _op_con(op_nom, cambios)
                from academic_core.domain.circuits.circuits.sintesis_opamp import aplica_opamp
                circ, ex, _ = aplica_opamp(original, op)
                if not ex:
                    redondeo.append(signos)
            cache[signos] = _h_en(circ, salida, vals, ws)
        return cache[signos]

    from academic_core.domain.circuits.circuits.contrato import con_precision
    with con_precision():                      # la resta de dB, también a 50 cifras
        for i in range(len(ws)):
            h0 = _db(nominal[i])
            if not refs:
                sube.append(Decimal(0)); baja.append(Decimal(0))
                continue
            if exhaustivo:
                dbs = [_db(esquina(sg)[i]) - h0 for sg in product((-1, 1), repeat=len(refs))]
                sube.append(max(dbs)); baja.append(min(dbs))
            else:
                arriba = tuple(1 if sens[r][i].re > 0 else -1 for r in refs)
                abajo = tuple(-s for s in arriba)
                sube.append(_db(esquina(arriba)[i]) - h0)
                baja.append(_db(esquina(abajo)[i]) - h0)
    notas.append(("las 2^n esquinas" + ("" if redondeo else ", exactas") if exhaustivo else
                  "esquina de primer orden por frecuencia (signo de Re S), evaluada"
                  + ("" if redondeo else " exacta") + "; no es "
                  "siempre la peor de las 2^n") + f": {len(cache)} MNA")
    if redondeo:
        notas.append(f"{len(redondeo)} esquina(s) con GBW o ω₂ en p·(1 ± t): la C del polo no es "
                     "decimal y va a 50 cifras (no exacta)")
    return Tolerancias(ws, nominal, sens, tuple(sube), tuple(baja), exhaustivo, len(cache), notas)


@dataclass
class MonteCarlo:
    frecuencias: tuple
    n: int
    semilla: int
    alfa: Fraction
    epsilon: Decimal                     # banda DKW/Hoeffding (probabilidad ≥ 1 − α)
    muestras_db: tuple                   # por ω: ΔdB de cada muestra, en orden de muestreo
    comprobaciones: list = field(default_factory=list)

    def cdf(self, i: int, x) -> Fraction:
        """Fracción empírica de muestras con ΔdB ≤ x en la ω i."""
        x = Decimal(x)
        return Fraction(sum(1 for d in self.muestras_db[i] if d <= x), self.n)

    def cuantil(self, i: int, p) -> Decimal:
        """Cuantil empírico (el menor ΔdB con CDF empírica ≥ p) en la ω i."""
        p = Fraction(p)
        orden = sorted(self.muestras_db[i])
        k = max(0, -((-p * self.n).__floor__()) - 1)          # ⌈p·n⌉ − 1
        return orden[min(k, self.n - 1)]

    def rendimiento(self, maximo_db) -> tuple:
        """(p̂, inferior, superior) de la fracción de muestras con |ΔdB| ≤ maximo_db en
        **todas** las ω; el intervalo, con probabilidad ≥ 1 − α (Hoeffding)."""
        m = Decimal(maximo_db)
        ok = sum(1 for j in range(self.n) if all(abs(f[j]) <= m for f in self.muestras_db))
        p = Fraction(ok, self.n)
        e = Fraction(self.epsilon)
        return p, max(Fraction(0), p - e), min(Fraction(1), p + e)


def monte_carlo_tolerancias(circuito, salida: str, tolerancias: dict, frecuencias, n: int,
                            semilla: int, alfa=Fraction(1, 1000), opamp=None,
                            distribucion: str = "uniforme") -> MonteCarlo:
    """``n`` muestras de cada R, C o L con tolerancia (como en
    `sensibilidad_tolerancias`); H exacta por muestra. ``alfa``: nivel de la banda.

    ``distribucion``: ``"uniforme"`` en [−t, t] o (quinta tanda) ``"normal"``
    truncada a ±t con σ = t/3 (`random.gauss` con rechazo fuera de ±3σ). En las dos,
    la desviación relativa va en una rejilla de 10⁻⁶·t (la normal se redondea a
    ella). La banda DKW/Hoeffding vale para cualquier distribución de muestreo.

    Con ``opamp`` (sexta tanda), ``tolerancias`` admite también ``"A0"``, ``"GBW"`` y
    ``"POLO2"``: cada muestra saca un valor de cada uno (la misma distribución) y lo
    pone **en todos los O a la vez** (un mismo lote; no hay tolerancias por
    op-amp). Si A0/GBW o 1/ω₂ de una muestra no es decimal finito, su C va a 50
    cifras: se cuenta en ``comprobaciones``."""
    import random
    from academic_core.domain.circuits.circuits.contrato import con_precision
    if isinstance(n, bool) or not isinstance(n, int) or n < 1:
        raise EntradaInvalida("n entero ≥ 1")
    if isinstance(semilla, bool) or not isinstance(semilla, int):
        raise EntradaInvalida("la semilla, un entero (reproducible)")
    alfa = Fraction(alfa)
    if not (0 < alfa < 1):
        raise EntradaInvalida("α en (0, 1)")
    if distribucion not in ("uniforme", "normal"):
        raise EntradaInvalida(f"distribución {distribucion!r}: «uniforme» o «normal»")
    tolerancias, tol_op, op_nom = _tol_opamp(tolerancias, opamp, circuito)
    base = sensibilidad_tolerancias(circuito, salida, tolerancias, frecuencias, opamp=opamp)
    ws, nominal = base.frecuencias, base.nominal
    original = circuito
    if opamp is not None:
        from academic_core.domain.circuits.circuits.sintesis_opamp import aplica_opamp
        circuito, _ex, _int = aplica_opamp(circuito, opamp)
    comps = {}
    for comp in circuito.components:
        if comp.ref in base.sensibilidades:
            tol = {str(k).upper(): Fraction(v) for k, v in tolerancias.items()}
            t = tol.get(comp.ref.upper(), tol.get(comp.type.upper()))
            comps[comp.ref] = (Fraction(Decimal(comp.value.to_base())), t)
    K = 10 ** 6
    rng = random.Random(semilla)
    with con_precision():
        h0 = [_db(h) for h in nominal]
    filas = [[] for _ in ws]

    def paso() -> int:
        if distribucion == "uniforme":
            return rng.randrange(2 * K + 1) - K
        while True:                                   # normal truncada a ±3σ
            z = rng.gauss(0.0, 1.0)
            if -3.0 <= z <= 3.0:
                return round(z * K / 3)
    redondeadas = 0
    for _ in range(n):
        vals = {r: x * (1 + t * Fraction(paso(), K))
                for r, (x, t) in sorted(comps.items())}
        circ = circuito
        if tol_op:
            cambios = {(ro, k): _nominal_op(op_nom, ro, k) * (1 + tk * Fraction(paso(), K))
                       for (ro, k), tk in sorted(tol_op.items())}
            circ, ex, _ = aplica_opamp(original, _op_con(op_nom, cambios))
            redondeadas += not ex
        hs = _h_en(circ, salida, vals, ws)
        with con_precision():
            for i, h in enumerate(hs):
                filas[i].append(+(_db(h) - h0[i]))
    with con_precision():
        a = Decimal(alfa.numerator) / Decimal(alfa.denominator)
        eps = +((2 / a).ln() / (2 * n)).sqrt()
    forma = "uniformes" if distribucion == "uniforme" else "normales truncadas a ±3σ (σ = t/3)"
    notas = [f"Monte Carlo: {n} muestras {forma} (rejilla 10⁻⁶ de la tolerancia, semilla "
             f"{semilla}) de {len(comps)} componentes; H exacta por muestra"
             + (" (salvo la C redondeada de abajo)" if tol_op else ""),
             *([f"op-amps: tolerancia de {', '.join(_etiqueta(r, k) for r, k in sorted(tol_op))}"
                f" (sin «O:», el mismo valor en todos los O por muestra; con «O:», solo en ese "
                f"O, independiente); {redondeadas} muestra(s) con la C de algún polo a 50 "
                f"cifras"] if tol_op else []),
             f"estadístico, no una cota: con probabilidad ≥ 1 − {alfa}, CDF y rendimiento a "
             f"≤ ε = {eps:.6g} de los empíricos (DKW-Massart, Hoeffding)"]
    return MonteCarlo(ws, n, semilla, alfa, eps, tuple(tuple(f) for f in filas), notas)
