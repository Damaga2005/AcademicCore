# SPDX-License-Identifier: MIT
"""Respuesta a excitaciones generales y a señales periódicas (CI-AC-31, CI-AC-35).

* ``calc_excitacion_general`` (AC-31): escalones, rampas, exponenciales y pulsos como
  suma de funciones base desplazadas; la respuesta sale del teorema del desplazamiento
  temporal con Laplace exacto (``y_g(t−t₀)·u(t−t₀)``). Segundo camino: la convolución
  numérica ``h * x`` partida en los saltos de ``x`` (Gauss–Legendre compuesto).
* ``calc_fourier_filtro`` (AC-35): serie de Fourier de la entrada, ``H(jkω₀)`` por
  armónico y suma de la salida en régimen permanente. Segundo camino: simulación ZOH
  exacta del espacio de estados hasta alcanzar el régimen y Parseval.

Dominio declarado: ``H(s)`` propia (grado del numerador ≤ grado del denominador), con
coeficientes racionales y denominador que factoriza exacto (``laplace.factoriza``);
Fourier solo para ``H`` estable. Lo que no cumple se rehúsa con motivo.
"""

from __future__ import annotations

from decimal import Decimal
from fractions import Fraction

from academic_core.domain.circuits.circuits.calculadoras import Calculadora, registra
from academic_core.domain.circuits.circuits.contrato import (
    DIFIERE, FUERA_DE_RANGO, VERIFICADO, EntradaInvalida, Resultado, Sello, Traza,
    con_precision,
)
from academic_core.domain.circuits.circuits.laplace import (
    factoriza_completa, fracciones_parciales,
)
from academic_core.domain.circuits.math.trig import (
    decimal_atan2, decimal_cos, decimal_pi, decimal_sin, decimal_sqrt,
)

Poli = tuple


def _frac(v, que: str) -> Fraction:
    if isinstance(v, bool) or isinstance(v, float):
        raise EntradaInvalida(f"{que} llegó como {type(v).__name__}; usa texto, int o Fraction")
    try:
        return Fraction(str(v).strip().replace(",", ".")) if not isinstance(v, Fraction) else v
    except (ValueError, ZeroDivisionError) as exc:
        raise EntradaInvalida(f"{que}: {v!r} no es un número racional") from exc


def _dec(f: Fraction) -> Decimal:
    return Decimal(f.numerator) / Decimal(f.denominator)


def _poli(coefs, que: str) -> Poli:
    p = [_frac(c, que) for c in coefs]
    while len(p) > 1 and p[0] == 0:
        p.pop(0)
    if not p or all(c == 0 for c in p):
        raise EntradaInvalida(f"{que} nulo")
    return tuple(p)


def _mul_s(den: Poli, k: int) -> Poli:
    return tuple(den) + (Fraction(0),) * k


def _mul(a: Poli, b: Poli) -> Poli:
    out = [Fraction(0)] * (len(a) + len(b) - 1)
    for i, x in enumerate(a):
        for j, y in enumerate(b):
            out[i + j] += x * y
    return tuple(out)


def _estable(den: Poli) -> bool:
    lineales, cuads = factoriza_completa(den)
    if any(r >= 0 for r, _ in lineales):
        return False
    for (a, b, c), _m in cuads:
        # raíces σ ± √d: las dos con parte real < 0 ⇔ σ < 0 y c/a > 0
        if -b / (2 * a) >= 0 or c / a <= 0:
            return False
    return True


def _evalua_terminos(terminos, t: Decimal) -> Decimal:
    return sum((x.evalua(t) for x in terminos if x.kind != "delta"), Decimal(0))


def _delta(terminos) -> Fraction:
    return sum((x.params[0] for x in terminos if x.kind == "delta"), Fraction(0))


# ---------------------------------------------------------------------------
# CI-AC-31
# ---------------------------------------------------------------------------

registra(Calculadora(
    "CI-CALC-excitacion-general", "señales", "Respuesta a rampa, exponencial y pulsos",
    (("num", "coef"), ("den", "coef"), ("excitacion", "lista"), ("t", "s")),
    ("y(t)", "descomposicion", "estable"),
    "H(s) racional propia; x(t) como suma de escalón, rampa y e^(−a t) desplazados",
    "sistema lineal invariante con condiciones iniciales nulas",
    "convolución numérica h*x partida en los saltos de x", "AC"))

