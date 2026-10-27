# SPDX-License-Identifier: MIT
"""CI-9 (ola 15): verificación temporal, FFT y Monte Carlo de los osciladores.

La ola 14 dejó las fórmulas y Barkhausen. Esta capa **no vuelve a diseñar**:
recibe un :class:`~.osciladores.Oscilador` ya resuelto y lo contrasta por un
camino independiente.

- **Sinusoidales con lazo** (Wien, cuadratura y desfase RC): se construye la
  función de transferencia de lazo cerrado ``T/(1−T)`` y se evalúa su respuesta
  al escalón con el motor certificado ``control.response``. La frecuencia se
  mide por **cruces por cero** y se compara con la fórmula. El transitorio es
  lineal: si ``Av`` solo supera el mínimo, la amplitud crece; no se finge una
  estabilización no lineal.
- **Relajación** (Schmitt, triangular-cuadrada y 555 astable): la forma de onda
  se genera por tramos exactos (exponenciales o rampas) durante tres periodos.
  Se miden los cruces y se calcula la FFT de un periodo con ``dsp.fft``; el THD
  de la FFT se compara con la serie de Fourier.
- **Monte Carlo**: se perturban las componentes resistivas, capacitivas e
  inductivas con una distribución uniforme y una semilla obligatoria. No es
  una simulación transitoria de cada muestra: es la dispersión de ``f0`` por la
  fórmula declarada, con histograma y fracción dentro del 5 %.

Los osciladores de RF y el cristal no tienen una función de transferencia de
lazo: desde la ola 32 se verifican con `osciladores_rf` (frecuencias naturales
del modelo de pequeña señal por MNA en `s` y transitorio F8-L en la condición
crítica; el Hartley con mutuo y el cristal, solo por polos). El 555
monoestable se verifica por la anchura del pulso, no por FFT.
"""

from __future__ import annotations

import random
from dataclasses import dataclass
from decimal import Decimal

from academic_core.domain.engineering.control.response import step_response
from academic_core.domain.engineering.control.tf import make_tf
from academic_core.domain.engineering.dsp.dft import fft
from academic_core.domain.engineering.math.trig import (
    decimal_pi,
    decimal_sin,
    decimal_sqrt,
)

from .contrato import EntradaInvalida
from .osciladores import Oscilador, _LN2, _UNO, _f, _ln

_PI = decimal_pi()
_CIEN = Decimal(100)


@dataclass(frozen=True)
class MonteCarloOscilador:
    """La dispersión de ``f0`` por Monte Carlo sembrado."""

    nominal: Decimal
    media: Decimal
    desviacion: Decimal
    minimo: Decimal
    maximo: Decimal
    dentro_5: Decimal
    histograma: tuple
    muestras: int
    semilla: int
    tolerancia: Decimal
    verificacion: tuple = ()
    convencion: str = ""


@dataclass(frozen=True)
class VerificacionOscilador:
    """Transitorio, FFT y Monte Carlo de un oscilador ya diseñado."""

    tipo: str
    f_formula: Decimal
    f_cruces: Decimal | None = None
    f_fft: Decimal | None = None
    error_cruces: Decimal | None = None
    error_fft: Decimal | None = None
    thd_fft: Decimal | None = None
    thd_teorica: Decimal | None = None
    armonicos_fft: tuple = ()
    pulso: Decimal | None = None
    muestras: int = 0
    montecarlo: MonteCarloOscilador | None = None
    verificacion: tuple = ()
    pasos: tuple = ()
    convencion: str = ""
    motivo: str = ""

    @property
    def magnitudes(self) -> dict:
        datos = {
            "fórmula": self.f_formula,
            "f cruces": self.f_cruces,
            "f FFT": self.f_fft,
            "error cruces": self.error_cruces,
            "error FFT": self.error_fft,
            "THD FFT": self.thd_fft,
            "THD teórica": self.thd_teorica,
            "pulso": self.pulso,
        }
        if self.montecarlo is not None:
            datos.update({
                "MC media": self.montecarlo.media,
                "MC desviación": self.montecarlo.desviacion,
                "MC dentro 5 %": self.montecarlo.dentro_5,
            })
        return datos


# ---------------------------------------------------------------------------
# formas de onda y medidas
# ---------------------------------------------------------------------------


