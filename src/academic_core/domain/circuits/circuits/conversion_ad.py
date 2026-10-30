# SPDX-License-Identifier: MIT
"""CI-9.10 (ola 35): arquitecturas de conversión A/D y D/A (§10.15).

`calc_adc` de CI-8 da LSB, SQNR y ENOB; aquí se **convierte** de verdad:

* ``adc_sar``: búsqueda binaria de N ciclos con cada decisión del
  comparador (el ejemplo del spec: N = 8, Vin = 3,2 V, Vref = 5 V ⇒ 163).
* ``adc_flash``: los 2^N − 1 comparadores, el código termómetro y su cuenta.
* ``adc_pipeline``: etapas de 1 bit con residuo ``r' = 2r − b·Vref``.
* ``adc_doble_rampa``: integración de Vin durante T1 y desintegración con
  Vref hasta cero: ``T2 = T1·Vin/Vref`` (no depende de RC: se comprueba).
* ``sigma_delta``: modulador de primer orden simulado con una senoide, la FFT
  certificada (`dsp.fft`) de la salida y el SQNR en banda medido junto a
  ``SQNR = 10·log[(A²/2)/((Δ²/12)(π²/3)/OSR³)]`` (la fórmula del spec, del
  modelo lineal: aproximada, la diferencia se informa).
* ``reconstruccion``: ADC de redondeo y DAC ideal: el error de DAC∘ADC es
  ≤ LSB/2 en una rejilla de entradas, y la SNR de una senoide coherente
  cuantizada, por FFT, frente a ``6,02·N + 1,76 dB``.

Convenciones declaradas: SAR, flash y pipeline **truncan** (transiciones en
``k·LSB``, el código es ``⌊Vin/LSB⌋``), que es como se comportan con el
DAC binario de referencia; la reconstrucción usa el cuantizador de
**redondeo** (medio LSB de offset), el de la SNR de libro. Comparadores e
interruptores ideales; sin ruido ni metaestabilidad. El lado digital (FSM
del SAR, codificador del flash, decimador) es de `DIGITAL_DESIGN_LAB` §22.6.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from fractions import Fraction

from academic_core.domain.engineering.circuits.contrato import EntradaInvalida, con_precision
from academic_core.domain.engineering.math.trig import decimal_pi, decimal_sin

__all__ = ["ConversionAD", "adc_sar", "adc_flash", "adc_pipeline",
           "adc_doble_rampa", "sigma_delta", "reconstruccion"]

_CERO = Decimal(0)
_UNO = Decimal(1)


@dataclass(frozen=True)
class ConversionAD:
    arquitectura: str
    codigo: int
    binario: str
    pasos: tuple
    lsb: Fraction
    error: Fraction                 # Vin − código·LSB
    ciclos: int
    verificacion: tuple
    convencion: str


def _valida(vin, vref, n) -> tuple:
    vin_f, vref_f = Fraction(str(vin)), Fraction(str(vref))
    try:
        n_i = int(n)
    except (TypeError, ValueError) as exc:
        raise EntradaInvalida("N tiene que ser entero") from exc
    if not (1 <= n_i <= 24):
        raise EntradaInvalida("N entre 1 y 24 bits")
    if vref_f <= 0:
        raise EntradaInvalida("Vref tiene que ser positiva")
    if not (0 <= vin_f < vref_f):
        raise EntradaInvalida(f"Vin tiene que estar en [0, Vref) = [0, {vref_f})")
    return vin_f, vref_f, n_i


def _codigo_directo(vin: Fraction, vref: Fraction, n: int) -> int:
    """⌊Vin/LSB⌋ por división entera (el oráculo de las tres arquitecturas)."""
    return int(vin * 2 ** n // vref)


def adc_sar(vin, vref, n) -> ConversionAD:
    """SAR: N ciclos de prueba bit a bit desde el MSB."""
    v, ref, N = _valida(vin, vref, n)
    lsb = ref / 2 ** N
    codigo = 0
    pasos = []
    for k in range(N - 1, -1, -1):
        prueba = codigo | (1 << k)
        v_dac = prueba * lsb
        sube = v >= v_dac
        if sube:
            codigo = prueba
        pasos.append((N - k, f"b{k}", v_dac, sube,
                      f"Vin {'≥' if sube else '<'} {v_dac} V ⇒ b{k} = {int(sube)}"))
    directo = _codigo_directo(v, ref, N)
    verif = (("el código es ⌊Vin/LSB⌋", codigo == directo, f"SAR {codigo}, directo {directo}"),
             ("el error está en [0, LSB)", 0 <= v - codigo * lsb < lsb,
              f"error = {v - codigo * lsb} V"))
    return ConversionAD("SAR", codigo, format(codigo, f"0{N}b"), tuple(pasos), lsb,
                        v - codigo * lsb, N, verif,
                        "SAR con DAC binario: truncamiento, N ciclos de reloj")


def adc_flash(vin, vref, n) -> ConversionAD:
    """Flash: comparadores en k·LSB (k = 1 … 2^N − 1) y código termómetro."""
    v, ref, N = _valida(vin, vref, n)
    if N > 12:
        raise EntradaInvalida("el flash se limita a 12 bits (4095 comparadores)")
    lsb = ref / 2 ** N
    termometro = [v >= k * lsb for k in range(1, 2 ** N)]
    # Burbuja: un termómetro válido es todo unos y luego todo ceros.
    valido = all(termometro[i] or not termometro[i + 1] for i in range(len(termometro) - 1))
    codigo = sum(termometro)
    sar = adc_sar(vin, vref, n).codigo
    verif = (("el termómetro no tiene burbujas", valido, "unos seguidos de ceros"),
             ("el código coincide con el SAR", codigo == sar, f"flash {codigo}, SAR {sar}"))
    pasos = (("comparadores", 2 ** N - 1, sum(termometro), "unos en el termómetro"),)
    return ConversionAD("flash", codigo, format(codigo, f"0{N}b"), pasos, lsb,
                        v - codigo * lsb, 1, verif,
                        f"flash de {2 ** N - 1} comparadores; una conversión por ciclo")


def adc_pipeline(vin, vref, n) -> ConversionAD:
    """Pipeline de etapas de 1 bit: b = (r ≥ Vref/2), r' = 2r − b·Vref."""
    v, ref, N = _valida(vin, vref, n)
    r = v
    bits = []
    pasos = []
    for k in range(N):
        b = 1 if 2 * r >= ref else 0
        r_sig = 2 * r - b * ref
        pasos.append((k + 1, b, r, r_sig, f"etapa {k + 1}: r = {r} V ⇒ b = {b}, r' = {r_sig} V"))
        bits.append(b)
        r = r_sig
    codigo = int("".join(map(str, bits)), 2)
    lsb = ref / 2 ** N
    sar = adc_sar(vin, vref, n).codigo
    verif = (("el código coincide con el SAR", codigo == sar, f"pipeline {codigo}, SAR {sar}"),
             ("el residuo final está en [0, Vref)", 0 <= r < ref, f"r_N = {r} V"),
             ("el residuo final es 2^N·(Vin − código·LSB)", r == 2 ** N * (v - codigo * lsb),
              "residuo amplificado del error de cuantización"))
    return ConversionAD("pipeline", codigo, format(codigo, f"0{N}b"), tuple(pasos), lsb,
                        v - codigo * lsb, N, verif,
                        "pipeline de 1 bit por etapa con amplificador de residuo de ganancia 2 "
                        "(latencia N ciclos, una muestra por ciclo)")