_BASES = {"escalon": 1, "rampa": 2}


def _descompone(excitacion) -> list:
    """Lista de ``(tipo, coef, desplazamiento, a)``; los pulsos son dos escalones."""
    out = []
    if not excitacion:
        raise EntradaInvalida("la excitación está vacía")
    for e in excitacion:
        k = str(e[0]).lower()
        if k == "escalon" and len(e) == 3:
            out.append(("escalon", _frac(e[1], "amplitud"), _frac(e[2], "t0"), None))
        elif k == "rampa" and len(e) == 3:
            out.append(("rampa", _frac(e[1], "pendiente"), _frac(e[2], "t0"), None))
        elif k == "exp" and len(e) == 4:
            a = _frac(e[2], "a")
            out.append(("exp", _frac(e[1], "amplitud"), _frac(e[3], "t0"), a))
        elif k == "pulso" and len(e) == 4:
            t0, t1 = _frac(e[2], "t0"), _frac(e[3], "t1")
            if t1 <= t0:
                raise EntradaInvalida("el pulso necesita t1 > t0")
            amp = _frac(e[1], "amplitud")
            out.append(("escalon", amp, t0, None))
            out.append(("escalon", -amp, t1, None))
        else:
            raise EntradaInvalida(
                f"excitación {e!r} no válida: ('escalon', A, t0), ('rampa', m, t0), "
                f"('exp', A, a, t0) o ('pulso', A, t0, t1)")
    if any(d[2] < 0 for d in out):
        raise EntradaInvalida("los instantes t0 deben ser ≥ 0 (causalidad)")
    return out


def _x_de_t(base, t: Decimal) -> Decimal:
    """Entrada ``x(t)`` evaluada directamente de la descomposición."""
    total = Decimal(0)
    for tipo, c, t0, a in base:
        tau = t - _dec(t0)
        if tau < 0:
            continue
        cd = _dec(c)
        if tipo == "escalon":
            total += cd
        elif tipo == "rampa":
            total += cd * tau
        else:
            total += cd * (-_dec(a) * tau).exp()
    return total


def calc_excitacion_general(num, den, excitacion, tiempos):
    """``y(t)`` por el teorema del desplazamiento, contrastada con la convolución."""
    calc = _CALC("CI-CALC-excitacion-general")
    N, Dn = _poli(num, "numerador"), _poli(den, "denominador")
    if len(N) > len(Dn):
        raise EntradaInvalida("H(s) debe ser propia: grado del numerador ≤ grado del denominador")
    ts = [_frac(t, "t") for t in tiempos]
    if not ts or any(t < 0 for t in ts):
        raise EntradaInvalida("los tiempos deben ser ≥ 0 y no estar vacíos")
    base = _descompone(excitacion)
    estable = _estable(Dn)
    tr = Traza()
    # respuestas unitarias: y_escalon = L⁻¹{H/s}, y_rampa = L⁻¹{H/s²}, y_exp = L⁻¹{H/(s+a)}
    unidades: dict = {}
    for tipo, _, _, a in base:
        clave = (tipo, a)
        if clave in unidades:
            continue
        if tipo == "escalon":
            terminos, _ = fracciones_parciales(N, _mul_s(Dn, 1), impulsos=False, raices=False)
        elif tipo == "rampa":
            terminos, _ = fracciones_parciales(N, _mul_s(Dn, 2), impulsos=False, raices=False)
        else:
            terminos, _ = fracciones_parciales(N, _mul(Dn, (Fraction(1), a)),
                                              impulsos=False, raices=False)
        unidades[clave] = terminos
        tr.anade("laplace", {"escalon": "L⁻¹{H(s)/s}", "rampa": "L⁻¹{H(s)/s²}",
                             "exp": f"L⁻¹{{H(s)/(s+{a})}}"}[tipo],
                 despues=" + ".join(x.formula for x in terminos if x.kind != "delta") or "0",
                 motivo="una excitación general se escribe como suma de funciones base y "
                        "cada una tiene su respuesta unitaria en la tabla")
    tr.anade("desplazamiento", "y(t) = Σ c·y_g(t−t₀)·u(t−t₀)",
             despues=f"{len(base)} término(s)",
             motivo="teorema del desplazamiento temporal: retrasar la entrada retrasa la salida")
    with con_precision():
        y = []
        for t in ts:
            td = _dec(t)
            acum = Decimal(0)
            for tipo, c, t0, a in base:
                tau = td - _dec(t0)
                if tau < 0:
                    continue
                acum += _dec(c) * _evalua_terminos(unidades[(tipo, a)], tau)
            y.append((t, acum))
        # segundo camino: convolución numérica h * x (partida en los saltos de x)
        ok, det, desv = _convolucion(N, Dn, base, ts, [v for _, v in y])
    veredicto = VERIFICADO if ok is True else DIFIERE if ok is False else FUERA_DE_RANGO
    return Resultado(
        calc.id, "y(t) = Σ c·y_g(t−t₀)·u(t−t₀)",
        {"y": y, "estable": estable, "descomposicion": [(b[0], b[1], b[2], b[3]) for b in base],
         "desviacion_convolucion": desv},
        tr, Sello(veredicto, "convolución numérica de h con x (Gauss–Legendre compuesto)", det),
        f"H = {N}/{Dn}", (), calc.validez)


