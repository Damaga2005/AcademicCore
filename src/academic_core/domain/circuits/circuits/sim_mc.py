# SPDX-License-Identifier: MIT
"""CI-6 §8.7.2–§8.7.4: Monte Carlo ampliado, peor caso por sensibilidad y la
tabla MC frente a WCA frente a GUM.

**Muestreo** (`muestras_uniformes`): `random.Random(semilla)` (Mersenne
Twister, estable entre versiones de Python para `random()` y `shuffle`) da
uniformes en (0, 1); cada ley se obtiene por su **inversa de la función de
distribución**, así el hipercubo latino (LHS: un valor por estrato `[k/N,
(k+1)/N)` en cada variable, estratos permutados) vale para todas:

* `uniforme(min, max)`; `normal(media, dev | tol)` con σ = tol·nominal/3 si
  se da `tol`, **truncada** a `[min, max]` por la inversa (sin rechazo:
  `u' = Φ(a) + u·(Φ(b) − Φ(a))`);
* `triangular(min, moda, max)`;
* `lognormal(nominal, tol)`: `ln x ~ N(ln nominal, σ_ln)`, σ_ln = ln(1+tol)/3;
* `discreta(nominal, tol, serie)`: equiprobable entre los valores de la
  serie E (E6…E192) dentro de `nominal·(1 ± tol)`;
* **correlacionada** `LOT/DEV` (como SPICE): `x = nominal·(1 + L_g + D_i)`,
  con `L_g` común a todas las piezas del grupo `g` (`lot`, semiancho
  relativo) y `D_i` propia (`dev`); cada uno uniforme o normal (±3σ).

**Estadísticas**: n, media, σ, mín/máx, percentiles 1/5/50/95/99 (tipo 7),
IC 99 % de la media (t de Student), rendimiento, cp/cpk, correlación de
Pearson entrada→salida, **histograma** (Sturges) con el **ajuste normal**
(cuentas esperadas por intervalo y χ² con k − 3 grados de libertad: es una
medida de la discrepancia, no un contraste formal).

**Tabla** (`compara`): sensibilidades por diferencia central sobre la
medida; **GUM** de primer orden `u_y = √Σ(S_i·u_i)²` (u_i por la ley:
a/√3, a/√6, σ…) y `U = 2·u_y`; **WCA** por sensibilidad con signo (la
esquina se **evalúa**, no se linealiza), comparada con las 2ⁿ esquinas si
n ≤ 12, y la **pieza que domina** (mayor |S_i·a_i|); **MC** (media, σ,
percentiles 2,5–97,5).
"""

from __future__ import annotations

import math
import random
from decimal import Decimal
from fractions import Fraction
from itertools import product
from statistics import NormalDist

from academic_core.domain.circuits.circuit import Circuit
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from academic_core.domain.circuits.circuits.invariantes import InvarianteRota

LEYES = ("uniforme", "normal", "triangular", "lognormal", "discreta", "lotdev")
MAX_EXHAUSTIVO = 12
_N = NormalDist()


# --------------------------------------------------------------- muestreo ----

def muestras_uniformes(n: int, k: int, semilla: int, lhs: bool = False) -> list:
    """n filas de k uniformes en (0, 1)."""
    if n < 1 or k < 1:
        raise EntradaInvalida("muestreo: n ≥ 1 y k ≥ 1")
    rng = random.Random(semilla)
    if not lhs:
        return [[_abierto(rng.random()) for _ in range(k)] for _ in range(n)]
    cols = []
    for _ in range(k):
        col = [(i + rng.random()) / n for i in range(n)]
        rng.shuffle(col)
        cols.append([_abierto(u) for u in col])
    return [[cols[j][i] for j in range(k)] for i in range(n)]


def _abierto(u: float) -> float:
    return min(max(u, 1e-300), 1 - 1e-16)


