# SPDX-License-Identifier: MIT
"""CI-9 (ola 40): lo que la ola 35 dejó sin probar en la conversión A/D.

* ``sigma_delta_general``: modulador Σ-Δ de **orden 1 o 2** con integradores
  con retardo y cuantizador de **B bits** (2^B niveles en [−1, 1]):

      orden 1: x[n+1] = x[n] + u[n] − y[n],      y = Q(x)
      orden 2: x1[n+1] = x1[n] + u[n] − y[n]
               x2[n+1] = x2[n] + x1[n+1] − y[n], y = Q(x2)

  que dan exactamente `Y = z⁻¹·U + (1 − z⁻¹)^L·E` con `e = y − Q_entrada`.
  Segundo camino: esa identidad se comprueba muestra a muestra en
  aritmética exacta (`Fraction`); además, la amplitud en banda (FFT) y la
  cota de los integradores (estabilidad).
* ``adc_pipeline_15``: etapas de 1,5 bits (comparadores en ±Vref/4,
  `d ∈ {−1, 0, 1}`, `r' = 2r − d·Vref`) con **corrección digital**: el
  código es `Σ d_k·2^(M−1−k)` más la etapa final; con offsets de comparador
  `|δ| < Vref/4` los residuos no salen de `[−Vref, Vref]` y el error total
  queda acotado por la resolución final (la redundancia lo absorbe).
* ``snr_jitter``: SNR de apertura `−20·log(2π·f·σ_t)` (aproximación) y la
  expresión **exacta** para jitter gaussiano `−10·log(2(1 − e^{−s²/2}))`,
  `s = 2π·f·σ_t`, con un Monte Carlo en Decimal (Box-Muller con bits del
  generador, sin coma flotante) como tercer camino.
* ``metaestabilidad``: comparador regenerativo `dV/dt = V/τ` con entrada
  `ΔV` uniforme en `[−V_rango, V_rango]`: no resuelve en `t_r` si
  `|ΔV| < V_lógica·e^{−t_r/τ}`; `P = V_lógica·e^{−t_r/τ}/V_rango`, tasa de
  errores `f_clk·P` y `MTBF = 1/tasa`. Segundo camino: Monte Carlo del
  tiempo de regeneración `τ·ln(V_lógica/|ΔV|)`.
"""

from __future__ import annotations

import random
from decimal import Decimal
from fractions import Fraction

from academic_core.domain.engineering.circuits.contrato import EntradaInvalida, con_precision
from academic_core.domain.engineering.math.trig import decimal_cos, decimal_pi, decimal_sin

__all__ = ["sigma_delta_general", "adc_pipeline_15", "snr_jitter", "metaestabilidad"]

_CERO = Decimal(0)
_UNO = Decimal(1)


def _uniforme(rng: random.Random) -> Decimal:
    """Uniforme en (0, 1) con 53 bits del generador, sin pasar por float."""
    return (Decimal(rng.getrandbits(53)) + Decimal("0.5")) / Decimal(2 ** 53)


# ---------------------------------------------------------------------------
# Σ-Δ de orden 1 y 2, multibit
# ---------------------------------------------------------------------------

def _cuantiza(v: Fraction, niveles: int) -> Fraction:
    """Cuantizador de `niveles` niveles uniformes en [−1, 1] (redondeo)."""
    if niveles == 2:
        return Fraction(1) if v >= 0 else Fraction(-1)
    paso = Fraction(2, niveles - 1)
    k = round((v + 1) / paso)
    k = max(0, min(niveles - 1, k))
    return -1 + k * paso


