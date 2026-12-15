# SPDX-License-Identifier: MIT
"""Analisis de la ley de los grandes numeros, en el bloque escindido de ``grandes_numeros.py``.

Procedencia: escisión por tema de ``grandes_numeros.py`` (regla de organización
de AGENTS.md); el código se mueve sin cambios. Helpers compartidos en
``grandes_numeros_base``; el módulo original queda como shim de compatibilidad.

Spec: MATH_LAB ML-25/ML-26, ley de los grandes números (`docs/labs/MATH_LAB.md`).
Incluye: Definiciones públicas: analiza.
"""

from __future__ import annotations

import math
from fractions import Fraction

from academic_core.domain.circuits.mathlab import contrato as C
from academic_core.domain.circuits.mathlab import (
    probabilidad_base,
    probabilidad_distribuciones,
    probabilidad_intervalos,
)
from academic_core.domain.circuits.mathlab.grandes_numeros_base import (
    _NOTA_NUMERICAS,
    COSTE_MAX,
    ESTADOS_MAX,
    IRWIN_HALL_N_MAX,
    LEYES,
    MUESTRAS_MAX,
    N_MAX,
    N_MAX_CONTINUA,
    PRESUPUESTO,
    TOL_REL,
    _colas_binomial,
    _colas_negbin,
    _colas_uniforme,
    _colas_uniforme_continua,
    _exacta,
    _no_disponible,
    _numerica,
)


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

    n = probabilidad_base.fraccion(entrada.get("n"), "n")
    # la uniforme continua solo da cola exacta hasta IRWIN_HALL_N_MAX; por encima
    # quedan las cotas, que no dependen de enumerar estados: se admite n mayor
    tope = N_MAX_CONTINUA if ley == "uniforme" else N_MAX
    if n.denominator != 1 or not 1 <= n <= tope:
        raise C.error("BAD_INPUT", f"n tiene que ser un entero entre 1 y {tope}")
    n = int(n)
    eps = probabilidad_base.fraccion(entrada.get("eps"), "eps")
    if eps <= 0:
        raise C.error("BAD_INPUT", "eps tiene que ser positiva")
    # sin «muestras» explícitas se ajusta al presupuesto (nunca por debajo de 100)
    muestras = probabilidad_base.fraccion(entrada.get("muestras", max(100, min(2000, PRESUPUESTO // n))),
                          "muestras")
    if muestras.denominator != 1 or not 100 <= muestras <= MUESTRAS_MAX:
        raise C.error("BAD_INPUT", f"muestras tiene que ser un entero entre 100 y {MUESTRAS_MAX}")
    muestras = int(muestras)
    if n * muestras > PRESUPUESTO:
        raise C.error("BAD_INPUT",
                      f"presupuesto excedido: n·muestras = {n * muestras} > {PRESUPUESTO}")
    semilla = probabilidad_base.fraccion(entrada.get("semilla", semilla_peticion), "semilla")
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
        p = probabilidad_base.fraccion(entrada.get("p"), "p")
        if not 0 < p < 1:
            raise C.error("BAD_INPUT", f"p = {p} no es una probabilidad estricta (0 < p < 1)")
        ensayos = 1 if ley == "bernoulli" else probabilidad_base.fraccion(entrada.get("ensayos"), "ensayos")
        if ensayos.denominator != 1 or ensayos < 1:
            raise C.error("BAD_INPUT", "ensayos tiene que ser un entero ≥ 1")
        ensayos = int(ensayos)
        total = n * ensayos
        if total > N_MAX:
            raise C.error("BAD_INPUT",
                          f"n·ensayos = {total} supera {N_MAX}; la cola exacta no se afirma")
        d = probabilidad_distribuciones.distribucion(ley, {"p": p} if ley == "bernoulli" else
                           {"p": p, "n": ensayos})
        colas = _colas_binomial(total, p, d.media_f(), eps, n)
        acotada = (0, ensayos)
        n_bernoulli = total
        descripcion = ("Bernoulli iid" if ley == "bernoulli" else
                       f"Bin({ensayos}, {p}) iid, suma Bin({total}, {p})")

    elif ley == "uniforme_discreta":
        a = probabilidad_base.fraccion(entrada.get("a"), "a")
        b = probabilidad_base.fraccion(entrada.get("b"), "b")
        if a.denominator != 1 or b.denominator != 1 or b <= a:
            raise C.error("BAD_INPUT", "a y b tienen que ser enteros con b > a")
        a, b = int(a), int(b)
        if n * (b - a) + 1 > ESTADOS_MAX:
            raise C.error("BAD_INPUT",
                          f"la convolución tiene {n * (b - a) + 1} estados, límite {ESTADOS_MAX}")
        d = probabilidad_distribuciones.distribucion("uniforme_discreta", {"a": a, "b": b})
        colas = _colas_uniforme(a, b, n, d.media_f(), eps)
        parametros = {"a": a, "b": b}
        acotada = (a, b)
        descripcion = f"U{{{a}…{b}}} iid, convolución de {n} leyes"

    elif ley in ("geometrica", "binomial_negativa"):
        p = probabilidad_base.fraccion(entrada.get("p"), "p")
        if not 0 < p < 1:
            raise C.error("BAD_INPUT", f"p = {p} no es una probabilidad estricta (0 < p < 1)")
        if ley == "geometrica":
            desde = probabilidad_base.fraccion(entrada.get("desde", 1), "desde")
            if desde.denominator != 1 or int(desde) not in (0, 1):
                raise C.error("BAD_INPUT", "desde tiene que ser 0 (fracasos) o 1 (ensayos)")
            desde = int(desde)
            d = probabilidad_distribuciones.distribucion("geometrica", {"p": p, "desde": desde})
            shift, alpha = n * desde, n
            descripcion = (f"Geom(p={p}, desde={desde}) iid; "
                           f"S − {shift} ~ BinNeg({alpha}, {p})")
        else:
            r = probabilidad_base.fraccion(entrada.get("r"), "r")
            if r.denominator != 1 or r < 1:
                raise C.error("BAD_INPUT", "r tiene que ser un entero ≥ 1")
            r = int(r)
            d = probabilidad_distribuciones.distribucion("binomial_negativa", {"r": r, "p": p})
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
        a = probabilidad_base.fraccion(entrada.get("a", 0), "a")
        b = probabilidad_base.fraccion(entrada.get("b", 1), "b")
        if b <= a:
            raise C.error("BAD_INPUT", "la uniforme continua necesita b > a")
        d = probabilidad_distribuciones.distribucion("uniforme", {"a": a, "b": b})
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
        lam = probabilidad_base.fraccion(entrada.get("lambda", entrada.get("λ", entrada.get("media"))), "lambda")
        if lam <= 0:
            raise C.error("BAD_INPUT", f"lambda = {lam} tiene que ser positiva")
        d = probabilidad_distribuciones.distribucion("poisson", {"lambda": lam})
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

    sim = probabilidad_intervalos.simula(indicador, muestras, semilla)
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
