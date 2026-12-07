# SPDX-License-Identifier: MIT
"""Ley de los grandes números: media muestral iid (ML-25, ampliada ML-26).

La ley débil se demuestra en los casos con probabilidad exacta racional:
Bernoulli/binomial (suma cerrada), uniforme discreta (convolución exacta) y
las leyes de conteo geometrica / binomial negativa (cola de una binomial
negativa en forma cerrada, sin resto sin acotar). Poisson se acepta solo de
forma *parcial y declarada*: su pmf es simbólica (``exp``), así que se da la
cota de Chebyshev pero NO se finge una probabilidad exacta.

Caminos de comprobación (cada uno con su dominio de validez):

- enumeración exacta sobre ``Fraction`` de la cola y de sus dos extremos;
- cotas analíticas: Chebyshev (siempre), Markov y Cantelli (momentos exactos),
  Hoeffding (solo soporte acotado) y Chernoff (solo sumas de Bernoulli);
- simulación sembrada, que solo se usa como puerta cuando tiene potencia.

Las cotas ``exp`` se calculan en coma flotante y se entregan en
``cotas_numericas`` como valores **numéricos con tolerancia declarada**: no son
valores racionales exactos y nunca se presentan como tales. Las cotas racionales
se contrastan con la cola exacta y cualquier violación se devuelve como
``DISCREPANT`` (el calculador lo convierte en sello).
"""
from __future__ import annotations

import math
from fractions import Fraction

from academic_core.domain.circuits.mathlab import contract as C
from academic_core.domain.circuits.mathlab import probabilidad as P

N_MAX = 2000
N_MAX_CONTINUA = 20000        # tope de n para la uniforme continua (solo cotas si n > 300)
MUESTRAS_MAX = 20000
PRESUPUESTO = 2_000_000
COSTE_MAX = 20_000_000        # coste total de simulación (n·muestras·coste por muestra)
ESTADOS_MAX = 2000
BINOM_N_MAX = 20000           # tope de ensayos de la suma binomial exacta
TOL_REL = 1e-12               # tolerancia relativa declarada para las cotas numéricas

LEYES = ("bernoulli", "binomial", "uniforme_discreta",
         "geometrica", "binomial_negativa", "poisson", "uniforme")
IRWIN_HALL_N_MAX = 300        # tope de n para la cola exacta de la uniforme continua

_NOTA_NUMERICAS = ("Cotas analíticas calculadas con math.exp: valores NUMÉRICOS "
                   "aproximados, NO probabilidades racionales exactas. Se contrastan "
                   "con la cola exacta con la tolerancia declarada.")


def _exacta(valor: Fraction, formula: str, suceso: str, **extra) -> dict:
    """Cota racional exacta, con su precisión y su suceso declarados."""
    return {"disponible": True, "valor": str(valor), "precision": "exacta (Fraction)",
            "formula": formula, "suceso": suceso, **extra}


def _no_disponible(motivo: str, **extra) -> dict:
    """Cota que no se afirma: se dice por qué, nunca se rellena con un número."""
    return {"disponible": False, "motivo": motivo, **extra}


def _numerica(valor: float, formula: str, suceso: str, **extra) -> dict:
    """Cota numérica: queda explícito que no es un valor racional exacto."""
    v = float(valor)
    if not math.isfinite(v):
        raise C.unsupported("una cota analítica dio un valor no finito")
    return {"disponible": True, "valor": v, "precision": "numerica (math.exp)",
            "tolerancia_relativa": TOL_REL, "formula": formula, "suceso": suceso, **extra}


def _binom_cdf_le(N: int, p: Fraction, c: int) -> Fraction:
    """``P(Bin(N, p) ≤ c)`` por recurrencia exacta sobre ``Fraction``.

    Solo se recorren ``c + 1`` términos (aunque ``N`` sea grande), partiendo de
    ``q**N``. ``N`` se acota: por encima la fracción crece sin límite y no se
    afirmaría exactitud, así que se falla cerrado con ``C.unsupported``.
    """
    if c < 0:
        return Fraction(0)
    if c >= N:
        return Fraction(1)
    if N > BINOM_N_MAX:
        raise C.unsupported(
            f"la cola exacta necesita Bin({N}, {p}): más de {BINOM_N_MAX} ensayos, "
            "no se afirma un valor racional")
    q = 1 - p
    termino = q ** N
    total = termino
    for j in range(c):
        termino *= Fraction(N - j, j + 1) * p / q
        total += termino
    return total


def _nb_ge(k: int, alpha: int, p: Fraction) -> Fraction:
    """``P(M ≥ k)`` con ``M ~ BinNeg(alpha, p)`` = fallos antes del éxito ``alpha``.

    Identidad cerrada: ``P(M ≥ k) = P(Bin(k + alpha − 1, p) ≤ alpha − 1)``.
    Es una fracción exacta: no hay truncamiento ni resto sin acotar.
    """
    if k <= 0:
        return Fraction(1)
    return _binom_cdf_le(k + alpha - 1, p, alpha - 1)


def _nb_le(m: int, alpha: int, p: Fraction) -> Fraction:
    """``P(M ≤ m) = 1 − P(Bin(m + alpha, p) ≤ alpha − 1)``, exacta."""
    if m < 0:
        return Fraction(0)
    return Fraction(1) - _binom_cdf_le(m + alpha, p, alpha - 1)


def _colas_binomial(total: int, p: Fraction, media: Fraction,
                    eps: Fraction, n: int) -> tuple[Fraction, Fraction]:
    """``(cola_inferior, cola_superior)`` de ``|S/n − μ| ≥ ε``, S ~ Bin(total, p)."""
    objetivo, umbral = n * media, n * eps
    actual = (1 - p) ** total
    ratio = p / (1 - p)
    inf = sup = Fraction(0)
    for k in range(total + 1):
        desviacion = Fraction(k) - objetivo
        if desviacion >= umbral:
            sup += actual
        if desviacion <= -umbral:
            inf += actual
        if k < total:
            actual *= Fraction(total - k, k + 1) * ratio
    return inf, sup


def _colas_uniforme(a: int, b: int, n: int, media: Fraction,
                    eps: Fraction) -> tuple[Fraction, Fraction]:
    """Convolución n-ésima exacta de U{a,…,b}; devuelve (inf, sup)."""
    m = b - a + 1
    dist = {0: Fraction(1)}
    for _ in range(n):
        nuevo: dict[int, Fraction] = {}
        for s, prob in dist.items():
            for k in range(a, b + 1):
                nuevo[s + k] = nuevo.get(s + k, Fraction(0)) + prob / m
        dist = nuevo
    inf = sup = Fraction(0)
    for s, prob in dist.items():
        desviacion = Fraction(s, n) - media
        if desviacion >= eps:
            sup += prob
        if desviacion <= -eps:
            inf += prob
    return inf, sup