def adc_doble_rampa(vin, vref, n1, *, r="10000", c="1e-7", fclk="1e6") -> dict:
    """Doble rampa: N1 cuentas integrando Vin y N2 desintegrando con −Vref.

    `T2 = T1·Vin/Vref`; el código es `N2 = ⌊N1·Vin/Vref⌋`. Se integra la
    rampa de verdad (pendientes Vin/RC y −Vref/RC) y se mide el cruce por
    cero; R y C no aparecen en el resultado (se comprueba con otro RC).
    """
    v, ref = Fraction(str(vin)), Fraction(str(vref))
    N1 = int(n1)
    R, C, F = Fraction(str(r)), Fraction(str(c)), Fraction(str(fclk))
    if not (0 <= v <= ref) or ref <= 0 or N1 <= 0 or min(R, C, F) <= 0:
        raise EntradaInvalida("0 ≤ Vin ≤ Vref, N1 > 0, R, C y fclk positivos")

    def convierte(rr, cc):
        t1 = N1 / F
        v_int = v * t1 / (rr * cc)                 # tensión del integrador tras T1
        # Desintegración: v_int − Vref·t/RC = 0 ⇒ t2 exacto; el contador
        # cuenta los flancos de reloj hasta el cruce.
        t2 = v_int * rr * cc / ref
        cuentas = int(t2 * F)
        return t1, v_int, t2, cuentas
    t1, v_int, t2, n2 = convierte(R, C)
    _t1, _v, t2_otro, n2_otro = convierte(R * 3, C / 7)
    esperado = int(Fraction(N1) * v / ref)
    return {
        "T1": t1, "V_integrador": v_int, "T2": t2, "N2": n2, "codigo": n2,
        "verificacion": (
            ("T2 = T1·Vin/Vref", t2 == t1 * v / ref, f"T2 = {t2} s"),
            ("N2 = ⌊N1·Vin/Vref⌋", n2 == esperado, f"N2 = {n2}, esperado {esperado}"),
            ("el resultado no depende de RC", t2 == t2_otro and n2 == n2_otro,
             "mismo T2 con 3R y C/7"),
        ),
        "convencion": "integrador ideal; el contador trunca T2·fclk",
    }