def serie_e(nominal: Decimal, tol: Decimal, serie: str) -> list:
    from academic_core.domain.circuits.circuits.sintesis import SERIES_E
    if serie.upper() not in SERIES_E:
        raise EntradaInvalida(f"serie {serie!r}: E6…E192")
    lo, hi = nominal * (1 - tol), nominal * (1 + tol)
    out = []
    for m in SERIES_E[serie.upper()]:
        mf = Fraction(m)
        while mf >= 10:                       # mantisa en [1, 10)
            mf /= 10
        while mf < 1:
            mf *= 10
        base = Decimal(mf.numerator) / Decimal(mf.denominator)
        for e in range(-15, 16):
            v = base * Decimal(10) ** e
            if lo <= v <= hi:
                out.append(v)
    return sorted(set(out))


#: claves obligatorias de cada ley (alguna de cada tupla interna)
_CLAVES = {"uniforme": (("min",), ("max",)), "triangular": (("min",), ("moda",), ("max",)),
           "normal": (("media", "nominal"), ("dev", "tol")),
           "lognormal": (("nominal",), ("tol",)), "discreta": (("nominal",), ("tol",)),
           "lotdev": (("nominal",), ("lot",), ("dev",), ("grupo",))}


def valida_ley(ref: str, d: dict) -> None:
    tipo = d.get("tipo", "normal")
    if tipo not in _CLAVES:
        raise EntradaInvalida(f"{ref}: ley {tipo!r}; son {', '.join(LEYES)}")
    falta = [" o ".join(alt) for alt in _CLAVES[tipo] if not any(k in d for k in alt)]
    if falta:
        raise EntradaInvalida(f"{ref}: la ley {tipo} necesita {', '.join(falta)}")


def _inversa(d: dict, u: float) -> Decimal:
    tipo = d.get("tipo", "normal")
    if tipo == "uniforme":
        a, b = Decimal(str(d["min"])), Decimal(str(d["max"]))
        return a + (b - a) * Decimal(repr(u))
    if tipo == "normal":
        media = Decimal(str(d.get("media", d.get("nominal"))))
        sd = Decimal(str(d["dev"])) if "dev" in d else media * Decimal(str(d["tol"])) / 3
        nd = NormalDist(float(media), float(sd))
        if "min" in d or "max" in d:
            fa = nd.cdf(float(d["min"])) if "min" in d else 0.0
            fb = nd.cdf(float(d["max"])) if "max" in d else 1.0
            if fb <= fa:
                raise EntradaInvalida("normal truncada: intervalo vacío o sin masa")
            u = _abierto(fa + u * (fb - fa))
        return Decimal(repr(nd.inv_cdf(u)))
    if tipo == "triangular":
        a, c, b = (float(d[k]) for k in ("min", "moda", "max"))
        if not a <= c <= b or a == b:
            raise EntradaInvalida("triangular: min ≤ moda ≤ max y min < max")
        fc = (c - a) / (b - a)
        x = a + math.sqrt(u * (b - a) * (c - a)) if u < fc else \
            b - math.sqrt((1 - u) * (b - a) * (b - c))
        return Decimal(repr(x))
    if tipo == "lognormal":
        nom, tol = float(d["nominal"]), float(d["tol"])
        s = math.log(1 + tol) / 3
        return Decimal(repr(math.exp(math.log(nom) + s * _N.inv_cdf(u))))
    if tipo == "discreta":
        vals = serie_e(Decimal(str(d["nominal"])), Decimal(str(d["tol"])),
                       d.get("serie", "E24"))
        if not vals:
            raise EntradaInvalida("discreta: ningún valor de la serie en la banda")
        return vals[min(int(u * len(vals)), len(vals) - 1)]
    raise EntradaInvalida(f"ley {tipo!r}: {', '.join(LEYES)}")


def _desvio(ley: str, semiancho: float, u: float) -> float:
    if ley == "uniforme":
        return semiancho * (2 * u - 1)
    if ley == "normal":
        return semiancho / 3 * _N.inv_cdf(u)
    raise EntradaInvalida("LOT/DEV: ley uniforme o normal")