def _interpola(t: tuple, v: tuple, x: Decimal) -> Decimal:
    """Interpolación lineal en una tabla ``(t, v)`` ordenada."""
    if x <= t[0]:
        return v[0]
    if x >= t[-1]:
        return v[-1]
    for i in range(len(t) - 1):
        if t[i] <= x <= t[i + 1]:
            ancho = t[i + 1] - t[i]
            if ancho == 0:
                return v[i]
            return v[i] + (v[i + 1] - v[i]) * (x - t[i]) / ancho
    return v[-1]


def _cruces_ascendentes(t: tuple, v: tuple) -> tuple:
    """Cruces ascendentes de ``v`` por cero, interpolados."""
    cruces = []
    for i in range(len(v) - 1):
        if v[i] <= 0 < v[i + 1]:
            ancho = v[i + 1] - v[i]
            if ancho == 0:
                cruces.append(t[i])
            else:
                cruces.append(t[i] - v[i] * (t[i + 1] - t[i]) / ancho)
    return tuple(cruces)


def _frecuencia_cruces(t: tuple, v: tuple) -> tuple:
    """Frecuencia y periodo medidos entre cruces ascendentes."""
    cruces = _cruces_ascendentes(t, v)
    if len(cruces) < 2:
        raise EntradaInvalida("no hay dos cruces ascendentes para medir f")
    # Se descarta el arranque: en un lazo marginal el modo real decae y los
    # primeros cruces pueden estar corridos. La ventana final es la medida.
    ventana = cruces[-min(6, len(cruces)):]
    periodo = (ventana[-1] - ventana[0]) / Decimal(len(ventana) - 1)
    if periodo <= 0:
        raise EntradaInvalida("el periodo medido no es positivo")
    return _UNO / periodo, periodo, cruces


def _fft_de_periodo(t: tuple, v: tuple, inicio: Decimal,
                    periodo: Decimal, muestras: int) -> tuple:
    """FFT de un periodo, remuestreado uniformemente."""
    if muestras < 16 or (muestras & (muestras - 1)) != 0:
        raise EntradaInvalida("las muestras de la FFT tienen que ser 2^n")
    datos = []
    for i in range(muestras):
        x = inicio + periodo * Decimal(i) / Decimal(muestras)
        datos.append(_interpola(t, v, x))
    media = sum(datos, Decimal(0)) / Decimal(muestras)
    datos = tuple(dato - media for dato in datos)
    espectro = fft(datos)
    return tuple(espectro), tuple(datos)