def sigma_delta_general(amplitud="0.5", osr=32, n_muestras=4096, ciclos=3, *,
                        orden: int = 2, bits: int = 1, cota: str = "20") -> dict:
    """Σ-Δ de orden 1 o 2 con cuantizador de `bits` bits; la identidad exacta."""
    from academic_core.domain.engineering.dsp.dft import fft
    A = Decimal(str(amplitud))
    if orden not in (1, 2):
        raise EntradaInvalida("orden 1 o 2")
    if not (1 <= bits <= 8):
        raise EntradaInvalida("de 1 a 8 bits")
    if not (0 < A < 1):
        raise EntradaInvalida("la amplitud tiene que estar en (0, 1)")
    if osr < 4 or n_muestras & (n_muestras - 1) or n_muestras > 4096:
        raise EntradaInvalida("OSR ≥ 4 y muestras potencia de 2 hasta 4096")
    banda = n_muestras // (2 * osr)
    if not (1 <= ciclos < banda):
        raise EntradaInvalida("la senoide tiene que caer dentro de la banda útil")
    niveles = 2 ** bits
    limite = Fraction(cota)
    with con_precision():
        dos_pi = 2 * decimal_pi()
        # Entrada racional: la senoide de 50 cifras pasada a Fraction exacta.
        u = [Fraction(A * decimal_sin(dos_pi * ciclos * k / n_muestras))
             for k in range(n_muestras)]
    x1 = x2 = Fraction(0)
    ys, es, maximo = [], [], Fraction(0)
    for k in range(n_muestras):
        v = x1 if orden == 1 else x2
        y = _cuantiza(v, niveles)
        ys.append(y)
        es.append(y - v)
        if orden == 1:
            x1 = x1 + u[k] - y
        else:
            x1 = x1 + u[k] - y
            x2 = x2 + x1 - y
        maximo = max(maximo, abs(x1), abs(x2))
    # Identidad exacta: y[n] = u[n−1] + Σ_j c_j·e[n−j], (1 − z⁻¹)^L.
    coef = (1, -1) if orden == 1 else (1, -2, 1)
    identidad = True
    for n in range(len(coef), n_muestras):
        lado = u[n - 1] + sum(c * es[n - j] for j, c in enumerate(coef))
        if lado != ys[n]:
            identidad = False
            break
    with con_precision():
        salida = tuple(Decimal(y.numerator) / Decimal(y.denominator) for y in ys)
        espectro = fft(salida)
        pot = [(z.re * z.re + z.im * z.im) for z in espectro]
        senal = 2 * pot[ciclos]
        amplitud_salida = 2 * espectro[ciclos].modulus() / n_muestras
        ruido = sum((2 * pot[k] for k in range(1, banda + 1) if k != ciclos), _CERO)
        sqnr = 10 * (senal / ruido).log10()
        pi = decimal_pi()
        delta = Decimal(2) / Decimal(niveles - 1)
        l2 = 2 * orden
        ruido_teorico = (delta * delta / 12) * (pi ** l2 / (l2 + 1)) / Decimal(osr) ** (l2 + 1)
        sqnr_teorico = 10 * ((A * A / 2) / ruido_teorico).log10()
    estable = maximo <= limite
    return {
        "salida": salida, "sqnr_medido_dB": sqnr, "sqnr_teorico_dB": sqnr_teorico,
        "diferencia_dB": sqnr - sqnr_teorico, "maximo_integradores": maximo,
        "amplitud_en_banda": amplitud_salida, "banda_bins": banda,
        "verificacion": (
            ("la salida cumple exactamente Y = z⁻¹U + (1 − z⁻¹)^L·E",
             identidad, f"orden {orden}, {n_muestras} muestras en aritmética exacta"),
            ("los integradores quedan acotados (el modulador es estable)",
             estable, f"máx |x| = {float(maximo):.4g} frente a la cota {cota}"),
            ("la componente en banda reproduce la amplitud de entrada",
             estable and abs(amplitud_salida / A - 1) <= Decimal("0.01"),
             f"|Y(f0)| = {amplitud_salida} frente a A = {A}"),
        ),
        "convencion": (f"orden {orden}, cuantizador de {bits} bit(s) ({niveles} niveles en "
                       "[−1, 1]), integradores con retardo, STF = z⁻¹, NTF = (1 − z⁻¹)^L; el "
                       "SQNR teórico es el del modelo lineal (informativo)"),
    }


# ---------------------------------------------------------------------------
# Pipeline de 1,5 bits con corrección digital
# ---------------------------------------------------------------------------

def adc_pipeline_15(vin, vref="1", etapas: int = 8, *, offsets=None) -> dict:
    """Pipeline de `etapas` de 1,5 bits más una etapa final de 2 bits.

    Entrada en `[−Vref, Vref]`. `offsets`: un par `(δ−, δ+)` por etapa (V)
    que se suma a los umbrales ∓Vref/4. Devuelve el código corregido y su
    valor `D·Vref`.
    """
    v, ref = Fraction(str(vin)), Fraction(str(vref))
    if ref <= 0 or not (-ref <= v <= ref):
        raise EntradaInvalida("Vref > 0 y −Vref ≤ Vin ≤ Vref")
    M = int(etapas)
    if not (1 <= M <= 24):
        raise EntradaInvalida("de 1 a 24 etapas")
    offs = [(Fraction(0), Fraction(0))] * M if offsets is None else [
        (Fraction(str(a)), Fraction(str(b))) for a, b in offsets]
    if len(offs) != M:
        raise EntradaInvalida("un par de offsets por etapa")
    r = v
    ds, residuos = [], []
    for k in range(M):
        bajo, alto = -ref / 4 + offs[k][0], ref / 4 + offs[k][1]
        d = 1 if r > alto else (-1 if r < bajo else 0)
        r = 2 * r - d * ref
        ds.append(d)
        residuos.append(r)
    # Etapa final de 2 bits (flash en −Vref/2, 0, Vref/2): niveles −¾, −¼, ¼, ¾.
    if r < -ref / 2:
        fin = Fraction(-3, 4)
    elif r < 0:
        fin = Fraction(-1, 4)
    elif r < ref / 2:
        fin = Fraction(1, 4)
    else:
        fin = Fraction(3, 4)
    # Corrección digital: suma con solape de bits (la redundancia).
    d_total = sum(Fraction(d, 2 ** (k + 1)) for k, d in enumerate(ds)) + fin / 2 ** M
    valor = d_total * ref
    error = v - valor
    cota = ref / 2 ** (M + 2)                    # medio escalón de la etapa final
    dentro = all(-ref <= x <= ref for x in residuos)
    return {
        "decisiones": tuple(ds), "residuos": tuple(residuos), "final": fin,
        "D": d_total, "valor": valor, "error": error, "cota": cota,
        "verificacion": (
            ("los residuos no salen de [−Vref, Vref]", dentro,
             f"máx |r| = {max(abs(x) for x in residuos)} V"),
            ("el error tras la corrección digital es ≤ Vref/2^(M+2)",
             abs(error) <= cota, f"|error| = {abs(error)} V, cota {cota} V"),
        ),
        "convencion": ("etapas de 1,5 bits (d ∈ {−1, 0, 1}, umbrales ±Vref/4), residuo "
                       "2r − d·Vref, etapa final de 2 bits; la corrección digital suma las "
                       "decisiones con solape; tolera offsets de comparador |δ| < Vref/4"),
    }