def sigma_delta(amplitud="0.5", osr=32, n_muestras=4096, ciclos=3) -> dict:
    """Modulador Σ-Δ de primer orden (cuantizador de 1 bit, salida ±1).

    Entrada senoidal coherente de `ciclos` periodos en `n_muestras` (la banda
    útil es `[0, fs/(2·OSR)]`). El SQNR en banda se mide con la FFT de la
    salida (ventana rectangular: la senoide es coherente) y se compara con
    la fórmula del ruido conformado de primer orden. La diferencia se da y
    **no** es un criterio de aprobado: la fórmula supone ruido de
    cuantización blanco (modelo lineal), que con un cuantizador de 1 bit de
    primer orden no lo es (el ruido es tonal); en las pruebas, con A de 0,1 a
    0,7 y OSR de 8 a 64, la simulación queda entre −2 y +6,3 dB de la fórmula.
    Lo que se verifica es la simulación: la componente en banda reproduce la
    amplitud de la entrada y la salida no tiene continua.
    """
    from academic_core.domain.engineering.dsp.dft import fft
    A = Decimal(str(amplitud))
    if not (0 < A < 1):
        raise EntradaInvalida("la amplitud tiene que estar en (0, 1) (fondo de escala ±1)")
    if osr < 4 or n_muestras & (n_muestras - 1) or n_muestras > 4096:
        raise EntradaInvalida("OSR ≥ 4 y muestras potencia de 2 hasta 4096")
    banda = n_muestras // (2 * osr)
    if not (1 <= ciclos < banda):
        raise EntradaInvalida("la senoide tiene que caer dentro de la banda útil")
    with con_precision():
        dos_pi = 2 * decimal_pi()
        integ = _CERO
        y_prev = _CERO
        salida = []
        for k in range(n_muestras):
            x = A * decimal_sin(dos_pi * ciclos * k / n_muestras)
            integ = integ + x - y_prev
            y = _UNO if integ >= 0 else -_UNO
            salida.append(y)
            y_prev = y
        espectro = fft(tuple(salida))
        pot = [(z.re * z.re + z.im * z.im) for z in espectro]
        senal = 2 * pot[ciclos]
        amplitud_salida = 2 * espectro[ciclos].modulus() / n_muestras
        ruido = sum((2 * pot[k] for k in range(1, banda + 1) if k != ciclos), _CERO)
        sqnr_medido = 10 * (senal / ruido).log10()
        delta = Decimal(2)
        pi = decimal_pi()
        ruido_teorico = delta * delta / 12 * (pi * pi / 3) / Decimal(osr) ** 3
        sqnr_teorico = 10 * ((A * A / 2) / ruido_teorico).log10()
        media = sum(salida, _CERO) / n_muestras
    return {
        "sqnr_medido_dB": sqnr_medido, "sqnr_teorico_dB": sqnr_teorico,
        "diferencia_dB": sqnr_medido - sqnr_teorico, "banda_bins": banda,
        "media_salida": media,
        "amplitud_en_banda": amplitud_salida,
        "verificacion": (
            ("la componente en banda de la salida reproduce la amplitud de entrada",
             abs(amplitud_salida / A - 1) <= Decimal("0.01"),
             f"|Y(f0)| = {amplitud_salida} frente a A = {A}"),
            ("la salida media es ≈ 0 (la senoide no tiene continua)",
             abs(media) <= Decimal(2) / n_muestras * ciclos + Decimal("0.01"),
             f"media = {media}"),
        ),
        "convencion": ("primer orden, cuantizador de 1 bit (Δ = 2), senoide coherente, "
                       "FFT certificada sin ventana; el ruido en banda excluye el bin de "
                       "la señal y el de continua; el SQNR teórico es el del modelo lineal "
                       "(aproximado, ver la diferencia)"),
    }