def _CALC(id_):
    from academic_core.domain.circuits.circuits.calculadoras import CALC
    return CALC[id_]


def _gauss5(f, a: Decimal, b: Decimal, paneles: int) -> Decimal:
    """Gauss–Legendre de 5 puntos compuesto: no evalúa en los extremos (donde ``x`` salta)."""
    if b <= a:
        return Decimal(0)
    r = decimal_sqrt(Decimal(10) / 7)
    x1 = decimal_sqrt(5 - 2 * r) / 3
    x2 = decimal_sqrt(5 + 2 * r) / 3
    s70 = decimal_sqrt(70)
    nodos = ((Decimal(0), Decimal(128) / 225), (x1, (322 + 13 * s70) / 900),
             (-x1, (322 + 13 * s70) / 900), (x2, (322 - 13 * s70) / 900),
             (-x2, (322 - 13 * s70) / 900))
    h = (b - a) / paneles
    total = Decimal(0)
    for k in range(paneles):
        c = a + (k + Decimal("0.5")) * h
        for x, w in nodos:
            total += w * f(c + x * h / 2)
    return total * h / 2


def _convolucion(N, Dn, base, ts, ys):
    terminos_h, _ = fracciones_parciales(N, Dn, impulsos=False, raices=False)
    k = _dec(_delta(terminos_h))
    peor = Decimal(0)
    for t_f, y_ref in zip(ts, ys):
        t = _dec(t_f)
        cortes = sorted({Decimal(0), t} | {t - _dec(b[2]) for b in base
                                           if 0 < t - _dec(b[2]) < t})
        def integral(n: int) -> Decimal:
            total = Decimal(0)
            for a, b in zip(cortes, cortes[1:]):
                total += _gauss5(
                    lambda tau: _evalua_terminos(terminos_h, tau) * _x_de_t(base, t - tau), a, b, n)
            return total
        paneles, i1 = 8, integral(8)
        while True:
            paneles *= 2
            i2 = integral(paneles)
            if abs(i2 - i1) <= Decimal("1e-13") * max(Decimal(1), abs(i2)):
                break
            if paneles >= 256:
                return None, ("la integral numérica no converge con 256 paneles "
                              "(h oscila demasiado): no se contrasta"), None
            i1 = i2
        # x(t) en t: el término δ de h aporta k·x(t)
        val = k * _x_de_t(base, t) + i2
        peor = max(peor, abs(val - y_ref) / max(Decimal(1), abs(y_ref)))
    ok = peor <= Decimal("1e-9")
    return ok, (f"la convolución coincide (desviación máxima {peor})" if ok else
                f"DIFIERE: desviación {peor}"), peor


# ---------------------------------------------------------------------------
# CI-AC-35
# ---------------------------------------------------------------------------

registra(Calculadora(
    "CI-CALC-fourier-filtro", "señales", "Señal periódica a través de un filtro",
    (("forma", "txt"), ("amplitud", "V"), ("periodo", "s"), ("num", "coef"), ("den", "coef")),
    ("armonicos", "K", "potencia_acumulada", "salida"),
    "cuadrada ±A (serie de senos) o triangular 0..A (V0/2 + cosenos impares)",
    "H(s) estable y propia; régimen permanente",
    "simulación ZOH exacta del espacio de estados y Parseval", "AC"))