# ---------------------------------------------------------------------------
# Jitter de apertura
# ---------------------------------------------------------------------------

def snr_jitter(f_in, sigma_t, *, muestras: int = 4000, semilla: int = 1) -> dict:
    """SNR por jitter gaussiano de muestreo en una senoide de frecuencia `f_in`."""
    with con_precision():
        F, S = Decimal(str(f_in)), Decimal(str(sigma_t))
        if F <= 0 or S <= 0:
            raise EntradaInvalida("f y σ_t positivos")
        if muestras < 100:
            raise EntradaInvalida("al menos 100 muestras para el Monte Carlo")
        s = 2 * decimal_pi() * F * S
        aproximada = -20 * s.log10()
        exacta = -10 * (2 * (_UNO - (-(s * s) / 2).exp())).log10()
        rng = random.Random(semilla)
        acc = _CERO
        dos_pi = 2 * decimal_pi()
        for k in range(muestras):
            # Box-Muller en Decimal.
            u1, u2 = _uniforme(rng), _uniforme(rng)
            z = (-2 * u1.ln()).sqrt() * decimal_cos(dos_pi * u2)
            theta = dos_pi * Decimal(k) / Decimal(muestras) * Decimal("7.3")
            e = decimal_sin(theta + s * z) - decimal_sin(theta)
            acc += e * e
        ruido = acc / muestras
        mc = 10 * ((_UNO / 2) / ruido).log10()
        # Error típico del Monte Carlo de la potencia de ruido: ≈ √(2/N) relativo.
        tol_mc = 10 * (_UNO + 5 * (Decimal(2) / muestras).sqrt()).log10()
    return {
        "s": s, "snr_aproximada_dB": aproximada, "snr_exacta_dB": exacta,
        "snr_monte_carlo_dB": mc,
        "verificacion": (
            ("el Monte Carlo cae a menos de 5 errores típicos de la expresión exacta",
             abs(mc - exacta) <= tol_mc, f"MC {mc} dB, exacta {exacta} dB (± {tol_mc} dB)"),
        ),
        "convencion": ("jitter gaussiano blanco de σ_t sobre una senoide de amplitud 1; la "
                       "fórmula −20·log(2πfσ) es la de s ≪ 1, la exacta es "
                       "−10·log(2(1 − e^{−s²/2}))"),
    }


# ---------------------------------------------------------------------------
# Metaestabilidad del comparador
# ---------------------------------------------------------------------------

def metaestabilidad(tau, t_r, v_logica="1", v_rango="1", f_clk="1e8", *,
                    muestras: int = 20000, semilla: int = 1) -> dict:
    """Probabilidad de no resolver en `t_r`, tasa de errores y MTBF."""
    with con_precision():
        T, TR = Decimal(str(tau)), Decimal(str(t_r))
        VL, VR, F = Decimal(str(v_logica)), Decimal(str(v_rango)), Decimal(str(f_clk))
        if min(T, VL, VR, F) <= 0 or TR < 0:
            raise EntradaInvalida("τ, V_lógica, V_rango, f_clk > 0 y t_r ≥ 0")
        umbral = VL * (-TR / T).exp()
        p = min(_UNO, umbral / VR)
        tasa = F * p
        mtbf = _UNO / tasa if tasa > 0 else None
        rng = random.Random(semilla)
        fallos = 0
        for _ in range(muestras):
            dv = (2 * _uniforme(rng) - 1) * VR
            if dv == 0:
                fallos += 1
                continue
            t_reg = T * (VL / abs(dv)).ln() if abs(dv) < VL else _CERO
            fallos += t_reg > TR
        p_mc = Decimal(fallos) / muestras
        sigma = (p * (1 - p) / muestras).sqrt()
    return {
        "P": p, "tasa": tasa, "MTBF": mtbf, "P_monte_carlo": p_mc,
        "verificacion": (
            ("el Monte Carlo del tiempo de regeneración da la misma P (5σ)",
             abs(p_mc - p) <= 5 * sigma + Decimal(1) / muestras,
             f"MC {p_mc}, cerrada {p} (σ = {sigma})"),
        ),
        "convencion": ("regeneración lineal dV/dt = V/τ desde ΔV uniforme en ±V_rango; "
                       "error si no alcanza V_lógica en t_r"),
    }