def plan(vars_: dict, n: int, semilla: int, lhs: bool = False) -> list:
    """Lista de n dicts {ref: valor} (Decimal, unidades base)."""
    refs = list(vars_)
    for r in refs:
        valida_ley(r, vars_[r])
    grupos = sorted({d["grupo"] for d in vars_.values() if d.get("tipo") == "lotdev"})
    # columnas: una por variable (o su DEV) y una por grupo de LOT
    k = len(refs) + len(grupos)
    filas = muestras_uniformes(n, k, semilla, lhs)
    out = []
    for fila in filas:
        lote = {g: fila[len(refs) + j] for j, g in enumerate(grupos)}
        asig = {}
        for i, r in enumerate(refs):
            d = vars_[r]
            if d.get("tipo") == "lotdev":
                nom = Decimal(str(d["nominal"]))
                ley = d.get("ley", "uniforme")
                L = _desvio(ley, float(d["lot"]), lote[d["grupo"]])
                Dv = _desvio(ley, float(d["dev"]), fila[i])
                asig[r] = nom * (1 + Decimal(repr(L)) + Decimal(repr(Dv)))
            else:
                asig[r] = _inversa(d, fila[i])
        out.append(asig)
    return out


# ------------------------------------------------------------ evaluación ----

#: contraste de la primera muestra rápida con el OP exacto
REL_CONTRASTE = Decimal("1e-9")
ABS_CONTRASTE = Decimal("1e-12")


def medida_nudo(nudo: str, motor: str = "auto"):
    """Tensión de `nodo` en el OP de cada muestra.

    `motor` (§8.15): "exacto" = Newton del motor (`solve_nonlinear_dc`, vale
    lineal y no lineal); "rapido" = `mna.rapido.OpRepetido` (coma flotante,
    solo lineal); "auto" = el rápido si `mna.rapido.conviene` para la primera
    muestra. Con el rápido, la **primera** muestra se contrasta con el OP
    exacto (`solve_linear_dc`, fracciones): |rápido − exacto| ≤ 10⁻⁹·|exacto| +
    10⁻¹² V o `InvarianteRota`. El motor usado se lee con `m.motor()`."""
    from academic_core.domain.circuits.mna.nonlinear import (
        NonlinearStatus, solve_nonlinear_dc,
    )
    from academic_core.domain.circuits.mna.analysis import dc_equivalent
    if motor not in ("auto", "exacto", "rapido"):
        raise EntradaInvalida(f"motor {motor!r}: auto, exacto o rapido")
    estado: dict = {"motor": None, "rapida": None}

    def exacta(c: Circuit) -> Decimal:
        r = solve_nonlinear_dc(dc_equivalent(c))
        if r.status != NonlinearStatus.CONVERGED:
            raise InvarianteRota(f"muestra sin OP: {r.status.value}")
        for nv in r.node_voltages:
            if nv.node == nudo:
                return nv.voltage.to_base()
        raise EntradaInvalida(f"sin nodo {nudo!r}")

    def decide(c: Circuit) -> None:
        from academic_core.domain.circuits.mna import rapido as R
        if motor == "exacto":
            estado["motor"] = "exacto"
            return
        if motor == "rapido":
            try:
                R.ensambla(c)
            except R.NoSoportado as exc:
                raise EntradaInvalida(f"motor rápido: {exc}") from None
        elif not R.conviene(c)[0]:
            estado["motor"] = "exacto"
            return
        if nudo not in c.nets:
            raise EntradaInvalida(f"sin nodo {nudo!r}")
        rapida = R.OpRepetido(nudo)
        v = Decimal(repr(rapida(c)))
        if {x.type.upper() for x in c.components} & {"D", "Q", "M", "J"}:
            ref = exacta(c)
        else:
            from academic_core.domain.circuits.mna.solver import solve_linear_dc
            ref = next(nv.voltage.to_base() for nv in solve_linear_dc(dc_equivalent(c)).node_voltages
                       if nv.node == nudo)
        if abs(v - ref) > REL_CONTRASTE * abs(ref) + ABS_CONTRASTE:
            raise InvarianteRota(f"OP rápido {v} frente a exacto {ref} en {nudo}")
        estado["motor"], estado["rapida"], estado["primera"] = "rapido", rapida, v

    def m(c: Circuit) -> Decimal:
        if estado["motor"] is None:
            decide(c)
            if estado["motor"] == "rapido":
                return estado.pop("primera")
        if estado["motor"] == "rapido":
            return Decimal(repr(estado["rapida"](c)))
        return exacta(c)
    m.motor = lambda: estado["motor"]
    m.clave = ("nudo", nudo, motor)     # reanudación (§8.1/§8.2): misma medida
    return m


