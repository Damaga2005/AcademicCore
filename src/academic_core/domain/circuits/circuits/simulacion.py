# SPDX-License-Identifier: MIT
"""CI-6 núcleo (§8): todos los análisis con pasos y segundo camino.

Orquesta los motores certificados (OP por CI-1, barridos DC/paramétricos,
AC, transitorio, Monte Carlo, peor caso, sensibilidad) con traza común,
medidas sobre formas de onda (§8.9.4: media, eficaz, pico, subida 10–90)
y verificación por camino independiente en cada análisis. Sin ruido
numérico (llega con los modelos de CI-9) y sin gráficas (CI-7).
"""

from __future__ import annotations

import hashlib
import math
from dataclasses import dataclass, field
from decimal import Decimal

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.errors import AcademicCoreError
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from academic_core.domain.circuits.circuits.invariantes import (
    InvarianteRota,
)
from academic_core.domain.circuits.circuits.pasos import Traza

TIPOS = ("OP", "DC", "AC", "TRAN", "MC", "WORST", "SENS", "PARAM", "TF", "LAZO",
         "OBJETIVO", "OPTIM", "NOISE")

#: §8.7.3: tope de esquinas que el segundo camino del peor caso recorre todas
#: (2⁶); por encima solo se recalculan las dos esquinas extremas, y se dice.
MAX_ESQUINAS_EXHAUSTIVO = 64


class SimulacionSinSolucion(AcademicCoreError):
    """§8.14: el circuito no tiene solución (o no única) en este análisis.

    Código estable `AC-SIM-001`. El mensaje ya trae las causas en el lenguaje
    del circuito (DRC de §7.8, vía `resolver_dc`) y lo que se puede hacer."""

    code = "AC-SIM-001"
    category = "simulation"


@dataclass(frozen=True)
class Analisis:
    """Qué correr, como dato (no como llamada)."""

    tipo: str
    params: dict = field(default_factory=dict)

    def __post_init__(self):
        if self.tipo not in TIPOS:
            raise EntradaInvalida(
                f"análisis {self.tipo!r}; son {', '.join(TIPOS)}")


@dataclass
class ResultadoSim:
    tipo: str
    puntos: list = field(default_factory=list)  # [(x, y)] Decimal
    etiqueta_x: str = ""
    etiqueta_y: str = ""
    medidas: dict = field(default_factory=dict)
    segundo: str = ""
    digest: str = ""
    traza: Traza = field(default_factory=Traza)
    informe: object = None        # SimulationReport (§8.11), lo pone `corre`


#: Tope de muestras del espectro (la DFT es O(N^2) ✓).
TOPO_ESPECTRO = 256


#: Convención de las amplitudes del espectro.
CONVENCION_ESPECTRO = (
    "amplitud de pico de cada componente, espectro de una cara "
    "(2·|X[k]|/N; |X[0]|/N en continua y en Nyquist), en dB re 1 unidad; "
    "ventana rectangular: una frecuencia que no cae en un bin sale hasta "
    "3,9 dB por debajo y reparte su energía en los bins vecinos")

#: Margen relativo con el que el paso de muestreo se da por uniforme.
_TOLERANCIA_PASO = Decimal("1e-6")

#: Potencia alterna fuera de la banda válida a partir de la cual se avisa.
_AVISO_FUERA = 0.01


@dataclass(frozen=True)
class Espectro:
    """El espectro de una onda: los puntos (frecuencia, dB) y su detalle.

    Solo lleva las frecuencias de ``0`` a ``f_max``: por encima de ``f_max``
    el espectro no es fiable (Nyquist o la banda de paso del filtro
    antialiasing) y no se muestra.
    """

    puntos: tuple = ()            # ((frecuencia Hz, dB), ...)
    fs: Decimal = Decimal(0)     # la frecuencia de muestreo efectiva
    n_muestras: int = 0
    n_usadas: int = 0
    detalle: str = ""
    status: str = "SOLVED"
    f_max: Decimal = Decimal(0)  # la frecuencia más alta representada
    potencia_fuera: Decimal = Decimal(0)  # fracción de potencia alterna > f_max
    convencion: str = CONVENCION_ESPECTRO
    # CI-7 (reapertura, §8.10): la ventana y la resolución del analizador.
    ventana: str = "rectangular"
    delta_f: Decimal = Decimal(0)    # Δf = fs/N (separación de los bins)
    enbw_bins: Decimal = Decimal(1)  # ancho de banda equivalente de ruido, en bins
    rbw: Decimal = Decimal(0)        # RBW = ENBW·Δf


#: Convención con ventana distinta de la rectangular.
CONVENCION_ESPECTRO_VENTANA = (
    "amplitud de pico de cada componente, espectro de una cara "
    "(2·|Σ w·x·e^(−jωt)|/Σw: corregida por la ganancia coherente de la "
    "ventana {ventana}; |·|/Σw en continua y en Nyquist), en dB re 1 unidad; "
    "la ventana baja la fuga lejana a costa de ensanchar el lóbulo principal "
    "(RBW = ENBW·Δf)")


def _filtro_antialias(paso: int) -> tuple:
    """Paso bajo FIR de fase lineal para diezmar por ``paso`` sin aliasing.

    Sinc enventanada con Blackman (atenuación ≈ 74 dB en la banda de rechazo),
    corte en ``0,4/paso`` ciclos por muestra y banda de transición de
    ``±0,1/paso``: deja pasar hasta ``0,6`` de la nueva Nyquist y rechaza
    desde la nueva Nyquist, de modo que nada que se pliegue cae dentro de la
    banda que se muestra. Ganancia unidad en continua.
    """
    mitad = 14 * paso                # L = 28·paso + 1 ≈ 5,5/(0,2/paso)
    corte = 0.4 / paso
    coefs = []
    for i in range(-mitad, mitad + 1):
        sinc = 2 * corte if i == 0 else math.sin(2 * math.pi * corte * i) / (math.pi * i)
        n = i + mitad
        ventana = (0.42 - 0.5 * math.cos(2 * math.pi * n / (2 * mitad))
                   + 0.08 * math.cos(4 * math.pi * n / (2 * mitad)))
        coefs.append(sinc * ventana)
    total = sum(coefs)
    return tuple(c / total for c in coefs)


def _varianza(xs) -> float:
    media = sum(xs) / len(xs)
    return sum((x - media) ** 2 for x in xs) / len(xs)