def _polyval_c(coefs, w: Decimal):
    """Horner en ``s = jω`` con coeficientes ``Decimal`` (mayor a menor)."""
    re, im = Decimal(0), Decimal(0)
    for c in coefs:
        re, im = -im * w + c, re * w          # (re + j im)·(jω) + c
    return re, im


def _h_jw(N, Dn, w: Decimal):
    nr, ni = _polyval_c([_dec(c) for c in N], w)
    dr, di = _polyval_c([_dec(c) for c in Dn], w)
    den = dr * dr + di * di
    if den == 0:
        raise EntradaInvalida(f"H(jω) no está definida en ω = {w} (polo sobre el eje)")
    hr, hi = (nr * dr + ni * di) / den, (ni * dr - nr * di) / den
    # (mod, fase) para el sello y las trazas; (hr, hi) = H(jω) para muestrear la serie
    # sin pasar por seno y coseno de la fase (ver _muestras).
    return decimal_sqrt(hr * hr + hi * hi), decimal_atan2(hi, hr), hr, hi


def _armonico(forma: str, n: int, A: Decimal) -> tuple:
    """``(amplitud, tipo)`` del armónico ``n``; tipo ``sin`` o ``cos``."""
    pi = decimal_pi()
    if n % 2 == 0:
        return Decimal(0), "sin" if forma == "cuadrada" else "cos"
    if forma == "cuadrada":
        return 4 * A / (n * pi), "sin"
    return 4 * A / (n * n * pi * pi), "cos"


def calc_fourier_filtro(forma: str, amplitud, periodo, num, den,
                        potencia_min="0.99", max_armonicos: int = 400):
    """Armónicos de entrada y salida, ``K`` por potencia acumulada y muestras de ``y(t)``."""
    calc = _CALC("CI-CALC-fourier-filtro")
    fm = str(forma).lower()
    if fm not in ("cuadrada", "triangular"):
        raise EntradaInvalida("forma: cuadrada o triangular")
    A = _dec(_frac(amplitud, "amplitud"))
    T = _dec(_frac(periodo, "periodo"))
    pmin = _dec(_frac(potencia_min, "potencia_min"))
    if A <= 0 or T <= 0 or not (0 < pmin < 1) or max_armonicos < 3:
        raise EntradaInvalida("amplitud y periodo > 0, 0 < potencia_min < 1, al menos 3 armónicos")
    N, Dn = _poli(num, "numerador"), _poli(den, "denominador")
    if len(N) > len(Dn):
        raise EntradaInvalida("H(s) debe ser propia")
    if not _estable(Dn):
        raise EntradaInvalida("el régimen permanente por Fourier exige un sistema estable")
    tr = Traza()
    with con_precision():
        pi = decimal_pi()
        w0 = 2 * pi / T
        p_total = A * A if fm == "cuadrada" else A * A / 3
        dc = Decimal(0) if fm == "cuadrada" else A / 2
        # H(0) real: cociente de los términos independientes (el sistema es estable, den(0) ≠ 0)
        dc_out = dc * _dec(N[-1] / Dn[-1]) if fm == "triangular" else Decimal(0)
        armon, acum = [], dc * dc
        # Los ocho muestreos son t_j = (2j+1)T/16, así que n·ω₀·t_j + φ = n(2j+1)·π/8 + φ:
        # seno y coseno dependen solo de n(2j+1) módulo 16. Sumando por n mod 16, cada
        # muestra es una combinación de 16 sumas parciales con senos y cosenos tabulados,
        # en vez de 200 evaluaciones trigonométricas por muestra.
        re_in = [Decimal(0)] * 16
        re_out, im_out = [Decimal(0)] * 16, [Decimal(0)] * 16
        K = None
        for n in range(1, max_armonicos + 1):
            c, tipo = _armonico(fm, n, A)
            if c == 0:
                continue
            mod, fase, hr, hi = _h_jw(N, Dn, n * w0)
            b = n % 16
            re_in[b] += c
            re_out[b] += c * hr
            im_out[b] += c * hi
            acum += c * c / 2
            armon.append({"n": n, "f": n / T, "c_in": c, "tipo": tipo, "H_mod": mod,
                          "H_fase": fase, "c_out": c * mod, "fase_out": fase,
                          "potencia_acumulada": acum / p_total})
            if K is None and acum / p_total >= pmin:
                K = n
        tr.anade("coeficientes",
                 "b_n = 4A/(nπ), n impar" if fm == "cuadrada" else "V0/2 + Σ 4V0/(n²π²)cos(nω₀t), n impar",
                 despues=f"ω₀ = {w0} rad/s", motivo="la serie de Fourier descompone la señal en "
                 "senoides: cada una es un régimen permanente sinusoidal")
        tr.anade("armónicos", "|H(jnω₀)| y ∠H(jnω₀) en cada armónico",
                 despues=f"{len(armon)} armónicos calculados, K = {K}",
                 motivo="el sistema es lineal: la salida es la suma de las respuestas por armónico")
        tr.anade("truncado", f"potencia acumulada ≥ {pmin}",
                 despues="K = " + str(K), motivo="criterio declarado: se corta cuando la serie "
                 "recoge esa fracción de la potencia total de la entrada")
        salida = _muestras(fm, re_out, im_out, dc_out, T)                     # lejos de los saltos
        entrada = _muestras(fm, re_in, _CERO16, dc, T)
        ok, det = _simulacion(N, Dn, fm, A, T, salida)
        p_ok = _parseval(fm, A, T, p_total)
    if K is None:
        raise EntradaInvalida(f"con {max_armonicos} armónicos no se alcanza el {pmin} de la potencia")
    veredicto = (VERIFICADO if (ok is True and p_ok) else DIFIERE if ok is False or not p_ok
                 else FUERA_DE_RANGO)
    return Resultado(
        calc.id, "y(t) = Σ |H(jkω₀)|·c_k·cos(kω₀t + ∠H), o seno",
        {"armonicos": armon, "K": K, "potencia_total": p_total, "dc_in": dc, "dc_out": dc_out,
         "salida": salida, "entrada": entrada, "w0": w0, "parseval_ok": p_ok},
        tr, Sello(veredicto, "simulación ZOH exacta del espacio de estados + Parseval",
                  det + ("; Parseval cuadra" if p_ok else "; Parseval NO cuadra")),
        f"{fm}, A={amplitud}, T={periodo}", (), calc.validez)