def _con(circuito: Circuit, asig: dict) -> Circuit:
    from academic_core.domain.circuits.circuits.sim_parametrico import aplica
    c = circuito
    for r, v in asig.items():
        c = aplica(c, r, v)
    return c


def percentil(ordenados: list, p: Decimal) -> Decimal:
    """Percentil tipo 7 (interpolación lineal entre estadísticos de orden)."""
    n = len(ordenados)
    h = (n - 1) * Decimal(p) / 100
    lo = int(h)
    hi = min(lo + 1, n - 1)
    return ordenados[lo] + (h - lo) * (ordenados[hi] - ordenados[lo])


def estadisticas(xs_por_var: dict, ys: list, limites=None) -> dict:
    from academic_core.domain.circuits.mathlab.probabilidad_intervalos import cuantil_tabla
    n = len(ys)
    if n < 2:
        raise EntradaInvalida("estadísticas: al menos 2 muestras")
    media = sum(ys, Decimal(0)) / n
    var = sum((y - media) ** 2 for y in ys) / (n - 1)
    sd = var.sqrt()
    orden = sorted(ys)
    out: dict = {"n": n, "media": media, "sigma": sd, "min": orden[0], "max": orden[-1]}
    for p in (1, 5, 50, 95, 99):
        out[f"p{p}"] = percentil(orden, Decimal(p))
    tq = Decimal(str(cuantil_tabla("t", 0.995, nu=n - 1)[0]))
    semi = tq * sd / Decimal(n).sqrt()
    out["ic99_media"] = (media - semi, media + semi)
    if limites:
        a, b = Decimal(str(limites[0])), Decimal(str(limites[1]))
        out["rendimiento"] = Decimal(sum(1 for y in ys if a <= y <= b)) / n
        if sd > 0:
            out["cp"] = (b - a) / (6 * sd)
            out["cpk"] = min(b - media, media - a) / (3 * sd)
    corr = {}
    for r, xs in xs_por_var.items():
        mx = sum(xs, Decimal(0)) / n
        sxy = sum((x - mx) * (y - media) for x, y in zip(xs, ys))
        sxx = sum((x - mx) ** 2 for x in xs)
        syy = sum((y - media) ** 2 for y in ys)
        corr[r] = sxy / (sxx * syy).sqrt() if sxx > 0 and syy > 0 else None
    out["correlacion"] = corr
    out["histograma"] = histograma(orden, media, sd)
    return out