def espectro_de_onda(tiempos, valores, max_puntos: int = TOPO_ESPECTRO,
                     ventana: str = "rectangular") -> Espectro:
    """El espectro de amplitudes de una onda muestreada.

    ``tiempos`` y ``valores`` son las muestras (en Decimal), con paso
    uniforme. Se calcula la DFT con el motor del mathlab y se devuelven las
    frecuencias (exactas) y las amplitudes en dB según
    ``CONVENCION_ESPECTRO`` (numéricas, en ``float``: declarado).

    Si las muestras superan ``max_puntos`` se diezman, pero **antes** pasan
    por un filtro antialiasing (``_filtro_antialias``): diezmar sin filtrar
    pliega las componentes altas sobre las bajas y da picos falsos. Tras
    diezmar solo se muestra hasta ``0,6`` de la nueva Nyquist, y si una parte
    apreciable de la potencia alterna queda por encima, se dice cuánta.

    ``ventana`` (``sim_fourier.VENTANAS``: rectangular, hann,
    blackman-harris) multiplica las muestras usadas antes de la DFT y la
    amplitud se corrige por su ganancia coherente ``Σw``. El resultado lleva
    la resolución del analizador (§8.10): ``Δf = fs/N`` y
    ``RBW = ENBW·Δf`` con ``ENBW = N·Σw²/(Σw)²`` bins.
    """
    from academic_core.domain.circuits.circuits.sim_fourier import (
        VENTANAS,
        _ventana,
    )
    from academic_core.domain.circuits.mathlab.senales_dtft_dft import dft
    if ventana not in VENTANAS:
        raise EntradaInvalida(f"ventana {ventana!r}: use {', '.join(VENTANAS)}")
    if not tiempos or len(tiempos) != len(valores):
        raise EntradaInvalida("el espectro necesita muestras parejas")
    n = len(valores)
    if n < 4:
        raise EntradaInvalida("el espectro necesita al menos cuatro muestras")
    instantes = [Decimal(str(t)) for t in tiempos]
    dt = (instantes[-1] - instantes[0]) / Decimal(n - 1)
    if dt <= 0:
        raise EntradaInvalida("las muestras no avanzan en el tiempo")
    for a, b in zip(instantes, instantes[1:]):
        if abs((b - a) - dt) > dt * _TOLERANCIA_PASO:
            raise EntradaInvalida(
                "el espectro necesita un paso de muestreo uniforme; "
                f"entre {a} s y {b} s el paso es {b - a} s y la media {dt} s")
    fs = Decimal(1) / dt
    crudos = [float(v) for v in valores]
    paso = 1
    potencia_fuera = 0.0
    if n > max_puntos:
        paso = (n + max_puntos - 1) // max_puntos
        coefs = _filtro_antialias(paso)
        mitad = len(coefs) // 2
        centros = list(range(mitad, n - mitad, paso))[:max_puntos]
        if len(centros) < 4:
            raise EntradaInvalida(
                f"con {n} muestras y un tope de {max_puntos} no quedan "
                "muestras suficientes tras el filtro antialiasing")
        muestreados = [sum(c * crudos[k - mitad + j] for j, c in enumerate(coefs))
                       for k in centros]
        tramo = crudos[centros[0]:centros[-1] + 1]
        var_original = _varianza(tramo)
        if var_original > 0:
            potencia_fuera = max(0.0, 1 - _varianza(muestreados) / var_original)
        fs = fs / Decimal(paso)
        f_max = fs * Decimal("0.3")          # 0,6 de la nueva Nyquist
    else:
        muestreados = crudos
        f_max = fs / 2
    usadas = len(muestreados)
    pesos = _ventana(ventana, usadas)
    suma_w = sum(pesos)
    enbw = usadas * sum(w * w for w in pesos) / (suma_w * suma_w)
    transformada = dft([w * x for w, x in zip(pesos, muestreados)])
    puntos = []
    for indice in range(usadas // 2 + 1):
        frecuencia = fs * Decimal(indice) / Decimal(usadas)
        if frecuencia > f_max:
            break
        borde = indice == 0 or 2 * indice == usadas
        amplitud = abs(transformada[indice]) / suma_w * (1 if borde else 2)
        if amplitud <= 0:
            puntos.append((frecuencia, Decimal("-999")))
        else:
            puntos.append((frecuencia, Decimal(str(20 * math.log10(amplitud)))))
    detalle = f"{usadas} muestras de {n}"
    if paso > 1:
        detalle += (f" (filtro antialiasing y diezmado cada {paso}; "
                    f"se muestra hasta {float(f_max):.6g} Hz)")
        if potencia_fuera > _AVISO_FUERA:
            detalle += (f"; el {100 * potencia_fuera:.3g} % de la potencia "
                        f"alterna está por encima de {float(f_max):.6g} Hz y "
                        "no se representa: reduce el tramo o sube el tope")
    delta_f = fs / Decimal(usadas)
    enbw_d = Decimal(str(round(enbw, 12)))
    convencion = (CONVENCION_ESPECTRO if ventana == "rectangular"
                  else CONVENCION_ESPECTRO_VENTANA.format(ventana=ventana))
    return Espectro(tuple(puntos), fs, n, usadas, detalle,
                    f_max=f_max,
                    potencia_fuera=Decimal(str(round(potencia_fuera, 6))),
                    convencion=convencion, ventana=ventana, delta_f=delta_f,
                    enbw_bins=enbw_d, rbw=enbw_d * delta_f)


@dataclass(frozen=True)
class DiagramaOjo:
    """Los tramos del diagrama de ojo: una lista de tramos por periodo ✓."""

    tramos: tuple = ()            # (muestras del tramo, ...) ✓
    periodo: Decimal = Decimal(0)
    n_muestras: int = 0
    detalle: str = ""
    status: str = "SOLVED"


def diagrama_ojo(tiempos, valores, periodo, max_tramos: int = 64
                 ) -> DiagramaOjo:
    """El diagrama de ojo de una onda muestreada ✓.

    ``periodo`` es el tiempo de un simbolo ✓.  La señal se parte en trozos de
    ese periodo ✓ y cada trozo se dibuja desde el origen ✓.  Si hay mas
    tramos que ``max_tramos`` ✓ se toman los primeros ✓ (y se dice ✓: el ojo
    se ve igual ✓, con menos superposicion ✓).
    """
    if not tiempos or len(tiempos) != len(valores):
        raise EntradaInvalida("el diagrama de ojo necesita muestras parejas")
    periodo = Decimal(str(periodo))
    if periodo <= 0:
        raise EntradaInvalida("el periodo del ojo debe ser positivo")
    t0 = Decimal(str(tiempos[0]))
    total = Decimal(str(tiempos[-1])) - t0
    if total < periodo:
        raise EntradaInvalida("la señal no llega a un periodo entero")
    n_tramos = int(total / periodo) + 1
    n_tramos = min(n_tramos, max_tramos)
    tramos = []
    for indice in range(n_tramos):
        inicio = t0 + Decimal(indice) * periodo
        fin = inicio + periodo
        puntos = []
        for t, v in zip(tiempos, valores):
            if inicio <= t < fin:
                puntos.append((t - inicio, v))
        if puntos:
            tramos.append(tuple(puntos))
    detalle = f"{len(tramos)} tramos de {periodo} s"
    if n_tramos == max_tramos and int(total / periodo) + 1 > max_tramos:
        detalle += f" (tope de {max_tramos} aplicado)"
    return DiagramaOjo(tuple(tramos), periodo, len(valores), detalle)


def thd(tiempos, valores, f0, armonicos: int = 10) -> dict:
    """§8.8 THD de una onda periódica de fundamental `f0` (Hz).

    Proyecta la onda sobre cada armónico `k·f0` (k = 1…`armonicos`) con la
    suma de Fourier sobre la ventana, que debe contener un **número entero de
    ciclos** con paso uniforme (si no, se niega: la fuga falsearía el THD).
    `THD = √(Σ_{k≥2} A_k²) / A_1`, en tanto por uno y en dB. Los armónicos por
    encima de Nyquist no se cuentan y se dice.
    """
    xs = [float(x) for x in tiempos]
    ys = [float(y) for y in valores]
    n = len(ys)
    if n < 8 or len(xs) != n:
        raise EntradaInvalida("THD: hacen falta al menos 8 muestras parejas")
    paso = (xs[-1] - xs[0]) / (n - 1)
    if paso <= 0 or any(abs((xs[i + 1] - xs[i]) - paso) > abs(paso) * 1e-6
                        for i in range(n - 1)):
        raise EntradaInvalida("THD: el paso de muestreo no es uniforme")
    f0 = float(f0)
    ventana = n * paso                     # muestras [0, n) cubren n·paso
    ciclos = ventana * f0
    if abs(ciclos - round(ciclos)) > 1e-6 or round(ciclos) < 1:
        raise EntradaInvalida(f"THD: la ventana tiene {ciclos:.6g} ciclos de f0; "
                              "debe ser un número entero (fuga espectral)")
    nyquist = 1 / (2 * paso)
    amps = {}
    for k in range(1, armonicos + 1):
        if k * f0 >= nyquist:
            break
        w = 2 * math.pi * k * f0
        re = sum(y * math.cos(w * (x - xs[0])) for x, y in zip(xs, ys))
        im = sum(y * math.sin(w * (x - xs[0])) for x, y in zip(xs, ys))
        amps[k] = 2 * math.hypot(re, im) / n
    if amps.get(1, 0) == 0:
        raise EntradaInvalida("THD: la fundamental es nula")
    resto = math.sqrt(sum(a * a for k, a in amps.items() if k >= 2))
    r = resto / amps[1]
    return {"thd": r, "thd_db": 20 * math.log10(r) if r > 0 else float("-inf"),
            "armonicos": amps, "contados": max(amps),
            "convencion": "amplitud de pico por armónico; ventana rectangular con ciclos enteros"}


def _digest(*partes) -> str:
    return hashlib.sha256("\n".join(
        str(p) for p in partes).encode()).hexdigest()[:16]


def mide(xs: list, ys: list) -> dict:
    """Medidas §8.9.4 sobre muestras (todo Decimal, sin reloj)."""
    if not ys or len(xs) != len(ys):
        raise EntradaInvalida("medidas sin muestras parejas")
    n = len(ys)
    media = sum(ys, Decimal(0)) / n
    rms = (sum(y * y for y in ys) / n).sqrt()
    pico, valle = max(ys), min(ys)
    out = {"media": media, "eficaz": rms, "max": pico, "min": valle,
           "puntos": n}
    final = ys[-1]
    base = ys[0]
    amp = abs(final - base)
    if amp > 0:
        # subida 10–90 % por interpolación lineal entre muestras
        def cruza(nivel):
            for i in range(1, n):
                a, b = ys[i - 1], ys[i]
                if (a - nivel) * (b - nivel) <= 0 and a != b:
                    f = (nivel - a) / (b - a)
                    return xs[i - 1] + f * (xs[i] - xs[i - 1])
            return None
        lo = base + Decimal("0.1") * (final - base)
        hi = base + Decimal("0.9") * (final - base)
        t10, t90 = cruza(lo), cruza(hi)
        if t10 is not None and t90 is not None and t90 > t10:
            out["t_subida_10_90"] = t90 - t10
        sobre = (pico - final) / amp if final != base else Decimal(0)
        out["sobreoscilacion"] = sobre
    return out


def corre(circuito: Circuit, analisis: Analisis,
          traza: Traza | None = None, control=None) -> ResultadoSim:
    """Despacha el análisis con pasos y verificación.

    `control` (`sim_control.Control`): cancelación, plazo y progreso; el
    resultado lleva su `SimulationReport` en `informe` (§8.11)."""
    import time
    from datetime import datetime, timezone

    from academic_core.domain.circuits.circuits import sim_control
    token = sim_control.activa(control) if control is not None else None
    iniciado = datetime.now(timezone.utc).isoformat()
    t0 = time.monotonic()
    try:
        r = _corre(circuito, analisis, traza)
    finally:
        if token is not None:
            sim_control.desactiva(token)
    r.informe = sim_control.informe(circuito, analisis, r, iniciado, time.monotonic() - t0,
                                    control)
    return r


def _corre(circuito: Circuit, analisis: Analisis, traza: Traza | None) -> ResultadoSim:
    traza = Traza() if traza is None else traza
    traza.anade("CLASSIFY", analisis.tipo, "análisis pedido",
                antes=str(sorted(analisis.params.items())),
                motivo="el análisis lo pide el ejercicio, no el motor")
    from academic_core.domain.circuits.circuits.drc_electrico import reglas
    from academic_core.domain.circuits.mna.errors import (
        FloatingCircuitError, InconsistentSystemError, MissingReferenceError,
        NumericalSolveError, SingularSystemError,
    )
    if analisis.tipo != "TRAN":
        conmutados = [c.ref for c in circuito.components
                      if c.type.upper() == "R" and "interruptor" in (c.parameters or {})]
        if conmutados:
            raise EntradaInvalida(f"{analisis.tipo}: {', '.join(conmutados)} son interruptores "
                                  "controlados por tiempo; solo se simulan en TRAN (§8.13)")
    from academic_core.domain.circuits.circuits.lineas import en_continua, tiene_lineas
    lineas = tiene_lineas(circuito)
    if lineas and _en_continua(analisis):
        # §8.13 (2026-12-02; antes se rehusaba): en los análisis de continua la línea
        # es su equivalente exacto en ω = 0 (transformador 1:1 o π de resistencias)
        circuito = en_continua(circuito)
        traza.anade("ASSUME", analisis.tipo, f"líneas {', '.join(lineas)} en continua",
                    despues="sin pérdidas: transformador 1:1; con pérdidas: π de "
                            "resistencias de su ABCD en ω = 0",
                    motivo="en continua una línea no tiene retardo ni reactancias (§8.13)")
    fn = {"OP": _op, "DC": _dc, "AC": _ac, "TRAN": _tran, "MC": _mc,
          "WORST": _worst, "SENS": _sens, "PARAM": _param, "TF": _tf,
          "LAZO": _lazo, "OBJETIVO": _objetivo, "OPTIM": _optim,
          "NOISE": _noise}[analisis.tipo]
    try:
        return fn(circuito, analisis.params, traza)
    except (SingularSystemError, InconsistentSystemError, NumericalSolveError,
            FloatingCircuitError, MissingReferenceError) as exc:
        texto = str(exc)
        if "En el circuito:" not in texto:          # resolver_dc ya las pone a veces
            causas = [f"{h.codigo} {h.ref}: {h.motivo}" for h in reglas(circuito)
                      if h.severidad == "error"]
            if causas:
                texto += " En el circuito: " + "; ".join(causas) + "."
        error = SimulacionSinSolucion(
            f"{analisis.tipo}: el circuito no tiene solución única. {texto} "
            "Qué hacer: dar a cada nodo un camino en continua a tierra, quitar "
            "lazos de fuentes de tensión o bobinas y cortes de fuentes de corriente "
            "o condensadores (§7.8).")
        # §8.14 «arreglar»: lo que el DRC sabe arreglar (propuesto, no aplicado)
        from academic_core.domain.circuits.circuits.sim_arreglos import para_drc
        error.arreglos = tuple(para_drc(circuito))
        raise error from exc


def _en_continua(analisis: Analisis) -> bool:
    """Los análisis que resuelven en continua (la línea es su equivalente en
    ω = 0). TRAN, AC, LAZO, NOISE y SENS en alterna la tienen en su motor; PARAM
    por familias, OBJETIVO y OPTIM corren otro análisis, que decide."""
    p = analisis.params
    if analisis.tipo == "MC":
        return "medida" not in p        # con «medida», el análisis de esa medida
    if analisis.tipo in ("OP", "DC", "WORST"):
        return True
    if analisis.tipo == "SENS":
        return "f" not in p
    if analisis.tipo == "PARAM":
        return "pasos" not in p
    return False


def _op(circuito: Circuit, params: dict, traza: Traza) -> ResultadoSim:
    """§8.3: lineal por la tubería exacta de CI-1 (con potencias y balance
    exactos); no lineal por Newton con rescates y búsqueda de soluciones
    (`sim_op`)."""
    from academic_core.domain.circuits.circuits import sim_op
    from academic_core.domain.circuits.circuits.solver import resolver_dc
    from academic_core.domain.circuits.mna.analysis import dc_equivalent
    if "acoplo_termico" in params:
        # CI-7 ola 47 (§7.5): Tj = Ta + Rθ·P, opcional; sin la clave nada cambia
        from academic_core.domain.circuits.circuits.acoplo_termico import resuelve
        sobra = set(params) - {"acoplo_termico"}
        if sobra:
            raise EntradaInvalida(f"OP con acoplo térmico: {sorted(sobra)} no se combinan "
                                  "con el acoplo (se rehúsa en vez de ignorarlos)")
        sol = resuelve(circuito, params["acoplo_termico"])
        r = sol["resultado"]
        r.medidas["acoplo_termico"] = {k: v for k, v in sol.items() if k != "resultado"}
        r.traza.pasos[:0] = traza.pasos
        r.traza.anade("SOLVE", "OP", "acoplo térmico Tj = Ta + Rθ·P por punto fijo",
                      despues=_txt_tj(sol),
                      motivo=f"{sol['iteraciones']} iteraciones con ω = {sol['omega']}; "
                             f"residuo {sol['residuo_k']:.3g} K")
        return r
    original = circuito
    circuito = dc_equivalent(original)
    if circuito is not original:
        # 2026-11-12: antes un C o una L hacía rehusar el OP («hay reactivos»)
        traza.anade("ASSUME", "OP", "equivalente en continua: C abiertos, L en corto",
                    motivo="punto de trabajo en régimen permanente de continua (§8.3)")
    if sim_op.es_lineal(circuito):
        from academic_core.domain.circuits.mna.errors import FloatingCircuitError
        try:
            inf = resolver_dc(circuito)
        except FloatingCircuitError as exc:
            # el elector automático de CI-1 escoge serie-paralelo y falla con una R
            # colgante (un extremo al aire); el MNA la resuelve y la sella
            traza.anade("BACKTRACK", "OP", f"el método elegido por CI-1 falla: {exc}",
                        motivo="se reintenta por MNA (también sellado por CI-1)")
            inf = resolver_dc(circuito, metodo="MNA")
        if not inf.sello.ok:
            raise InvarianteRota("el OP no se sella")
        traza.pasos.extend(inf.traza.pasos)
        traza.anade("VERIFY", "OP", "sello CI-1",
                    despues=inf.sello.linea(),
                    motivo="el punto de trabajo es un DC sellado")
        pot, bal = sim_op.potencias_lineales(circuito, inf.solucion)
        if bal != 0:
            raise InvarianteRota(f"balance de potencias exacto ≠ 0 ({bal})")
        traza.anade("VERIFY", "OP", "balance de potencias Σ P = 0 (exacto)",
                    motivo="Tellegen: conservación en fracciones")
        from academic_core.domain.circuits.circuits.contrato import con_precision
        with con_precision():     # 50 cifras (antes, las 28 del contexto por defecto)
            puntos = [(k, Decimal(v.numerator) / Decimal(v.denominator))
                      for k, v in sorted(inf.solucion.tensiones.items())]
        med = {"potencias": pot, "balance": bal, "corrientes": dict(inf.solucion.corrientes)}
        return ResultadoSim(
            "OP", puntos, "nudo", "V", med, inf.sello.metodo_2,
            _digest(circuito.to_netlist(), "OP", puntos), traza)
    sols = sim_op.op_no_lineal(circuito, params, traza)
    s0 = sols[0]
    puntos = sorted(s0.tensiones.items())
    med = {"dispositivos": s0.dispositivos, "potencias": s0.potencias,
           "balance": s0.balance, "kcl_max": s0.kcl_max, "rescate": s0.rescate,
           "corrientes": s0.corrientes, "n_soluciones": len(sols)}
    if len(sols) > 1:
        med["soluciones"] = [dict(sorted(s.tensiones.items())) for s in sols]
        med["aviso"] = (f"{len(sols)} puntos de operación distintos (biestable o "
                        "Schmitt): se dan todos los hallados; la búsqueda no es exhaustiva")
    return ResultadoSim(
        "OP", puntos, "nudo", "V", med, "KCL con ensamblado propio y balance de potencias",
        _digest(circuito.to_netlist(), "OP", puntos, len(sols)), traza)


def _txt_tj(sol: dict) -> str:
    return ", ".join(f"Tj({r}) = {t:.6g} °C" for r, t in sol["tj"].items())


def _dc_puntos_rapidos(circuito: Circuit, params: dict, grid, curvas: dict | None = None) -> list:
    """Barrido DC en flotante por punto, con arranque en caliente entre puntos.

    Mismo contrato de reanudación que el exacto (`recorre` con huella): cada
    punto es independiente y se puede cortar y reanudar. Con ``huecos`` en los
    parámetros, un punto de en medio que no tiene solución única se salta (la
    lista sale más corta) en vez de tirar el barrido entero. Los extremos los
    contrasta después `_extremos_contra_op` como en la ruta exacta."""
    from academic_core.domain.circuits.mna import rapido as R
    from academic_core.domain.circuits.mna.analysis import (
        circuit_digest,
        expand_grid,
    )
    from academic_core.domain.circuits.circuits.sim_control import recorre
    valores = expand_grid(grid)
    mira = params.get("mira", ["out"])
    previo: dict = {"x": None}

    def en_k(k):
        twin = _con_valor(circuito, params["barre"], valores[k])
        sis = R.ensambla(twin)
        for x0 in dict.fromkeys((previo["x"] and tuple(previo["x"]), None)):   # desde el punto anterior y, si no, en frío
            try:
                x = R.op(sis, x0=x0 and list(x0))
            except R.SingularRapido as exc:
                fallo = exc
                continue
            previo["x"] = x
            return tuple(Decimal(repr(sis.tension(x, net))) for net in mira)
        # justo donde dos transistores ideales en saturación se pelean por un nudo, el jacobiano es casi singular:
        # el OP con rescates (gmin, fuentes) llega a veces
        from academic_core.domain.circuits.circuits.sim_op import op_no_lineal
        from academic_core.domain.circuits.mna.analysis import dc_equivalent
        try:
            v = op_no_lineal(dc_equivalent(twin), {}, Traza())[0].tensiones
            return tuple(v.get(net, Decimal(0)) for net in mira)
        except (ValueError, ArithmeticError):
            pass
        if params.get("huecos") and 0 < k < len(valores) - 1:
            return None
        raise InvarianteRota(f"barrido DC rápido en {params['barre']} = "
                             f"{valores[k]}: {fallo}") from None

    hechos = recorre("DC", (circuit_digest(circuito), "rapido", params["barre"],
                            repr(valores), tuple(mira), bool(params.get("huecos"))),
                     len(valores), en_k, "DC rápido: punto")
    salen = [k for k, h in enumerate(hechos) if h is not None]
    if curvas is not None:
        curvas.update({n: [hechos[k][i] for k in salen] for i, n in enumerate(mira)})
    return [(valores[k], hechos[k][0]) for k in salen]


def _dc(circuito: Circuit, params: dict, traza: Traza) -> ResultadoSim:
    from academic_core.domain.circuits.mna.analysis import (
        ObservableSpec, ParamAddress, SweepConfig, solve_dc_sweep,
    )
    grid = _rejilla(params)
    obs = tuple(ObservableSpec("node_voltage", n)
                for n in params.get("mira", ["out"]))
    cfg = SweepConfig(ParamAddress(params["barre"], "value"), grid, obs)
    from academic_core.domain.circuits.circuits.sim_transitorio import elige_motor
    motor_dc, _motivo_dc = elige_motor(circuito, params.get("motor", "auto"))
    if motor_dc == "rapido":
        curvas: dict = {}
        puntos = _dc_puntos_rapidos(circuito, params, grid, curvas)
        traza.anade("SOLVE", "DC", f"barrido {params['barre']} ({len(puntos)} puntos)",
                    motivo="motor rápido flotante por punto (Newton con arranque "
                           "en caliente entre puntos de la rejilla)")
    else:
        from academic_core.domain.circuits.circuits.sim_control import memoria
        from academic_core.domain.circuits.mna.analysis import circuit_digest
        with memoria("DC", circuit_digest(circuito), repr(sorted(params.items()))):
            res = solve_dc_sweep(circuito, cfg, solve=_resolutor_reanudable("DC"))
        if str(res.status) != "SweepStatus.COMPLETED":
            raise InvarianteRota(f"barrido DC: {res.status} ({res.diagnostics})")
        traza.anade("SOLVE", "DC", f"barrido {params['barre']}",
                    despues=f"{len(res.points)} puntos",
                    motivo="MNA exacto por punto (warm start)")
        puntos = []
        for p in res.points:
            x = dict(p.parameters)[f"{params['barre']}.value"]
            y = p.observables[f"node_voltage:{params.get('mira', ['out'])[0]}"]
            puntos.append((x, y))
        curvas = {n: [p.observables[f"node_voltage:{n}"] for p in res.points] for n in params.get("mira", ["out"])}
    for otro in params.get("mira", ["out"])[1:]:
        _extremos_contra_op(circuito, {**params, "mira": [otro]},
                            [(puntos[k][0], curvas[otro][k]) for k in (0, -1)], f"barrido DC ({otro})")
    lineal = _extremos_contra_op(circuito, params, puntos, "barrido DC")
    traza.anade("VERIFY", "DC", "extremos contra OP" if lineal else
                "extremos contra el OP no lineal en frío (KCL con ensamblado propio)",
                motivo="dos MNA independientes no comparten error" if lineal else
                "otro arranque (en frío y con rescates) y otra comprobación de Kirchhoff")
    med = mide([p[0] for p in puntos], [p[1] for p in puntos]) if len(puntos) > 1 else {}
    return ResultadoSim(
        "DC", puntos, params["barre"], "V", med | {"curvas": curvas}, "OP en extremos" if lineal else
        "OP no lineal en frío en los extremos",
        _digest(circuito.to_netlist(), "DC", params, puntos), traza)


def _extremos_contra_op(circuito: Circuit, params: dict, puntos: list, que: str) -> bool:
    """Segundo camino del barrido DC y del paramétrico de rejilla: los dos
    extremos contra un OP independiente. Lineal: el OP sellado de CI-1, exacto.
    No lineal (2026-12-02; antes se rehusaba porque el sello de CI-1 no admite
    no lineales): el OP no lineal de §8.3 en frío, con sus rescates y su KCL con
    ensamblado propio. Devuelve si el circuito es lineal."""
    from academic_core.domain.circuits.circuits import sim_op
    from academic_core.domain.circuits.mna.analysis import dc_equivalent
    nudo = params.get("mira", ["out"])[0]
    lineal = sim_op.es_lineal(dc_equivalent(circuito))
    for x, y in (puntos[0], puntos[-1]):
        twin = _con_valor(circuito, params["barre"], x)
        if lineal:
            v = _exacto(twin, nudo)
            if not _cerca(v, y):
                raise InvarianteRota(f"{que}: en {x} el OP sellado da {v} y el barrido {y}")
            continue
        v = sim_op.op_no_lineal(dc_equivalent(twin), {}, Traza())[0].tensiones.get(
            nudo, Decimal(0))
        if abs(v - y) > TOL_DC_NO_LINEAL * max(Decimal(1), abs(y)):
            raise InvarianteRota(
                f"{que}: en {params['barre']} = {x} el barrido (arranque en caliente) da "
                f"{y} V y el OP en frío {v} V. Si el circuito tiene varias soluciones "
                "(biestable, Schmitt), el barrido sigue una rama y el OP puede caer en otra; "
                "se rehúsa en vez de elegir (§8.4)")
    return lineal


#: diferencia máxima, relativa a max(1 V, |V|), entre el barrido DC no lineal y el OP
#: en frío en un extremo: las dos son raíces del mismo sistema certificadas por el
#: Newton del motor con RTOL = 1e-9, así que no pueden separarse más que eso
TOL_DC_NO_LINEAL = Decimal("1e-8")


def _rejilla(params: dict):
    from academic_core.domain.circuits.mna.analysis import GridSpec
    modo = params.get("modo", "lin")
    ini, fin = Decimal(str(params["desde"])), Decimal(str(params["hasta"]))
    if modo == "lin":
        return GridSpec.linear(ini, fin, Decimal(str(params["paso"])))
    if modo == "log":
        return GridSpec.log(ini, fin, int(params["n"]))
    raise EntradaInvalida(f"rejilla {modo!r}; lin o log")


def _resolutor_reanudable(etiqueta: str):
    """§8.1/§8.2: el `solve` de los barridos del motor (`mna.analysis`) con un
    punto de control antes de cada resolución y la memoria de evaluaciones de
    `sim_control` (reanudar repite el algoritmo y saca de la memoria lo ya
    resuelto). Sin control devuelve None: el motor corre exactamente como antes."""
    from academic_core.domain.circuits.circuits.sim_control import hay_control, memo, punto
    if not hay_control():
        return None
    from academic_core.domain.circuits.mna.analysis import solve_point

    def solve(variant, x0, label):
        def calcula():
            punto(f"{etiqueta}: {label}")
            return solve_point(variant, x_init=x0)
        return memo(lambda: (label, None if x0 is None else tuple(map(repr, x0))), calcula)
    return solve


def _con_valor(circuito: Circuit, ref: str, valor: Decimal) -> Circuit:
    """Copia con la pieza `ref` al valor dado **en unidades base** (lo que dan
    los barridos). Antes se escribía en la unidad de la pieza: un barrido de
    `R1 = 2 kohm` a 1000 Ω la ponía a 1000 kΩ."""
    from academic_core.domain.circuits.units import Quantity
    copia = Circuit(f"{circuito.name}@{ref}={valor}")
    for c in circuito.components:
        if c.ref.upper() == ref.upper():
            copia.add(Component(c.ref, c.type,
                                Quantity(valor / c.value.unit.factor, c.value.unit),
                                dict(c.pins), dict(c.parameters),
                                dict(c.metadata or {})))
        else:
            copia.add(c)
    return copia


def _ac(circuito: Circuit, params: dict, traza: Traza) -> ResultadoSim:
    from academic_core.domain.circuits.ac.response import (
        Endpoint, ResponseDefinition, frequency_response,
    )
    from academic_core.domain.circuits.circuits.fasores import (
        solve_fasorial,
    )
    from academic_core.domain.circuits.circuits.pasos import Traza as T
    from academic_core.domain.circuits.math.logarithm import decimal_log10
    from academic_core.domain.circuits.math.trig import (
        decimal_pi, make_context,
    )
    ctx = make_context()
    f1, f2, n = (Decimal(str(params["f1"])), Decimal(str(params["f2"])),
                 int(params.get("n", 20)))
    freqs = [_f_hz(f1 * (f2 / f1) ** (Decimal(i) / (n - 1)))
             for i in range(n)] if n > 1 else [_f_hz(f1)]
    src = params["fuente"]
    from academic_core.domain.circuits.circuits.sim_transitorio import elige_motor
    motor, motivo = elige_motor(circuito, params.get("motor", "auto"))
    traza.anade("ASSUME", "AC", f"motor {motor}", motivo=motivo)
    if motor == "rapido" and any(
            c.type.upper() == "Q"
            and (c.parameters or {}).get("Xtf") is not None
            for c in circuito.components):
        traza.anade("ASSUME", "AC", "motor exacto (pequeña señal)",
                    motivo="XTF: el término cruzado dQbe/dVbc no está en la AC "
                           "rápida; la exacta lo declara no soportado")
        return _ac_pequena_senal(circuito, params, freqs, traza)
    if motor == "rapido":
        return _ac_rapido(circuito, params, freqs, traza)
    if {c.type.upper() for c in circuito.components} & {"D", "Q", "M", "J"}:
        return _ac_pequena_senal(circuito, params, freqs, traza)
    circuito = _solo_fuente(circuito, src)
    d = ResponseDefinition(
        "transfer", (Endpoint("voltage", params["entrada"], "0"),
                     Endpoint("voltage", params["salida"], "0"), src))
    # por bloques de BLOQUE_AC frecuencias: cada frecuencia es un análisis
    # independiente (`frequency_response`), así que el barrido por bloques da
    # los mismos puntos y se puede cortar y reanudar entre bloques (§8.1/§8.2)
    from academic_core.domain.circuits.circuits.sim_control import recorre
    from academic_core.domain.circuits.mna.analysis import circuit_digest
    bloques = [freqs[i:i + BLOQUE_AC] for i in range(0, len(freqs), BLOQUE_AC)]
    hechos = recorre("AC", (circuit_digest(circuito), repr(d), repr(freqs)), len(bloques),
                     lambda k: list(frequency_response(circuito, d, bloques[k]).points),
                     "AC: bloque")
    from academic_core.domain.circuits.circuits.sim_ac import _a_decimal_complex
    puntos = []
    for p in (p for bloque in hechos for p in bloque):
        if not p.value.defined:
            continue
        # el motor da un complejo racional exacto en redes resistivas (sin `phase`)
        z = _a_decimal_complex(p.value.value)
        mod = z.modulus()
        mag = Decimal(20) * decimal_log10(mod, ctx)
        fase = z.phase() * 180 / decimal_pi()
        f_hz = p.frequency.to_base() if hasattr(p.frequency, "to_base") \
            else Decimal(str(p.frequency))
        puntos.append((f_hz, mag, fase))
    if not puntos:
        raise InvarianteRota("barrido AC vacío")
    traza.anade("SOLVE", "AC", f"barrido {f1}–{f2} Hz ({len(puntos)} ptos)",
                motivo="una MNA compleja por frecuencia")
    # segundo camino: fasorial con pasos en la frecuencia media
    fmid = puntos[len(puntos) // 2][0]
    from academic_core.domain.circuits.circuits.lineas import tiene_lineas
    from academic_core.domain.circuits.circuits.sim_control import memo, memoria
    with memoria("AC-comprobacion", circuit_digest(circuito), repr(sorted(params.items()))):
        if tiene_lineas(circuito):
            # §8.13 (2026-12-02): el fasorial de CI-2 no tiene la línea; otro camino,
            # la ABCD del motor rápido (otro código, coma flotante) en f media
            mag2db = memo(lambda: ("rapido-lineas", repr(fmid)),
                          lambda: _db_rapido(circuito, params, fmid))
            segundo = "ABCD del motor rápido en f media"
        else:
            ref = memo(lambda: ("fasorial", repr(fmid)),
                       lambda: solve_fasorial(circuito, f"{fmid} Hz", "pico", T()))
            mag2 = ref.tensiones[params["salida"]][0] / ref.tensiones[params["entrada"]][0]
            mag2db = Decimal(20) * decimal_log10(mag2, ctx)
            segundo = "fasorial"
        if abs(mag2db - puntos[len(puntos) // 2][1]) > Decimal("1e-6") + abs(
                puntos[len(puntos) // 2][1]) * Decimal("1e-9"):
            raise InvarianteRota(f"el segundo camino ({segundo}) discrepa del barrido")
        traza.anade("VERIFY", "AC", f"{segundo} en f media" if segundo != "fasorial"
                    else "fasorial con pasos en f media",
                    motivo="dos caminos complejos independientes")
        med = _medidas_ac(circuito, params, [f for f, _m, _p in puntos], traza)
    return ResultadoSim(
        "AC", [(f, m) for f, m, _p in puntos], "Hz", "dB", med,
        segundo, _digest(circuito.to_netlist(), "AC", params, puntos),
        traza)


def _solo_fuente(circuito: Circuit, fuente: str) -> Circuit:
    """H(f) es de una sola fuente: las demás se anulan y la pedida vale 1. Antes una segunda fuente entraba en
    el contraste fasorial (que discrepaba) y con «AC 1» sin continua el barrido salía vacío."""
    from academic_core.domain.circuits.ac.impedance import deactivate_sources
    from academic_core.domain.circuits.units import Quantity
    out = Circuit(circuito.name)
    for c in deactivate_sources(circuito, keep=fuente):
        if c.ref.upper() == fuente.upper():
            c = Component(c.ref, c.type, Quantity(Decimal(1), c.value.unit), dict(c.pins), {}, dict(c.metadata or {}))
        out.add(c)
    out.nets.update(circuito.nets)
    return out


def _db_rapido(circuito: Circuit, params: dict, f_hz: Decimal) -> Decimal:
    """|V(salida)/V(entrada)| en dB por el motor rápido a una frecuencia."""
    import math as _m

    from academic_core.domain.circuits.mna import rapido as R
    try:
        sis = R.ensambla(circuito)
        ((_f, h),) = R.barrido_ac(sis, [float(f_hz)], params["fuente"], params["salida"],
                                  params["entrada"])
    except R.NoSoportado as exc:
        raise InvarianteRota(f"AC con líneas: sin segundo camino ({exc})") from None
    return Decimal(repr(20 * _m.log10(abs(h))))


#: frecuencias por bloque del barrido AC exacto (punto de control y de reanudación)
BLOQUE_AC = 8

#: residuo relativo máximo de la solución rápida en el sistema del motor de CA
RESIDUO_AC_RAPIDO = 1e-9
def _op_dc_con_arranque(circuito):
    """OP exacto de continua, con arranque flotante si el circuito es grande.

    El certificado sigue siendo el del Newton en Decimal; el flotante solo
    acua las iteraciones (a 100 diodos, desde cero son ~44 s medidos)."""
    from academic_core.domain.circuits.circuits.sim_op import _arranque_flotante
    from academic_core.domain.circuits.mna.analysis import dc_equivalent
    from academic_core.domain.circuits.mna.nonlinear import (
        NonlinearStatus,
        solve_nonlinear_dc,
    )
    dc_circ = dc_equivalent(circuito)
    x0 = _arranque_flotante(dc_circ)
    res = solve_nonlinear_dc(dc_circ, x_init=x0) if x0 is not None else solve_nonlinear_dc(dc_circ)
    if res.status != NonlinearStatus.CONVERGED:
        raise InvarianteRota(f"pequeña señal: OP de continua {res.status.value} ({res.diagnostics})")
    return res


def _bloques_decimales(circuito, sis, x_op):
    """Bloques jacobianos en Decimal (modelos certificados) en el OP flotante.

    Devuelve los bloques en `float` con la forma de `rapido_no_lineal.evalua`,
    o None si hay un BJT con Rbm (su contraste sigue yendo por la pequeña
    señal exacta completa). Las tensiones del OP son las flotantes pasadas a
    Decimal por `repr`: suficientes para un contraste al 1e-6, sin pagar el
    OP exacto denso a 100 nodos (~44 s desde cero)."""
    from academic_core.domain.circuits.mna.diode import (
        extract_diode_params,
        extract_diode_variant_params,
        shockley_conductance,
        variant_conductance,
    )
    from academic_core.domain.circuits.mna.bjt import (
        bjt_jacobian,
        extract_bjt_params,
    )
    from academic_core.domain.circuits.mna.jfet import (
        extract_jfet_params,
        jfet_jacobian,
    )
    from academic_core.domain.circuits.mna.mosfet import (
        extract_mosfet_params,
        mos_jacobian,
    )
    from academic_core.domain.circuits.math.trig import make_context
    ctx = make_context()
    volt = {net: Decimal(repr(x_op[i])) for net, i in sis.nudos.items()}

    def vf(net):
        return volt.get(net, Decimal(0))

    bloques = []
    for d in sis.dispositivos:
        # el componente de cada dispositivo: mismo tipo y mismos pines indexados
        comp = None
        for c in circuito.components:
            if c.type.upper() != d.tipo:
                continue
            pins = []
            orden = {"D": ("A", "K"), "Q": ("C", "B", "E"),
                     "M": ("D", "G", "S", "B"), "J": ("D", "G", "S")}[d.tipo]
            if tuple(sis.nudos.get(c.pins[k]) for k in orden) == d.idx:
                comp = c
                break
        if comp is None:
            return None
        if d.tipo == "D":
            vd = vf(comp.pins["A"]) - vf(comp.pins["K"])
            if "kind" in (comp.parameters or {}):
                g = variant_conductance(vd, extract_diode_variant_params(comp), ctx)
            else:
                g = shockley_conductance(vd, extract_diode_params(comp), ctx)
            if not g.is_finite():
                return None
            gf = float(g)
            bloques.append((d.idx, d.idx, ((gf, -gf), (-gf, gf))))
        elif d.tipo == "Q":
            p = extract_bjt_params(comp, allow_rbb=True)
            if p.rb_modulated:
                return None
            jac = bjt_jacobian(vf(comp.pins["C"]), vf(comp.pins["B"]),
                               vf(comp.pins["E"]), p, ctx)
            if jac is None:
                return None
            bloques.append((d.idx, d.idx,
                            tuple(tuple(float(x) for x in fila) for fila in jac)))
        elif d.tipo == "M":
            p = extract_mosfet_params(comp)
            jac = mos_jacobian(vf(comp.pins["D"]), vf(comp.pins["G"]),
                               vf(comp.pins["S"]), vf(comp.pins["B"]), p, ctx)
            if jac is None:
                return None
            bloques.append((d.idx, d.idx,
                            tuple(tuple(float(x) for x in fila) for fila in jac)))
        elif d.tipo == "J":
            p = extract_jfet_params(comp)
            jac = jfet_jacobian(vf(comp.pins["D"]), vf(comp.pins["G"]),
                                vf(comp.pins["S"]), p, ctx)
            if jac is None:
                return None
            bloques.append((d.idx, d.idx,
                            tuple(tuple(float(x) for x in fila) for fila in jac)))
    return bloques


def _h_pequena_senal(circuito, src, ent, sal, f_hz, dc_res=None):
    """H(f) = V(sal)/V(ent) por la pequeña señal exacta (`ac.small_signal`).

    El OP de continua se resuelve sobre el circuito completo (con su
    polarización); el de alterna, sobre el mismo con las fuentes de
    continua desactivadas y la de entrada a fasor unidad. Devuelve el
    complejo en `float` (para comparar) — quien barre lo pasa a Decimal.
    """
    from academic_core.domain.circuits.ac.impedance import deactivate_sources
    from academic_core.domain.circuits.ac.small_signal import solve_small_signal_ac
    from academic_core.domain.circuits.ac.solution import ACStatus
    from academic_core.domain.circuits.mna.analysis import dc_equivalent
    from academic_core.domain.circuits.mna.nonlinear import (
        NonlinearStatus,
        solve_nonlinear_dc,
    )
    from academic_core.domain.circuits.units import Quantity as _Q
    from academic_core.domain.circuits.units import parse_unit as _pu
    fresco = Circuit(circuito.name + "+ss")
    for c in deactivate_sources(circuito, keep=src):
        if c.ref.upper() == src.upper():
            par = dict(c.parameters or {})
            par["ac_mag"] = _Q(Decimal(1), _pu("V" if c.type.upper() == "V" else "A"))
            c = Component(c.ref, c.type, c.value, dict(c.pins), par,
                          dict(c.metadata or {}))
        fresco.add(c)
    if dc_res is None:
        dc_res = _op_dc_con_arranque(circuito)
    ss = solve_small_signal_ac(fresco, _Q(f_hz, _pu("Hz")), dc_result=dc_res)
    if ss.status != ACStatus.SOLVED:
        raise InvarianteRota(f"pequeña señal exacta: {ss.status} {ss.diagnostics}")

    def _ph(nodo):
        z = ss.voltage_of(nodo)
        return complex(0.0) if z is None else complex(float(z.re), float(z.im))

    den = _ph(ent) if ent not in ("0", "GND", "gnd") else 1.0
    if den == 0:
        raise InvarianteRota(f"pequeña señal: V({ent}) = 0 a {f_hz} Hz")
    return _ph(sal) / den


def _ac_pequena_senal(circuito: Circuit, params: dict, freqs: list,
                      traza: Traza) -> ResultadoSim:
    """§8.6: barrido AC exacto con dispositivos, por pequeña señal en Decimal.

    `frequency_response` (la ruta lineal de `_ac`) no admite D/Q/M/J; este
    camino linealiza en el OP de continua (`ac.small_signal`) por frecuencia.
    Segundo camino: el barrido flotante del motor rápido en f media (si el
    rápido rehúsa el circuito, queda anotado y manda la pequeña señal, que
    trae sus propios residuales KCL/KVL)."""
    import cmath as _cm
    import math as _m

    from academic_core.domain.circuits.mna import rapido as R
    from academic_core.domain.circuits.mna.analysis import dc_equivalent
    from academic_core.domain.circuits.mna.nonlinear import (
        NonlinearStatus,
        solve_nonlinear_dc,
    )
    src, ent, sal = params["fuente"], params["entrada"], params["salida"]
    if params.get("comun", "0") not in ("0", "GND", "gnd"):
        raise EntradaInvalida("AC con dispositivos: referido a masa (comun = 0)")
    dc_res = _op_dc_con_arranque(circuito)
    fs = [f.to_base() for f in freqs]
    cache: dict = {}

    def h_en(f_dec):
        clave = float(f_dec)
        if clave not in cache:
            cache[clave] = _h_pequena_senal(circuito, src, ent, sal, f_dec, dc_res)
        return cache[clave]

    puntos = []
    for f_dec in fs:
        h = h_en(f_dec)
        if h == 0:
            continue
        puntos.append((f_dec, Decimal(repr(20 * _m.log10(abs(h)))),
                       Decimal(repr(_m.degrees(_cm.phase(h))))))
    if not puntos:
        raise InvarianteRota("barrido AC vacío (pequeña señal)")
    traza.anade("SOLVE", "AC", f"barrido {fs[0]}–{fs[-1]} Hz ({len(puntos)} ptos)",
                motivo="pequeña señal exacta por frecuencia (Decimal)")
    fmid = fs[len(fs) // 2]
    try:
        sis = R.ensambla(circuito)
        (_f, _hr), = R.barrido_ac(sis, [float(fmid)], src, sal, ent)
    except R.NoSoportado as exc:
        traza.anade("VERIFY", "AC", "sin segundo camino flotante",
                    despues=f"el motor rápido rehúsa: {exc}",
                    motivo="manda la pequeña señal exacta, con sus residuales KCL/KVL")
    else:
        _he = h_en(fmid)
        rel = abs(_hr - _he) / max(abs(_he), 1e-30)
        if not rel <= 1e-6:
            raise InvarianteRota(f"el AC rápido discrepa de la pequeña señal exacta "
                                 f"en {fmid} Hz (diferencia relativa {rel:.3g})")
        traza.anade("VERIFY", "AC", "motor rápido en f media",
                    despues=f"diferencia relativa {rel:.3g} ≤ 1e-06",
                    motivo="linealización flotante en el OP frente a la exacta en Decimal")
    from academic_core.domain.circuits.math.decimal_complex import DecimalComplex

    def h_exacta(f):
        ff = f.to_base() if hasattr(f, "to_base") else f
        z = h_en(ff)
        return DecimalComplex(Decimal(repr(z.real)), Decimal(repr(z.imag)))

    from academic_core.domain.circuits.circuits.sim_control import memoria
    from academic_core.domain.circuits.mna.analysis import circuit_digest
    with memoria("AC-medidas-ss", circuit_digest(circuito), repr(sorted(params.items()))):
        med = _medidas_ac(circuito, params, [f for f, _m2, _p in puntos], traza, h_exacta)
    med["motor"] = "exacto"
    med["fase"] = [(f, p) for f, _m2, p in puntos]
    return ResultadoSim(
        "AC", [(f, m) for f, m, _p in puntos], "Hz", "dB", med,
        "pequeña señal exacta por frecuencia",
        _digest(circuito.to_netlist(), "AC", params, puntos), traza)


def _ac_rapido(circuito: Circuit, params: dict, freqs: list, traza: Traza) -> ResultadoSim:
    """§8.15: el barrido con `mna.rapido` (coma flotante, LU dispersa).

    Segundo camino: la solución rápida en la frecuencia media se mete en el
    sistema `A x = b` que **ensambla el motor de CA** (`ac.problem`, otro
    código) para el mismo circuito con solo la fuente de entrada; su residuo
    relativo ‖A x − b‖ / (‖A‖‖x‖ + ‖b‖) debe ser ≤ `RESIDUO_AC_RAPIDO`. Eso
    contrasta el ensamblado y la resolución, no el redondeo de los demás puntos.
    """
    import cmath
    import math as _m

    from academic_core.domain.circuits.mna import rapido as R
    src, ent, sal = params["fuente"], params["entrada"], params["salida"]
    if params.get("comun", "0") not in ("0", "GND", "gnd"):
        raise EntradaInvalida("motor rápido: AC referido a masa (comun = 0)")
    sis = R.ensambla(circuito)
    fs = [f.to_base() for f in freqs]
    # por bloques de BLOQUE_AC frecuencias, como el exacto: cada frecuencia es
    # una LU propia (`barrido_ac` no arrastra nada de una a otra), así que por
    # bloques da los mismos números y se puede cortar y reanudar (§8.1/§8.2)
    from academic_core.domain.circuits.circuits.sim_control import recorre
    from academic_core.domain.circuits.mna.analysis import circuit_digest
    bloques = [fs[i:i + BLOQUE_AC] for i in range(0, len(fs), BLOQUE_AC)]
    try:
        hechos = recorre("AC", (circuit_digest(circuito), "rapido", src, sal, ent, repr(fs)),
                         len(bloques),
                         lambda k: R.barrido_ac(sis, [float(f) for f in bloques[k]], src, sal, ent),
                         "AC rápido: bloque")
    except R.SingularRapido as exc:
        raise InvarianteRota(f"AC rápido: {exc}") from None
    hs = [p for bloque in hechos for p in bloque]
    puntos = []
    for f, (_ff, h) in zip(fs, hs):
        if h == 0:
            continue
        puntos.append((f, Decimal(repr(20 * _m.log10(abs(h)))),
                       Decimal(repr(_m.degrees(cmath.phase(h))))))
    if not puntos:
        raise InvarianteRota("barrido AC vacío")
    traza.anade("SOLVE", "AC", f"barrido {fs[0]}–{fs[-1]} Hz ({len(puntos)} ptos)",
                motivo="una LU dispersa compleja por frecuencia (motor rápido)")
    from academic_core.domain.circuits.circuits.sim_control import memoria
    with memoria("AC-medidas-rapido", circuit_digest(circuito), repr(sorted(params.items()))):
        return _ac_rapido_comprueba_y_mide(circuito, params, sis, fs, hs, puntos, traza)


def _ac_rapido_comprueba_y_mide(circuito, params, sis, fs, hs, puntos, traza):
    from academic_core.domain.circuits.circuits.sim_control import memo
    from academic_core.domain.circuits.mna import rapido as R
    src, ent, sal = params["fuente"], params["entrada"], params["salida"]
    fmid = fs[len(fs) // 2]
    # 2026-12-02: también con líneas (antes, su equivalente en π a una frecuencia,
    # que fallaba cerrado con retornos distintos o con θ = kπ): `ac.problem` ya
    # tiene la línea con su ABCD exacta (`mna.linea`), otro código que el rápido
    if sis.dispositivos:
        (_fr, _mr, _pr), = [p for p in puntos if p[0] == fmid]
        _he_directo = None
        _bloques_c = _bloques_decimales(circuito, sis, R.op(sis))
        if _bloques_c is not None:
            _x_c = R.factoriza(R.matriz_ac(sis, float(fmid), None, _bloques_c)).resuelve(
                R.excitacion_unitaria(sis, src))
            _den_c = sis.tension(_x_c, ent) if ent not in ("0", "GND", "gnd") else 1.0
            if _den_c != 0:
                _he_directo = complex(sis.tension(_x_c, sal) / _den_c)
        if _he_directo is None:
            _he_directo = _h_pequena_senal(circuito, src, ent, sal, fmid)

        import cmath as _cm
        import math as _m
        _hr = _cm.rect(10 ** (float(_mr) / 20.0), _m.radians(float(_pr)))
        _he = _he_directo
        rel = abs(_hr - _he) / max(abs(_he), 1e-30)
        if not rel <= 1e-6:
            raise InvarianteRota(f"el AC rápido no coincide con el exacto en {fmid} Hz "
                                 f"(diferencia relativa {rel:.3g})")
        traza.anade("VERIFY", "AC", "AC exacto completo en f media (con dispositivos)",
                    despues=f"diferencia relativa {rel:.3g} ≤ 1e-06",
                    motivo="otra tuberia (sim_ac + pequena senal en Decimal) contrasta "
                           "la linealización flotante en el OP")
    else:
        rel = memo(lambda: ("residuo-ca", repr(fmid)),
                   lambda: _residuo_en_motor_ca(circuito, src, sis, fmid))
        if not rel <= RESIDUO_AC_RAPIDO:
            raise InvarianteRota(f"el barrido rápido no resuelve el sistema del motor de CA "
                                 f"en {fmid} Hz (residuo relativo {rel:.3g})")
        traza.anade("VERIFY", "AC", "residuo en el sistema del motor de CA (f media)",
                    despues=f"residuo relativo {rel:.3g} ≤ {RESIDUO_AC_RAPIDO:g}",
                    motivo="otro ensamblado (ac.problem) contrasta el del motor rápido")

    from academic_core.domain.circuits.math.decimal_complex import DecimalComplex

    memo = {float(f): z for f, (_ff, z) in zip(fs, hs)}

    def h_rapida(f):
        ff = float(f.to_base() if hasattr(f, "to_base") else f)
        z = memo.get(ff)
        if z is None:
            (_f, z), = R.barrido_ac(sis, [ff], src, sal, ent)
            memo[ff] = z
        return DecimalComplex(Decimal(repr(z.real)), Decimal(repr(z.imag)))
    med = _medidas_ac(circuito, params, [f for f, _m2, _p in puntos], traza, h_rapida)
    med["motor"] = "rapido"
    med["residuo_contraste"] = rel
    med["fase"] = [(f, p) for f, _m2, p in puntos]
    return ResultadoSim(
        "AC", [(f, m) for f, m, _p in puntos], "Hz", "dB", med,
        "residuo en el sistema del motor de CA (f media)",
        _digest(circuito.to_netlist(), "AC", params, puntos), traza)


#: |sen θ| mínimo de cada línea en la frecuencia del contraste en π (lejos de
#: θ = kπ, donde el π degenera: Z → 0 o Y → ∞)
SEN_MIN_PI = 0.05


def equivalente_pi(circuito: Circuit, f_hz: Decimal) -> Circuit:
    """El circuito con cada línea ideal `Z` cambiada por su equivalente en π
    **exacto a la frecuencia** `f_hz`: entre 1 y 3 la serie Z = jZ0·sen θ y,
    de 1 a 2 y de 3 a 4, Y = j·tan(θ/2)/Z0 (θ = 2πf·TD); cada reactancia es
    una L o una C con el valor que da esa reactancia a `f_hz`. Solo si los
    retornos (2 y 4) son la misma red: si no, `EntradaInvalida`. Con
    |sen θ| < `SEN_MIN_PI`, también (el π degenera)."""
    import math as _m

    from academic_core.domain.circuits.mna.problem import validate_line
    from academic_core.domain.circuits.units import parse_quantity as _q
    usados = {c.ref.upper() for c in circuito.components}

    def libre(letra: str) -> str:
        k = 90001
        while f"{letra}{k}" in usados:
            k += 1
        usados.add(f"{letra}{k}")
        return f"{letra}{k}"
    w = 2 * _m.pi * float(f_hz)

    def reactancia(a: str, b: str, x: float) -> Component:
        if x > 0:
            return Component(libre("L"), "L", _q(f"{repr(x / w)} H"), {"1": a, "2": b})
        return Component(libre("C"), "C", _q(f"{repr(-1 / (w * x))} F"), {"1": a, "2": b})
    out = Circuit(f"{circuito.name}+pi@{f_hz}")
    for c in circuito.components:
        if c.type.upper() != "Z":
            out.add(c)
            continue
        if c.pins["2"] != c.pins["4"]:
            raise EntradaInvalida(f"{c.ref}: el equivalente en π pide los dos retornos (2 y 4) "
                                  "en la misma red")
        z0, td = (float(v) for v in validate_line(c))
        th = w * td
        if abs(_m.sin(th)) < SEN_MIN_PI:
            raise EntradaInvalida(f"{c.ref}: |sen θ| = {abs(_m.sin(th)):.3g} < {SEN_MIN_PI} "
                                  f"en {f_hz} Hz (el π degenera)")
        out.add(reactancia(c.pins["1"], c.pins["3"], z0 * _m.sin(th)))
        b = _m.tan(th / 2) / z0                  # susceptancia de cada rama en paralelo
        for p in ("1", "3"):
            out.add(reactancia(c.pins[p], c.pins["2"], -1 / b))
    return out


def _residuo_en_motor_ca(circuito: Circuit, fuente: str, sis, f_hz: Decimal) -> float:
    """Residuo relativo de la solución rápida en el `A x = b` de `ac.problem`."""
    from academic_core.domain.circuits.ac.impedance import deactivate_sources
    from academic_core.domain.circuits.ac.operating_point import ACOperatingPoint
    from academic_core.domain.circuits.ac.problem import build_ac_problem
    from academic_core.domain.circuits.ac.topology import reference_net
    from academic_core.domain.circuits.mna import rapido as R
    from academic_core.domain.circuits.units import Quantity, parse_unit
    fresco = Circuit(f"{circuito.name}+contraste")
    for c in deactivate_sources(circuito, keep=fuente):
        fresco.add(c)
    op = ACOperatingPoint.from_frequency(Quantity(f_hz, parse_unit("Hz")),
                                         reference_net(fresco.nets))
    prob = build_ac_problem(fresco, op)

    def cx(v) -> complex:
        re, im = v.re, v.im
        return complex(float(re), float(im))
    a = [{j: cx(v) for j, v in enumerate(fila) if not (v.re == 0 and v.im == 0)}
         for fila in prob.matrix]
    b = [cx(v) for v in prob.rhs]
    x_r = R.factoriza(R.matriz_ac(sis, float(f_hz))).resuelve(R.excitacion_unitaria(sis, fuente))
    d = sis.fuentes[fuente.upper()]
    escala = b[prob.vsource_index[next(r for r in prob.vsource_index
                                         if r.upper() == fuente.upper())]] if d[0] == "V" \
        else next((s * b[prob.node_index[c.pins[p]]] for c in fresco.components
                   if c.ref.upper() == fuente.upper() for p, s in (("+", 1), ("-", -1))
                   if c.pins[p] in prob.node_index), None)      # con el «+» a masa se lee en el otro
    if escala is None:
        raise InvarianteRota("contraste AC: no se lee la amplitud de la fuente")
    x = [0j] * prob.size
    for red, i in prob.node_index.items():
        x[i] = escala * sis.tension(x_r, red)
    for ref, i in prob.vsource_index.items():
        k = sis.aux.get(ref)
        if k is None:
            raise InvarianteRota(f"contraste AC: la incógnita {ref} no está en el motor rápido")
        x[i] = escala * x_r[k]
    return R.residuo_relativo(a, x, b)


def _medidas_ac(circuito: Circuit, params: dict, freqs: list, traza: Traza,
                h_rapida=None) -> dict:
    """§8.6: métricas del Bode (cruces refinados), fase por punto y, si se piden,
    Zin(f), Zout(f) y retardo de grupo (`sim_ac`). Con el motor rápido,
    `h_rapida` da H(f) para las métricas y el retardo de grupo (Zin y Zout
    siguen por el motor de CA)."""
    from academic_core.domain.circuits.circuits import sim_ac
    from academic_core.domain.circuits.circuits.sim_control import memo, punto
    fuente, ent, sal = params["fuente"], params["entrada"], params["salida"]
    comun = params.get("comun", "0")

    def con_punto(etiqueta, fn):
        def calcula():
            punto(etiqueta)
            return fn()
        return calcula

    def h(f):
        if h_rapida is not None:
            return h_rapida(f)
        # cada evaluación del refinado, en la memoria de la corrida (reanudar no la repite)
        return memo(lambda: ("H", repr(f)), con_punto("AC: métricas", lambda: sim_ac.transferencia(
            circuito, fuente, ent, sal, comun, [f])[0][1]))
    med: dict = {}
    if len(freqs) > 1:
        med["metricas"] = sim_ac.metricas(h, freqs)
        traza.anade("SOLVE", "AC", "métricas del Bode",
                    despues=str(sorted(k for k in med["metricas"])),
                    motivo="cruces refinados por bisección en log f con el motor de CA")
    if params.get("cortes") and len(freqs) > 1:
        med["cortes"] = sim_ac.cortes(h, freqs)
        traza.anade("SOLVE", "AC", "cortes a 1/√2 del máximo", despues=str(med["cortes"]),
                    motivo="refinados por bisección en log f")
    if params.get("zin"):
        med["zin"], med["zin_segundo"] = memo(
            lambda: ("Zin", repr(freqs)),
            con_punto("AC: Zin", lambda: sim_ac.impedancia(circuito, ent, comun, freqs,
                                                           quita=fuente)))
    if params.get("zout"):
        med["zout"], med["zout_segundo"] = memo(
            lambda: ("Zout", repr(freqs)),
            con_punto("AC: Zout", lambda: sim_ac.impedancia(circuito, sal, comun, freqs)))
    if params.get("retardo_grupo"):
        med["retardo_grupo"] = [(f, sim_ac.retardo_grupo(h, f)) for f in freqs]
    return med


def _tf(circuito: Circuit, params: dict, traza: Traza) -> ResultadoSim:
    """§8.8 `.tf`: ganancia, Rin, Rout en continua y H(s) con polos/ceros.

    Con líneas de transmisión (2026-12-02; antes se rehusaba) H(s) no es
    racional: lleva e^(−s·TD) y tiene infinitos polos. Se dan exactos la
    ganancia, Rin y Rout en continua (la línea, por su equivalente en ω = 0) y
    se dice que H(s) es trascendente; la respuesta en frecuencia es el AC."""
    from academic_core.domain.circuits.circuits.lineas import en_continua, tiene_lineas
    lineas = tiene_lineas(circuito)
    if lineas:
        from academic_core.domain.circuits.circuits import sim_ac
        from academic_core.domain.circuits.mna.analysis import dc_equivalent
        from academic_core.domain.circuits.circuits.sim_control import memoria
        from academic_core.domain.circuits.mna.analysis import circuit_digest
        cdc = dc_equivalent(en_continua(circuito))
        with memoria("TF", circuit_digest(circuito), repr(sorted(params.items()))):
            t = sim_ac.tf_continua(cdc, params["fuente"], params["entrada"], params["salida"],
                                   params.get("comun", "0"))
        t.update({"h_s": None, "zin_s": None, "zout_s": None, "polos": None, "ceros": None,
                  "aviso": f"líneas {', '.join(lineas)}: H(s) lleva e^(−s·TD) y no es una "
                           "función racional (infinitos polos); la respuesta en frecuencia "
                           "exacta es el análisis AC"})
        traza.anade("SOLVE", "TF", "ganancia, Rin y Rout en continua (líneas por su "
                    "equivalente en ω = 0)",
                    despues=f"A = {t['ganancia_dc']}, Rin = {t['rin_dc']}, Rout = {t['rout_dc']}",
                    motivo="H(s) con retardos no tiene forma racional")
        return ResultadoSim("TF", [], "", "", t, "OP sellado de CI-1 con la fuente de prueba",
                            _digest(circuito.to_netlist(), "TF", sorted(params.items())), traza)
    from academic_core.domain.circuits.circuits import sim_ac
    from academic_core.domain.circuits.circuits.sim_control import memoria
    from academic_core.domain.circuits.mna.analysis import circuit_digest
    with memoria("TF", circuit_digest(circuito), repr(sorted(params.items()))):
        t = sim_ac.tf(circuito, params["fuente"], params["entrada"], params["salida"],
                      params.get("comun", "0"))
    traza.anade("SOLVE", "TF", "H(s), Zin(s), Zout(s) por MNA simbólico; s = 0",
                despues=f"A = {t['ganancia_dc']}, Rin = {t['rin_dc']}, Rout = {t['rout_dc']}",
                motivo="exacto en fracciones; el MNA simbólico se contrasta con el motor")
    return ResultadoSim("TF", [], "", "", t, "MNA simbólico contrastado con el motor exacto",
                        _digest(circuito.to_netlist(), "TF", sorted(params.items())), traza)


def _lazo(circuito: Circuit, params: dict, traza: Traza) -> ResultadoSim:
    """§8.6 ganancia de lazo T(f) por sonda (Tian/Middlebrook) y sus márgenes."""
    from academic_core.domain.circuits.circuits import sim_ac
    from academic_core.domain.circuits.math.logarithm import decimal_log10
    f1, f2, n = (Decimal(str(params["f1"])), Decimal(str(params["f2"])),
                 int(params.get("n", 41)))
    freqs = [f1 * (f2 / f1) ** (Decimal(i) / (n - 1)) for i in range(n)]
    sonda = params["sonda"]
    # cada frecuencia son dos análisis de CA propios (`ganancia_lazo` no arrastra
    # nada de una a otra): por bloques da lo mismo y se reanuda entre bloques
    from academic_core.domain.circuits.circuits.sim_control import memo, memoria, punto, recorre
    from academic_core.domain.circuits.mna.analysis import circuit_digest
    huella_l = (circuit_digest(circuito), sonda, repr(freqs))
    bloques = [freqs[i:i + BLOQUE_AC] for i in range(0, len(freqs), BLOQUE_AC)]
    filas = [fila for bloque in recorre(
        "LAZO", huella_l, len(bloques),
        lambda k: sim_ac.ganancia_lazo(circuito, sonda, bloques[k]), "LAZO: bloque")
        for fila in bloque]

    def t(f):
        def calcula():
            punto("LAZO: métricas")
            return sim_ac.ganancia_lazo(circuito, sonda, [f])[0][1]
        return memo(lambda: ("T", repr(f)), calcula)
    with memoria("LAZO-metricas", *huella_l):
        med = sim_ac.metricas(t, freqs, es_lazo=True)
    med["tv_ti"] = [(f, tv, ti) for f, _T, tv, ti in filas]
    traza.anade("SOLVE", "LAZO", f"sonda {sonda}: inyección de tensión y de corriente",
                despues=f"MF = {med.get('margen_fase')}, MG = {med.get('margen_ganancia_db')} dB",
                motivo="Tian/Middlebrook: T = (Tv·Ti − 1)/(Tv + Ti + 2)")
    puntos = [(f, Decimal(20) * decimal_log10(T.modulus())) for f, T, _a, _b in filas]
    return ResultadoSim("LAZO", puntos, "Hz", "dB", med,
                        "dos inyecciones (tensión y corriente) combinadas",
                        _digest(circuito.to_netlist(), "LAZO", sorted(params.items())), traza)


def _noise(circuito: Circuit, params: dict, traza: Traza) -> ResultadoSim:
    """§8.8 ruido (`ruido_circuito.analiza_ruido`, CI-9) con la densidad referida a
    la entrada, SNR, figura de ruido y temperatura de ruido."""
    from academic_core.domain.circuits.circuits import sim_ac
    from academic_core.domain.circuits.circuits.ruido_circuito import analiza_ruido
    sal, ent = params["salida"], params.get("fuente")
    T = Decimal(str(params.get("temperatura", "300")))
    a = analiza_ruido(circuito, sal, params["f1"], params["f2"], temperatura=T,
                      opamps=params.get("opamps"), entrada=ent, f_ref=params.get("f_ref"),
                      transistores=params.get("transistores"))
    if not a.certificado:
        raise InvarianteRota(f"ruido: integral no certificada ({a.motivo})")
    med: dict = {"total_rms": a.total_rms, "densidad_salida": a.densidad,
                 "contribuciones": a.contribuciones, "entrada_rms": a.entrada_rms,
                 "ganancia_ref": a.ganancia_ref, "convencion": a.convencion}
    if ent:
        nudo_in = params["entrada"]
        med["densidad_entrada"] = [
            (f, d / sim_ac.transferencia(circuito, ent, nudo_in, sal, params.get("comun", "0"),
                                         [f])[0][1].modulus())
            for f, d in a.densidad]
    if "senal_rms" in params:
        s = Decimal(str(params["senal_rms"]))
        med["snr_db"] = 20 * (s / a.total_rms).ln() / Decimal(10).ln()
    rs = params.get("resistencia_fuente")
    if rs:
        de_rs = next((v2 for nombre, v2, _p in a.contribuciones
                      if nombre.startswith(f"{rs} ")), None)
        if not de_rs:
            raise EntradaInvalida(f"{rs}: no aporta ruido térmico a la salida")
        F = a.total_rms ** 2 / de_rs
        med["figura_ruido"] = F
        med["nf_db"] = 10 * F.ln() / Decimal(10).ln()
        med["temperatura_ruido"] = T * (F - 1)
        med["nota_f"] = (f"F a la temperatura del análisis (T = {T} K); la norma IEEE la "
                         "define a T0 = 290 K")
    traza.anade("SOLVE", "NOISE", f"ruido en {sal} de {params['f1']} a {params['f2']} Hz",
                despues=f"{a.total_rms} V rms", motivo=a.convencion)
    from academic_core.domain.circuits.circuits import sim_ruido
    if "cuantizacion" in params:
        # §8.8: el ADC tras el circuito; su ruido se suma en cuadratura al del circuito
        cq = dict(params["cuantizacion"])
        sobra = set(cq) - {"bits", "vfs", "fs", "banda"}
        if sobra:
            raise EntradaInvalida(f"cuantizacion: claves desconocidas {sorted(sobra)}")
        med["cuantizacion"] = sim_ruido.cuantizacion(
            senal_rms=params.get("senal_rms"), ruido_circuito_rms=a.total_rms, **cq)
        traza.anade("SOLVE", "NOISE", f"ruido de cuantización de {cq.get('bits')} bits",
                    despues=f"ENOB {med['cuantizacion']['enob']:.4g}",
                    motivo="q/√12 (error uniforme), contrastado con una rampa exacta")
    if "ruido_fase" in params:
        med["ruido_fase"] = sim_ruido.ruido_fase(**params["ruido_fase"])
        traza.anade("SOLVE", "NOISE", "ruido de fase (Leeson)",
                    despues=str(med["ruido_fase"].get("jitter_s", "sin banda de jitter")),
                    motivo="modelo de Leeson; integral cerrada contra Simpson en log f")
    return ResultadoSim("NOISE", list(a.densidad), "Hz", "V/√Hz", med,
                        f"cuadratura de Gauss-Legendre con n y n/2 (error {a.error_cuadratura})",
                        _digest(circuito.to_netlist(), "NOISE", str(sorted(params.items(), key=str)),
                                a.total_rms), traza)


def _f_hz(x: Decimal):
    from academic_core.domain.circuits.units import Quantity, parse_unit
    return Quantity(x, parse_unit("Hz"))


def _tran(circuito: Circuit, params: dict, traza: Traza) -> ResultadoSim:
    """§8.5: ver `sim_transitorio` (método, paso, condición inicial, quiebros,
    cruces y segundo camino con tolerancia relativa + absoluta)."""
    from academic_core.domain.circuits.circuits.sim_transitorio import corre_tran
    from academic_core.domain.circuits.circuits.sim_medidas import mide_completo
    ts, ys, extra, segundo, r = corre_tran(circuito, params, traza)
    med = mide(ts, ys)
    med.update(extra)
    if params.get("sondas"):
        med["sondas"] = {n: list(r["nudos"][n]) for n in params["sondas"]}
    ent = params.get("entrada_nudo")
    med["tiempo"] = mide_completo(
        ts, ys, t0=params.get("t0"), banda=params.get("banda", "0.02"),
        entrada=r["nudos"][ent] if ent else None, r_carga=params.get("r_carga"))
    return ResultadoSim(
        "TRAN", list(zip(ts, ys)), "s", "V", med, segundo,
        _digest(circuito.to_netlist(), "TRAN", sorted(params.items(), key=str), med), traza)


def _mc(circuito: Circuit, params: dict, traza: Traza) -> ResultadoSim:
    """Monte Carlo nativo (§8.7.4) con estadísticas de salida.

    `vars`: {ref: {"media", "dev", "min", "max"}} (normal truncada) o
    {ref: {"tipo": "uniforme", "min", "max"}}. `limites`: (inf, sup) de la
    salida para rendimiento y cp/cpk. La repetición con la misma semilla
    comprueba **reproducibilidad**, no que el resultado sea correcto: la
    corrección la contrasta la prueba T8-5 con la propagación teórica.
    """
    from academic_core.domain.circuits.mathlab.probabilidad_intervalos import cuantil_tabla
    from academic_core.domain.circuits.mna.analysis import (
        MCConfig, MCStatus, NormalDist, ObservableSpec, ParamAddress, UniformDist,
        run_monte_carlo_native,
    )
    leyes = {d.get("tipo", "normal") for d in params["vars"].values()}
    from academic_core.domain.circuits.circuits.sim_transitorio import elige_motor
    if "medida" not in params and \
            elige_motor(circuito, params.get("motor", "auto"))[0] == "rapido":
        # §8.15: el MC nativo resuelve cada muestra por Newton en Decimal (0,8 s por
        # muestra a 50 nodos); el ampliado admite el motor rápido por muestra
        return _mc_ampliado(circuito, params, traza)
    if params.get("lhs") or params.get("compara") or "medida" in params \
            or not leyes <= {"normal", "uniforme"} \
            or any("tol" in d for d in params["vars"].values()):
        return _mc_ampliado(circuito, params, traza)

    def ley(d):
        if d.get("tipo", "normal") == "uniforme":
            return UniformDist(Decimal(str(d["min"])), Decimal(str(d["max"])))
        if d.get("tipo", "normal") != "normal":
            raise EntradaInvalida(f"distribución {d.get('tipo')!r}: solo normal y uniforme "
                                  "(triangular, log-normal, discreta y correlacionada no "
                                  "están hechas)")
        return NormalDist(Decimal(str(d["media"])), Decimal(str(d["dev"])),
                          Decimal(str(d["min"])), Decimal(str(d["max"])))

    refs = list(params["vars"])
    dists = tuple((ParamAddress(r, "value"), ley(params["vars"][r])) for r in refs)
    nudo = params.get("mira", ["out"])[0]
    obs = (ObservableSpec("node_voltage", nudo),)
    cfg = MCConfig(iterations=int(params.get("n", 100)), distributions=dists,
                   seed=int(params.get("semilla", 7)), observables=obs)
    from academic_core.domain.circuits.circuits.sim_control import memoria
    from academic_core.domain.circuits.mna.analysis import circuit_digest
    huella_mc = (circuit_digest(circuito), repr(sorted(params.items())))
    with memoria("MC", *huella_mc, "primera"):
        r1 = run_monte_carlo_native(circuito, cfg, solve=_resolutor_reanudable("MC"))
    # `invalid_sample` es el rechazo de una muestra normal fuera de [min, max]:
    # así se trunca la normal, no es un fallo. Cualquier otro fallo (Newton…)
    # sesga la estadística: fail closed.
    otros = {k: v for k, v in r1.failure_statuses.items() if k != "invalid_sample"}
    if r1.status not in (MCStatus.COMPLETED, MCStatus.COMPLETED_WITH_FAILURES) or otros:
        raise InvarianteRota(f"Monte Carlo: {r1.status.value}, fallos {r1.failure_statuses}")
    # la repetición tiene su propia memoria: si compartiera la de la primera
    # pasada, la comparación de digests sería trivial
    with memoria("MC", *huella_mc, "repeticion"):
        r2 = run_monte_carlo_native(circuito, cfg, solve=_resolutor_reanudable("MC (repetición)"))
    if r1.digest != r2.digest:
        raise InvarianteRota("Monte Carlo no reproducible con semilla fija")
    clave = f"node_voltage:{nudo}"
    st = r1.statistics[clave]
    n, media, sd = st["n"], st["mean"], st["std"]
    med: dict = {"n": n, "rechazadas_por_truncado": r1.failure_statuses.get("invalid_sample", 0),
                 "media": media, "sigma": sd, "min": st["min"], "max": st["max"],
                 **{k: v for k, v in st["percentiles"].items()}}
    if n >= 2:
        tq = Decimal(str(cuantil_tabla("t", 0.995, nu=n - 1)[0]))
        semi = tq * sd / Decimal(n).sqrt()
        med["ic99_media"] = (media - semi, media + semi)
    validas = [it for it in r1.iterations if it.status == "ok"]
    ys = [it.observables[clave] for it in validas]
    lim = params.get("limites")
    if lim:
        inf_, sup = Decimal(str(lim[0])), Decimal(str(lim[1]))
        med["rendimiento"] = Decimal(sum(1 for y in ys if inf_ <= y <= sup)) / len(ys)
        if sd > 0:
            med["cp"] = (sup - inf_) / (6 * sd)
            med["cpk"] = min(sup - media, media - inf_) / (3 * sd)
    # qué parámetro manda: correlación de Pearson entrada → salida
    correl = {}
    for r in refs:
        xs = [dict(it.parameters)[f"{r}.value"] for it in validas]
        mx = sum(xs) / len(xs)
        sxy = sum((x - mx) * (y - media) for x, y in zip(xs, ys))
        sxx = sum((x - mx) ** 2 for x in xs)
        syy = sum((y - media) ** 2 for y in ys)
        correl[r] = sxy / (sxx * syy).sqrt() if sxx > 0 and syy > 0 else None
    med["correlacion"] = correl
    traza.anade("SOLVE", "MC", f"{cfg.iterations} iteraciones (semilla {cfg.seed})",
                despues=f"media {media}, σ {sd}",
                motivo="misma semilla, mismo digest: reproducible (no prueba corrección)")
    return ResultadoSim(
        "MC", [], "", "V", med, "reproducibilidad con semilla (la corrección: prueba T8-5)",
        r1.digest, traza)


#: §19 E6: tope de muestras de una Monte Carlo cuyas muestras son transitorios
MAX_MC_TRANSITORIO = 1_000


def _usa_transitorio(medida) -> bool:
    """¿La medida de la Monte Carlo corre un transitorio (también dentro de un
    paramétrico, una búsqueda o una optimización)?"""
    if not isinstance(medida, dict):
        return False
    base = medida.get("analisis")
    while base is not None:
        tipo = base.tipo if isinstance(base, Analisis) else base.get("tipo")
        if tipo == "TRAN":
            return True
        p = base.params if isinstance(base, Analisis) else base.get("params", {})
        base = p.get("analisis") if isinstance(p, dict) else None
    return False


from academic_core.domain.circuits.mna.analysis import MAX_MC_ITERATIONS  # noqa: E402

def _mc_ampliado(circuito: Circuit, params: dict, traza: Traza) -> ResultadoSim:
    """§8.7.4 con las leyes nuevas, LOT/DEV, LHS y la tabla MC/WCA/GUM (`sim_mc`).

    Segundo camino: la misma semilla da las mismas muestras y salidas
    (reproducibilidad); la corrección la contrastan las pruebas con la teoría."""
    from academic_core.domain.circuits.circuits import sim_mc
    if "medida" in params:
        # §8.7.4 «variables objetivo»: cualquier medida de otro análisis (p. ej. la fc)
        from academic_core.domain.circuits.circuits.sim_parametrico import medidor
        m = params["medida"]
        medida = medidor(_base(m), m["clave"])
    else:
        medida = sim_mc.medida_nudo(params.get("mira", ["out"])[0],
                                    params.get("motor", "auto"))
    n, semilla, lhs = int(params.get("n", 100)), int(params.get("semilla", 7)), \
        bool(params.get("lhs"))
    # §19 E6 (2026-12-02; antes la Monte Carlo ampliada no tenía tope): 100 000
    # muestras de OP/AC y 1 000 si cada muestra es un transitorio
    tope = MAX_MC_TRANSITORIO if _usa_transitorio(params.get("medida")) else MAX_MC_ITERATIONS
    if not 2 <= n <= tope:
        raise EntradaInvalida(f"Monte Carlo: n = {n}; de 2 a {tope} muestras"
                              + (" cuando cada muestra es un transitorio (§19)"
                                 if tope == MAX_MC_TRANSITORIO else " (§19)"))
    if params.get("compara"):
        t = sim_mc.compara(circuito, params["vars"], medida, n, semilla, lhs, params.get("limites"))
        med = {"tabla": t["tabla"], "gum_u": t["gum_u"], "wca": t["wca"],
               "sensibilidades": t["sensibilidades"], "y_nominal": t["y_nominal"],
               **{k: v for k, v in t["mc"].items() if k not in ("muestras",)}}
        r1 = t["mc"]
    else:
        r1 = sim_mc.monte_carlo(circuito, params["vars"], medida, n, semilla, lhs,
                                params.get("limites"))
        med = {k: v for k, v in r1.items() if k != "muestras"}
    if hasattr(medida, "motor"):
        med["motor"] = medida.motor()
        traza.anade("ASSUME", "MC", f"motor {medida.motor()} por muestra",
                    motivo="la primera muestra rápida se contrasta con el OP exacto"
                    if medida.motor() == "rapido" else "OP del motor (Newton en Decimal)")
    r2 = sim_mc.plan(params["vars"], n, semilla, lhs)
    if r2 != r1["muestras"]:
        raise InvarianteRota("Monte Carlo no reproducible con la semilla")
    traza.anade("SOLVE", "MC", f"{n} muestras ({r1['muestreo']}, semilla {semilla})",
                despues=f"media {r1['media']}, σ {r1['sigma']}",
                motivo="inversa de la distribución sobre uniformes sembradas")
    return ResultadoSim("MC", [], "", "V", med,
                        "reproducibilidad con semilla (la corrección: pruebas contra la teoría)",
                        _digest(circuito.to_netlist(), "MC", str(params), r1["salidas"]), traza)


def _exacto(circuito: Circuit, nudo: str) -> Decimal:
    """Tensión de `nodo` por la tubería sellada de CI-1 (fracciones exactas)."""
    from academic_core.domain.circuits.circuits.solver import resolver_dc
    from academic_core.domain.circuits.mna.analysis import dc_equivalent
    v = resolver_dc(dc_equivalent(circuito)).solucion.tensiones[nudo]      # C abiertos y L en corto
    return Decimal(v.numerator) / Decimal(v.denominator)


def _con_valores(circuito: Circuit, valores: dict) -> Circuit:
    out = circuito
    for ref, val in valores.items():
        out = _con_valor(out, ref, val)
    return out


def _cerca(a: Decimal, b: Decimal, rel: str = "1e-9") -> bool:
    return abs(a - b) <= max(abs(a), abs(b)) * Decimal(rel) + Decimal("1e-18")


def _worst(circuito: Circuit, params: dict, traza: Traza) -> ResultadoSim:
    from itertools import product

    from academic_core.domain.circuits.mna.analysis import (
        ObservableSpec, ParamAddress, WorstCaseConfig, WorstCaseStatus, solve_worst_case,
    )
    vars_ = {r: (Decimal(str(d[0])), Decimal(str(d[1]))) for r, d in params["vars"].items()}
    pars = tuple((ParamAddress(r, "value"), lo, hi) for r, (lo, hi) in vars_.items())
    nudo = params.get("mira", ["out"])[0]
    obs = (ObservableSpec("node_voltage", nudo),)
    res = solve_worst_case(circuito, WorstCaseConfig(pars, obs))
    if res.status != WorstCaseStatus.COMPLETED:
        # fail closed: una esquina sin resolver deja el extremo sin garantía
        raise InvarianteRota(f"peor caso: {res.status.value} ({res.diagnostics})")
    ext = res.extrema[f"node_voltage:{nudo}"]
    y_min, y_max = ext["min"]["value"], ext["max"]["value"]
    traza.anade("SOLVE", "WORST", f"{len(pars)} parámetros, {len(res.corners)} esquinas",
                despues=f"[{y_min}, {y_max}]",
                motivo="extremo de esquinas: garantizado solo si la salida es "
                       "monótona en cada parámetro (se dice, no se supone)")
    # segundo camino: la tubería exacta de CI-1, esquina a esquina
    refs = sorted(vars_, key=str.upper)
    if 2 ** len(refs) <= MAX_ESQUINAS_EXHAUSTIVO:
        from academic_core.domain.circuits.circuits.sim_control import recorre
        from academic_core.domain.circuits.mna.analysis import circuit_digest
        esquinas = list(product((0, 1), repeat=len(refs)))
        # cada esquina es independiente: reanudable (§8.1/§8.2)
        valores = recorre("WORST", (circuit_digest(circuito), nudo, repr(sorted(vars_.items()))),
                          len(esquinas), lambda k_: _exacto(_con_valores(
                              circuito, {r: vars_[r][b] for r, b in zip(refs, esquinas[k_])}),
                              nudo), "WORST: esquina")
        lo2, hi2 = min(valores), max(valores)
        segundo = f"las {len(valores)} esquinas por la tubería exacta de CI-1"
    else:
        def en(etiqueta):
            asig = dict(x.split("=") for x in etiqueta.split("|"))
            return _exacto(_con_valores(circuito, {
                r: vars_[r][1 if asig[f"{r}.value"] == "high" else 0] for r in refs}), nudo)
        lo2, hi2 = en(ext["min"]["arg_corner"]), en(ext["max"]["arg_corner"])
        segundo = "las dos esquinas extremas por la tubería exacta (no todas: 2^k > 64)"
    if not (_cerca(lo2, y_min) and _cerca(hi2, y_max)):
        raise InvarianteRota(f"peor caso: el segundo camino da [{lo2}, {hi2}] "
                             f"y el motor [{y_min}, {y_max}]")
    traza.anade("VERIFY", "WORST", segundo, motivo="dos motores DC independientes")
    medidas = {"y_min": y_min, "y_max": y_max, "esquina_min": ext["min"]["arg_corner"],
               "esquina_max": ext["max"]["arg_corner"], "esquinas": len(res.corners)}
    # §8.7.3: por sensibilidad con signo (la esquina se evalúa) y qué pieza domina
    from academic_core.domain.circuits.circuits import sim_mc
    nominales = {r: (lo + hi) / 2 for r, (lo, hi) in vars_.items()}
    y0, S = sim_mc.sensibilidades(circuito, nominales, sim_mc.medida_nudo(nudo))
    semi = {r: (hi - lo) / 2 for r, (lo, hi) in vars_.items()}
    alto = {r: nominales[r] + (semi[r] if S[r] > 0 else -semi[r]) for r in vars_}
    bajo = {r: nominales[r] - (semi[r] if S[r] > 0 else -semi[r]) for r in vars_}
    contrib = {r: abs(S[r]) * semi[r] for r in vars_}
    tot = sum(contrib.values()) or Decimal(1)
    ys_ = (_exacto(_con_valores(circuito, bajo), nudo), _exacto(_con_valores(circuito, alto), nudo))
    medidas["por_sensibilidad"] = {
        "y_nominal": y0, "y_min": ys_[0], "y_max": ys_[1],
        "coincide_con_esquinas": _cerca(ys_[0], y_min) and _cerca(ys_[1], y_max),
        "domina": max(contrib, key=lambda r: contrib[r]),
        "cuota": {r: contrib[r] / tot for r in vars_}}
    return ResultadoSim(
        "WORST", [], "", "V", medidas, segundo,
        _digest(circuito.to_netlist(), "WORST", params, y_min, y_max), traza)


def _sens_ac(circuito: Circuit, params: dict, traza: Traza) -> ResultadoSim:
    """§8.7.2 en alterna: ∂|H|/∂p, ∂φ/∂p y ∂dB/∂p (M4-AC del motor) contrastadas
    con la diferencia central sobre `sim_ac.transferencia`."""
    from academic_core.domain.circuits.circuits.sim_control import memo, memoria, punto
    from academic_core.domain.circuits.mna.analysis import circuit_digest
    refs = list(params["vars"])
    nudo, f = params.get("mira", ["out"])[0], Decimal(str(params["f"]))
    with memoria("SENS-AC", circuit_digest(circuito), repr(sorted(params.items()))):
        return _sens_ac_en_memoria(circuito, params, traza, refs, nudo, f, memo, punto)


def _sens_ac_en_memoria(circuito, params, traza, refs, nudo, f, memo, punto):
    from academic_core.domain.circuits.circuits import sim_ac
    from academic_core.domain.circuits.circuits.sim_parametrico import aplica
    from academic_core.domain.circuits.mna.analysis import ParamAddress
    from academic_core.domain.circuits.mna.sensitivity import (
        ACSensitivityConfig, ObservableSpec as SObs, solve_ac_sensitivity,
    )

    def analitica():
        punto("SENS: analítica")
        return solve_ac_sensitivity(circuito, ACSensitivityConfig(
            _f_hz(f), tuple(ParamAddress(r, "value") for r in refs),
            (SObs("node_voltage", nudo),)))
    res = memo(lambda: ("analitica",), analitica)
    if "COMPLETED" not in str(res.status):
        raise InvarianteRota(f"sensibilidad AC: {res.status} {res.diagnostics}")
    rec = res.observables[f"node_voltage:{nudo}"]
    fuente, ent = params["fuente"], params["entrada"]
    valores = {c.ref.upper(): c.value.to_base() for c in circuito.components
               if c.value is not None}
    v_in = valores[fuente.upper()]
    medidas: dict = {"magnitud": rec["magnitude"]}
    for r in refs:
        it = rec["sensitivities"][f"{r.upper()}.value"]
        p = valores[r.upper()]
        h = abs(p) * Decimal("1e-6")

        def mag(c):
            return sim_ac.transferencia(c, fuente, ent, nudo, params.get("comun", "0"),
                                        [f])[0][1].modulus() * v_in

        def diferencia(r=r, p=p, h=h):
            punto(f"SENS: diferencias de {r}")
            return (mag(aplica(circuito, r, p + h)) - mag(aplica(circuito, r, p - h))) / (2 * h)
        dfd = memo(lambda r=r: ("diferencias", r), diferencia)
        d = it["d_magnitude"]
        if d is None or abs(d - dfd) > max(abs(d), rec["magnitude"] / p) * Decimal("1e-6"):
            raise InvarianteRota(f"sensibilidad AC a {r}: analítica {d}, diferencias {dfd}")
        medidas[r] = {"d_magnitud": d, "d_fase_grados": it["d_phase_deg"], "d_db": it["d_db"],
                      "relativa": d * p / rec["magnitude"] if rec["magnitude"] else None}
    medidas["pareto"] = sorted(refs, key=lambda r: -abs(medidas[r]["d_magnitud"]
                                                          * valores[r.upper()]))
    traza.anade("VERIFY", "SENS", f"AC en {f} Hz: diferencia central de |V|",
                motivo="otro camino: barrido de CA con el parámetro movido")
    return ResultadoSim("SENS", [], "", "", medidas, "diferencias finitas sobre el barrido de CA",
                        _digest(circuito.to_netlist(), "SENS-AC", str(params)), traza)


def _sens(circuito: Circuit, params: dict, traza: Traza) -> ResultadoSim:
    if "f" in params:
        return _sens_ac(circuito, params, traza)
    from academic_core.domain.circuits.mna.analysis import ParamAddress
    from academic_core.domain.circuits.circuits.sim_control import memo, memoria, punto
    from academic_core.domain.circuits.mna.analysis import circuit_digest
    refs = list(params.get("vars", ["R1"]))
    nudo = params.get("mira", ["out"])[0]
    pars = tuple(ParamAddress(r, "value") for r in refs)
    with memoria("SENS", circuit_digest(circuito), repr(sorted(params.items()))):
        return _sens_dc_en_memoria(circuito, params, traza, refs, nudo, pars, memo, punto)


def _sens_dc_en_memoria(circuito, params, traza, refs, nudo, pars, memo, punto):
    from academic_core.domain.circuits.mna.sensitivity import (
        ObservableSpec as SObs, SensitivityConfig, solve_dc_sensitivity,
    )

    def analitica():
        punto("SENS: analítica")
        return solve_dc_sensitivity(circuito, SensitivityConfig(
            pars, (SObs("node_voltage", nudo),), normalized=True))
    res = memo(lambda: ("analitica",), analitica)
    if "COMPLETED" not in str(res.status):
        raise InvarianteRota(f"sensibilidad: {res.status}")
    obs = res.observables[f"node_voltage:{nudo}"]
    y = obs["value"]
    traza.anade("SOLVE", "SENS", f"dY/dp en {len(pars)} parámetros",
                despues=str({k: v["derivative"] for k, v in obs["sensitivities"].items()}),
                motivo="sensibilidad analítica (−J⁻¹·∂F/∂p)")
    valores = {c.ref.upper(): c.value.to_base() for c in circuito.components
               if c.value is not None}
    medidas: dict = {"y": y}
    for r in refs:
        d = obs["sensitivities"][f"{r}.value"]["derivative"]
        p = valores[r.upper()]
        # segundo camino: diferencia central sobre la tubería exacta de CI-1.
        # En una red lineal V(p) es racional: el error es O(h²) ≈ 1e-12 relativo
        h = abs(p) * Decimal("1e-6")

        def diferencia(r=r, p=p, h=h):
            punto(f"SENS: diferencias de {r}")
            return (_exacto(_con_valor(circuito, r, p + h), nudo)
                    - _exacto(_con_valor(circuito, r, p - h), nudo)) / (2 * h)
        dfd = memo(lambda r=r: ("diferencias", r), diferencia)
        escala = max(abs(d), abs(y / p) if p else Decimal(0), Decimal("1e-30"))
        if abs(d - dfd) > escala * Decimal("1e-8"):
            raise InvarianteRota(f"sensibilidad a {r}: analítica {d}, "
                                 f"diferencias finitas {dfd}")
        medidas[r] = {"absoluta": d,                      # ∂y/∂p
                      "relativa": d * p / y if y else None,  # (p/y)·∂y/∂p
                      "semirrelativa": d * p}             # p·∂y/∂p = ∂y/∂(ln p)
    medidas["pareto"] = sorted(refs, key=lambda r: -abs(medidas[r]["semirrelativa"]))
    traza.anade("VERIFY", "SENS", "diferencia central exacta (h = p·10⁻⁶)",
                motivo="otro motor y otro método: derivada numérica de la tubería CI-1")
    return ResultadoSim(
        "SENS", [], "", "", medidas, "diferencias finitas exactas",
        _digest(circuito.to_netlist(), "SENS", params, str(medidas)), traza)


def _base(params: dict) -> "Analisis":
    b = params["analisis"]
    return b if isinstance(b, Analisis) else Analisis(b["tipo"], dict(b.get("params", {})))


def _familia(circuito: Circuit, params: dict, traza: Traza) -> ResultadoSim:
    """§8.7.1: hasta 3 parámetros, para cualquier análisis (`sim_parametrico`)."""
    from academic_core.domain.circuits.circuits.sim_parametrico import familia
    base = _base(params)
    curvas = familia(circuito, base, params["pasos"], params.get("combinacion", "producto"))
    traza.anade("SOLVE", "PARAM", f"{len(curvas)} corridas de {base.tipo}",
                despues="; ".join(c[0] for c in curvas[:6]) + (" …" if len(curvas) > 6 else ""),
                motivo="cada corrida con su propio segundo camino")
    med = {"curvas": [{"leyenda": ley, "asignacion": asig, "puntos": r.puntos,
                       "medidas": r.medidas, "segundo": r.segundo} for ley, asig, r in curvas]}
    return ResultadoSim("PARAM", [], "", "", med, "el de cada análisis",
                        _digest(circuito.to_netlist(), "PARAM", str(params),
                                [r.digest for _l, _a, r in curvas]), traza)


def _objetivo(circuito: Circuit, params: dict, traza: Traza) -> ResultadoSim:
    """§8.7.1 búsqueda de objetivo: el valor del parámetro que da la medida pedida."""
    from academic_core.domain.circuits.circuits.sim_parametrico import (
        aplica, busca_objetivo, extrae, medidor,
    )
    from academic_core.domain.circuits.circuits.sim_control import memoria
    from academic_core.domain.circuits.mna.analysis import circuit_digest
    m = medidor(_base(params), params["medida"])
    with memoria("OBJETIVO", circuit_digest(circuito), repr(sorted(params.items(), key=str))):
        r = busca_objetivo(circuito, params["parametro"], params["desde"], params["hasta"], m,
                           params["objetivo"], Decimal(str(params.get("tol", "1e-9"))))
    # segundo camino: la medida, recalculada en el valor hallado, da el objetivo
    final = extrae(corre(aplica(circuito, params["parametro"], r["valor"]), _base(params)),
                   params["medida"])
    r["medida_en_el_valor"] = final
    traza.anade("SOLVE", "OBJETIVO", f"{params['parametro']} tal que {params['medida']} = "
                f"{params['objetivo']}", despues=f"{r['valor']} ({r['evaluaciones']} evaluaciones)",
                motivo=r["metodo"])
    return ResultadoSim("OBJETIVO", [], "", "", r, "la medida recalculada en el valor hallado",
                        _digest(circuito.to_netlist(), "OBJETIVO", str(params), r["valor"]), traza)


def _optim(circuito: Circuit, params: dict, traza: Traza) -> ResultadoSim:
    from academic_core.domain.circuits.circuits.sim_parametrico import medidor, optimiza
    from academic_core.domain.circuits.circuits.sim_control import memoria
    from academic_core.domain.circuits.mna.analysis import circuit_digest
    m = medidor(_base(params), params["medida"])
    with memoria("OPTIM", circuit_digest(circuito), repr(sorted(params.items(), key=str))):
        r = optimiza(circuito, params["limites"], m, params["objetivo"],
                     int(params.get("barridas", 3)))
    traza.anade("SOLVE", "OPTIM", f"min |{params['medida']} − {params['objetivo']}|",
                despues=f"{r['valores']} (coste {r['coste']})", motivo=r["aviso"])
    return ResultadoSim("OPTIM", [], "", "", r, "coste recalculado en el mínimo",
                        _digest(circuito.to_netlist(), "OPTIM", str(params)), traza)


def _param(circuito: Circuit, params: dict, traza: Traza) -> ResultadoSim:
    if "pasos" in params:
        return _familia(circuito, params, traza)
    from academic_core.domain.circuits.mna.analysis import (
        ObservableSpec, ParamAddress, ParamSweepConfig,
        solve_param_sweep,
    )
    grid = _rejilla(params)
    obs = tuple(ObservableSpec("node_voltage", n)
                for n in params.get("mira", ["out"]))
    cfg = ParamSweepConfig(mode="grid",
                           target=ParamAddress(params["barre"], "value"),
                           grid=grid, observables=obs)
    from academic_core.domain.circuits.circuits.sim_control import memoria
    from academic_core.domain.circuits.mna.analysis import circuit_digest
    with memoria("PARAM", circuit_digest(circuito), repr(sorted(params.items()))):
        res = solve_param_sweep(circuito, cfg, solve=_resolutor_reanudable("PARAM"))
    puntos = []
    for p in res.points:
        x = dict(p.parameters)[f"{params['barre']}.value"]
        y = p.observables[f"node_voltage:{params.get('mira', ['out'])[0]}"]
        puntos.append((x, y))
    if not puntos or len(puntos) != len(res.points):
        raise InvarianteRota(f"paramétrico: {res.status} ({res.diagnostics})")
    traza.anade("SOLVE", "PARAM", f"barrido {params['barre']}",
                despues=f"{len(puntos)} puntos",
                motivo="MNA por punto (warm start)")
    lineal = _extremos_contra_op(circuito, params, puntos, "paramétrico")
    traza.anade("VERIFY", "PARAM", "extremos contra OP sellado" if lineal else
                "extremos contra el OP no lineal en frío (KCL con ensamblado propio)",
                motivo="dos MNA independientes no comparten error" if lineal else
                "otro arranque (en frío y con rescates) y otra comprobación de Kirchhoff")
    return ResultadoSim(
        "PARAM", puntos, params["barre"], "V", {}, "OP sellado en extremos" if lineal else
        "OP no lineal en frío en los extremos",
        _digest(circuito.to_netlist(), "PARAM", params, puntos), traza)


__all__ = ["MAX_ESQUINAS_EXHAUSTIVO", "TIPOS", "Analisis", "ResultadoSim", "SimulacionSinSolucion",
           "corre", "mide", "thd"]


@dataclass(frozen=True)
class Lissajous:
    """CI-7 (reapertura, §8.10): el modo X-Y del osciloscopio.

    ``puntos`` son los pares (canal X, canal Y) **en el mismo instante**:
    los canales del osciloscopio comparten la rejilla de tiempos, y si no la
    comparten se rehúsa (no se interpola un canal sobre el otro).
    """

    puntos: tuple = ()           # ((x, y), ...) Decimal
    canal_x: str = ""
    canal_y: str = ""
    unidad_x: str = ""
    unidad_y: str = ""
    desfase_grados: object = None  # |φ| de la elipse, o None
    detalle: str = ""


def lissajous(datos, canal_x: int = 0, canal_y: int = 1) -> Lissajous:
    """Los pares X-Y de dos canales de un ``ScopeData`` (acoplados).

    El desfase se lee como en el laboratorio: ``|φ| = asin(y(x=0)/y_max)``
    sobre la propia figura (``y`` medida desde su centro), promediando los
    cruces de ``x`` por su valor medio. Solo vale para dos senoides de la
    misma frecuencia; da el **valor absoluto** (la elipse no dice el signo) y
    si la figura no es una elipse cerrada no se da.
    """
    canales = getattr(datos, "channels", ()) or ()
    if len(canales) < 2:
        raise EntradaInvalida("el modo X-Y necesita dos canales")
    for i in (canal_x, canal_y):
        if not 0 <= i < len(canales):
            raise EntradaInvalida(f"no hay canal {i + 1}")
    if canal_x == canal_y:
        raise EntradaInvalida("X e Y deben ser canales distintos")
    a, b = canales[canal_x], canales[canal_y]
    if tuple(a.times) != tuple(b.times):
        raise EntradaInvalida(
            "los dos canales no comparten los instantes: el X-Y no se forma")
    xs = [Decimal(str(v)) for v in a.coupled]
    ys = [Decimal(str(v)) for v in b.coupled]
    puntos = tuple(zip(xs, ys))
    desfase, detalle = None, ""
    if len(xs) >= 8:
        mx = sum(xs) / len(xs)
        my = sum(ys) / len(ys)
        y_max = max(abs(y - my) for y in ys)
        cortes = []
        for i in range(1, len(xs)):
            x0, x1 = xs[i - 1] - mx, xs[i] - mx
            if x0 == 0:
                cortes.append(abs(ys[i - 1] - my))
            elif x0 * x1 < 0:
                t = x0 / (x0 - x1)
                cortes.append(abs(ys[i - 1] + t * (ys[i] - ys[i - 1]) - my))
        if y_max > 0 and len(cortes) >= 2:
            r = min(Decimal(1), sum(cortes) / len(cortes) / y_max)
            desfase = Decimal(str(math.degrees(math.asin(float(r)))))
            detalle = (f"|φ| = asin(y(x=0)/y_max) con {len(cortes)} cruces de X; "
                       "solo para senoides de la misma frecuencia, sin signo")
        else:
            detalle = "sin cruces de X suficientes: no se lee el desfase"
    return Lissajous(puntos, a.probe_key, b.probe_key, a.unit_label,
                     b.unit_label, desfase, detalle)
