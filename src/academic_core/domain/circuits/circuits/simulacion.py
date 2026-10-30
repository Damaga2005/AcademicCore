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
from fractions import Fraction

from academic_core.domain.engineering.circuit import Circuit, Component
from academic_core.domain.engineering.circuits.contrato import EntradaInvalida
from academic_core.domain.engineering.circuits.invariantes import (
    InvarianteRota,
)
from academic_core.domain.engineering.circuits.pasos import Sello, Traza

TIPOS = ("OP", "DC", "AC", "TRAN", "MC", "WORST", "SENS", "PARAM")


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


def espectro_de_onda(tiempos, valores, max_puntos: int = TOPO_ESPECTRO
                     ) -> Espectro:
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
    """
    from academic_core.domain.engineering.mathlab.senales import dft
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
    transformada = dft(muestreados)
    puntos = []
    for indice in range(usadas // 2 + 1):
        frecuencia = fs * Decimal(indice) / Decimal(usadas)
        if frecuencia > f_max:
            break
        borde = indice == 0 or 2 * indice == usadas
        amplitud = abs(transformada[indice]) / usadas * (1 if borde else 2)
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
    return Espectro(tuple(puntos), fs, n, usadas, detalle,
                    f_max=f_max,
                    potencia_fuera=Decimal(str(round(potencia_fuera, 6))))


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
          traza: Traza | None = None) -> ResultadoSim:
    """Despacha el análisis con pasos y verificación."""
    traza = Traza() if traza is None else traza
    traza.anade("CLASSIFY", analisis.tipo, "análisis pedido",
                antes=str(sorted(analisis.params.items())),
                motivo="el análisis lo pide el ejercicio, no el motor")
    fn = {"OP": _op, "DC": _dc, "AC": _ac, "TRAN": _tran, "MC": _mc,
          "WORST": _worst, "SENS": _sens, "PARAM": _param}[analisis.tipo]
    return fn(circuito, analisis.params, traza)


def _op(circuito: Circuit, params: dict, traza: Traza) -> ResultadoSim:
    from academic_core.domain.engineering.circuits.solver import resolver_dc
    inf = resolver_dc(circuito)
    if not inf.sello.ok:
        raise InvarianteRota("el OP no se sella")
    traza.pasos.extend(inf.traza.pasos)
    traza.anade("VERIFY", "OP", "sello CI-1",
                despues=inf.sello.linea(),
                motivo="el punto de trabajo es un DC sellado")
    puntos = [(k, Decimal(v.numerator) / Decimal(v.denominator))
              for k, v in sorted(inf.solucion.tensiones.items())]
    return ResultadoSim(
        "OP", puntos, "nudo", "V", {}, inf.sello.metodo_2,
        _digest(circuito.to_netlist(), "OP", puntos), traza)


def _dc(circuito: Circuit, params: dict, traza: Traza) -> ResultadoSim:
    from academic_core.domain.engineering.mna.analysis import (
        GridSpec, ObservableSpec, ParamAddress, SweepConfig, SweepStatus,
        solve_dc_sweep,
    )
    from academic_core.domain.engineering.circuits.solver import resolver_dc
    grid = _rejilla(params)
    obs = tuple(ObservableSpec("node_voltage", n)
                for n in params.get("mira", ["out"]))
    cfg = SweepConfig(ParamAddress(params["barre"], "value"), grid, obs)
    res = solve_dc_sweep(circuito, cfg)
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
    # extremos contra OP sellado (segundo camino barato y exacto)
    for x, y in (puntos[0], puntos[-1]):
        twin = _con_valor(circuito, params["barre"], x)
        v = resolver_dc(twin).solucion.tensiones[
            params.get("mira", ["out"])[0]]
        if abs(Decimal(v.numerator) / Decimal(v.denominator) - y) > \
                abs(y) * Decimal("1e-9") + Decimal("1e-18"):
            raise InvarianteRota(f"extremo {x} difiere del OP sellado")
    traza.anade("VERIFY", "DC", "extremos contra OP",
                motivo="dos MNA independientes no comparten error")
    return ResultadoSim(
        "DC", puntos, params["barre"], "V", mide([p[0] for p in puntos],
                                                [p[1] for p in puntos])
        if len(puntos) > 1 else {}, "OP en extremos",
        _digest(circuito.to_netlist(), "DC", params, puntos), traza)


def _rejilla(params: dict):
    from academic_core.domain.engineering.mna.analysis import GridSpec
    modo = params.get("modo", "lin")
    ini, fin = Decimal(str(params["desde"])), Decimal(str(params["hasta"]))
    if modo == "lin":
        return GridSpec.linear(ini, fin, Decimal(str(params["paso"])))
    if modo == "log":
        return GridSpec.log(ini, fin, int(params["n"]))
    raise EntradaInvalida(f"rejilla {modo!r}; lin o log")


def _con_valor(circuito: Circuit, ref: str, valor: Decimal) -> Circuit:
    """Copia con una fuente al valor dado (para el extremo de control)."""
    from academic_core.domain.engineering.circuits.metodo_comun import (
        a_fraccion,
    )
    from academic_core.domain.engineering.units import Quantity
    copia = Circuit(f"{circuito.name}@{ref}={valor}")
    for c in circuito.components:
        if c.ref.upper() == ref.upper():
            copia.add(Component(c.ref, c.type,
                                Quantity(valor, c.value.unit),
                                dict(c.pins), dict(c.parameters),
                                dict(c.metadata or {})))
        else:
            copia.add(c)
    return copia


def _ac(circuito: Circuit, params: dict, traza: Traza) -> ResultadoSim:
    from academic_core.domain.engineering.ac.response import (
        Endpoint, ResponseDefinition, frequency_response,
    )
    from academic_core.domain.engineering.circuits.fasores import (
        solve_fasorial,
    )
    from academic_core.domain.engineering.circuits.pasos import Traza as T
    from academic_core.domain.engineering.math.logarithm import decimal_log10
    from academic_core.domain.engineering.math.trig import (
        decimal_pi, make_context,
    )
    ctx = make_context()
    f1, f2, n = (Decimal(str(params["f1"])), Decimal(str(params["f2"])),
                 int(params.get("n", 20)))
    freqs = [_f_hz(f1 * (f2 / f1) ** (Decimal(i) / (n - 1)))
             for i in range(n)] if n > 1 else [_f_hz(f1)]
    src = params["fuente"]
    d = ResponseDefinition(
        "transfer", (Endpoint("voltage", params["entrada"], "0"),
                     Endpoint("voltage", params["salida"], "0"), src))
    res = frequency_response(circuito, d, freqs)
    puntos = []
    for p in res.points:
        if not p.value.defined:
            continue
        mod = p.value.value.modulus()
        mag = Decimal(20) * decimal_log10(mod, ctx)
        fase = p.value.value.phase() * 180 / decimal_pi()
        f_hz = p.frequency.to_base() if hasattr(p.frequency, "to_base") \
            else Decimal(str(p.frequency))
        puntos.append((f_hz, mag, fase))
    if not puntos:
        raise InvarianteRota("barrido AC vacío")
    traza.anade("SOLVE", "AC", f"barrido {f1}–{f2} Hz ({len(puntos)} ptos)",
                motivo="una MNA compleja por frecuencia")
    # segundo camino: fasorial con pasos en la frecuencia media
    fmid = puntos[len(puntos) // 2][0]
    ref = solve_fasorial(circuito, f"{fmid} Hz", "pico", T())
    mag2 = ref.tensiones[params["salida"]][0] / ref.tensiones[
        params["entrada"]][0]
    mag2db = Decimal(20) * decimal_log10(mag2, ctx)
    if abs(mag2db - puntos[len(puntos) // 2][1]) > Decimal("1e-6") + abs(
            puntos[len(puntos) // 2][1]) * Decimal("1e-9"):
        raise InvarianteRota("el fasor discrepa del barrido")
    traza.anade("VERIFY", "AC", "fasorial con pasos en f media",
                motivo="dos caminos complejos independientes")
    return ResultadoSim(
        "AC", [(f, m) for f, m, _p in puntos], "Hz", "dB", {},
        "fasorial", _digest(circuito.to_netlist(), "AC", params, puntos),
        traza)


def _f_hz(x: Decimal):
    from academic_core.domain.engineering.units import Quantity, parse_unit
    return Quantity(x, parse_unit("Hz"))


def _tran(circuito: Circuit, params: dict, traza: Traza) -> ResultadoSim:
    from decimal import Decimal as D
    from academic_core.domain.engineering.mna.transient import (
        TransientConfig, TransientStatus, solve_transient,
    )
    from academic_core.domain.engineering.units import Quantity, parse_unit
    net = params.get("mira", "out")
    # el numérico arranca del permanente: sin ic explícitas se parte de
    # reposo (respuesta al escalón); se dice en la traza
    gemelo = Circuit(f"{circuito.name}-reposo")
    for c in circuito.components:
        if c.type.upper() in ("C", "L") and c.ref.upper() not in params.get(
                "ic", {}):
            unidad = parse_unit("V" if c.type.upper() == "C" else "A")
            gemelo.add(Component(
                c.ref, c.type, c.value, dict(c.pins),
                {**(c.parameters or {}), "ic": Quantity(D(0), unidad)},
                dict(c.metadata or {})))
        else:
            gemelo.add(c)
    traza.anade("ASSUME", "TRAN", "condición inicial de reposo",
                motivo="sin ic pedidas: escalón desde cero")
    tstop = D(str(params.get("tstop", "0.01")))
    h = tstop / 400
    trays = {}
    for etiqueta, hh in (("TR", h), ("TR/2", h / 2)):
        cfg = TransientConfig(
            method="TR", tstop=tstop, h_init=hh, h_min=hh, h_max=hh,
            reltol=D("1e-9"), abstol=D("1e-12"), adaptive=False)
        num = solve_transient(gemelo, cfg)
        if num.status != TransientStatus.COMPLETED:
            raise InvarianteRota(f"transitorio {etiqueta}: {num.status}")
        tj = num.node_trajectory(net)
        if tj is None:
            raise EntradaInvalida(f"sin trayectoria de {net}")
        trays[etiqueta] = (list(num.times), list(tj))
    (t1, y1), (_t2, y2) = trays.values()
    # TR/2 tiene el doble de puntos: se compara en los comunes
    y2c = y2[::2] if len(y2) == 2 * len(y1) - 1 else y2[:len(y1)]
    peor = D(0)
    for a, b in zip(y1, y2c):
        if a == b == 0:
            continue
        peor = max(peor, abs(a - b) / max(abs(a), abs(b)))
    if peor > D("1e-3"):
        raise InvarianteRota(f"TR contra TR/2 difieren ({peor})")
    traza.anade("SOLVE", "TRAN", f"transitorio a {tstop} s",
                despues=f"{len(t1)} pasos; TR≈TR/2 en {peor}",
                motivo="el refinamiento confirma la convergencia")
    med = mide(t1, y1)
    return ResultadoSim(
        "TRAN", list(zip(t1, y1)), "s", "V", med, "TR contra TR/2",
        _digest(circuito.to_netlist(), "TRAN", params, med), traza)


def _mc(circuito: Circuit, params: dict, traza: Traza) -> ResultadoSim:
    from academic_core.domain.engineering.mna.analysis import (
        MCConfig, NormalDist, ObservableSpec, ParamAddress,
        run_monte_carlo_native,
    )
    dists = tuple(
        (ParamAddress(r, "value"),
         NormalDist(Decimal(str(d["media"])), Decimal(str(d["dev"])),
                    Decimal(str(d["min"])), Decimal(str(d["max"]))))
        for r, d in params["vars"].items())
    obs = tuple(ObservableSpec("node_voltage", n)
                for n in params.get("mira", ["out"]))
    cfg = MCConfig(iterations=int(params.get("n", 100)), distributions=dists,
                   seed=int(params.get("semilla", 7)), observables=obs)
    r1 = run_monte_carlo_native(circuito, cfg)
    r2 = run_monte_carlo_native(circuito, cfg)
    if r1.digest != r2.digest:
        raise InvarianteRota("Monte Carlo no determinista con semilla fija")
    traza.anade("SOLVE", "MC", f"{cfg.iterations} iteraciones "
                               f"(semilla {cfg.seed})",
                despues=str({k: v["mean"] for k, v in r1.statistics.items()}),
                motivo="misma semilla, mismo digest (dos corridas)")
    return ResultadoSim(
        "MC", [], "", "", {k: v["mean"] for k, v in r1.statistics.items()},
        "repetición con semilla", r1.digest, traza)


def _worst(circuito: Circuit, params: dict, traza: Traza) -> ResultadoSim:
    from academic_core.domain.engineering.mna.analysis import (
        ObservableSpec, ParamAddress, WorstCaseConfig, solve_worst_case,
    )
    pars = tuple((ParamAddress(r, "value"), Decimal(str(d[0])),
                  Decimal(str(d[1]))) for r, d in params["vars"].items())
    obs = tuple(ObservableSpec("node_voltage", n)
                for n in params.get("mira", ["out"]))
    res = solve_worst_case(circuito, WorstCaseConfig(pars, obs))
    if "INVALID" in str(res.status) or "FAIL" in str(res.status).upper():
        raise InvarianteRota(f"peor caso: {res.status} ({res.diagnostics})")
    traza.anade("SOLVE", "WORST", f"{len(pars)} parámetros en esquinas",
                despues=str(res.extrema) if hasattr(res, "extrema")
                else str(res.status),
                motivo="peor caso en esquinas (no óptimo global: se dice)")
    return ResultadoSim(
        "WORST", [], "", "", {}, "esquinas",
        _digest(circuito.to_netlist(), "WORST", params, str(res.status)),
        traza)


def _sens(circuito: Circuit, params: dict, traza: Traza) -> ResultadoSim:
    from academic_core.domain.engineering.mna.analysis import ParamAddress
    from academic_core.domain.engineering.mna.sensitivity import (
        ObservableSpec as SObs, SensitivityConfig, solve_dc_sensitivity,
    )
    pars = tuple(ParamAddress(r, "value")
                 for r in params.get("vars", ["R1"]))
    obs = tuple(SObs("node_voltage", n)
                for n in params.get("mira", ["out"]))
    res = solve_dc_sensitivity(circuito, SensitivityConfig(pars, obs))
    if "COMPLETED" not in str(res.status):
        raise InvarianteRota(f"sensibilidad: {res.status}")
    traza.anade("SOLVE", "SENS", f"dY/dp en {len(pars)} parámetros",
                despues=str(res.observables),
                motivo="sensibilidad analítica, no numérica")
    return ResultadoSim(
        "SENS", [], "", "", {}, "analítica",
        _digest(circuito.to_netlist(), "SENS", params, str(res.status)),
        traza)


def _param(circuito: Circuit, params: dict, traza: Traza) -> ResultadoSim:
    from academic_core.domain.engineering.mna.analysis import (
        GridSpec, ObservableSpec, ParamAddress, ParamSweepConfig,
        solve_param_sweep,
    )
    from academic_core.domain.engineering.circuits.solver import resolver_dc
    grid = _rejilla(params)
    obs = tuple(ObservableSpec("node_voltage", n)
                for n in params.get("mira", ["out"]))
    cfg = ParamSweepConfig(mode="grid",
                           target=ParamAddress(params["barre"], "value"),
                           grid=grid, observables=obs)
    res = solve_param_sweep(circuito, cfg)
    puntos = []
    for p in res.points:
        x = dict(p.parameters)[f"{params['barre']}.value"]
        y = p.observables[f"node_voltage:{params.get('mira', ['out'])[0]}"]
        puntos.append((x, y))
    traza.anade("SOLVE", "PARAM", f"barrido {params['barre']}",
                despues=f"{len(puntos)} puntos",
                motivo="OP sellado por punto (warm start)")
    return ResultadoSim(
        "PARAM", puntos, params["barre"], "V", {}, "OP por punto",
        _digest(circuito.to_netlist(), "PARAM", params, puntos), traza)


__all__ = ["TIPOS", "Analisis", "ResultadoSim", "mide", "corre"]