_CERO16 = (Decimal(0),) * 16
_OCTAVOS: tuple | None = None


def _octavos():
    """``(sin, cos)`` de ``r·π/8`` para ``r = 0..15``: la rejilla de los ocho muestreos."""
    global _OCTAVOS
    if _OCTAVOS is None:
        pi = decimal_pi()
        _OCTAVOS = (tuple(decimal_sin(pi * r / 8) for r in range(16)),
                    tuple(decimal_cos(pi * r / 8) for r in range(16)))
    return _OCTAVOS


def _muestras(fm, real, imag, dc, T):
    """Los ocho muestreos ``t_j = (2j+1)T/16`` de la serie truncada.

    ``real[r]`` e ``imag[r]`` suman ``c·Re H(jnω₀)`` y ``c·Im H(jnω₀)`` de los armónicos
    con ``n ≡ r (mod 16)``.  Como ``n·ω₀·t_j = n(2j+1)π/8`` solo depende de ``n(2j+1)``
    módulo 16, cada muestra es una suma de 16 términos con senos y cosenos tabulados:
    ``c·sen(nθ+φ) = c[Re H·sen(nθ) + Im H·cos(nθ)]`` y análogo para el coseno.
    """
    sen, cos = _octavos()
    salida = []
    for j in range(8):
        m = 2 * j + 1
        s = dc
        if fm == "cuadrada":
            for r in range(16):
                k = (r * m) % 16
                s += real[r] * sen[k] + imag[r] * cos[k]
        else:
            for r in range(16):
                k = (r * m) % 16
                s += real[r] * cos[k] - imag[r] * sen[k]
        salida.append(((Decimal(m) / 16) * T, s))
    return salida


def _parseval(fm, A, T, p_total) -> bool:
    """Potencia de la señal por muestreo del cuadrado (independiente de la serie)."""
    n = 2000
    s = Decimal(0)
    for k in range(n):
        ph = (Decimal(2 * k + 1)) / (2 * n)
        if fm == "cuadrada":
            v = A if ph < Decimal("0.5") else -A
        else:
            v = A * abs(1 - 2 * ph)          # máximo A en t = 0, mínimo 0 en T/2
        s += v * v
    return abs(s / n - p_total) <= Decimal("1e-5") * p_total


