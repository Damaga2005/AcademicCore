# SPDX-License-Identifier: MIT
"""ML-9 (§4.6, tipos 4, 5 y 11 de §15.1): estadística.

- **Descriptiva** exacta con fracciones: media, mediana, moda, cuartiles (método
  declarado), varianza con ``n`` y con ``n − 1`` (las dos, convención declarada,
  §15.2 punto 5), atípicos por ``1,5·RIC`` y los datos del histograma y del
  diagrama de caja.
- **Intervalos de confianza**: media (z con σ conocida, t con σ estimada: la
  elección se justifica), varianza (χ²), proporción, diferencias y **tamaño de
  muestra**. Segundo camino: el cuantil se comprueba con la F por cuadratura y el
  **método** se contrasta con su cobertura en una simulación sembrada.
- **Contrastes** z, t, χ² (varianza, bondad de ajuste, independencia), con
  p-valor por la función especial y por cuadratura.
- **Regresión** por mínimos cuadrados exacta: ``Xᵀe = 0`` comprobado en ℚ.
- **Estimadores** por momentos y máxima verosimilitud de las familias del curso
  (forma cerrada) y de una densidad con parámetro (numérico, declarado), con la
  log-verosimilitud dibujada y su máximo buscado por otro camino (sección áurea).

Spec: MATH_LAB ML-9 (`docs/labs/MATH_LAB.md`).
Incluye: Definiciones públicas: Descriptiva, descriptiva, Intervalo, intervalo, Contraste, contraste, Regresion, regresion, Estimadores, estimadores, comparar_ecm_asintotico.
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass, field
from fractions import Fraction

from academic_core.domain.circuits.mathlab import contraste_de_grupos
from academic_core.domain.circuits.mathlab import mvexpr_evaluacion_especiales
from academic_core.domain.circuits.mathlab import mvexpr_parser
from academic_core.domain.circuits.mathlab import probabilidad_base
from academic_core.domain.circuits.mathlab import probabilidad_distribuciones
from academic_core.domain.circuits.mathlab import probabilidad_intervalos
from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.errors import UnsupportedError, ValidationError


def _error(codigo: str, mensaje: str) -> ValidationError:
    return ValidationError(f"{codigo}: {mensaje}")


def _no(mensaje: str) -> UnsupportedError:
    return UnsupportedError(f"UNSUPPORTED: {mensaje}")


def _datos(xs) -> list[Fraction]:
    if xs is None:
        raise _error("BAD_INPUT", "no hay datos")
    if isinstance(xs, str):
        xs = [t for t in xs.replace(";", " ").replace("\n", " ").split() if t]
    datos = [probabilidad_base.fraccion(v, "un dato") for v in xs]
    if not datos:
        raise _error("BAD_INPUT", "no hay datos")
    return datos


def _f(v) -> float:
    return float(v)


def _num(v: Fraction | float) -> str:
    if isinstance(v, Fraction):
        if v.denominator == 1:
            return str(v.numerator)
        return f"{v} ≈ {float(v):.6g}"
    return f"{v:.6g}"


# ---------------------------------------------------------------------------
# descriptiva
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class SesgoECM:
    esperanza: Fraction
    parametro: Fraction
    varianza: Fraction
    sesgo: Fraction
    ecm: Fraction
    insesgado: bool
    traza: Trace


def sesgo_y_ecm(esperanza, parametro, varianza) -> SesgoECM:
    """Calcula exactamente en ℚ el sesgo ``B(θ̂) = E[θ̂] − θ`` y el error cuadrático medio ``ECM = Var(θ̂) + B²``."""
    e_val = probabilidad_base.fraccion(esperanza, "esperanza")
    theta = probabilidad_base.fraccion(parametro, "parámetro")
    var = probabilidad_base.fraccion(varianza, "varianza")
    if var < 0:
        raise _error("BAD_INPUT", "la varianza de un estimador no puede ser negativa")
    sesgo = e_val - theta
    ecm = var + sesgo * sesgo
    traza = Trace()
    traza.regla("est.sesgo", f"B(θ̂) = E[θ̂] − θ = {_num(e_val)} − {_num(theta)} = {_num(sesgo)}")
    traza.regla("est.insesgadez", "Insesgado (B = 0)" if sesgo == 0 else f"Sesgado (B = {_num(sesgo)})")
    traza.regla("est.ecm", f"ECM(θ̂) = Var(θ̂) + B(θ̂)² = {_num(var)} + ({_num(sesgo)})² = {_num(ecm)}")
    return SesgoECM(
        esperanza=e_val,
        parametro=theta,
        varianza=var,
        sesgo=sesgo,
        ecm=ecm,
        insesgado=(sesgo == 0),
        traza=traza,
    )


@dataclass(frozen=True)
class Descriptiva:
    n: int
    media: Fraction
    mediana: Fraction
    modas: tuple[Fraction, ...]
    q1: Fraction
    q3: Fraction
    var_n: Fraction
    var_n1: Fraction | None
    minimo: Fraction
    maximo: Fraction
    atipicos: tuple[Fraction, ...]
    bigotes: tuple[Fraction, Fraction]
    histograma: tuple[tuple[float, float, int], ...]

    @property
    def ric(self) -> Fraction:
        return self.q3 - self.q1

    def texto(self) -> str:
        partes = [f"n = {self.n}", f"x̄ = {_num(self.media)}", f"mediana = {_num(self.mediana)}",
                  "moda = " + (", ".join(_num(m) for m in self.modas) if self.modas else "no hay"),
                  f"Q1 = {_num(self.q1)}, Q3 = {_num(self.q3)}, RIC = {_num(self.ric)}",
                  f"varianza con n: {_num(self.var_n)} (σ = {math.sqrt(self.var_n):.6g})"]
        if self.var_n1 is not None:
            partes.append(f"cuasivarianza con n − 1: {_num(self.var_n1)} "
                          f"(s = {math.sqrt(self.var_n1):.6g})")
        if self.atipicos:
            partes.append("atípicos: " + ", ".join(_num(a) for a in self.atipicos))
        return "; ".join(partes)


def _cuantil_tipo7(orden: list[Fraction], p: Fraction) -> Fraction:
    """Interpolación lineal entre estadísticos de orden en ``h = (n − 1)·p`` (la de R
    por defecto y la de las hojas de cálculo)."""
    n = len(orden)
    h = (n - 1) * p
    i = int(h)
    frac = h - i
    if i + 1 >= n:
        return orden[-1]
    return orden[i] + frac * (orden[i + 1] - orden[i])


def descriptiva(xs, trace: Trace | None = None) -> Descriptiva:
    trace = trace if trace is not None else Trace()
    datos = _datos(xs)
    n = len(datos)
    orden = sorted(datos)
    media = sum(datos, Fraction(0)) / n
    trace.regla("desc.media", f"x̄ = Σxᵢ/n = {sum(datos, Fraction(0))}/{n} = {_num(media)}")
    mediana = orden[n // 2] if n % 2 else (orden[n // 2 - 1] + orden[n // 2]) / 2
    trace.regla("desc.mediana", f"mediana = {_num(mediana)}",
                why="dato central de los ordenados (media de los dos centrales si n es par)")
    cuenta: dict[Fraction, int] = {}
    for x in datos:
        cuenta[x] = cuenta.get(x, 0) + 1
    maxc = max(cuenta.values())
    modas = tuple(sorted(x for x, c in cuenta.items() if c == maxc)) if maxc > 1 else ()
    q1 = _cuantil_tipo7(orden, Fraction(1, 4))
    q3 = _cuantil_tipo7(orden, Fraction(3, 4))
    trace.convencion("desc.cuartiles", "cuartiles por interpolación lineal en h = (n − 1)·p "
                                       "(tipo 7: R, hojas de cálculo); otros libros usan la "
                                       "posición (n + 1)·p y dan valores algo distintos")
    trace.regla("desc.cuartiles", f"Q1 = {_num(q1)}, Q3 = {_num(q3)}")
    sc = sum(((x - media) ** 2 for x in datos), Fraction(0))
    var_n = sc / n
    var_n1 = sc / (n - 1) if n > 1 else None
    trace.convencion("desc.varianza", "se dan las dos: con n (varianza de los datos) y con "
                                      "n − 1 (cuasivarianza, estimador insesgado)")
    trace.regla("desc.varianza", f"Σ(xᵢ − x̄)² = {_num(sc)}; /n = {_num(var_n)}"
                + (f"; /(n − 1) = {_num(var_n1)}" if var_n1 is not None else ""))
    # segundo camino: identidad Σx² − n·x̄² (exacta) y mediana por recuento
    sc2 = sum((x * x for x in datos), Fraction(0)) - n * media * media
    if sc2 != sc:
        raise _error("DISCREPANT", "Σ(x − x̄)² ≠ Σx² − n·x̄²")
    menores = sum(1 for x in datos if x < mediana)
    mayores = sum(1 for x in datos if x > mediana)
    if menores > n // 2 or mayores > n // 2:
        raise _error("DISCREPANT", "la mediana no deja la mitad a cada lado")
    trace.verificacion("desc.identidad", "Σ(xᵢ − x̄)² = Σxᵢ² − n·x̄² (exacto) y la mediana deja "
                                         f"{menores} datos por debajo y {mayores} por encima")
    ric = q3 - q1
    lo_b, hi_b = q1 - Fraction(3, 2) * ric, q3 + Fraction(3, 2) * ric
    atip = tuple(x for x in orden if x < lo_b or x > hi_b)
    dentro = [x for x in orden if lo_b <= x <= hi_b]
    bigotes = (dentro[0], dentro[-1]) if dentro else (orden[0], orden[-1])
    k = max(1, math.ceil(math.log2(n) + 1))
    trace.convencion("desc.histograma", f"{k} clases por la regla de Sturges, ⌈log₂ n + 1⌉")
    a, b = float(orden[0]), float(orden[-1])
    ancho = (b - a) / k if b > a else 1.0
    clases = []
    for i in range(k):
        lo, hi = a + i * ancho, a + (i + 1) * ancho
        c = sum(1 for x in datos if (lo <= float(x) < hi) or (i == k - 1 and float(x) == hi))
        clases.append((lo, hi, c))
    return Descriptiva(n, media, mediana, modas, q1, q3, var_n, var_n1, orden[0], orden[-1],
                       atip, bigotes, tuple(clases))


# ---------------------------------------------------------------------------
# intervalos de confianza
# ---------------------------------------------------------------------------


@dataclass
class Intervalo:
    tipo: str
    estimacion: float
    lo: float
    hi: float
    nivel: Fraction
    cuantiles: dict
    formula: str
    exacto: str = ""
    cobertura: probabilidad_intervalos.Simulacion | None = None
    extra: dict = field(default_factory=dict)

    def texto(self) -> str:
        return (f"IC al {float(self.nivel) * 100:g} % para {self.tipo}: "
                f"[{self.lo:.6g}, {self.hi:.6g}]" + (f" = {self.exacto}" if self.exacto else ""))


def _resumen(e: dict, trace: Trace) -> tuple[int, Fraction, Fraction | None]:
    """``(n, x̄, s²)`` de los datos o del resumen dado (``n``, ``media``, ``s`` o ``s2``)."""
    if e.get("datos") is not None:
        d = descriptiva(e["datos"], Trace())
        trace.regla("ic.resumen", f"de los datos: n = {d.n}, x̄ = {_num(d.media)}, "
                                  f"s² (n − 1) = {_num(d.var_n1) if d.var_n1 is not None else '—'}")
        return d.n, d.media, d.var_n1
    n = int(probabilidad_base.fraccion(e["n"], "n"))
    media = probabilidad_base.fraccion(e.get("media", e.get("x")), "la media")
    s2 = None
    if e.get("s2") is not None:
        s2 = probabilidad_base.fraccion(e["s2"], "s²")
    elif e.get("s") is not None:
        s2 = probabilidad_base.fraccion(e["s"], "s") ** 2
    return n, media, s2


def _z(alfa_medio: float) -> float:
    return probabilidad_base.Phi_inv(1 - alfa_medio)


def _comprueba_cuantil(ley: str, q: float, p: float, trace: Trace, **gl) -> None:
    d = probabilidad_distribuciones.distribucion(ley, gl)
    Fq = probabilidad_intervalos.F_por_cuadratura(d, q)
    if abs(Fq - p) > 1e-7:
        raise _error("DISCREPANT", f"F({q}) por cuadratura = {Fq} y no {p}")
    trace.verificacion("ic.cuantil", f"{d.titulo()}: F({q:.6g}) = {Fq:.10f} por cuadratura de "
                                     f"la densidad (se buscaba {p})")


def intervalo(e: dict, trace: Trace | None = None, semilla: int = 20261007) -> Intervalo:
    """``e["parametro"]`` ∈ media, varianza, proporcion, dif_medias, dif_proporciones,
    tamano_media, tamano_proporcion; ``e["nivel"]`` (0,95 por defecto)."""
    trace = trace if trace is not None else Trace()
    nivel = probabilidad_base.fraccion(e.get("nivel", "0.95"), "el nivel de confianza")
    if not 0 < nivel < 1:
        raise _error("BAD_INPUT", "el nivel tiene que estar entre 0 y 1")
    alfa = 1 - nivel
    par = str(e.get("parametro", "media")).lower()
    trace.convencion("ic.nivel", f"nivel 1 − α = {nivel}: α = {alfa}, α/2 = {alfa / 2}")
    if par == "media":
        return _ic_media(e, nivel, trace, semilla)
    if par == "varianza":
        return _ic_varianza(e, nivel, trace, semilla)
    if par == "proporcion":
        return _ic_proporcion(e, nivel, trace, semilla)
    if par == "dif_medias":
        return _ic_dif_medias(e, nivel, trace)
    if par == "dif_proporciones":
        return _ic_dif_prop(e, nivel, trace)
    if par in ("cociente_varianzas", "razon_varianzas", "f_varianzas"):
        return _ic_cociente_varianzas(e, nivel, trace)
    if par == "poisson":
        return _ic_poisson(e, nivel, trace, semilla)
    if par in ("tamano_media", "tamano_proporcion"):
        return _tamano(e, par, nivel, trace)
    raise _error("BAD_INPUT", f"parámetro «{par}» no reconocido")


def _ic_media(e, nivel, trace, semilla) -> Intervalo:
    n, media, s2 = _resumen(e, trace)
    a2 = float(1 - nivel) / 2
    sigma = e.get("sigma")
    if sigma is not None:
        sig = probabilidad_base.fraccion(sigma, "σ")
        q = _z(a2)
        trace.metodo("ic.eleccion", f"σ = {sig} conocida → z",
                     why="con σ conocida, (X̄ − μ)/(σ/√n) es N(0, 1) exacta (población normal) o "
                         "aproximada (TCL); no hay nada que estimar en el denominador",
                     alternatives=(("t de Student", "solo cuando σ se sustituye por s"),))
        _comprueba_cuantil("normal", q, 1 - a2, trace)
        ancho = q * float(sig) / math.sqrt(n)
        formula = f"x̄ ± z_(α/2)·σ/√n = {_num(media)} ± {q:.6g}·{sig}/√{n}"
        sim = _cobertura(lambda g: _cubre_z(g, n, float(sig), q), nivel, semilla)
        cuant = {"z": q}
    else:
        if s2 is None:
            raise _error("BAD_INPUT", "falta σ (conocida) o s / los datos")
        if n < 2:
            raise _error("BAD_INPUT", "con un dato no se puede estimar la varianza")
        q = probabilidad_distribuciones.distribucion("t", {"nu": n - 1}).cuantil(1 - a2)
        trace.metodo("ic.eleccion", f"σ desconocida → t de Student con ν = n − 1 = {n - 1}",
                     why="al sustituir σ por s, (X̄ − μ)/(s/√n) sigue una t de Student con n − 1 "
                         "grados de libertad si la población es normal; con n grande se parece "
                         "a z, pero t es la correcta",
                     alternatives=(("z", f"subestima el ancho con n = {n}" if n < 30 else
                                    "aproximación aceptable con n ≥ 30, pero t sigue siendo "
                                    "la exacta"),))
        trace.hipotesis("ic.normalidad", "población normal (o n grande, por el TCL)", "se asume")
        _comprueba_cuantil("t", q, 1 - a2, trace, nu=n - 1)
        ancho = q * math.sqrt(float(s2)) / math.sqrt(n)
        formula = f"x̄ ± t_(n−1, α/2)·s/√n = {_num(media)} ± {q:.6g}·{math.sqrt(float(s2)):.6g}/√{n}"
        sim = _cobertura(lambda g: _cubre_t(g, n, q), nivel, semilla) if n <= 400 else None
        cuant = {"t": q, "ν": n - 1}
    trace.regla("ic.media", formula + f" = [{float(media) - ancho:.6g}, {float(media) + ancho:.6g}]")
    I = Intervalo("la media μ", float(media), float(media) - ancho, float(media) + ancho, nivel,
                  cuant, formula, cobertura=sim)
    I.extra["tabla"] = {k: probabilidad_intervalos.redondeo_tabla(v, 3) for k, v in cuant.items() if k != "ν"}
    return I


def _cubre_z(g, n, sigma, q) -> float:
    m = sum(sigma * probabilidad_distribuciones.normal_std(g) for _ in range(n)) / n
    return 1.0 if abs(m) <= q * sigma / math.sqrt(n) else 0.0


def _cubre_t(g, n, q) -> float:
    xs = [probabilidad_distribuciones.normal_std(g) for _ in range(n)]
    m = sum(xs) / n
    s = math.sqrt(sum((x - m) ** 2 for x in xs) / (n - 1))
    return 1.0 if abs(m) <= q * s / math.sqrt(n) else 0.0


def _cobertura(experimento, nivel, semilla, repeticiones: int = 3000) -> probabilidad_intervalos.Simulacion | None:
    sim = probabilidad_intervalos.simula(experimento, repeticiones, semilla)
    if not sim.dentro(float(nivel), 5):
        raise _error("DISCREPANT", f"la cobertura simulada del método es {sim.texto()}, no "
                                   f"{float(nivel)}")
    return sim


def _ic_varianza(e, nivel, trace, semilla) -> Intervalo:
    n, media, s2 = _resumen(e, trace)
    if s2 is None or n < 2:
        raise _error("BAD_INPUT", "hacen falta s² (o los datos) y n ≥ 2")
    a2 = float(1 - nivel) / 2
    chi = probabilidad_distribuciones.distribucion("chi2", {"k": n - 1})
    qa, qb = chi.cuantil(a2), chi.cuantil(1 - a2)
    trace.metodo("ic.varianza", f"(n − 1)s²/σ² ~ χ²_{n - 1}",
                 why="con población normal, la cuasivarianza escalada sigue una χ²; el intervalo "
                     "no es simétrico porque la χ² no lo es")
    trace.hipotesis("ic.normalidad", "población normal (aquí el TCL no basta)", "se asume")
    _comprueba_cuantil("chi2", qa, a2, trace, k=n - 1)
    _comprueba_cuantil("chi2", qb, 1 - a2, trace, k=n - 1)
    lo, hi = (n - 1) * float(s2) / qb, (n - 1) * float(s2) / qa
    formula = f"[(n−1)s²/χ²_(1−α/2), (n−1)s²/χ²_(α/2)] con χ² = {qb:.6g} y {qa:.6g}"
    trace.regla("ic.varianza_res", formula + f" = [{lo:.6g}, {hi:.6g}]")

    def cubre(g):
        xs = [probabilidad_distribuciones.normal_std(g) for _ in range(n)]
        m = sum(xs) / n
        s = sum((x - m) ** 2 for x in xs) / (n - 1)
        return 1.0 if (n - 1) * s / qb <= 1 <= (n - 1) * s / qa else 0.0
    sim = _cobertura(cubre, nivel, semilla) if n <= 400 else None
    I = Intervalo("la varianza σ²", float(s2), lo, hi, nivel, {"χ²_inf": qa, "χ²_sup": qb},
                  formula, cobertura=sim)
    I.extra["desviación típica"] = (math.sqrt(lo), math.sqrt(hi))
    return I


def _ic_proporcion(e, nivel, trace, semilla) -> Intervalo:
    n = int(probabilidad_base.fraccion(e["n"], "n"))
    if e.get("exitos") is not None:
        x = int(probabilidad_base.fraccion(e["exitos"], "los éxitos"))
        p = Fraction(x, n)
    else:
        p = probabilidad_base.fraccion(e["p"], "p̂")
    a2 = float(1 - nivel) / 2
    q = _z(a2)
    _comprueba_cuantil("normal", q, 1 - a2, trace)
    se = math.sqrt(float(p * (1 - p)) / n)
    trace.metodo("ic.proporcion", "p̂ ± z·√(p̂(1 − p̂)/n) (Wald, aproximación normal)",
                 why="por el TCL, p̂ es aproximadamente normal con varianza p(1 − p)/n")
    cumple = n * p >= 5 and n * (1 - p) >= 5
    trace.hipotesis("ic.np5", f"n·p̂ = {_num(n * p)} ≥ 5 y n·(1 − p̂) = {_num(n * (1 - p))} ≥ 5",
                    "se cumple" if cumple else "NO se cumple: la aproximación es pobre")
    lo, hi = float(p) - q * se, float(p) + q * se
    # Wilson como contraste (mejor cobertura con n pequeño)
    z2 = q * q
    centro = (float(p) + z2 / (2 * n)) / (1 + z2 / n)
    semi = q * math.sqrt(float(p * (1 - p)) / n + z2 / (4 * n * n)) / (1 + z2 / n)
    trace.regla("ic.proporcion_res", f"[{lo:.6g}, {hi:.6g}]; Wilson (contraste): "
                                     f"[{centro - semi:.6g}, {centro + semi:.6g}]")
    I = Intervalo("la proporción p", float(p), lo, hi, nivel, {"z": q},
                  f"p̂ ± z·√(p̂(1−p̂)/n) con p̂ = {p}")
    I.extra["wilson"] = (centro - semi, centro + semi)
    I.extra["condicion"] = cumple
    return I


def _ic_dif_medias(e, nivel, trace) -> Intervalo:
    g1, g2 = e["grupo1"], e["grupo2"]
    t1, t2 = Trace(), Trace()
    n1, m1, s1 = _resumen(g1, t1)
    n2, m2, s2 = _resumen(g2, t2)
    a2 = float(1 - nivel) / 2
    dif = float(m1 - m2)
    if g1.get("sigma") is not None and g2.get("sigma") is not None:
        v = float(probabilidad_base.fraccion(g1["sigma"], "σ1")) ** 2 / n1 + float(probabilidad_base.fraccion(g2["sigma"], "σ2")) ** 2 / n2
        q = _z(a2)
        trace.metodo("ic.dif_z", "σ₁ y σ₂ conocidas → z", why="la diferencia de medias normales "
                                                            "es normal con varianza σ₁²/n₁ + σ₂²/n₂")
        cuant = {"z": q}
    elif e.get("varianzas_iguales", True):
        sp2 = ((n1 - 1) * float(s1) + (n2 - 1) * float(s2)) / (n1 + n2 - 2)
        v = sp2 * (1 / n1 + 1 / n2)
        q = probabilidad_distribuciones.distribucion("t", {"nu": n1 + n2 - 2}).cuantil(1 - a2)
        trace.metodo("ic.dif_t", f"varianzas iguales → t con ν = n₁ + n₂ − 2 = {n1 + n2 - 2} y "
                                 f"s_p² = {sp2:.6g}",
                     why="la varianza común se estima ponderando las dos cuasivarianzas")
        trace.hipotesis("ic.igualdad", "σ₁² = σ₂² (declarado)", "se asume")
        _comprueba_cuantil("t", q, 1 - a2, trace, nu=n1 + n2 - 2)
        cuant = {"t": q, "ν": n1 + n2 - 2}
    else:
        a, b = float(s1) / n1, float(s2) / n2
        nu = (a + b) ** 2 / (a * a / (n1 - 1) + b * b / (n2 - 1))
        v = a + b
        q = probabilidad_distribuciones.distribucion("t", {"nu": Fraction(nu).limit_denominator(10 ** 6)}).cuantil(1 - a2)
        trace.metodo("ic.dif_welch", f"varianzas distintas → Welch, ν ≈ {nu:.4g}",
                     why="Welch-Satterthwaite aproxima los grados de libertad")
        cuant = {"t": q, "ν": nu}
    ancho = q * math.sqrt(v)
    trace.regla("ic.dif_medias", f"(x̄₁ − x̄₂) ± q·√V = {dif:.6g} ± {ancho:.6g}")
    return Intervalo("μ₁ − μ₂", dif, dif - ancho, dif + ancho, nivel, cuant,
                     "(x̄₁ − x̄₂) ± q·√V")


def _ic_dif_prop(e, nivel, trace) -> Intervalo:
    def lee(g):
        n = int(probabilidad_base.fraccion(g["n"], "n"))
        p = Fraction(int(probabilidad_base.fraccion(g["exitos"], "éxitos")), n) if g.get("exitos") is not None \
            else probabilidad_base.fraccion(g["p"], "p")
        return n, p
    n1, p1 = lee(e["grupo1"])
    n2, p2 = lee(e["grupo2"])
    a2 = float(1 - nivel) / 2
    q = _z(a2)
    se = math.sqrt(float(p1 * (1 - p1)) / n1 + float(p2 * (1 - p2)) / n2)
    dif = float(p1 - p2)
    trace.metodo("ic.dif_prop", "(p̂₁ − p̂₂) ± z·√(p̂₁q̂₁/n₁ + p̂₂q̂₂/n₂)",
                 why="dos proporciones independientes, aproximación normal")
    trace.regla("ic.dif_prop_res", f"{dif:.6g} ± {q * se:.6g}")
    return Intervalo("p₁ − p₂", dif, dif - q * se, dif + q * se, nivel, {"z": q},
                     "(p̂₁ − p̂₂) ± z·SE")


def _tamano(e, par, nivel, trace) -> Intervalo:
    a2 = float(1 - nivel) / 2
    q = _z(a2)
    E = probabilidad_base.fraccion(e["error"], "el error máximo E")
    if par == "tamano_media":
        sigma = probabilidad_base.fraccion(e["sigma"], "σ")
        bruto = (q * float(sigma) / float(E)) ** 2
        formula = f"n ≥ (z·σ/E)² = ({q:.6g}·{sigma}/{E})² = {bruto:.6g}"
    else:
        p = probabilidad_base.fraccion(e.get("p", "0.5"), "p")
        if e.get("p") is None:
            trace.convencion("ic.p_conservador", "sin estimación previa se toma p = 1/2, que "
                                                 "maximiza p(1 − p) (el caso peor)")
        bruto = q * q * float(p * (1 - p)) / float(E) ** 2
        formula = f"n ≥ z²·p(1 − p)/E² = {bruto:.6g}"
    n = math.ceil(bruto - 1e-9)
    trace.regla("ic.tamano", formula + f" → n = {n}",
                why="se despeja n del semiancho del intervalo y se redondea HACIA ARRIBA")
    # segundo camino: con n el semiancho es ≤ E y con n − 1 ya no
    def semi(m):
        if par == "tamano_media":
            return q * float(sigma) / math.sqrt(m)
        return q * math.sqrt(float(p * (1 - p)) / m)
    if semi(n) > float(E) + 1e-12 or (n > 1 and semi(n - 1) <= float(E) - 1e-12):
        raise _error("DISCREPANT", "el tamaño no es el mínimo")
    trace.verificacion("ic.tamano_min", f"con n = {n} el semiancho es {semi(n):.6g} ≤ {E}; con "
                                        f"n − 1 sería {semi(n - 1) if n > 1 else math.inf:.6g}")
    return Intervalo("el tamaño de muestra", n, n, n, nivel, {"z": q}, formula, exacto=str(n))


def _ic_cociente_varianzas(e: dict, nivel: Fraction, trace: Trace) -> Intervalo:
    def _extrae_s2_n(g: dict, nombre: str) -> tuple[int, Fraction]:
        if "datos" in g:
            d = descriptiva(g["datos"])
            if d.var_n1 is None:
                raise _error("BAD_INPUT", f"{nombre}: n ≥ 2 requerido")
            return d.n, d.var_n1
        n = int(probabilidad_base.fraccion(g["n"], f"n de {nombre}"))
        if g.get("s2") is not None:
            s2 = probabilidad_base.fraccion(g["s2"], f"s² de {nombre}")
        elif g.get("s") is not None:
            s2 = probabilidad_base.fraccion(g["s"], f"s de {nombre}") ** 2
        else:
            raise _error("BAD_INPUT", f"{nombre}: hace falta s² o s")
        return n, s2

    g1, g2 = e["grupo1"], e["grupo2"]
    n1, s1 = _extrae_s2_n(g1, "grupo1")
    n2, s2 = _extrae_s2_n(g2, "grupo2")
    if n1 < 2 or n2 < 2:
        raise _error("BAD_INPUT", "hacen falta tamaños de muestra n1 ≥ 2, n2 ≥ 2")
    d1, d2 = n1 - 1, n2 - 1
    a2 = float(1 - nivel) / 2
    f_dist = probabilidad_distribuciones.distribucion("f", {"d1": d1, "d2": d2})
    q_inf = f_dist.cuantil(a2)
    q_sup = f_dist.cuantil(1 - a2)
    trace.metodo("ic.cociente_varianzas", f"(s₁²/σ₁²)/(s₂²/σ₂²) ~ F({d1}, {d2})",
                 why="bajo normalidad de ambas poblaciones independientes, el cociente de cuasivarianzas "
                     "escaladas sigue una distribución F de Fisher-Snedecor con d1=n1-1 y d2=n2-1 g.l.")
    trace.hipotesis("ic.normalidad_e_independencia", "poblaciones normales e independientes", "se asume")
    _comprueba_cuantil("f", q_sup, 1 - a2, trace, d1=d1, d2=d2)
    ratio = float(s1) / float(s2)
    lo = ratio / q_sup
    hi = ratio / q_inf
    formula = f"[(s₁²/s₂²)/F_(1−α/2), (s₁²/s₂²)/F_(α/2)] con F = {q_sup:.6g} y {q_inf:.6g}"
    trace.regla("ic.cociente_var_res", f"{formula} = [{lo:.6g}, {hi:.6g}]")
    I = Intervalo("σ₁² / σ₂²", ratio, lo, hi, nivel, {"F_inf": q_inf, "F_sup": q_sup, "d1": d1, "d2": d2}, formula)
    I.extra["σ₁/σ₂"] = (math.sqrt(lo), math.sqrt(hi))
    return I


def _ic_poisson(e: dict, nivel: Fraction, trace: Trace, semilla: int = 20261007) -> Intervalo:
    if "n" in e and ("k" in e or "total" in e):
        n = int(probabilidad_base.fraccion(e["n"], "n"))
        k = int(probabilidad_base.fraccion(e.get("k", e.get("total")), "total de eventos"))
        lam = Fraction(k, n)
    elif "lambda" in e:
        lam = probabilidad_base.fraccion(e["lambda"], "λ")
        n = int(probabilidad_base.fraccion(e.get("n", 1), "n"))
    elif "media" in e:
        lam = probabilidad_base.fraccion(e["media"], "media")
        n = int(probabilidad_base.fraccion(e.get("n", 1), "n"))
    else:
        n, lam, _ = _resumen(e, trace)
    if n <= 0 or lam < 0:
        raise _error("BAD_INPUT", "n ≥ 1 y λ ≥ 0")
    a2 = float(1 - nivel) / 2
    q = _z(a2)
    _comprueba_cuantil("normal", q, 1 - a2, trace)
    se = math.sqrt(float(lam) / n)
    ancho = q * se
    lam_f = float(lam)
    lo, hi = max(0.0, lam_f - ancho), lam_f + ancho
    trace.metodo("ic.poisson_tcl", "λ̂ ± z_(α/2)·√(λ̂/n) (aproximación por el TCL)",
                 why="por el Teorema Central del Límite (TCL), la media muestral de conteos de Poisson converge "
                     "a una normal con media λ y varianza λ/n")
    cumple = n * lam_f >= 10
    trace.hipotesis("ic.poisson_condicion", f"n·λ̂ = {n * lam_f:.4g} (≥ 10 para TCL en Poisson)",
                    "se cumple" if cumple else "NO se cumple: aproximación pobre")
    formula = f"λ̂ ± z·√(λ̂/n) = {lam_f:.6g} ± {ancho:.6g}"
    trace.regla("ic.poisson_res", f"{formula} = [{lo:.6g}, {hi:.6g}]")
    I = Intervalo("el parámetro λ de Poisson", lam_f, lo, hi, nivel, {"z": q}, formula)
    I.extra["condicion"] = cumple
    return I


# ---------------------------------------------------------------------------
# contrastes de hipótesis
# ---------------------------------------------------------------------------


@dataclass
class Contraste:
    nombre: str
    estadistico: float
    ley: str
    p_valor: float
    critico: tuple[float, ...]
    rechaza: bool
    alfa: Fraction
    alternativa: str
    detalle: dict = field(default_factory=dict)
    pocas: int = 0                              # casillas con menos de 5 esperados

    def texto(self) -> str:
        decision = "se rechaza H₀" if self.rechaza else "no se rechaza H₀"
        return (f"{self.nombre}: estadístico = {self.estadistico:.6g} ({self.ley}), "
                f"p-valor = {self.p_valor:.6g}; con α = {self.alfa}: {decision}")


def _p_valor(d: probabilidad_distribuciones.Distribucion, t: float, alternativa: str) -> tuple[float, float]:
    """``(p por F cerrada, p por cuadratura)``."""
    F = d.F(t)
    Fq = probabilidad_intervalos.F_por_cuadratura(d, t)
    if alternativa == "mayor":
        return 1 - F, 1 - Fq
    if alternativa == "menor":
        return F, Fq
    return 2 * min(F, 1 - F), 2 * min(Fq, 1 - Fq)



def otra_medida(pide: str, datos, d) -> str:
    """Las que solo se dan si se piden: coeficiente de variación, medias geométrica y armónica, rango."""
    from academic_core.domain.circuits.mathlab import expresiones_ast, mvexpr_presentacion, valores_exactos

    x = [probabilidad_base.fraccion(v) for v in datos]

    def escrito(e, v: float) -> str:
        e = valores_exactos.exactos(e)
        return str(e.value) if isinstance(e, expresiones_ast.Num) else f"{mvexpr_presentacion.pretty(e)} ≈ {v:.10g}"
    if pide.startswith("coeficiente"):
        if not d.media:
            raise _error("BAD_INPUT", "con media 0 el coeficiente de variación no existe")
        cv = math.sqrt(d.var_n) / abs(d.media)
        return escrito(expresiones_ast.Root(2, expresiones_ast.Num(d.var_n / d.media**2)), cv) + f": un {100 * cv:.4g} % (con la desviación de n)"
    if pide in ("media geométrica", "media armónica"):
        if min(x) <= 0:
            raise _error("BAD_INPUT", f"la {pide} es para datos positivos")
        if pide == "media armónica":
            return str(len(x) / sum(1 / v for v in x))
        p = math.prod(x)
        r = tuple(round(v ** (1 / len(x))) if v < 10**300 else 0 for v in (p.numerator, p.denominator))
        if r[1] and r[0] ** len(x) == p.numerator and r[1] ** len(x) == p.denominator:
            return str(Fraction(*r))
        v = math.exp(sum(math.log(v) for v in x) / len(x))
        return f"raíz {len(x)}.ª de {p} ≈ {v:.10g}" if len(str(p)) < 30 else f"≈ {v:.10g}"
    if pide == "rango":
        return str(max(x) - min(x))
    if m := re.fullmatch(r"percentil (\d+(?:\.\d+)?)", pide):    # interpolando, como Q1 y Q3; y, si no coincide, el dato que ocupa el lugar p·n/100
        p = Fraction(m[1])
        if not 0 < p < 100:
            raise _error("BAD_INPUT", "el percentil va de 0 a 100, sin llegar a ninguno de los dos")
        y, k = sorted(x), p * len(x) / 100
        contando = (y[int(k) - 1] + y[int(k)]) / 2 if k.denominator == 1 else y[int(k)]
        h = p * (len(x) - 1) / 100
        i = int(h)
        entre = y[i] + (h - i) * (y[min(i + 1, len(y) - 1)] - y[i])
        return str(entre) + ("" if entre == contando else f" interpolando; {contando} si se cuentan los datos sin interpolar")
    if pide == "desviación media":
        return str(sum((abs(v - d.media) for v in x), Fraction(0)) / len(x))
    if pide == "rango intercuartílico":
        return str(d.q3 - d.q1)
    return ""


def contraste(e: dict, trace: Trace | None = None) -> Contraste:
    """``e["tipo"]`` ∈ media, proporcion, varianza, bondad, independencia, y los que comparan grupos: dif_medias, pareadas, dos_varianzas, dif_proporciones, anova;
    ``alternativa`` ∈ distinta (bilateral), mayor, menor."""
    trace = trace if trace is not None else Trace()
    alfa = probabilidad_base.fraccion(e.get("alfa", "0.05"), "α")
    alt = str(e.get("alternativa", "distinta")).lower()
    if alt not in ("distinta", "mayor", "menor"):
        raise _error("BAD_INPUT", "alternativa: distinta, mayor o menor")
    tipo = str(e.get("tipo", "media")).lower()
    simbolo = {"distinta": "≠", "mayor": ">", "menor": "<"}[alt]
    detalle: dict = {}
    if tipo == "media":
        n, media, s2 = _resumen(e, trace)
        mu0 = probabilidad_base.fraccion(e["mu0"], "μ₀")
        if e.get("sigma") is not None:
            sigma = float(probabilidad_base.fraccion(e["sigma"], "σ"))
            d = probabilidad_distribuciones.distribucion("normal", {})
            ley = "N(0, 1)"
        else:
            if s2 is None:
                raise _error("BAD_INPUT", "falta σ o s")
            sigma = math.sqrt(float(s2))
            d = probabilidad_distribuciones.distribucion("t", {"nu": n - 1})
            ley = f"t con {n - 1} g.l."
        if sigma <= 0 or n < 2:
            raise _error("BAD_INPUT", "con σ (o s) = 0 o un solo dato el estadístico no está "
                                      "definido")
        t = (float(media) - float(mu0)) / (sigma / math.sqrt(n))
        nombre = f"H₀: μ = {mu0} frente a H₁: μ {simbolo} {mu0}"
        trace.metodo("contraste.media", f"T = (x̄ − μ₀)/(σ/√n) = {t:.6g} ~ {ley} bajo H₀",
                     why="σ conocida da z; estimada por s da t con n − 1 grados")
    elif tipo == "proporcion":
        n = int(probabilidad_base.fraccion(e["n"], "n"))
        x = int(probabilidad_base.fraccion(e["exitos"], "éxitos"))
        p0 = probabilidad_base.fraccion(e["p0"], "p₀")
        if not 0 < p0 < 1 or n < 1:
            raise _error("BAD_INPUT", "p₀ entre 0 y 1 (sin incluirlos) y n ≥ 1")
        t = (x / n - float(p0)) / math.sqrt(float(p0 * (1 - p0)) / n)
        d = probabilidad_distribuciones.distribucion("normal", {})
        ley = "N(0, 1) aproximada"
        nombre = f"H₀: p = {p0} frente a H₁: p {simbolo} {p0}"
        trace.metodo("contraste.proporcion", f"Z = (p̂ − p₀)/√(p₀(1 − p₀)/n) = {t:.6g}",
                     why="bajo H₀ la varianza es la de p₀, no la de p̂")
    elif tipo == "varianza":
        n, media, s2 = _resumen(e, trace)
        v0 = probabilidad_base.fraccion(e["sigma2_0"], "σ₀²")
        t = (n - 1) * float(s2) / float(v0)
        d = probabilidad_distribuciones.distribucion("chi2", {"k": n - 1})
        ley = f"χ² con {n - 1} g.l."
        nombre = f"H₀: σ² = {v0} frente a H₁: σ² {simbolo} {v0}"
        trace.metodo("contraste.varianza", f"(n − 1)s²/σ₀² = {t:.6g} ~ {ley}",
                     why="población normal: la cuasivarianza escalada es χ²")
    elif tipo in ("bondad", "independencia"):
        return _chi2_tabla(e, tipo, alfa, trace)
    elif tipo in contraste_de_grupos.TIPOS:
        q = contraste_de_grupos.plantea(e, tipo, alt, trace)
        nombre, t, d, ley, alt, detalle = q.nombre, q.estadistico, q.distribucion, q.ley, q.alternativa, q.detalle
    else:
        raise _error("BAD_INPUT", f"contraste «{tipo}» no reconocido")
    p, pq = _p_valor(d, t, alt)
    if abs(p - pq) > 1e-7:
        raise _error("DISCREPANT", f"p-valor {p} frente a cuadratura {pq}")
    trace.verificacion("contraste.p_cuadratura", f"p-valor por la función especial {p:.10g} y "
                                                 f"por cuadratura de la densidad {pq:.10g}")
    a = float(alfa)
    if alt == "distinta":
        crit = (d.cuantil(a / 2), d.cuantil(1 - a / 2))
    elif alt == "mayor":
        crit = (d.cuantil(1 - a),)
    else:
        crit = (d.cuantil(a),)
    rechaza = p < a
    en_region = (t < crit[0] or t > crit[1]) if alt == "distinta" else \
        (t > crit[0] if alt == "mayor" else t < crit[0])
    if en_region != rechaza:
        raise _error("DISCREPANT", "la región crítica y el p-valor no coinciden")
    trace.verificacion("contraste.region", "región crítica " + ", ".join(f"{c:.6g}" for c in crit)
                       + f": el estadístico {'cae' if en_region else 'no cae'} en ella, como dice "
                         "el p-valor")
    trace.regla("contraste.decision", f"p = {p:.6g} {'<' if rechaza else '≥'} α = {alfa}: "
                                      f"{'se rechaza' if rechaza else 'no se rechaza'} H₀",
                why="el p-valor es la probabilidad, bajo H₀, de un estadístico tan extremo o más")
    return Contraste(nombre, t, ley, p, crit, rechaza, alfa, alt, detalle)


def _chi2_tabla(e, tipo, alfa, trace) -> Contraste:
    if tipo == "bondad":
        obs = [probabilidad_base.fraccion(v, "observada") for v in e["observadas"]]
        n = sum(obs, Fraction(0))
        if e.get("probabilidades") is not None:
            ps = [probabilidad_base.fraccion(v, "p") for v in e["probabilidades"]]
            if len(ps) != len(obs):
                raise _error("BAD_INPUT", f"hay {len(obs)} recuentos y {len(ps)} probabilidades: tiene que haber las mismas")
            if min(ps, default=0) <= 0:
                raise _error("BAD_INPUT", "cada probabilidad tiene que ser mayor que 0")
            if sum(ps, Fraction(0)) != 1:
                raise _error("BAD_INPUT", "las probabilidades no suman 1")
            esp = [n * p for p in ps]
        else:
            esp = [n / len(obs)] * len(obs)
        estimados = int(e.get("parametros_estimados", 0))
        gl = len(obs) - 1 - estimados
        if min(obs, default=0) < 0 or not n:
            raise _error("BAD_INPUT", "los recuentos no pueden ser negativos ni ser todos 0")
        celdas = list(zip(obs, esp, strict=True))
        nombre = "bondad de ajuste χ²"
    else:
        tabla = [[probabilidad_base.fraccion(v, "frecuencia") for v in fila] for fila in e["tabla"]]
        if len({len(f) for f in tabla}) != 1:
            raise _error("BAD_INPUT", "todas las filas de la tabla tienen que tener las mismas columnas")
        if min((v for f in tabla for v in f), default=0) < 0:
            raise _error("BAD_INPUT", "los recuentos no pueden ser negativos")
        filas = [sum(f, Fraction(0)) for f in tabla]
        cols = [sum((f[j] for f in tabla), Fraction(0)) for j in range(len(tabla[0]))]
        n = sum(filas, Fraction(0))
        if 0 in filas or 0 in cols:
            raise _error("BAD_INPUT", "hay una fila o una columna sin ningún caso: se quita de la tabla")
        celdas = [(tabla[i][j], filas[i] * cols[j] / n) for i in range(len(tabla))
                  for j in range(len(cols))]
        gl = (len(tabla) - 1) * (len(cols) - 1)
        nombre = "independencia χ² (tabla de contingencia)"
    if gl < 1:
        raise _error("BAD_INPUT", "sin grados de libertad")
    estad = sum(((o - E) ** 2 / E for o, E in celdas), Fraction(0))
    pocas = [float(E) for _, E in celdas if E < 5]
    trace.metodo("contraste.chi2", f"χ² = Σ(O − E)²/E = {_num(estad)} con {gl} g.l.",
                 why="la discrepancia entre observadas y esperadas bajo H₀ es aproximadamente χ²")
    trace.hipotesis("contraste.esperadas5", "todas las frecuencias esperadas ≥ 5",
                    "se cumple" if not pocas else f"NO se cumple ({len(pocas)} celdas < 5)")
    d = probabilidad_distribuciones.distribucion("chi2", {"k": gl})
    p, pq = _p_valor(d, float(estad), "mayor")
    if abs(p - pq) > 1e-7:
        raise _error("DISCREPANT", f"p-valor {p} frente a cuadratura {pq}")
    trace.verificacion("contraste.p_cuadratura", f"p-valor {p:.10g} (gamma incompleta) y "
                                                 f"{pq:.10g} (cuadratura)")
    crit = d.cuantil(1 - float(alfa))
    rechaza = p < float(alfa)
    if (float(estad) > crit) != rechaza:
        raise _error("DISCREPANT", "la región crítica y el p-valor no coinciden")
    return Contraste(nombre, float(estad), f"χ² con {gl} g.l.", p, (crit,), rechaza, alfa,
                     "mayor", {"esperadas": [str(E) for _, E in celdas], "exacto": str(estad)}, len(pocas))


# ---------------------------------------------------------------------------
# regresión lineal
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Regresion:
    a: Fraction
    b: Fraction
    r2: Fraction
    residuos: tuple[Fraction, ...]
    sxx: Fraction
    sxy: Fraction
    syy: Fraction

    def r(self) -> float:
        return math.copysign(math.sqrt(float(self.r2)), float(self.b))

    def texto(self) -> str:
        return (f"ŷ = {_num(self.a)} + {_num(self.b)}·x; r = {self.r():.6g}, "
                f"r² = {_num(self.r2)}")


def regresion(xs, ys, trace: Trace | None = None) -> Regresion:
    trace = trace if trace is not None else Trace()
    X, Y = _datos(xs), _datos(ys)
    if len(X) != len(Y) or len(X) < 2:
        raise _error("BAD_INPUT", "hacen falta al menos dos pares (x, y)")
    n = len(X)
    mx_, my = sum(X, Fraction(0)) / n, sum(Y, Fraction(0)) / n
    sxx = sum(((x - mx_) ** 2 for x in X), Fraction(0))
    sxy = sum(((x - mx_) * (y - my) for x, y in zip(X, Y)), Fraction(0))
    syy = sum(((y - my) ** 2 for y in Y), Fraction(0))
    if sxx == 0:
        raise _error("BAD_INPUT", "todas las x son iguales: la recta no está determinada")
    b = sxy / sxx
    a = my - b * mx_
    trace.metodo("regresion.mc", f"b = Sxy/Sxx = {_num(sxy)}/{_num(sxx)} = {_num(b)}; "
                                 f"a = ȳ − b·x̄ = {_num(a)}",
                 why="mínimos cuadrados: anular las derivadas de Σ(yᵢ − a − bxᵢ)² da las "
                     "ecuaciones normales")
    res = tuple(y - a - b * x for x, y in zip(X, Y))
    s0 = sum(res, Fraction(0))
    s1 = sum((r * x for r, x in zip(res, X)), Fraction(0))
    if s0 != 0 or s1 != 0:
        raise _error("DISCREPANT", "los residuos no son ortogonales")
    trace.verificacion("regresion.ortogonal", "Σeᵢ = 0 y Σeᵢxᵢ = 0 exactos (Xᵀe = 0)")
    r2 = sxy * sxy / (sxx * syy) if syy else Fraction(1)
    sce = sum((r * r for r in res), Fraction(0))
    if syy and sce != syy * (1 - r2):
        raise _error("DISCREPANT", "SCE ≠ Syy·(1 − r²)")
    trace.verificacion("regresion.descomposicion", f"Σeᵢ² = {_num(sce)} = Syy·(1 − r²) (exacto)")
    trace.regla("regresion.r", f"r² = Sxy²/(Sxx·Syy) = {_num(r2)}")
    return Regresion(a, b, r2, res, sxx, sxy, syy)


# ---------------------------------------------------------------------------
# estimadores: momentos y máxima verosimilitud
# ---------------------------------------------------------------------------


@dataclass
class Estimadores:
    familia: str
    momentos: dict
    mv: dict
    logL: object = None      # función θ → log L para dibujar
    rango: tuple[float, float] | None = None
    numerico: bool = False


def estimadores(familia: str, xs, trace: Trace | None = None, params: dict | None = None
                ) -> Estimadores:
    trace = trace if trace is not None else Trace()
    datos = _datos(xs)
    n = len(datos)
    m1 = sum(datos, Fraction(0)) / n
    m2 = sum((x * x for x in datos), Fraction(0)) / n
    var_n = m2 - m1 * m1
    fam = familia.lower()
    params = params or {}
    trace.regla("est.momentos_muestrales", f"m₁ = x̄ = {_num(m1)}, m₂ = {_num(m2)}, "
                                           f"m₂ − m₁² = {_num(var_n)}")
    if fam == "poisson":
        mom = {"λ": m1}
        mv = {"λ": m1}
        logL = lambda l: sum(float(x) * math.log(l) - l - math.lgamma(float(x) + 1) for x in datos)  # noqa: E731
        rango = (max(1e-6, float(m1) / 4), float(m1) * 3 + 1e-6)
        why = "E[X] = λ; la log-verosimilitud Σxᵢ·ln λ − nλ se anula en derivada en λ = x̄"
    elif fam == "exponencial":
        mom = {"λ": 1 / m1}
        mv = {"λ": 1 / m1}
        logL = lambda l: n * math.log(l) - l * float(sum(datos))  # noqa: E731
        rango = (float(1 / m1) / 4, float(1 / m1) * 3)
        why = "E[X] = 1/λ; ∂/∂λ (n ln λ − λΣxᵢ) = 0 da λ = 1/x̄"
    elif fam == "bernoulli":
        mom = {"p": m1}
        mv = {"p": m1}
        s = float(sum(datos))
        logL = lambda p: s * math.log(p) + (n - s) * math.log(1 - p)  # noqa: E731
        rango = (0.01, 0.99)
        why = "E[X] = p; la proporción muestral maximiza la verosimilitud"
    elif fam == "geometrica":
        mom = {"p": 1 / m1}
        mv = {"p": 1 / m1}
        s = float(sum(datos))
        logL = lambda p: n * math.log(p) + (s - n) * math.log(1 - p)  # noqa: E731
        rango = (0.01, 0.99)
        why = "geométrica desde 1: E[X] = 1/p; ∂/∂p (n ln p + (Σx − n) ln(1 − p)) = 0"
        trace.convencion("est.geometrica", "X = número de ensayos hasta el primer éxito (≥ 1)")
    elif fam == "binomial":
        N = int(probabilidad_base.fraccion(params.get("n"), "n de la binomial"))
        mom = {"p": m1 / N}
        mv = {"p": m1 / N}
        s = float(sum(datos))
        logL = lambda p: s * math.log(p) + (n * N - s) * math.log(1 - p)  # noqa: E731
        rango = (0.01, 0.99)
        why = f"E[X] = {N}·p"
    elif fam == "normal":
        mom = {"μ": m1, "σ²": var_n}
        mv = {"μ": m1, "σ²": var_n}
        logL = lambda mu: -n / 2 * math.log(2 * math.pi * float(var_n)) - sum(  # noqa: E731
            (float(x) - mu) ** 2 for x in datos) / (2 * float(var_n))
        rango = (float(m1) - 3 * math.sqrt(float(var_n)), float(m1) + 3 * math.sqrt(float(var_n)))
        why = "μ̂ = x̄ y σ̂² = (1/n)Σ(xᵢ − x̄)² (sesgado: el insesgado divide por n − 1)"
        trace.aviso("est.sesgo", "el EMV de σ² divide por n: es sesgado; s² (n − 1) es el "
                                 "insesgado")
    elif fam == "uniforme":
        mx_ = max(datos)
        mom = {"θ": 2 * m1}
        mv = {"θ": mx_}
        logL = lambda t: -n * math.log(t) if t >= float(mx_) else -math.inf  # noqa: E731
        rango = (float(mx_) / 2, float(mx_) * 2)
        why = ("U(0, θ): E[X] = θ/2 da θ̃ = 2x̄; la verosimilitud θ^(−n) decrece y solo vale "
               "si θ ≥ máx xᵢ, así que el máximo está en θ̂ = máx xᵢ (no se anula la derivada)")
    elif fam in ("pareto", "pareto_2p"):
        min_x = min(datos)
        if "sigma" in params:
            sig = probabilidad_base.fraccion(params["sigma"], "σ")
            if any(x < sig for x in datos):
                raise _error("BAD_INPUT", f"hay datos menores que σ = {sig}")
            if m1 <= sig:
                raise _error("BAD_INPUT", f"m1 = {m1} ≤ σ = {sig}: momento no válido para θ > 1")
            th_mom = m1 / (m1 - sig)
            mom = {"θ": th_mom, "σ": sig}
            suma_ln = sum(math.log(float(x / sig)) for x in datos)
            th_mv = Fraction(n) / Fraction(suma_ln).limit_denominator(10**6) if suma_ln > 0 else Fraction(1)
            mv = {"θ": th_mv, "σ": sig}
            logL = lambda t: n * math.log(t) + n * t * math.log(float(sig)) - (t + 1) * sum(math.log(float(x)) for x in datos)
            rango = (max(1e-4, float(th_mv) / 4), float(th_mv) * 3 + 1e-4)
            why = f"Pareto con σ={sig} fija: E[X]=θσ/(θ−1) da θ̃=x̄/(x̄−σ); ∂logL/∂θ = n/θ − Σln(xᵢ/σ) = 0 da θ̂ = n/Σln(xᵢ/σ)"
        else:
            r = m2 / (m1 * m1)
            if r <= 1:
                raise _error("BAD_INPUT", f"m2/m1² = {r} ≤ 1: varianza muestral no compatible con Pareto θ > 2")
            th_mom = Fraction(1 + math.sqrt(float(r / (r - 1)))).limit_denominator(10**6)
            sig_mom = m1 * (th_mom - 1) / th_mom
            mom = {"θ": th_mom, "σ": sig_mom}
            sig_mv = min_x
            suma_ln = sum(math.log(float(x / sig_mv)) for x in datos)
            th_mv = Fraction(n) / Fraction(suma_ln).limit_denominator(10**6) if suma_ln > 0 else Fraction(1)
            mv = {"θ": th_mv, "σ": sig_mv}
            logL = lambda t: n * math.log(t) + n * t * math.log(float(sig_mv)) - (t + 1) * sum(math.log(float(x)) for x in datos)
            rango = (max(1e-4, float(th_mv) / 4), float(th_mv) * 3 + 1e-4)
            why = "Pareto (θ, σ): MM resuelve m₁=θσ/(θ−1) y m₂=θσ²/(θ−2); MV maximiza L en σ fijando σ̂=mín xᵢ y derivando en θ"
    elif fam == "laplace":
        mu_val = probabilidad_base.fraccion(params.get("mu", 0), "μ")
        m2_c = sum(((x - mu_val) ** 2 for x in datos), Fraction(0)) / n
        if m2_c <= 0:
            raise _error("BAD_INPUT", "varianza respecto a μ es 0")
        lam_mom = Fraction(math.sqrt(2.0 / float(m2_c))).limit_denominator(10**6)
        suma_abs = sum(abs(x - mu_val) for x in datos)
        if suma_abs <= 0:
            raise _error("BAD_INPUT", "todos los datos coinciden con μ")
        lam_mv = Fraction(n, suma_abs)
        mom = {"λ": lam_mom}
        mv = {"λ": lam_mv}
        logL = lambda l: n * math.log(l / 2) - l * float(suma_abs)
        rango = (float(lam_mv) / 4, float(lam_mv) * 3)
        why = "Laplace: E[(X−μ)²] = 2/λ² da λ̃ = √(2/m₂); ∂logL/∂λ = n/λ − Σ|xᵢ−μ| = 0 da λ̂ = n/Σ|xᵢ−μ|"
    elif fam == "densidad":
        return _estimadores_densidad(params, datos, trace)
    else:
        raise _no(f"familia «{familia}» (poisson, exponencial, bernoulli, geometrica, binomial, "
                  "normal, uniforme, pareto, laplace o densidad con parámetro)")
    trace.metodo("est.formulas", "; ".join(f"momentos: {k} = {_num(v)}" for k, v in mom.items())
                 + "; " + "; ".join(f"MV: {k} = {_num(v)}" for k, v in mv.items()), why=why)
    # segundo camino: máximo numérico de log L (sección áurea) en el parámetro principal
    clave = next(iter(mv))
    objetivo = float(mv[clave])
    lo, hi = rango
    for _ in range(200):
        a, b = lo + (hi - lo) * 0.381966, lo + (hi - lo) * 0.618034
        if logL(a) < logL(b):
            lo = a
        else:
            hi = b
    hallado = (lo + hi) / 2
    if abs(hallado - objetivo) > 1e-5 * max(1, abs(objetivo)):
        raise _error("DISCREPANT", f"el máximo numérico de log L está en {hallado}, no en "
                                   f"{objetivo}")
    trace.verificacion("est.aurea", f"máximo de log L por sección áurea en {clave} ≈ "
                                    f"{hallado:.8g} (coincide con la fórmula)")
    return Estimadores(fam, mom, mv, logL, rango)


def _estimadores_densidad(params: dict, datos: list[Fraction], trace: Trace) -> Estimadores:
    """``f(x; θ)`` dada con su soporte; MV por sección áurea sobre log L y momentos
    resolviendo E_θ[X] = x̄ por bisección (los dos numéricos, declarados)."""
    from academic_core.domain.circuits.mathlab import va_continua_base
    from academic_core.domain.circuits.mathlab import va_expresiones

    f = mvexpr_parser.parse(str(params["f"]))
    th = str(params.get("parametro", "θ"))
    var = str(params.get("var", "x"))
    a, b = va_continua_base._extremo(params.get("desde", "0")), va_continua_base._extremo(params.get("hasta", "oo"))
    lo, hi = (float(probabilidad_base.fraccion(v)) for v in params.get("rango", ("0.01", "20")))
    xs = [float(x) for x in datos]

    def logL(t: float) -> float:
        total = 0.0
        for x in xs:
            v = mvexpr_evaluacion_especiales.valor_real(f, {var: x, th: t})
            if v is None or v <= 0:
                return -math.inf
            total += math.log(v)
        return total

    l, h = lo, hi
    for _ in range(200):
        p, q = l + (h - l) * 0.381966, l + (h - l) * 0.618034
        if logL(p) < logL(q):
            l = p
        else:
            h = q
    mv = (l + h) / 2
    media = sum(xs) / len(xs)

    def E(t: float) -> float:
        g = lambda x: x * float(mvexpr_evaluacion_especiales.valor_real(f, {var: x, th: t}) or 0.0)  # noqa: E731
        return va_expresiones._num_integral(g, None if a is None else float(a), None if b is None else float(b))

    try:
        lo_e, hi_e = E(lo), E(hi)
        sube = hi_e > lo_e
        l2, h2 = lo, hi
        for _ in range(100):
            m = (l2 + h2) / 2
            if (E(m) < media) == sube:
                l2 = m
            else:
                h2 = m
        mom = (l2 + h2) / 2
    except Exception:  # noqa: BLE001
        mom = math.nan
    # comprobación: la derivada numérica de log L se anula en el MV
    dl = (logL(mv + 1e-5) - logL(mv - 1e-5)) / 2e-5
    trace.metodo("est.densidad", f"MV: {th} ≈ {mv:.8g} (máximo de log L); momentos: E_{th}[X] "
                                 f"= x̄ = {media:.6g} da {th} ≈ {mom:.8g}",
                 why="sin forma cerrada general: se maximiza Σ ln f(xᵢ; θ) y se resuelve la "
                     "ecuación de momentos numéricamente")
    trace.verificacion("est.score", f"∂ log L/∂{th} ≈ {dl:.3g} en el máximo")
    return Estimadores("densidad", {th: mom}, {th: mv}, logL, (lo, hi), numerico=True)


def comparar_ecm_asintotico(familia: str, parametro: str, n: int, params: dict | None = None) -> dict:
    """Auditoría de tasa de convergencia asintótica y comparación formal de ECM entre estimadores."""
    params = params or {}
    fam = familia.lower()
    if fam in ("uniforme", "unif") and parametro in ("b", "θ", "theta"):
        b = float(probabilidad_base.fraccion(params.get("b", params.get("θ", params.get("theta", 1))), "b"))
        ecm_mom = (b ** 2) / (3.0 * n)
        ecm_mv = (2.0 * b ** 2) / ((n + 1) * (n + 2))
        ecm_ajustado = (b ** 2) / (n * (n + 2))
        eficiencia_relativa = ecm_mom / ecm_mv  # O(n)
        return {
            "familia": "U(0, b)",
            "n": n,
            "b": b,
            "ecm_momentos": ecm_mom,
            "ecm_mv": ecm_mv,
            "ecm_insesgado_ajustado": ecm_ajustado,
            "tasa_momentos": "O(1/n)",
            "tasa_mv": "O(1/n²)",
            "eficiencia_relativa": eficiencia_relativa,
            "justificacion": (
                "El soporte de U(0, b) depende del parámetro b, violando las hipótesis de regularidad "
                "de Cramér-Rao. El estimador MV (máximo muestral) converge a tasa O(1/n²), superando "
                "asintóticamente a la tasa O(1/n) del método de los momentos."
            ),
        }
    raise _no(f"comparación de ECM para «{familia}» con parámetro «{parametro}»")