def _irwin_hall_cdf(n: int, x: Fraction) -> Fraction:
    """P(U₁ + … + Uₙ ≤ x), Uᵢ ~ U[0,1] iid: (1/n!)·Σ_{k ≤ ⌊x⌋} (−1)ᵏ·C(n,k)·(x − k)ⁿ.

    Suma alterna exacta en ``Fraction`` (en coma flotante pierde todas las cifras
    para n ≳ 30); solo se usa con n ≤ ``IRWIN_HALL_N_MAX``.
    """
    if x <= 0:
        return Fraction(0)
    if x >= n:
        return Fraction(1)
    total = Fraction(0)
    for k in range(math.floor(x) + 1):
        total += (-1) ** k * math.comb(n, k) * (x - k) ** n
    return total / math.factorial(n)


def _colas_uniforme_continua(a: Fraction, b: Fraction, n: int, centro: Fraction,
                             eps: Fraction) -> tuple[Fraction, Fraction]:
    """(P(X̄ₙ − centro ≤ −ε), P(X̄ₙ − centro ≥ ε)) con Xᵢ ~ U[a,b]: X̄ₙ = a + (b−a)·T/n,
    T de Irwin–Hall. Ley continua: ≤ y < dan lo mismo."""
    ancho = b - a
    t_inf = n * (centro - eps - a) / ancho
    t_sup = n * (centro + eps - a) / ancho
    return _irwin_hall_cdf(n, t_inf), 1 - _irwin_hall_cdf(n, t_sup)


def _colas_negbin(shift: int, alpha: int, p: Fraction, media: Fraction,
                  eps: Fraction, n: int) -> tuple[Fraction, Fraction]:
    """Colas de ``S = shift + M``, M ~ BinNeg(alpha, p), con comparación en ``Fraction``.

    ``S ≥ n(μ+ε)`` equivale a ``S ≥ ceil(n(μ+ε))`` (S es entera); análogamente
    ``S ≤ floor(n(μ−ε))``. La cola de M se evalúa en forma cerrada, así que el
    resultado es exacto: no hay resto truncado que justificar.
    """
    umbral = n * eps
    centro = n * media
    U = math.ceil(centro + umbral)
    L = math.floor(centro - umbral)
    sup = Fraction(1) if U - shift <= 0 else _nb_ge(U - shift, alpha, p)
    inf = Fraction(0) if L - shift < 0 else _nb_le(L - shift, alpha, p)
    return inf, sup


def _media_abs_X(ley: str, mu: Fraction, params: dict) -> Fraction | None:
    """E|X| exacto, o ``None`` si la ley no lo da como fracción.

    Para las leyes de conteo con pmf racional (no negativas) E|X| = E[X] = μ.
    Para la uniforme discreta se suma |k| sobre su soporte finito. Poisson se
    declara no disponible: su pmf es simbólica (exp), no una fracción. Se usa
    que E|X̄ₙ| ≤ E|X|.
    """
    if not isinstance(mu, Fraction) or ley == "poisson":
        return None
    if ley in ("bernoulli", "binomial", "geometrica", "binomial_negativa"):
        return mu                      # X ≥ 0 ⇒ E|X| = E[X], pmf fraccionaria
    if ley == "uniforme_discreta":
        a, b = params["a"], params["b"]
        m = b - a + 1
        return sum((abs(k) for k in range(a, b + 1)), Fraction(0)) / m
    if ley == "uniforme":
        a, b = params["a"], params["b"]
        if a >= 0:
            return mu
        if b <= 0:
            return -mu
        return (a * a + b * b) / (2 * (b - a))     # ∫|x| dx/(b−a) partido en 0
    return None


def _bajo_cota_exacta(valor: Fraction, cota: Fraction) -> bool:
    """Comparación exacta; la tolerancia no entra en las cotas racionales."""
    return valor <= cota


def _bajo_cota_numerica(valor: Fraction, cota: float) -> bool:
    """La cola exacta (Fraction) frente a una cota numérica, con tolerancia declarada."""
    return float(valor) <= cota + TOL_REL * max(1.0, abs(cota))