def histograma(orden: list, media: Decimal, sd: Decimal) -> dict:
    n = len(orden)
    k = max(1, math.ceil(math.log2(n)) + 1)               # Sturges
    a, b = orden[0], orden[-1]
    if a == b:
        return {"bordes": [a, b], "cuentas": [n], "esperadas": None, "chi2": None, "gl": None}
    w = (b - a) / k
    bordes = [a + i * w for i in range(k)] + [b]
    cuentas = [0] * k
    for y in orden:
        cuentas[min(int((y - a) / w), k - 1)] += 1
    esperadas = None
    chi2 = None
    if sd > 0:
        nd = NormalDist(float(media), float(sd))
        esperadas = []
        for i in range(k):
            lo = -math.inf if i == 0 else float(bordes[i])
            hi = math.inf if i == k - 1 else float(bordes[i + 1])
            esperadas.append(n * (nd.cdf(hi) - nd.cdf(lo)))
        chi2 = sum((c - e) ** 2 / e for c, e in zip(cuentas, esperadas) if e > 0)
    return {"bordes": bordes, "cuentas": cuentas, "esperadas": esperadas, "chi2": chi2,
            "gl": k - 3 if k > 3 else None,
            "nota": "ajuste normal con la media y σ de la muestra; χ² describe la "
                    "discrepancia, no es un contraste formal"}


def monte_carlo(circuito: Circuit, vars_: dict, medida, n: int = 200, semilla: int = 7,
                lhs: bool = False, limites=None) -> dict:
    from academic_core.domain.circuits.circuits import sim_control as SC
    filas = plan(vars_, n, semilla, lhs)
    ys: list = []
    clave = None
    if SC.hay_control() and getattr(medida, "clave", None) is not None:
        # §8.1/§8.2: salidas tras cada muestra, para parciales y para reanudar;
        # solo con una medida de clave estable (si no, no se sabe si casa)
        from academic_core.domain.circuits.mna.analysis import circuit_digest
        clave = SC.huella("MC", circuit_digest(circuito), repr(sorted(vars_.items(), key=str)),
                          n, semilla, lhs, medida.clave)
        previo = SC.recupera(clave)
        if previo is not None:
            ys = list(previo.salidas[:previo.n])
    for i, asig in enumerate(filas):
        if i < len(ys):
            continue
        SC.punto("MC: muestra", i, n)
        ys.append(medida(_con(circuito, asig)))
        if clave is not None:
            SC.guarda(clave, SC.EstadoMC(len(ys), n, ys))
    xs = {r: [asig[r] for asig in filas] for r in vars_}
    est = estadisticas(xs, ys, limites)
    est["muestreo"] = "hipercubo latino" if lhs else "Monte Carlo simple"
    est["semilla"] = semilla
    est["muestras"] = filas
    est["salidas"] = ys
    return est


# ------------------------------------------- sensibilidades, GUM y WCA ----

def _nominal_y_semiancho(d: dict) -> tuple:
    """(nominal, semiancho a, incertidumbre típica u) de una variable."""
    tipo = d.get("tipo", "normal")
    if tipo == "uniforme":
        a, b = Decimal(str(d["min"])), Decimal(str(d["max"]))
        return (a + b) / 2, (b - a) / 2, (b - a) / 2 / Decimal(3).sqrt()
    if tipo == "triangular":
        a, c, b = (Decimal(str(d[k])) for k in ("min", "moda", "max"))
        if c != (a + b) / 2:
            raise EntradaInvalida("GUM/WCA: triangular simétrica (moda en el centro)")
        return c, (b - a) / 2, (b - a) / 2 / Decimal(6).sqrt()
    if tipo == "normal":
        nom = Decimal(str(d.get("media", d.get("nominal"))))
        sd = Decimal(str(d["dev"])) if "dev" in d else nom * Decimal(str(d["tol"])) / 3
        return nom, 3 * sd, sd
    if tipo in ("lognormal", "discreta"):
        nom = Decimal(str(d["nominal"]))
        a = nom * Decimal(str(d["tol"]))
        u = a / 3 if tipo == "lognormal" else a / Decimal(3).sqrt()
        return nom, a, u
    if tipo == "lotdev":
        nom = Decimal(str(d["nominal"]))
        a = nom * (Decimal(str(d["lot"])) + Decimal(str(d["dev"])))
        return nom, a, None          # correlacionadas: la u independiente no aplica
    raise EntradaInvalida(f"ley {tipo!r}")