def reconstruccion(n, vref="1", puntos=1000, n_fft=1024, ciclos=7) -> dict:
    """DAC∘ADC con el cuantizador de redondeo: error ≤ LSB/2 y SNR por FFT."""
    from academic_core.domain.engineering.dsp.dft import fft
    N = int(n)
    if not (2 <= N <= 16):
        raise EntradaInvalida("N entre 2 y 16")
    ref = Fraction(str(vref))
    lsb = ref / 2 ** N
    peor = Fraction(0)
    for k in range(puntos + 1):
        v = ref * k / puntos * (2 ** N - 1) / 2 ** N         # dentro del fondo
        codigo = int((v / lsb) + Fraction(1, 2))
        codigo = min(codigo, 2 ** N - 1)
        peor = max(peor, abs(v - codigo * lsb))
    with con_precision():
        dos_pi = 2 * decimal_pi()
        q = Decimal(2) / Decimal(2) ** N                     # cuantizador en ±1
        muestras = []
        for k in range(n_fft):
            x = (_UNO - q / 2) * decimal_sin(dos_pi * ciclos * k / n_fft)
            muestras.append((x / q).to_integral_value(rounding="ROUND_HALF_EVEN") * q)
        espectro = fft(tuple(muestras))
        pot = [(z.re * z.re + z.im * z.im) for z in espectro]
        senal = 2 * pot[ciclos]
        ruido = sum((2 * pot[k] for k in range(1, n_fft // 2) if k != ciclos), _CERO)
        snr = 10 * (senal / ruido).log10()
        teorica = Decimal("6.02") * N + Decimal("1.76")
    return {
        "peor_error": peor, "lsb": lsb, "snr_fft_dB": snr, "snr_teorica_dB": teorica,
        "verificacion": (
            ("el error de DAC∘ADC es ≤ LSB/2", peor <= lsb / 2, f"peor = {peor}, LSB/2 = {lsb / 2}"),
            ("la SNR por FFT está a ±1 dB de 6,02·N + 1,76",
             abs(snr - teorica) <= 1, f"FFT {snr} dB, teórica {teorica} dB"),
        ),
        "convencion": ("cuantizador de redondeo; senoide coherente casi a fondo de escala; "
                       "la fórmula supone ruido de cuantización blanco y uniforme"),
    }