def analiza(entrada: object, semilla_peticion: int | None = None) -> dict:
    if not isinstance(entrada, dict):
        raise C.error("BAD_INPUT", "grandes_numeros espera un diccionario")
    ley = str(entrada.get("ley", "bernoulli")).strip().lower()
    if ley not in LEYES:
        raise C.unsupported(
            f"ley «{ley}» fuera de alcance; se demuestra la ley débil para: {', '.join(LEYES)}")

    n = P.fraccion(entrada.get("n"), "n")
    # la uniforme continua solo da cola exacta hasta IRWIN_HALL_N_MAX; por encima
    # quedan las cotas, que no dependen de enumerar estados: se admite n mayor
    tope = N_MAX_CONTINUA if ley == "uniforme" else N_MAX
    if n.denominator != 1 or not 1 <= n <= tope:
        raise C.error("BAD_INPUT", f"n tiene que ser un entero entre 1 y {tope}")
    n = int(n)
    eps = P.fraccion(entrada.get("eps"), "eps")
    if eps <= 0:
        raise C.error("BAD_INPUT", "eps tiene que ser positiva")
    # sin «muestras» explícitas se ajusta al presupuesto (nunca por debajo de 100)
    muestras = P.fraccion(entrada.get("muestras", max(100, min(2000, PRESUPUESTO // n))),
                          "muestras")
    if muestras.denominator != 1 or not 100 <= muestras <= MUESTRAS_MAX:
        raise C.error("BAD_INPUT", f"muestras tiene que ser un entero entre 100 y {MUESTRAS_MAX}")
    muestras = int(muestras)
    if n * muestras > PRESUPUESTO:
        raise C.error("BAD_INPUT",
                      f"presupuesto excedido: n·muestras = {n * muestras} > {PRESUPUESTO}")
    semilla = P.fraccion(entrada.get("semilla", semilla_peticion), "semilla")
    if semilla.denominator != 1:
        raise C.error("BAD_INPUT", "semilla tiene que ser un entero")
    semilla = int(semilla)

    d = None
    descripcion = ""
    parametros: dict = {}
    acotada: tuple[int, int] | None = None      # [a,b] para Hoeffding
    n_bernoulli: int | None = None              # ensayos de Bernoulli para Chernoff
    colas: tuple[Fraction, Fraction] | None = None
    avisos: list[str] = []

    if ley in ("bernoulli", "binomial"):
        p = P.fraccion(entrada.get("p"), "p")
        if not 0 < p < 1:
            raise C.error("BAD_INPUT", f"p = {p} no es una probabilidad estricta (0 < p < 1)")
        ensayos = 1 if ley == "bernoulli" else P.fraccion(entrada.get("ensayos"), "ensayos")
        if ensayos.denominator != 1 or ensayos < 1:
            raise C.error("BAD_INPUT", "ensayos tiene que ser un entero ≥ 1")
        ensayos = int(ensayos)
        total = n * ensayos
        if total > N_MAX:
            raise C.error("BAD_INPUT",
                          f"n·ensayos = {total} supera {N_MAX}; la cola exacta no se afirma")
        d = P.distribucion(ley, {"p": p} if ley == "bernoulli" else
                           {"p": p, "n": ensayos})
        colas = _colas_binomial(total, p, d.media_f(), eps, n)
        acotada = (0, ensayos)
        n_bernoulli = total
        descripcion = ("Bernoulli iid" if ley == "bernoulli" else
                       f"Bin({ensayos}, {p}) iid, suma Bin({total}, {p})")

    elif ley == "uniforme_discreta":
        a = P.fraccion(entrada.get("a"), "a")
        b = P.fraccion(entrada.get("b"), "b")
        if a.denominator != 1 or b.denominator != 1 or b <= a:
            raise C.error("BAD_INPUT", "a y b tienen que ser enteros con b > a")
        a, b = int(a), int(b)
        if n * (b - a) + 1 > ESTADOS_MAX:
            raise C.error("BAD_INPUT",
                          f"la convolución tiene {n * (b - a) + 1} estados, límite {ESTADOS_MAX}")
        d = P.distribucion("uniforme_discreta", {"a": a, "b": b})
        colas = _colas_uniforme(a, b, n, d.media_f(), eps)
        parametros = {"a": a, "b": b}
        acotada = (a, b)
        descripcion = f"U{{{a}…{b}}} iid, convolución de {n} leyes"

    elif ley in ("geometrica", "binomial_negativa"):
        p = P.fraccion(entrada.get("p"), "p")
        if not 0 < p < 1:
            raise C.error("BAD_INPUT", f"p = {p} no es una probabilidad estricta (0 < p < 1)")
        if ley == "geometrica":
            desde = P.fraccion(entrada.get("desde", 1), "desde")
            if desde.denominator != 1 or int(desde) not in (0, 1):
                raise C.error("BAD_INPUT", "desde tiene que ser 0 (fracasos) o 1 (ensayos)")
            desde = int(desde)
            d = P.distribucion("geometrica", {"p": p, "desde": desde})
            shift, alpha = n * desde, n
            descripcion = (f"Geom(p={p}, desde={desde}) iid; "
                           f"S − {shift} ~ BinNeg({alpha}, {p})")
        else:
            r = P.fraccion(entrada.get("r"), "r")
            if r.denominator != 1 or r < 1:
                raise C.error("BAD_INPUT", "r tiene que ser un entero ≥ 1")
            r = int(r)
            d = P.distribucion("binomial_negativa", {"r": r, "p": p})
            shift = alpha = n * r
            descripcion = (f"BinNeg(r={r}, p={p}) iid; "
                           f"S − {shift} ~ BinNeg({alpha}, {p})")
        if alpha > N_MAX:
            raise C.unsupported(
                f"el parámetro de la binomial negativa de la suma es {alpha} > {N_MAX}; "
                "no se afirma la cola exacta")
        colas = _colas_negbin(shift, alpha, p, d.media_f(), eps, n)
        avisos.append("cola de infinito soporte en forma cerrada: P(M≥k) = "
                      "P(Bin(k+α−1,p) ≤ α−1); es exacta, no hay resto truncado")

    elif ley == "uniforme":
        # continua en [a, b] (2026-12-07, Grinstead & Snell Ej. 8.5)
        a = P.fraccion(entrada.get("a", 0), "a")
        b = P.fraccion(entrada.get("b", 1), "b")
        if b <= a:
            raise C.error("BAD_INPUT", "la uniforme continua necesita b > a")
        d = P.distribucion("uniforme", {"a": a, "b": b})
        parametros = {"a": a, "b": b}
        acotada = (a, b)
        descripcion = f"U[{a}, {b}] continua iid"
        if n <= IRWIN_HALL_N_MAX:
            colas = _colas_uniforme_continua(a, b, n, d.media_f(), eps)
            avisos.append("cola exacta por la distribución de Irwin–Hall (suma alterna en "
                          "Fraction)")
        else:
            colas = None
            avisos.append(C.NO_EXACT + f": n > {IRWIN_HALL_N_MAX}, la cola de Irwin–Hall no "
                          "se calcula; solo cotas")

    else:  # poisson: contribución honesta y parcial
        lam = P.fraccion(entrada.get("lambda", entrada.get("λ", entrada.get("media"))), "lambda")
        if lam <= 0:
            raise C.error("BAD_INPUT", f"lambda = {lam} tiene que ser positiva")
        d = P.distribucion("poisson", {"lambda": lam})
        colas = None
        parametros = {"lambda": lam}
        descripcion = f"Poisson(λ={lam}) iid"
        avisos.append(C.NO_EXACT +
                      ": la pmf de Poisson es una expresión simbólica con exp, "
                      "no una fracción; se da la cota de Chebyshev pero NO una "
                      "probabilidad exacta")

    mu, var = d.media_f(), d.varianza_f()
    if not isinstance(mu, Fraction) or not isinstance(var, Fraction):
        raise C.unsupported("la ley no da media y varianza exactas")

    inf, sup = colas if colas is not None else (None, None)
    cola = None if inf is None else inf + sup
    varianza_media = var / n
    cota = varianza_media / (eps * eps)

    # Chebyshev: se comprueba solo cuando hay cola exacta.
    if cola is not None and not _bajo_cota_exacta(cola, cota):
        raise C.error("DISCREPANT",
                      f"la enumeración {cola} supera la cota de Chebyshev {cota}")

    # Coste de la simulación: las leyes de conteo pueden costar 1/p draws por muestra.
    if n * muestras * float(d.coste) > COSTE_MAX:
        raise C.error("BAD_INPUT",
                      f"coste de simulación excedido: n·muestras·coste = "
                      f"{n * muestras * float(d.coste):.3g} > {COSTE_MAX}")

    # --- Markov: P(|X̄ₙ| ≥ ε) ≤ E|X̄ₙ|/ε ≤ E|X|/ε (suceso DISTINTO al de Chebyshev) ---
    E_abs = _media_abs_X(ley, mu, parametros)
    if E_abs is None:
        cota_markov = _no_disponible(
            "E|X| no se obtiene como fracción a partir de la pmf de esta ley")
    else:
        cota_markov_val = E_abs / eps
        cota_markov = _exacta(
            cota_markov_val,
            "P(|X̄ₙ| ≥ ε) ≤ E|X̄ₙ|/ε ≤ E|X|/ε; E|X̄ₙ| ≤ E|X| por desigualdad triangular",
            "|X̄ₙ| ≥ ε (NO es |X̄ₙ − μ| ≥ ε)",
            E_abs_X=str(E_abs),
            nota="cota del evento |X̄ₙ| ≥ ε; no se compara con la cola centrada")
        # Se contrasta con SU propio suceso (|X̄ₙ| ≥ ε), nunca con la cola centrada.
        # La cola del suceso |X̄ₙ| ≥ ε se obtiene reutilizando los enumeradores con μ = 0.
        if colas is not None:
            if ley in ("bernoulli", "binomial"):
                p_abs = mu if ley == "bernoulli" else mu / (n_bernoulli // n)
                abs_inf, abs_sup = _colas_binomial(n_bernoulli, p_abs, Fraction(0), eps, n)
            elif ley == "uniforme_discreta":
                abs_inf, abs_sup = _colas_uniforme(parametros["a"], parametros["b"], n,
                                                   Fraction(0), eps)
            elif ley == "uniforme":
                abs_inf, abs_sup = _colas_uniforme_continua(parametros["a"], parametros["b"],
                                                            n, Fraction(0), eps)
            else:  # geometrica / binomial_negativa
                abs_inf, abs_sup = _colas_negbin(shift, alpha, p, Fraction(0), eps, n)
            cola_abs = abs_inf + abs_sup
            if not _bajo_cota_exacta(cola_abs, cota_markov_val):
                raise C.error("DISCREPANT",
                              f"P(|X̄ₙ| ≥ ε) = {cola_abs} supera la cota de Markov {cota_markov_val}")

    # --- Cantelli (Chebyshev unilateral): P(X̄ₙ − μ ≥ ε) ≤ Var(X)/(Var(X)+n·ε²) ---
    if sup is None:
        cota_cantelli = _no_disponible(
            "sin cola unilateral exacta no se puede afirmar ni contrastar la cota")
    else:
        cota_cantelli_val = var / (var + n * eps * eps)
        cota_cantelli = _exacta(
            cota_cantelli_val,
            "P(X̄ₙ − μ ≥ ε) ≤ (Var X/n)/((Var X/n)+ε²) = Var X/(Var X+n·ε²)",
            "X̄ₙ − μ ≥ ε (unilateral derecha)")
        if not _bajo_cota_exacta(sup, cota_cantelli_val):
            raise C.error("DISCREPANT",
                          f"la cola derecha {sup} supera la cota de Cantelli {cota_cantelli_val}")

    # --- Cotas numéricas (exp): nunca se presentan como racionales exactas ---
    numericas: dict = {"nota": _NOTA_NUMERICAS}

    if acotada is None:
        numericas["hoeffding"] = _no_disponible(
            "Hoeffding exige soporte acotado [a,b] conocido; esta ley no es de soporte finito")
    else:
        a, b = acotada
        ancho = b - a
        expo = -2.0 * n * float(eps) ** 2 / float(ancho) ** 2
        valor = 2.0 * math.exp(expo)
        numericas["hoeffding"] = _numerica(
            valor,
            f"P(|X̄ₙ−μ| ≥ ε) ≤ 2·exp(−2n·ε²/(b−a)²), [a,b]=[{a},{b}]",
            "|X̄ₙ − μ| ≥ ε",
            intervalo=[a, b],
            contraste="cola exacta (dos lados)")
        if cola is not None and not _bajo_cota_numerica(cola, valor):
            raise C.error("DISCREPANT",
                          f"la cola exacta {cola} supera la cota de Hoeffding {valor:.6g}")

    if n_bernoulli is None:
        numericas["chernoff_inferior"] = _no_disponible(
            "Chernoff aquí se afirma para sumas de Bernoulli (Bernoulli/binomial)")
        numericas["chernoff_superior"] = _no_disponible(
            "Chernoff aquí se afirma para sumas de Bernoulli (Bernoulli/binomial)")
    else:
        media_X = mu
        delta = eps / media_X if media_X > 0 else None
        if delta is None or delta >= 1:
            motivo = ("se necesita δ = ε/μ con 0 < δ < 1 (ε < μ); "
                      f"μ = {media_X}, ε = {eps}")
            numericas["chernoff_inferior"] = _no_disponible(motivo)
            numericas["chernoff_superior"] = _no_disponible(motivo)
        else:
            # μ de la suma de Bernoulli = n_bernoulli · p; se recupera de la media de X:
            # para Bernoulli p = μ, para Bin(m,p) μ = m·p ⇒ p = μ/(n_bernoulli/n).
            p_bern = mu / (n_bernoulli // n)
            mu_sum = n_bernoulli * p_bern
            d2 = float(delta) ** 2
            val_inf = math.exp(-d2 * float(mu_sum) / 2.0)
            val_sup = math.exp(-d2 * float(mu_sum) / (2.0 + float(delta)))
            numericas["chernoff_inferior"] = _numerica(
                val_inf,
                f"P(X̄ₙ ≤ (1−δ)μ) ≤ exp(−δ²·n_Bern·p/2), δ=ε/μ={delta}",
                "X̄ₙ − μ ≤ −ε (unilateral izquierda)",
                delta=str(delta))
            numericas["chernoff_superior"] = _numerica(
                val_sup,
                f"P(X̄ₙ ≥ (1+δ)μ) ≤ exp(−δ²·n_Bern·p/(2+δ)), δ=ε/μ={delta}",
                "X̄ₙ − μ ≥ ε (unilateral derecha)",
                delta=str(delta))
            if inf is not None and not _bajo_cota_numerica(inf, val_inf):
                raise C.error("DISCREPANT",
                              f"la cola izquierda {inf} supera la cota de Chernoff {val_inf:.6g}")
            if sup is not None and not _bajo_cota_numerica(sup, val_sup):
                raise C.error("DISCREPANT",
                              f"la cola derecha {sup} supera la cota de Chernoff {val_sup:.6g}")

    # --- simulación (sembrada, con el mecanismo constructivo de la ley) ---
    def indicador(g):
        media_muestral = sum(d.muestra(g) for _ in range(n)) / n
        # Tolerancia solo en la simulación: el cálculo exacto de la cola usa Fraction.
        return 1.0 if abs(media_muestral - float(mu)) >= float(eps) - 1e-12 else 0.0

    sim = P.simula(indicador, muestras, semilla)
    informativa = cola is not None and muestras * float(cola) >= 20
    if informativa:
        p_exacta = float(cola)
        # Si todos los éxitos (o ninguno) dan varianza muestral 0, el error
        # estimado es 0 y una comparación puntual daría un DISCREPANT falso.
        # Se usa como suelo la desviación típica teórica de una Bernoulli.
        se = max(sim.error_tipico, math.sqrt(p_exacta * (1 - p_exacta) / muestras))
        if abs(sim.valor - p_exacta) > 5.0 * se + 1e-12:
            raise C.error("DISCREPANT",
                          f"la simulación {sim.texto()} no coincide con la enumeración {p_exacta:.6g}")
    simulacion = (sim.texto() if informativa else
                  ("simulación ilustrativa (sin cola exacta que contrastar)" if cola is None else
                   f"simulación no informativa ({muestras} muestras, "
                   f"éxitos esperados {muestras * float(cola):.3g})"))

    detalle = (f"cola = {cola if cola is not None else 'NO DISPONIBLE'}; Chebyshev ≤ {cota}; "
               f"Markov ≤ {cota_markov.get('valor', 'no disponible')}; "
               f"Cantelli ≤ {cota_cantelli.get('valor', 'no disponible')}; "
               f"cotas numéricas (exp, no exactas) verificadas; {simulacion}")

    return {
        "ley": descripcion,
        "media": str(mu),
        "varianza": str(var),
        "n": n,
        "eps": str(eps),
        "varianza_media": str(varianza_media),
        "cota": str(cota),
        "cota_markov": cota_markov,
        "cota_cantelli": cota_cantelli,
        "cotas_numericas": numericas,
        "probabilidad_exacta": None if cola is None else str(cola),
        "probabilidad_exacta_disponible": cola is not None,
        # Suceso complementario |S/n − μ| < ε: Chebyshev da P ≥ 1 − cota (nunca < 0)
        # y la enumeración exacta da 1 − cola. Ambos en Fraction, sin redondeo.
        "cota_inferior_dentro": str(max(Fraction(0), 1 - Fraction(cota))),
        "probabilidad_dentro": None if cola is None else str(1 - Fraction(cola)),
        "cola_inferior": None if inf is None else str(inf),
        "cola_superior": None if sup is None else str(sup),
        "probabilidad_simulada": f"{sim.valor:.9f}",
        "muestras": muestras,
        "semilla": semilla,
        "avisos": avisos,
        "detalle": detalle,
    }


# ----------------------------------------------------------------------------
# solo momentos (2026-12-07, MIT 6.041 Spring 2006 PS8, problemas 3 y 5)
# ----------------------------------------------------------------------------

CALCULOS_MOMENTOS = ("chebyshev_intervalo", "tamano_desviacion", "tamano_chebyshev",
                     "extremos_intervalo")


_UNIDADES = {"m": Fraction(1), "cm": Fraction(1, 100), "mm": Fraction(1, 1000),
             "km": Fraction(1000)}


def _con_unidad(valor, clave: str) -> tuple[Fraction, str | None]:
    """``"1.5 m"`` → (3/2, "m"); ``"5 cm"`` → (1/20, "m"): las longitudes se pasan a
    metros en el motor, para que la entrada transcriba el enunciado tal cual."""
    if isinstance(valor, str):
        partes = valor.strip().split()
        if len(partes) == 2:
            if partes[1] not in _UNIDADES:
                raise C.error("BAD_INPUT", f"{clave}: unidad «{partes[1]}» no reconocida "
                                           f"({', '.join(_UNIDADES)})")
            return P.fraccion(partes[0], clave) * _UNIDADES[partes[1]], "m"
    return P.fraccion(valor, clave), None


def _positiva(entrada: dict, clave: str, unidades: set | None = None) -> Fraction:
    v, u = _con_unidad(entrada.get(clave), clave)
    if unidades is not None:
        unidades.add(u)
    if v <= 0:
        raise C.error("BAD_INPUT", f"{clave} tiene que ser positiva")
    return v


def _sigma2(entrada: dict, unidades: set) -> Fraction:
    """Varianza dada directamente o como cota de la desviación típica."""
    if "varianza" in entrada:
        return _positiva(entrada, "varianza")
    if "desviacion" in entrada:
        s = _positiva(entrada, "desviacion", unidades)
        return s * s
    raise C.error("BAD_INPUT", "hace falta «varianza» o «desviacion»")


def _mismas_unidades(unidades: set) -> None:
    """O todas las longitudes llevan unidad (y se pasan a metros) o ninguna."""
    if len(unidades) > 1:
        raise C.error("BAD_INPUT", "mezcla de cantidades con y sin unidad")


def analiza_momentos(entrada: dict) -> dict:
    """Cálculos que solo usan E[X] y Var(X) (o una cota de σ), sin ley:

    * ``chebyshev_intervalo``: cota inferior de P(a ≤ X ≤ b) con μ ∈ (a, b).
      Con c = mín(μ − a, b − μ), {|X − μ| < c} ⊆ [a, b] y Chebyshev da
      P ≥ máx(0, 1 − σ²/c²). Si el intervalo no es simétrico la cota es la del
      simétrico interior (se dice).
    * ``tamano_desviacion``: menor n con σ/√n < objetivo ⇔ n > (σ/objetivo)².
    * ``tamano_chebyshev``: menor n con 1 − σ²/(n·ε²) ≥ confianza
      ⇔ n ≥ σ²/(ε²·(1 − confianza)).

    Todo en ``Fraction``: los decimales de la entrada se leen exactos.
    """
    calculo = str(entrada.get("calculo"))
    unidades: set = set()
    s2 = _sigma2(entrada, unidades)
    if calculo == "chebyshev_intervalo":
        mu = P.fraccion(entrada.get("media"), "media")
        a = P.fraccion(entrada.get("a"), "a")
        b = P.fraccion(entrada.get("b"), "b")
        if not a < mu < b:
            raise C.unsupported("Chebyshev solo acota intervalos que contienen la media "
                                "en su interior")
        c = min(mu - a, b - mu)
        cola = s2 / (c * c)
        cota = max(Fraction(0), 1 - cola)
        nota = ("" if mu - a == b - mu else
                f"; intervalo no simétrico: se usa el simétrico ({mu - c}, {mu + c})")
        return {"calculo": calculo, "media": str(mu), "varianza": str(s2), "c": str(c),
                "cota_cola": str(cola), "cota_inferior": str(cota),
                "informativa": cota > 0,
                "detalle": f"P(|X − {mu}| ≥ {c}) ≤ {s2}/{c}² = {cola}; "
                           f"P({a} ≤ X ≤ {b}) ≥ 1 − {cola} → {cota}"
                           + (" (cota trivial, no informativa)" if cota == 0 else "") + nota}
    if calculo == "tamano_desviacion":
        t = _positiva(entrada, "objetivo", unidades)
        _mismas_unidades(unidades)
        umbral = s2 / (t * t)                  # n > umbral
        n_min = math.floor(umbral) + 1
        return {"calculo": calculo, "varianza": str(s2), "objetivo": str(t),
                "umbral": str(umbral), "n_minimo": n_min,
                "detalle": f"σ/√n < {t} ⇔ n > σ²/({t})² = {umbral}; n mínimo = {n_min}"}
    if calculo == "tamano_chebyshev":
        eps = _positiva(entrada, "eps", unidades)
        _mismas_unidades(unidades)
        conf = P.fraccion(entrada.get("confianza"), "confianza")
        if not 0 < conf < 1:
            raise C.error("BAD_INPUT", "confianza tiene que estar en (0, 1)")
        umbral = s2 / (eps * eps * (1 - conf))  # n ≥ umbral
        n_min = math.ceil(umbral)
        # comprobación exacta: n_min cumple y n_min − 1 no
        cumple = 1 - s2 / (n_min * eps * eps) >= conf
        anterior = n_min - 1 < 1 or 1 - s2 / ((n_min - 1) * eps * eps) < conf
        if not (cumple and anterior):
            raise C.error("INTERNAL", "el n mínimo no es el mínimo")
        return {"calculo": calculo, "varianza": str(s2), "eps": str(eps),
                "confianza": str(conf), "umbral": str(umbral), "n_minimo": n_min,
                "detalle": f"1 − σ²/(n·ε²) ≥ {conf} ⇔ n ≥ σ²/(ε²·(1 − {conf})) = {umbral}; "
                           f"n mínimo = {n_min}"}
    if calculo == "extremos_intervalo":
        return _extremos_intervalo(entrada, s2)
    raise C.error("BAD_INPUT", f"calculo tiene que ser uno de {', '.join(CALCULOS_MOMENTOS)}")


def _comprueba_ley(puntos: list[tuple[Fraction, Fraction]], mu: Fraction, s2: Fraction,
                   a: Fraction, b: Fraction, cerrado: bool = False) -> Fraction:
    """Comprobación exacta de un testigo: probabilidades ≥ 0 que suman 1, media μ,
    varianza σ². Devuelve P(X ∈ I), con I = (a, b) o [a, b]."""
    if any(q < 0 for _, q in puntos) or sum(q for _, q in puntos) != 1:
        raise C.error("INTERNAL", "testigo con probabilidades inválidas")
    media = sum(x * q for x, q in puntos)
    var = sum((x - mu) ** 2 * q for x, q in puntos)
    if media != mu or var != s2:
        raise C.error("INTERNAL", "el testigo no tiene la media o la varianza pedidas")
    return sum(q for x, q in puntos if (a <= x <= b if cerrado else a < x < b))


def _texto_ley(puntos) -> str:
    return ", ".join(f"P(X = {x}) = {q}" for x, q in puntos if q)


# --- certificados duales: g(x) = α + βx + γx² con γ ≥ 0 ---------------------------

def _g_cuadrado(c: Fraction, s: Fraction) -> tuple[Fraction, Fraction, Fraction]:
    """g(x) = ((x − c)/s)²."""
    return (c * c / (s * s), -2 * c / (s * s), 1 / (s * s))


def _g_min(g, lo, hi) -> Fraction:
    """Mínimo exacto de g convexa en [lo, hi] (None = ±∞)."""
    al, be, ga = g
    if ga == 0:
        if be != 0 and (lo is None or hi is None):
            return Fraction(-10 ** 30)  # recta no constante: no acotada
        cand = [x for x in (lo, hi) if x is not None] or [Fraction(0)]
        return min(al + be * x for x in cand)
    v = -be / (2 * ga)
    if lo is not None and v < lo:
        v = lo
    if hi is not None and v > hi:
        v = hi
    return al + be * v + ga * v * v


def _g_esperanza(g, mu: Fraction, s2: Fraction) -> Fraction:
    al, be, ga = g
    return al + be * mu + ga * (s2 + mu * mu)


def _certifica(g, mu, s2, a, b, *, dentro: bool, valor: Fraction) -> str:
    """Comprueba que g ≥ 0 en ℝ, g ≥ 1 en el conjunto (I si «dentro», su complemento
    si no) y E[g] = valor: entonces P(X ∈ conjunto) ≤ valor para toda ley con esos
    momentos (dualidad del problema de momentos; P ≤ E[g] porque g ≥ indicatriz)."""
    if g[2] < 0 or _g_min(g, None, None) < 0:
        raise C.error("INTERNAL", "certificado dual negativo")
    if dentro:
        ok = _g_min(g, a, b) >= 1
    else:
        ok = _g_min(g, None, a) >= 1 and _g_min(g, b, None) >= 1
    if not ok or _g_esperanza(g, mu, s2) != valor:
        raise C.error("INTERNAL", "el certificado dual no acota o no da el valor")
    al, be, ga = g
    return f"g(x) = {al} + ({be})·x + ({ga})·x², E[g] = {valor}"


def _fuera_interior(mu, s2, a, b):
    """máx P(X ∉ (a, b)) con a < μ < b, 0 < σ² < (μ − a)(b − μ): valor, testigo
    (puntos en a, b y uno interior) y certificado g ≥ 1 fuera."""
    d1, d2 = mu - a, b - mu
    m, h = (a + b) / 2, (b - a) / 2
    cL, cR = mu + s2 / d1, mu - s2 / d2
    if cL <= m:
        V = s2 / (s2 + d1 * d1)
        return V, [(a, V), (cL, 1 - V)], _g_cuadrado(cL, cL - a), "a un lado (Cantelli)"
    if cR >= m:
        V = s2 / (s2 + d2 * d2)
        return V, [(cR, 1 - V), (b, V)], _g_cuadrado(cR, b - cR), "a un lado (Cantelli)"
    u = mu - m
    V = (s2 + u * u) / (h * h)
    pa, pb = (V - u / h) / 2, (V + u / h) / 2
    return V, [(a, pa), (m, 1 - V), (b, pb)], _g_cuadrado(m, h), "a los dos lados (Selberg)"


def _extremos_intervalo(entrada: dict, s2: Fraction) -> dict:
    """Ínfimo y supremo de P(X ∈ I), I = (a, b) o [a, b] («cerrado»), sobre TODAS las
    leyes con E[X] = μ y Var(X) = σ² > 0 (2026-12-07; general desde la tercera pasada).

    Cada extremo sale con dos pruebas exactas independientes:
    * primal: una ley testigo (2-3 puntos) comprobada en ``Fraction`` (suma 1, media,
      varianza) cuya probabilidad es el valor, o una familia que se acerca a él;
    * dual: una cuadrática g ≥ 0 con g ≥ 1 en el conjunto y E[g] = valor (P ≤ E[g]
      para toda ley con esos momentos).
    Si coinciden, el valor es el óptimo. «Alcanzado» se decide por la teoría del caso
    (dónde g toca a la indicatriz) y se dice en ``detalle``.
    """
    mu = P.fraccion(entrada.get("media"), "media")
    cerrado = bool(entrada.get("cerrado"))
    inf_a = _es_infinito(entrada.get("a"), -1)
    inf_b = _es_infinito(entrada.get("b"), 1)
    if inf_a and inf_b:
        raise C.error("BAD_INPUT", "I = ℝ: P(X ∈ ℝ) = 1, no hay nada que optimizar")
    if s2 <= 0:
        raise C.unsupported("varianza nula: X = μ casi seguro, no hay nada que optimizar")
    if inf_b:
        return _extremos_semirrecta(mu, s2, P.fraccion(entrada.get("a"), "a"), cerrado, 1)
    if inf_a:
        # reflexión X → −X: (−∞, b) pasa a (−b, ∞)
        return _extremos_semirrecta(-mu, s2, -P.fraccion(entrada.get("b"), "b"), cerrado, -1)
    a = P.fraccion(entrada.get("a"), "a")
    b = P.fraccion(entrada.get("b"), "b")
    if not a < b:
        raise C.error("BAD_INPUT", "el intervalo necesita a < b")
    if s2 <= 0:
        raise C.unsupported("varianza nula: X = μ casi seguro, no hay nada que optimizar")
    texto_I = f"[{a}, {b}]" if cerrado else f"({a}, {b})"
    en_I = (a <= mu <= b) if cerrado else (a < mu < b)
    ley = lambda pts: _comprueba_ley(pts, mu, s2, a, b, cerrado)
    certificados = []
    notas = []
    fam_inf: list = []
    familia: list = []
    ks = (10, 100, 1000)

    if en_I:
        d1, d2 = mu - a, b - mu
        tope = d1 * d2
        # --- supremo: 1 (g ≡ 1); alcanzado si cabe una ley dentro de I
        sup = Fraction(1)
        sup_alcanzado = s2 < tope or (cerrado and s2 == tope)
        if s2 < tope:
            r = s2 / tope
            e1 = d1 * (1 + r) / 2
            e2 = s2 / e1
            ley_sup = [(mu - e1, e2 / (e1 + e2)), (mu + e2, e1 / (e1 + e2))]
        elif sup_alcanzado:
            ley_sup = [(a, d2 / (d1 + d2)), (b, d1 / (d1 + d2))]
        else:
            ley_sup = None
            base = max(d1, d2)
            for k in (2, 10, 100):
                L = base * k
                q = s2 / (2 * L * L)
                pts = [(mu - L, q), (mu, 1 - 2 * q), (mu + L, q)]
                familia.append({"L": str(L), "P": str(ley(pts)), "ley": _texto_ley(pts)})
            notas.append(f"supremo 1 no alcanzado: σ² = {s2} "
                         + ("≥" if not cerrado else ">")
                         + f" (b − μ)(μ − a) = {tope} (Bhatia–Davis)")
        if ley_sup is not None and ley(ley_sup) != 1:
            raise C.error("INTERNAL", "el testigo del supremo no queda dentro")
        testigo_sup = _texto_ley(ley_sup) if ley_sup else None
        # --- ínfimo
        if s2 > tope or (not cerrado and s2 == tope):
            inf, inf_alcanzado = Fraction(0), True
            if s2 == tope:
                ley_inf = [(a, d2 / (d1 + d2)), (b, d1 / (d1 + d2))]
            else:
                e2 = d2 + (s2 / d1 - d2) / 2 if d1 > 0 else d2 + (b - a)
                e1 = s2 / e2
                ley_inf = [(mu - e1, e2 / (e1 + e2)), (mu + e2, e1 / (e1 + e2))]
            notas.append("ínfimo 0 alcanzado: toda la masa fuera de I")
        elif s2 == tope:          # cerrado, σ² = (μ − a)(b − μ): masa en a, b cuenta dentro
            inf, inf_alcanzado, ley_inf = Fraction(0), False, None
            for k in ks:
                eps = (b - a) / k
                V, pts, _, _ = _fuera_interior(mu, s2, a - eps, b + eps)
                fam_inf.append({"eps": str(eps), "P": str(ley(pts)), "ley": _texto_ley(pts)})
            notas.append("ínfimo 0 no alcanzado: con σ² = (b − μ)(μ − a) la única ley sin "
                         "masa en el interior vive en {a, b} ⊂ [a, b]")
        else:
            V, pts, g, regimen = _fuera_interior(mu, s2, a, b)
            certificados.append("P(X ∉ I) ≤ E[g]: " + _certifica(g, mu, s2, a, b,
                                                                   dentro=False, valor=V))
            inf = 1 - V
            if not cerrado:
                inf_alcanzado, ley_inf = True, pts
            else:
                inf_alcanzado, ley_inf = False, None
                for k in ks:
                    eps = (b - a) / k
                    _, pk, _, _ = _fuera_interior(mu, s2, a - eps, b + eps)
                    fam_inf.append({"eps": str(eps), "P": str(ley(pk)), "ley": _texto_ley(pk)})
                notas.append("ínfimo no alcanzado con I cerrado: g = 1 solo en a y b, "
                             "que están dentro")
            notas.append(f"ínfimo 1 − {V} = {inf}, masa fuera {regimen}")
        if ley_inf is not None and ley(ley_inf) != inf:
            raise C.error("INTERNAL", "el testigo del ínfimo no da el valor")
    else:
        # μ fuera de I: ínfimo 0 alcanzado; supremo de Cantelli por el lado de μ
        izq = mu <= a
        d = (a - mu) if izq else (mu - b)
        borde = a if izq else b
        signo = 1 if izq else -1               # hacia dentro de I
        # ínfimo: dos puntos fuera de I
        if d > 0:
            t = d if not cerrado else d / 2
        else:
            t = (b - a) + 1                    # μ en el borde (abierto): saltar al otro lado
        e1 = s2 / t
        ley_inf = [(mu + signo * t, e1 / (e1 + t)), (mu - signo * e1, t / (e1 + t))]
        inf, inf_alcanzado = Fraction(0), True
        if ley(ley_inf) != 0:
            raise C.error("INTERNAL", "el testigo del ínfimo no queda fuera")
        # supremo
        sup = s2 / (s2 + d * d)
        if d > 0:
            c = mu - signo * s2 / d
            g = _g_cuadrado(c, borde - c)
        else:
            g = (Fraction(1), Fraction(0), Fraction(0))
        certificados.append("P(X ∈ I) ≤ E[g]: " + _certifica(g, mu, s2, a, b,
                                                            dentro=True, valor=sup))
        if cerrado:
            c = mu - signo * s2 / d
            ley_sup = [(borde, sup), (c, 1 - sup)]
            sup_alcanzado, testigo_sup = True, _texto_ley(ley_sup)
            if ley(ley_sup) != sup:
                raise C.error("INTERNAL", "el testigo del supremo no da la cota")
        else:
            sup_alcanzado, testigo_sup = False, None
            for k in ks:
                x_in = borde + signo * (b - a) / k
                e = abs(x_in - mu)
                c = mu - signo * s2 / e
                q = s2 / (s2 + e * e)
                pts = [(x_in, q), (c, 1 - q)]
                familia.append({"eps": str((b - a) / k), "P": str(ley(pts)),
                                "ley": _texto_ley(pts)})
            notas.append(f"supremo {sup} no alcanzado: g = 1 solo en {borde}, fuera de I")
        notas.insert(0, f"μ fuera de I: ínfimo 0 alcanzado; supremo σ²/(σ² + d²) con "
                        f"d = {d} (Cantelli)")
    # las familias se acercan al extremo sin pasarlo
    for f in familia:
        if not Fraction(f["P"]) < sup:
            raise C.error("INTERNAL", "la familia del supremo lo supera")
    for f in fam_inf:
        if not Fraction(f["P"]) > inf:
            raise C.error("INTERNAL", "la familia del ínfimo lo supera")

    return {"calculo": "extremos_intervalo", "media": str(mu), "varianza": str(s2),
            "intervalo": texto_I,
            "infimo": str(inf), "infimo_alcanzado": inf_alcanzado,
            "testigo_infimo": _texto_ley(ley_inf) if ley_inf else None,
            "familia_infimo": fam_inf,
            "supremo": str(sup), "supremo_alcanzado": sup_alcanzado,
            "testigo_supremo": testigo_sup, "familia_supremo": familia,
            "certificados": certificados,
            "detalle": "; ".join([f"ínfimo {inf}" + (" (alcanzado)" if inf_alcanzado else ""),
                                  f"supremo {sup}" + (" (alcanzado)" if sup_alcanzado else "")]
                                 + notas)}


def _es_infinito(v, signo: int) -> bool:
    t = str(v).replace(" ", "").lower()
    if signo > 0:
        return t in ("oo", "+oo", "inf", "+inf", "∞", "+∞", "infinito")
    return t in ("-oo", "-inf", "-∞", "-infinito")


def _extremos_semirrecta(mu: Fraction, s2: Fraction, a: Fraction, cerrado: bool,
                         refl: int) -> dict:
    """Extremos de P(X ∈ I) con I = (a, ∞) o [a, ∞) (con ``refl`` = −1 se trabaja con −X
    y el resultado se escribe para I = (−∞, −a) o (−∞, −a]). Cantelli es el óptimo:
    testigo de dos puntos y certificado g = ((x − c)/(a − c))² comprobados exactos."""
    def en_I(x):
        return x >= a if cerrado else x > a

    def ley(pts):
        if any(q < 0 for _, q in pts) or sum(q for _, q in pts) != 1:
            raise C.error("INTERNAL", "testigo con probabilidades inválidas")
        m = sum(x * q for x, q in pts)
        if m != mu or sum((x - mu) ** 2 * q for x, q in pts) != s2:
            raise C.error("INTERNAL", "el testigo no tiene la media o la varianza pedidas")
        return sum(q for x, q in pts if en_I(x))

    def texto(pts):
        return _texto_ley([(refl * x, q) for x, q in sorted(pts, key=lambda p: refl * p[0])])

    def certifica(g, dentro: bool, valor: Fraction) -> str:
        ok = g[2] >= 0 and _g_min(g, None, None) >= 0
        ok = ok and (_g_min(g, a, None) >= 1 if dentro else _g_min(g, None, a) >= 1)
        if not ok or _g_esperanza(g, mu, s2) != valor:
            raise C.error("INTERNAL", "el certificado dual no acota o no da el valor")
        al, be, ga = g
        return f"g(y) = {al} + ({be})·y + ({ga})·y², y = {'X' if refl > 0 else '−X'}, E[g] = {valor}"

    d = mu - a
    ks = (10, 100, 1000)
    certificados, notas, fam_inf, familia = [], [], [], []
    testigo_inf = testigo_sup = None
    if d > 0:
        # --- μ dentro: supremo 1 alcanzado
        s_ = d / 2
        t_ = s2 / s_
        pts = [(mu - s_, t_ / (s_ + t_)), (mu + t_, s_ / (s_ + t_))]
        if ley(pts) != 1:
            raise C.error("INTERNAL", "el testigo del supremo no queda dentro")
        sup, sup_alc, testigo_sup = Fraction(1), True, texto(pts)
        # --- ínfimo: 1 − σ²/(σ² + d²) (Cantelli por debajo)
        V = s2 / (s2 + d * d)
        c = mu + s2 / d
        certificados.append("P(X ∉ I) ≤ E[g]: " + certifica(_g_cuadrado(c, c - a), False, V))
        inf = 1 - V
        if not cerrado:
            pts = [(a, V), (c, 1 - V)]
            if ley(pts) != inf:
                raise C.error("INTERNAL", "el testigo del ínfimo no da el valor")
            inf_alc, testigo_inf = True, texto(pts)
        else:
            inf_alc = False
            for k in ks:
                eps = max(Fraction(1), d) / k
                e = d + eps
                Ve = s2 / (s2 + e * e)
                pts = [(a - eps, Ve), (mu + s2 / e, 1 - Ve)]
                fam_inf.append({"eps": str(eps), "P": str(ley(pts)), "ley": texto(pts)})
            notas.append("ínfimo no alcanzado con I cerrado: g = 1 solo en el borde, que está dentro")
        notas.append(f"ínfimo 1 − σ²/(σ² + d²) con d = {d} (Cantelli)")
    elif d == 0:
        # μ en el borde: supremo 1 si cerrado no alcanzado; ínfimo 0 no alcanzado si cerrado
        sup = Fraction(1)
        inf = Fraction(0)
        sup_alc = inf_alc = False
        for k in ks:
            eps = Fraction(1, k)
            p = eps * eps / (s2 + eps * eps)
            L = s2 / eps
            arriba = [(a + eps, 1 - p), (a - L, p)]      # casi todo dentro
            abajo = [(a - eps, 1 - p), (a + L, p)]       # casi todo fuera
            familia.append({"eps": str(eps), "P": str(ley(arriba)), "ley": texto(arriba)})
            fam_inf.append({"eps": str(eps), "P": str(ley(abajo)), "ley": texto(abajo)})
        notas.append("μ en el borde: supremo 1 e ínfimo 0, ninguno alcanzado "
                     "(una ley a un solo lado de μ con media μ es constante)")
        certificados.append("sin certificado: los valores son los triviales 0 y 1")
    else:
        e = -d
        # --- ínfimo 0 alcanzado: toda la masa fuera de I
        t_ = e if not cerrado else e / 2
        s_ = s2 / t_
        pts = [(mu + t_, s_ / (s_ + t_)), (mu - s_, t_ / (s_ + t_))]
        if ley(pts) != 0:
            raise C.error("INTERNAL", "el testigo del ínfimo no queda fuera")
        inf, inf_alc, testigo_inf = Fraction(0), True, texto(pts)
        # --- supremo de Cantelli
        sup = s2 / (s2 + e * e)
        c = mu - s2 / e
        certificados.append("P(X ∈ I) ≤ E[g]: " + certifica(_g_cuadrado(c, a - c), True, sup))
        if cerrado:
            pts = [(a, sup), (c, 1 - sup)]
            if ley(pts) != sup:
                raise C.error("INTERNAL", "el testigo del supremo no da la cota")
            sup_alc, testigo_sup = True, texto(pts)
        else:
            sup_alc = False
            for k in ks:
                eps = max(Fraction(1), e) / k
                ee = e + eps
                q = s2 / (s2 + ee * ee)
                pts = [(a + eps, q), (mu - s2 / ee, 1 - q)]
                familia.append({"eps": str(eps), "P": str(ley(pts)), "ley": texto(pts)})
            notas.append("supremo no alcanzado con I abierto: g = 1 solo en el borde, fuera de I")
        notas.insert(0, f"μ fuera de I: ínfimo 0 alcanzado; supremo σ²/(σ² + d²) con "
                        f"d = {e} (Cantelli)")
    for f in familia:
        if not Fraction(f["P"]) < sup:
            raise C.error("INTERNAL", "la familia del supremo lo supera")
    for f in fam_inf:
        if not Fraction(f["P"]) > inf:
            raise C.error("INTERNAL", "la familia del ínfimo lo supera")
    borde = refl * a
    if refl > 0:
        texto_I = f"[{borde}, ∞)" if cerrado else f"({borde}, ∞)"
    else:
        texto_I = f"(−∞, {borde}]" if cerrado else f"(−∞, {borde})"
    return {"calculo": "extremos_intervalo", "media": str(refl * mu), "varianza": str(s2),
            "intervalo": texto_I,
            "infimo": str(inf), "infimo_alcanzado": inf_alc, "testigo_infimo": testigo_inf,
            "familia_infimo": fam_inf,
            "supremo": str(sup), "supremo_alcanzado": sup_alc,
            "testigo_supremo": testigo_sup, "familia_supremo": familia,
            "certificados": certificados,
            "detalle": "; ".join([f"ínfimo {inf}" + (" (alcanzado)" if inf_alc else ""),
                                  f"supremo {sup}" + (" (alcanzado)" if sup_alc else "")]
                                 + notas)}