def _simulacion(N, Dn, fm, A, T, salida):
    """Régimen permanente por ZOH exacto; devuelve ``(ok|None, detalle)``."""
    from academic_core.domain.circuits.control.discrete import zoh
    from academic_core.domain.circuits.control.statespace import tf_to_ss
    from academic_core.domain.circuits.control.tf import make_tf
    ss = tf_to_ss(make_tf([_dec(c) for c in N], [_dec(c) for c in Dn]))
    m = 400
    dt = T / m
    z = zoh([list(r) for r in ss.a], [list(r) for r in ss.b], dt)
    n = len(ss.a)
    x = [Decimal(0)] * n

    def entrada(k):
        ph = (Decimal(2 * (k % m) + 1)) / (2 * m)
        if fm == "cuadrada":
            return A if ph < Decimal("0.5") else -A
        return A * abs(1 - 2 * ph)

    def un_periodo(x):
        ys = []
        for k in range(m):
            u = entrada(k)
            ys.append(sum(ss.c[0][i] * x[i] for i in range(n)) + ss.d[0][0] * u)
            x = [sum(z.phi[i][j] * x[j] for j in range(n)) + z.gamma[i][0] * u for i in range(n)]
        return ys, x

    # El régimen permanente es el punto fijo del mapa de un periodo, x(T) = A_p·x + b_p:
    # el límite de iterar periodo a periodo. Se propaga el periodo una sola vez con las n
    # columnas de A_p y la de b_p y se resuelve (I − A_p)x = b_p; un transitorio lento, que
    # antes agotaba los 400 periodos sin converger, ya no cuesta 400 periodos.
    X = [[Decimal(1) if i == c else Decimal(0) for c in range(n + 1)] for i in range(n)]
    for k in range(m):
        u = entrada(k)
        X = [[sum(z.phi[i][j] * X[j][c] for j in range(n)) +
              (z.gamma[i][0] * u if c == n else Decimal(0)) for c in range(n + 1)]
             for i in range(n)]
    # (I − A_p)x = b_p por eliminación de Gauss con pivoteo parcial.
    M = [[(Decimal(1) if i == j else Decimal(0)) - X[i][j] for j in range(n)] + [X[i][n]]
         for i in range(n)]
    x, resoluble = [Decimal(0)] * n, True
    for col in range(n):
        piv = max(range(col, n), key=lambda r: abs(M[r][col]))
        if M[piv][col] == 0:
            resoluble = False
            break
        M[col], M[piv] = M[piv], M[col]
        for r in range(col + 1, n):
            f = M[r][col] / M[col][col]
            for j in range(col, n + 1):
                M[r][j] -= f * M[col][j]
    if resoluble:
        for i in reversed(range(n)):
            x[i] = (M[i][n] - sum(M[i][j] * x[j] for j in range(i + 1, n))) / M[i][i]
    ultimo = None
    if resoluble:
        ys, x_fin = un_periodo(x)
        escala_x = max([Decimal(1)] + [abs(v) for v in x])
        # si el punto fijo no se reproduce (mapa mal condicionado), se cae a la iteración
        if max(abs(a - b) for a, b in zip(x_fin, x)) <= Decimal("1e-25") * escala_x:
            ultimo = ys
    if ultimo is None:
        x, previo = [Decimal(0)] * n, None
        for periodo in range(400):
            ys, x = un_periodo(x)
            if previo is not None and max(abs(a - b) for a, b in zip(ys, previo)) <= \
                    Decimal("1e-12") * max(Decimal(1), max(abs(v) for v in ys)):
                ultimo = ys
                break
            previo = ys
    if ultimo is None:
        return None, "la simulación no llegó a régimen permanente en 400 periodos"
    escala = max(Decimal(1), max(abs(v) for v in ultimo))
    peor = Decimal(0)
    for t, y_f in salida:
        k = int(t / dt)
        peor = max(peor, abs(ultimo[k] - y_f) / escala)
    ok = peor <= Decimal("5e-3")
    return ok, (f"la simulación ZOH coincide (desviación {peor})" if ok else
                f"DIFIERE: simulación frente a Fourier, desviación {peor}")


__all__ = ["calc_excitacion_general", "calc_fourier_filtro"]