def sensibilidades(circuito: Circuit, nominales: dict, medida, rel=Decimal("1e-6")) -> dict:
    y0 = medida(_con(circuito, nominales))
    out = {}
    for r, p in nominales.items():
        h = abs(p) * rel
        yp = medida(_con(circuito, {**nominales, r: p + h}))
        ym = medida(_con(circuito, {**nominales, r: p - h}))
        out[r] = (yp - ym) / (2 * h)
    return y0, out


def compara(circuito: Circuit, vars_: dict, medida, n: int = 1000, semilla: int = 7,
            lhs: bool = False, limites=None) -> dict:
    """La tabla de §8.7.4: MC frente a WCA frente a GUM."""
    if any(d.get("tipo") == "lotdev" for d in vars_.values()):
        raise EntradaInvalida("la tabla GUM/WCA es para variables independientes "
                              "(LOT/DEV correlaciona: use MC)")
    info = {r: _nominal_y_semiancho(d) for r, d in vars_.items()}
    nominales = {r: v[0] for r, v in info.items()}
    y0, S = sensibilidades(circuito, nominales, medida)
    contrib = {r: abs(S[r]) * info[r][1] for r in vars_}
    total = sum(contrib.values()) or Decimal(1)
    u_y = sum((S[r] * info[r][2]) ** 2 for r in vars_).sqrt()
    # WCA por sensibilidad con signo: esquina evaluada
    alto = {r: nominales[r] + (info[r][1] if S[r] > 0 else -info[r][1]) for r in vars_}
    bajo = {r: nominales[r] - (info[r][1] if S[r] > 0 else -info[r][1]) for r in vars_}
    wca = {"y_max": medida(_con(circuito, alto)), "y_min": medida(_con(circuito, bajo)),
           "lineal": (y0 - sum(contrib.values()), y0 + sum(contrib.values())),
           "domina": max(contrib, key=lambda r: contrib[r]),
           "cuota": {r: contrib[r] / total for r in vars_}}
    if len(vars_) <= MAX_EXHAUSTIVO:
        refs = list(vars_)
        from academic_core.domain.circuits.circuits.sim_control import punto
        ys = []
        for k, bits in enumerate(product((0, 1), repeat=len(refs))):
            punto("WCA: esquina", k, 2 ** len(refs))
            ys.append(medida(_con(circuito, {r: nominales[r] + (1 if s else -1) * info[r][1]
                                             for r, s in zip(refs, bits)})))
        wca["exhaustivo"] = (min(ys), max(ys))
        wca["coincide_con_exhaustivo"] = (min(ys) == wca["y_min"] and max(ys) == wca["y_max"])
    mc = monte_carlo(circuito, vars_, medida, n, semilla, lhs, limites)
    orden = sorted(mc["salidas"])
    filas = [
        {"metodo": "WCA (sensibilidad con signo)", "centro": y0,
         "intervalo": (wca["y_min"], wca["y_max"]), "tipo": "cota garantizada si la "
         "salida es monótona en cada parámetro (lo comprueba el exhaustivo)"},
        {"metodo": "GUM (1.er orden)", "centro": y0, "u": u_y,
         "intervalo": (y0 - 2 * u_y, y0 + 2 * u_y), "tipo": "U = 2·u (≈ 95 % si normal)"},
        {"metodo": f"MC ({mc['muestreo']}, n = {n})", "centro": mc["media"], "u": mc["sigma"],
         "intervalo": (percentil(orden, Decimal("2.5")), percentil(orden, Decimal("97.5"))),
         "tipo": "percentiles 2,5–97,5"},
    ]
    return {"y_nominal": y0, "sensibilidades": S, "gum_u": u_y, "wca": wca, "mc": mc,
            "tabla": filas}


__all__ = ["LEYES", "muestras_uniformes", "serie_e", "plan", "medida_nudo", "estadisticas",
           "histograma", "monte_carlo", "sensibilidades", "compara", "percentil"]