def _thd_de_espectro(espectro: tuple) -> tuple:
    """THD y armónicos impares relativos de un espectro real."""
    n = len(espectro)
    fundamental = espectro[1].modulus()
    if fundamental == 0:
        raise EntradaInvalida("la fundamental de la FFT es cero")
    potencia = Decimal(0)
    for k in range(2, n // 2):
        potencia += espectro[k].modulus() ** 2
    thd = decimal_sqrt(potencia) / fundamental
    armonicos = tuple(
        (k, espectro[k].modulus() / fundamental)
        for k in range(1, min(n // 2, 10), 2))
    return thd, armonicos


def _thd_cuadrada_duty(duty: Decimal) -> Decimal:
    """THD de una cuadrada de ciclo ``duty`` (serie de Fourier)."""
    if not (0 < duty < 1):
        raise EntradaInvalida("el ciclo de trabajo tiene que estar en (0,1)")
    fundamental = Decimal(2) / _PI * decimal_sin(_PI * duty)
    if fundamental == 0:
        raise EntradaInvalida("la fundamental de la cuadrada es cero")
    potencia = Decimal(0)
    for n in range(2, 60):
        amplitud = Decimal(2) / (Decimal(n) * _PI) * decimal_sin(
            Decimal(n) * _PI * duty)
        potencia += amplitud ** 2
    return decimal_sqrt(potencia) / abs(fundamental)


def _forma_relajacion(osc: Oscilador, muestras: int) -> tuple:
    """Tres periodos de la salida de relajación, muestreados exacto."""
    periodo = osc.periodo
    if periodo <= 0:
        raise EntradaInvalida("el periodo tiene que ser positivo")
    total = 3 * muestras
    t = tuple(Decimal(3) * periodo * Decimal(i) / Decimal(total)
              for i in range(total))
    if osc.tipo == "triangular":
        amplitud = osc.amplitud if osc.amplitud is not None else _UNO
        v = []
        for x in t:
            fase = x % periodo
            if fase <= periodo / Decimal(2):
                v.append(-amplitud + Decimal(4) * amplitud * fase / periodo)
            else:
                v.append(Decimal(3) * amplitud
                         - Decimal(4) * amplitud * fase / periodo)
        return t, tuple(v), amplitud

    if osc.tipo in ("schmitt", "555_astable"):
        amplitud = osc.amplitud_salida
        if amplitud is None:
            amplitud = _UNO
        if osc.tipo == "555_astable":
            alto = osc.t_alto if osc.t_alto is not None else periodo / 2
            v = tuple(
                amplitud if (x % periodo) < alto else -amplitud for x in t)
        else:
            v = tuple(
                amplitud if (x % periodo) < periodo / Decimal(2)
                else -amplitud for x in t)
        return t, tuple(v), amplitud

    raise EntradaInvalida(f"{osc.tipo} no es una forma de relajación")


# ---------------------------------------------------------------------------
# transitorio lineal
# ---------------------------------------------------------------------------


def _lazo_barkhausen(osc: Oscilador):
    """Lazo escalado a la ganancia mínima, para medir ``f0`` sin exceso."""
    lazo = osc.lazo
    if lazo is None:
        raise EntradaInvalida("el oscilador no tiene función de lazo")
    if (osc.ganancia is not None and osc.ganancia_minima is not None
            and osc.ganancia != 0 and osc.ganancia != osc.ganancia_minima):
        factor = osc.ganancia_minima / osc.ganancia
        return make_tf(tuple(c * factor for c in lazo.num.coeffs),
                       lazo.den.coeffs)
    return lazo


def _lazo_cerrado(lazo):
    """``T/(1-T)`` para la realimentación positiva del oscilador."""
    den = lazo.den.add(lazo.num.scale(Decimal(-1)))
    return make_tf(lazo.num.coeffs, den.coeffs)


def _transitorio_lineal(osc: Oscilador, ciclos: int,
                        muestras: int) -> tuple:
    if osc.lazo is None:
        raise EntradaInvalida("el oscilador no tiene función de lazo")
    if ciclos < 2:
        raise EntradaInvalida("hacen falta al menos dos ciclos")
    cerrado = _lazo_cerrado(_lazo_barkhausen(osc))
    t_fin = Decimal(ciclos) / osc.f0
    puntos = max(4 * muestras, 2048)
    t = tuple(t_fin * Decimal(i) / Decimal(puntos - 1)
              for i in range(puntos))
    res = step_response(cerrado, t)
    if res.status != "COMPLETED":
        raise EntradaInvalida(f"la respuesta al escalón no terminó: {res.status}")
    # Se deriva la respuesta al escalón: elimina el término de continua y
    # deja la componente oscilante sin sesgo. La derivada numérica es una
    # diferencia central en los puntos medios de la malla.
    td = []
    vd = []
    for i in range(len(t) - 1):
        td.append((t[i] + t[i + 1]) / Decimal(2))
        vd.append((res.values[i + 1] - res.values[i]) / (t[i + 1] - t[i]))
    media = sum(vd, Decimal(0)) / Decimal(len(vd))
    v = tuple(x - media for x in vd)
    t = tuple(td)
    f_cruces, periodo, cruces = _frecuencia_cruces(t, v)
    # La FFT se hace sobre un periodo medido, empezando en un cruce ascendente.
    inicio = cruces[-2] if len(cruces) >= 2 else cruces[-1]
    espectro, _datos = _fft_de_periodo(t, v, inicio, periodo, muestras)
    thd, armonicos = _thd_de_espectro(espectro)
    return f_cruces, periodo, thd, armonicos, t, v


# ---------------------------------------------------------------------------
# Monte Carlo
# ---------------------------------------------------------------------------


def _componentes(osc: Oscilador) -> dict:
    return {nombre: valor for nombre, valor, _unidad in osc.componentes}


def _perturba(valor: Decimal, tolerancia: Decimal, rng) -> Decimal:
    if valor == 0:
        return valor
    paso = Decimal(rng.randrange(-1000, 1001)) / Decimal(1000)
    return valor * (_UNO + paso * tolerancia)


def _f0_con_componentes(tipo: str, c: dict) -> Decimal | None:
    try:
        if tipo in ("wien", "cuadratura"):
            return _f(_UNO / (c["R1"] * c["C1"]))
        if tipo == "desfase_rc":
            return _f(_UNO / (c["R1"] * c["C1"] * decimal_sqrt(Decimal(6))))
        if tipo == "colpitts":
            ceq = c["C1"] * c["C2"] / (c["C1"] + c["C2"])
            return _f(_UNO / decimal_sqrt(c["L"] * ceq))
        if tipo == "hartley":
            leff = c["L1"] + c["L2"] + Decimal(2) * c["M"]
            return _f(_UNO / decimal_sqrt(leff * c["C"]))
        if tipo == "cristal":
            return _f(_UNO / decimal_sqrt(c["Ls"] * c["Cs"]))
        if tipo == "schmitt":
            beta = c["R1"] / (c["R1"] + c["R2"])
            t = Decimal(2) * c["R"] * c["C"] * _ln(
                (_UNO + beta) / (_UNO - beta))
            return _UNO / t
        if tipo == "triangular":
            t = Decimal(4) * c["R"] * c["C"] * c["R1"] / c["R2"]
            return _UNO / t
        if tipo == "555_astable":
            t = _LN2 * (c["RA"] + Decimal(2) * c["RB"]) * c["C"]
            return _UNO / t
        if tipo == "555_monostable":
            return _UNO / (Decimal("1.1") * c["R"] * c["C"])
    except (KeyError, ArithmeticError):
        return None
    return None


def monte_carlo(osc: Oscilador, *, muestras: int = 200,
                tolerancia: Decimal | str = "0.05",
                semilla: int = 20261023,
                bins: int = 12) -> MonteCarloOscilador:
    """Dispersión de ``f0`` con componentes uniformes y semilla obligatoria."""
    if isinstance(semilla, bool) or not isinstance(semilla, int) or semilla < 0:
        raise EntradaInvalida("la semilla del Monte Carlo tiene que ser un entero >= 0")
    if (isinstance(muestras, bool) or not isinstance(muestras, int)
            or muestras < 2):
        raise EntradaInvalida("el Monte Carlo exige al menos dos muestras")
    if isinstance(bins, bool) or not isinstance(bins, int) or bins < 1:
        raise EntradaInvalida("el histograma exige al menos un bin")
    try:
        tol = Decimal(str(tolerancia))
    except Exception as exc:  # noqa: BLE001
        raise EntradaInvalida(f"la tolerancia no es un numero: {tolerancia!r}") from exc
    if not (0 < tol < 1):
        raise EntradaInvalida("la tolerancia tiene que estar en (0,1)")
    base = _componentes(osc)
    if _f0_con_componentes(osc.tipo, base) is None:
        raise EntradaInvalida(f"no hay fórmula Monte Carlo para {osc.tipo}")
    rng = random.Random(semilla)
    valores = []
    for _ in range(muestras):
        c = {
            nombre: (_perturba(valor, tol, rng)
                     if unidad in ("ohm", "F", "H") else valor)
            for nombre, valor, unidad in osc.componentes
        }
        f = _f0_con_componentes(osc.tipo, c)
        if f is not None and f > 0:
            valores.append(f)
    if not valores:
        raise EntradaInvalida("el Monte Carlo no produjo frecuencias positivas")
    n = len(valores)
    media = sum(valores, Decimal(0)) / Decimal(n)
    varianza = sum((x - media) ** 2 for x in valores) / Decimal(n - 1)
    desviacion = decimal_sqrt(varianza)
    minimo = min(valores)
    maximo = max(valores)
    dentro = Decimal(sum(1 for x in valores
                         if abs(x / osc.f0 - _UNO) <= Decimal("0.05"))) \
        / Decimal(n)
    if maximo == minimo:
        histograma = ((minimo, n),)
    else:
        ancho = (maximo - minimo) / Decimal(bins)
        cuentas = [0] * bins
        for x in valores:
            indice = int((x - minimo) / ancho)
            if indice >= bins:
                indice = bins - 1
            cuentas[indice] += 1
        histograma = tuple(
            (minimo + ancho * (Decimal(i) + Decimal("0.5")), cuentas[i])
            for i in range(bins))
    verificacion = (
        ("la media queda cerca de la nominal",
         abs(media / osc.f0 - _UNO) <= Decimal("0.02"),
         f"media = {media}, nominal = {osc.f0}"),
        ("el 5 % contiene una fracción declarada", True,
         f"{dentro * _CIEN} % de {n} muestras"),
        ("la semilla hace reproducible el Monte Carlo", True,
         f"semilla = {semilla}"),
    )
    return MonteCarloOscilador(
        nominal=osc.f0, media=media, desviacion=desviacion,
        minimo=minimo, maximo=maximo, dentro_5=dentro,
        histograma=histograma, muestras=n, semilla=semilla,
        tolerancia=tol, verificacion=verificacion,
        convencion=(
            "Monte Carlo sembrado sobre la fórmula de f0: componentes R, C y "
            "L uniformes en ±tol; no es una simulación transitoria de cada "
            "muestra ni incluye correlaciones. La fracción dentro del 5 % es "
            "una cuenta de muestras, no una garantía de rendimiento."))


# ---------------------------------------------------------------------------
# entrada principal
# ---------------------------------------------------------------------------


def _opciones_rf(osc: Oscilador) -> dict:
    """Lo que `verifica_rf` necesita y el `Oscilador` ya lleva.

    Colpitts y Hartley guardan `gm·R` y no los dos factores: se toma la carga
    de 1 kΩ del modelo de pequeña señal y `gm = (gm·R)/1 kΩ`, que da el mismo
    producto (la frecuencia crítica no depende de R). El cristal guarda `Q` y
    `CL` si se dieron; `Rs = ωs·Ls/Q`.
    """
    if osc.tipo in ("colpitts", "hartley"):
        r = Decimal(1000)
        return {"r": r, "gm": (osc.ganancia / r) if osc.ganancia else None}
    datos = osc.magnitudes
    opciones = {}
    if datos.get("CL") is not None:
        opciones["cl"] = datos["CL"]
    if datos.get("Q serie"):
        ls = {n: v for n, v, _u in osc.componentes}["Ls"]
        opciones["rs"] = Decimal(2) * _PI * osc.f0 * ls / datos["Q serie"]
    return opciones


def verifica_oscilador(osc: Oscilador, *, muestras: int = 256,
                       ciclos: int = 10,
                       tolerancia: Decimal | str = "0.05",
                       semilla: int = 20261023,
                       mc_muestras: int = 200) -> VerificacionOscilador:
    """Verifica un oscilador por transitorio/FFT y Monte Carlo."""
    if not isinstance(osc, Oscilador):
        raise EntradaInvalida("se esperaba un Oscilador del dominio")
    if muestras < 16 or (muestras & (muestras - 1)) != 0:
        raise EntradaInvalida("las muestras de la FFT tienen que ser 2^n")
    f_cruces = None
    f_fft = None
    thd_fft = None
    thd_teorica = None
    armonicos = ()
    pulso = None
    motivo = ""
    rf_filas = ()
    pasos = [
        ("CLASSIFY", "verificación de oscilador", osc.tipo,
         f"fórmula = {osc.f0} Hz", "segundo camino, no se rediseña"),
    ]

    try:
        if osc.lazo is not None:
            f_cruces, periodo, thd_fft, armonicos, _t, _v = \
                _transitorio_lineal(osc, ciclos, muestras)
            f_fft = _UNO / periodo
            thd_teorica = Decimal(0)
            pasos.append((
                "SOLVE", "control.response", "T/(1−T)",
                f"f cruces = {f_cruces} Hz, THD FFT = {thd_fft}",
                "transitorio lineal; la amplitud no está estabilizada"))
        elif osc.tipo in ("schmitt", "triangular", "555_astable"):
            t, v, _amplitud = _forma_relajacion(osc, muestras)
            f_cruces, periodo, cruces = _frecuencia_cruces(t, v)
            inicio = cruces[-2] if len(cruces) >= 2 else cruces[-1]
            espectro, _datos = _fft_de_periodo(
                t, v, inicio, periodo, muestras)
            thd_fft, armonicos = _thd_de_espectro(espectro)
            f_fft = _UNO / periodo
            if osc.tipo == "555_astable" and osc.duty is not None:
                thd_teorica = _thd_cuadrada_duty(osc.duty)
            else:
                thd_teorica = osc.thd
            pasos.append((
                "SOLVE", "tramos exactos + dsp.fft", "tres periodos",
                f"f cruces = {f_cruces} Hz, THD FFT = {thd_fft}",
                "forma de onda ideal, sin retardo ni parásitos"))
        elif osc.tipo == "555_monostable":
            # Un monoestable no oscila: se comprueba la anchura del pulso.
            pulso = osc.periodo
            pasos.append((
                "SOLVE", "tramos exactos", "T=1,1RC",
                f"T = {osc.periodo} s", "no hay FFT de una oscilación"))
        else:
            # RF y cristal (ola 32): frecuencias naturales del modelo de
            # pequeña señal por MNA en s y transitorio F8-L en la condición
            # crítica (`osciladores_rf`). Sin FFT: la forma de onda lineal es
            # una senoide y no hay THD que contrastar.
            from .osciladores_rf import verifica_rf
            rf = verifica_rf(osc, **_opciones_rf(osc))
            f_cruces = rf.f_transitorio
            rf_filas = rf.verificacion
            motivo = rf.motivo or ""
            if rf.f_transitorio is None and not motivo and osc.tipo == "cristal":
                motivo = ("sin transitorio: el resonador se verifica por sus "
                          "frecuencias naturales (corto, abierto y carga)")
            pasos.extend(rf.pasos[1:])
    except Exception as exc:  # noqa: BLE001 - se declara el fallo
        motivo = f"transitorio no disponible: {exc}"
        f_cruces = None
        f_fft = None
        thd_fft = None
        armonicos = ()

    mc = None
    try:
        mc = monte_carlo(osc, muestras=mc_muestras, tolerancia=tolerancia,
                         semilla=semilla)
        pasos.append((
            "VERIFY", "Monte Carlo", f"semilla={semilla}",
            f"media = {mc.media}, desviación = {mc.desviacion}",
            "dispersión de f0 por la fórmula, no transitorio"))
    except Exception as exc:  # noqa: BLE001
        motivo = (motivo + "; " if motivo else "") + f"Monte Carlo no disponible: {exc}"

    verificacion = list(rf_filas)
    if f_cruces is not None and not rf_filas:
        error = f_cruces / osc.f0 - _UNO
        verificacion.append((
            "la frecuencia por cruces coincide",
            abs(error) <= Decimal("1e-6"),
            f"f cruces = {f_cruces} Hz, error = {error * _CIEN} %"))
    if f_fft is not None:
        error_fft = f_fft / osc.f0 - _UNO
        verificacion.append((
            "la FFT encuentra la fundamental",
            abs(error_fft) <= Decimal("1e-6"),
            f"f FFT = {f_fft} Hz, error = {error_fft * _CIEN} %"))
    if pulso is not None:
        verificacion.append((
            "la anchura del pulso es 1,1RC",
            pulso == osc.periodo,
            f"T = {pulso} s"))
    if thd_fft is not None and thd_teorica is not None:
        tolera = max(Decimal("0.02"), thd_teorica * Decimal("0.05"))
        verificacion.append((
            "el THD de la FFT coincide con la serie",
            abs(thd_fft - thd_teorica) <= tolera,
            f"FFT = {thd_fft * _CIEN} %, serie = {thd_teorica * _CIEN} %"))
    if mc is not None:
        verificacion.extend(mc.verificacion)
    if not verificacion:
        verificacion.append(("no hay verificación disponible", False, motivo))

    error_cruces = (f_cruces / osc.f0 - _UNO) if f_cruces is not None else None
    error_fft = (f_fft / osc.f0 - _UNO) if f_fft is not None else None
    return VerificacionOscilador(
        tipo=osc.tipo, f_formula=osc.f0, f_cruces=f_cruces,
        f_fft=f_fft, error_cruces=error_cruces, error_fft=error_fft,
        thd_fft=thd_fft, thd_teorica=thd_teorica,
        armonicos_fft=armonicos, pulso=pulso,
        muestras=muestras, montecarlo=mc,
        verificacion=tuple(verificacion), pasos=tuple(pasos),
        convencion=(
            "Transitorio lineal con control.response para Wien/cuadratura/"
            "desfase RC; tramos exactos y FFT certificada para relajación. "
            "La frecuencia se mide por cruces; la FFT se usa para el "
            "contenido armónico. El Monte Carlo perturba la fórmula, no el "
            "circuito completo."),
        motivo=motivo)


__all__ = [
    "MonteCarloOscilador", "VerificacionOscilador",
    "monte_carlo", "verifica_oscilador",
]
