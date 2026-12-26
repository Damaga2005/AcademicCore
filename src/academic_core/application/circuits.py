"""Engineering application service (Phase 6): projects, circuits, calculations.

Coordinates domain + EngineeringRepository + doc links. Simulation backends
are exposed read-only (detect/validate/mock) — never executed here. No Qt.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from fractions import Fraction
from datetime import datetime, timezone
from decimal import Decimal
from typing import Any, ClassVar

from academic_core.application.circuits_archivos import CircuitsArchivos
from academic_core.application.circuits_persistence import CircuitsPersistence
from academic_core.domain.circuits import calc as C
from academic_core.domain.circuits import gum as G
from academic_core.domain.circuits import simulation as S
from academic_core.domain.circuits.circuit import (
    Circuit, Component, EngineeringProject,
)
from academic_core.domain.circuits.units import Quantity, parse_quantity


@dataclass(frozen=True)
class ParamSpec:
    """One model parameter the student fills in: what it is, a textbook default, how to read it."""
    key: str
    label: str
    default: str
    kind: str = "qty"          # qty | kp | lambda | text | net | ref
    choices: tuple = ()        # for text parameters that are a fixed set (polarity)


@dataclass(frozen=True)
class ComponentSpec:
    type: str
    name: str                  # what the student calls it
    pins: tuple                # ((pin, label), ...)
    value_label: str = ""      # "" = this component has no value
    value_default: str = ""
    params: tuple = ()         # ParamSpec...


_VT = ParamSpec("Vt", "Tensión térmica Vt", "25.85 mV")
_POL = lambda choices: ParamSpec("polarity", "Polaridad", choices[0], "text", choices)  # noqa: E731

COMPONENT_SPECS: dict[str, ComponentSpec] = {s.type: s for s in (
    ComponentSpec("R", "Resistencia", (("1", "Nodo 1"), ("2", "Nodo 2")), "Valor", "1 kohm"),
    ComponentSpec("C", "Condensador", (("1", "Nodo 1"), ("2", "Nodo 2")), "Valor", "1 uF"),
    ComponentSpec("L", "Bobina", (("1", "Nodo 1"), ("2", "Nodo 2")), "Valor", "10 mH"),
    ComponentSpec("V", "Fuente de tensión", (("+", "Nodo +"), ("-", "Nodo −")), "Valor", "5 V"),
    ComponentSpec("I", "Fuente de corriente", (("+", "Nodo +"), ("-", "Nodo −")), "Valor", "1 mA"),
    ComponentSpec("D", "Diodo", (("A", "Ánodo"), ("K", "Cátodo")), params=(
        ParamSpec("Is", "Corriente de saturación Is", "1e-14 A"),
        ParamSpec("n", "Factor de idealidad n", "1"), _VT)),
    ComponentSpec("Q", "Transistor bipolar", (("C", "Colector"), ("B", "Base"), ("E", "Emisor")), params=(
        _POL(("NPN", "PNP")),
        ParamSpec("Is", "Corriente de saturación Is", "1e-14 A"),
        ParamSpec("Bf", "Ganancia directa Bf", "100"), ParamSpec("Br", "Ganancia inversa Br", "1"),
        ParamSpec("Nf", "Idealidad directa Nf", "1"), ParamSpec("Nr", "Idealidad inversa Nr", "1"), _VT)),
    ComponentSpec("M", "MOSFET", (("D", "Drenador"), ("G", "Puerta"), ("S", "Surtidor"), ("B", "Sustrato")),
                  params=(_POL(("NMOS", "PMOS")),
                          # ola 44 (§7.4): «L1» = nivel 1 (sin la clave Model); «EKV» = EKV simplificado
                          ParamSpec("Model", "Modelo (L1 = nivel 1; EKV = todas las inversiones)", "L1",
                                    "text", ("L1", "EKV")),
                          ParamSpec("Kp", "Transconductancia Kp (A/V²)", "0.0002", "kp"),
                          ParamSpec("Vto", "Umbral Vto", "1 V"),
                          ParamSpec("Lambda", "Modulación de canal λ (1/V) · solo L1", "0.02", "lambda"),
                          ParamSpec("Phi", "Potencial de superficie Φ · solo L1", "0.6 V"),
                          ParamSpec("Gamma", "Efecto de sustrato γ · solo L1", "0.5"),
                          ParamSpec("N", "Factor de pendiente N (≥ 1) · solo EKV", "1.3"),
                          ParamSpec("Ut", "Tensión térmica U_T · solo EKV", "25.852 mV"))),
    ComponentSpec("J", "JFET", (("D", "Drenador"), ("G", "Puerta"), ("S", "Surtidor")), params=(
        _POL(("NCHAN", "PCHAN")), ParamSpec("Idss", "Corriente Idss", "0.01 A"),
        ParamSpec("Vp", "Tensión de estrangulamiento Vp", "3 V"),
        ParamSpec("Lambda", "Modulación de canal λ (1/V)", "0.01", "lambda"))),
    ComponentSpec("E", "Fuente de tensión controlada por tensión", (("+", "Salida +"), ("-", "Salida −")),
                  "Ganancia", "2", (ParamSpec("cp", "Control + (nodo)", "", "net"),
                                    ParamSpec("cn", "Control − (nodo)", "0", "net"))),
    ComponentSpec("G", "Fuente de corriente controlada por tensión", (("+", "Salida +"), ("-", "Salida −")),
                  "Transconductancia", "1 mS", (ParamSpec("cp", "Control + (nodo)", "", "net"),
                                                ParamSpec("cn", "Control − (nodo)", "0", "net"))),
    ComponentSpec("H", "Fuente de tensión controlada por corriente", (("+", "Salida +"), ("-", "Salida −")),
                  "Transresistencia", "1 kohm", (ParamSpec("control_ref", "Fuente que mide (ref)", "", "ref"),)),
    ComponentSpec("F", "Fuente de corriente controlada por corriente", (("+", "Salida +"), ("-", "Salida −")),
                  "Ganancia", "2", (ParamSpec("control_ref", "Fuente que mide (ref)", "", "ref"),)),
    ComponentSpec("O", "Amplificador operacional ideal", (("+", "Entrada +"), ("-", "Entrada −"), ("o", "Salida"))),
    ComponentSpec("T", "Transformador ideal", (("1", "Primario +"), ("2", "Primario −"),
                                               ("3", "Secundario +"), ("4", "Secundario −")),
                  "Relación de vueltas n", "2"),
)}


@dataclass(frozen=True)
class OnePortView:
    """Plain-string Thevenin/Norton result for a port (widgets never see domain objects)."""
    status: str            # the engine's status: verified, solved, unsupported, invalid_port...
    v_th: str = ""
    r_th: str = ""
    i_n: str = ""
    r_n: str = ""
    equivalent: bool = False   # Vth == In * Rth, checked exactly by the engine
    loads_passed: int = 0      # test-resistor comparisons original vs equivalent
    loads_total: int = 0
    diagnostics: tuple = ()

    @property
    def ok(self) -> bool:
        return self.status in ("verified", "solved")


@dataclass(frozen=True)
class SimbolicoView:
    """Plain-string symbolic equivalent (§4.11): widgets never see the expression tree."""
    estado: str              # SOLVED | UNSUPPORTED | LIMIT_EXCEEDED | ABIERTO | INVALID_INPUT
    texto: str = ""          # la expresión en formato UPC (R1//R2+R3)
    pasos: tuple = ()        # cada regla aplicada, en texto
    comprobacion: str = ""   # el contraste con el motor exacto de Thévenin
    valor: str = ""          # doble vista: el valor numérico cuando no hay símbolos

    @property
    def ok(self) -> bool:
        return self.estado == "SOLVED"


#: Los dispositivos no lineales cuyo modelo incremental usa el camino
#: simbólico (§4.11): el diodo y sus variantes.
_TIPOS_NO_LINEALES = ("D", "Q", "M", "J")


def _tiene_no_lineales(circuito) -> bool:
    """¿El circuito tiene algún dispositivo no lineal?"""
    return any(c.type.upper() in _TIPOS_NO_LINEALES
               for c in circuito.components)


def _simbolico_view(r) -> SimbolicoView:
    """El informe de dominio, en cadenas planas (los widgets no ven el árbol)."""
    return SimbolicoView(
        estado=r.estado, texto=r.texto,
        pasos=tuple(f"{p.regla}: {p.detalle}" for p in r.pasos),
        comprobacion=r.comprobacion, valor=r.valor)


@dataclass(frozen=True)
class EtapaView:
    """La respuesta en frecuencia de una etapa con transistores ✓."""

    estado: str                        # SOLVED | UNSUPPORTED | INVALID_INPUT
    ganancia_db: Decimal | None = None
    fase_grados: Decimal | None = None
    frecuencia: str = ""
    dispositivos: tuple = ()           # (ref, tipo, r_entrada, g_m, r_salida) ✓
    motivo: str = ""


@dataclass(frozen=True)
class ConmutacionView:
    """La conmutacion de un diodo por control de carga ✓."""

    estado: str                        # SOLVED | INVALID_INPUT
    t_s: Decimal | None = None         # el tiempo de almacenamiento ✓
    t_f: Decimal | None = None         # el tiempo de caida ✓
    t_sw: Decimal | None = None        # el tiempo total ✓
    q0: Decimal | None = None          # la carga almacenada ✓
    pasos: tuple = ()                  # (t, q, i) ✓: la solucion paso a paso ✓
    verificacion: str = ""             # el veredicto del segundo camino ✓
    desviacion: Decimal | None = None  # la desviacion de la carga ✓
    convencion: str = ""
    motivo: str = ""


@dataclass(frozen=True)
class HeterounionView:
    """Los saltos de banda y el potencial interno de una heterounion."""

    estado: str
    d_ec: Decimal | None = None
    d_ev: Decimal | None = None
    d_eg: Decimal | None = None
    vbi: Decimal | None = None
    comprobacion: Decimal | None = None
    pasos: tuple = ()
    convencion: str = ""
    motivo: str = ""


@dataclass(frozen=True)
class LedView:
    """El LED: el color, las eficiencias, la potencia y la resistencia."""

    estado: str
    lam_um: Decimal | None = None
    eta_int: Decimal | None = None
    eta_ext: Decimal | None = None
    potencia: Decimal | None = None
    r_limitadora: Decimal | None = None
    pasos: tuple = ()
    convencion: str = ""
    motivo: str = ""


@dataclass(frozen=True)
class FotodetectorView:
    """Un fotodetector: la responsividad, las dos corrientes y el ruido."""

    estado: str
    responsividad: Decimal | None = None
    isc: Decimal | None = None
    voc: Decimal | None = None
    i_shot: Decimal | None = None
    i_thermal: Decimal | None = None
    nep: Decimal | None = None
    pasos: tuple = ()
    convencion: str = ""
    motivo: str = ""


@dataclass(frozen=True)
class RealimentacionView:
    """Un lazo de realimentacion en su forma de bloques."""

    estado: str
    topologia: str = ""
    nombre: str = ""
    a: Decimal | None = None
    beta: Decimal | None = None
    t: Decimal | None = None
    af: Decimal | None = None
    af_ideal: Decimal | None = None
    error: Decimal | None = None
    sensibilidad: Decimal | None = None
    rif: Decimal | None = None
    rof: Decimal | None = None
    bw_f: Decimal | None = None
    pasos: tuple = ()
    convencion: str = ""
    motivo: str = ""


@dataclass(frozen=True)
class EstabilidadView:
    """El lazo realimentado del 10.8: diagnóstico, márgenes y escalón."""

    estado: str
    diagnostico: str = ""
    polos_cerrados: tuple = ()
    routh_veredicto: str = ""
    routh_cambios: int | None = None
    routh_tabla: tuple = ()
    margen_fase: Decimal | None = None
    margen_ganancia: Decimal | None = None
    margen_ganancia_db: Decimal | None = None
    omega_cruce_ganancia: Decimal | None = None
    omega_cruce_fase: Decimal | None = None
    k_critico: Decimal | None = None
    k_critico_bode: Decimal | None = None
    rango_k: tuple = ()
    cruces: tuple = ()
    asintotas: tuple = ()
    rupturas: tuple = ()
    zeta: Decimal | None = None
    zeta_mf: Decimal | None = None
    sobreimpulso: Decimal | None = None
    sobreimpulso_teorico: Decimal | None = None
    asentamiento: Decimal | None = None
    verificacion: tuple = ()
    pasos: tuple = ()
    convencion: str = ""
    motivo: str = ""


@dataclass(frozen=True)
class CompensacionView:
    """Una red de compensacion del 10.8: componentes, MF y verificacion."""

    estado: str
    tipo: str = ""
    filas: tuple = ()
    mf: Decimal | None = None
    mg_db: Decimal | None = None
    omega_c: Decimal | None = None
    verificacion: tuple = ()
    pasos: tuple = ()
    convencion: str = ""
    motivo: str = ""


def _extras_filtro(campos: dict, respuesta: str, _opcional, _numero) -> dict:
    """Los campos de las olas 21–29 del diálogo «Filtros…», ya convertidos."""
    def si(clave):
        return (campos.get(clave) or "").strip().lower() in ("si", "sí", "1", "true", "yes")

    def texto(clave, defecto=""):
        return (campos.get(clave) or defecto).strip().lower()

    def magnitud(clave):
        valor = ((campos.get(clave) or "").strip().replace("Ω", "ohm")
                 .replace("Ohm", "ohm"))
        bajo = valor.lower().replace("µ", "u").replace("\u03bc", "u").replace(" ", "")
        if bajo.endswith("v/us"):
            return Decimal((bajo[:-4] or "1").replace(",", ".")) * Decimal(1_000_000)
        if bajo.endswith("v/s"):
            return Decimal((bajo[:-3] or "1").replace(",", "."))
        if "/√hz" in bajo or "/rthz" in bajo or "/sqrt(hz)" in bajo:
            valor = valor.split("/")[0]
        return _opcional(valor)

    def cmrr(clave):
        """CMRR lineal; admite «80 dB» además del cociente directo."""
        valor = (campos.get(clave) or "").strip()
        bajo = valor.lower().replace(" ", "")
        if bajo.endswith("db"):
            try:
                db = Decimal(bajo[:-2].replace(",", "."))
            except Exception as exc:  # noqa: BLE001
                from academic_core.domain.circuits.circuits.contrato import (
                    EntradaInvalida,
                )
                raise EntradaInvalida(f"CMRR no es un número: {valor!r}") from exc
            return Decimal(10) ** (db / Decimal(20))
        return _opcional(valor)

    extras = {
        "tecnologia": texto("tecnologia", "rc") or "rc",
        "fclk": magnitud("fclk"),
        "sc_modo": texto("sc_modo", "bilineal") or "bilineal",
        "lc": si("lc"),
        "f2": magnitud("f2"),
        "sr": magnitud("sr"),
        "vsat": magnitud("vsat"),
        "vos": magnitud("vos"),
        "ib": magnitud("ib"),
        "en": magnitud("en"),
        "in_noise": magnitud("in_noise"),
        "cmrr": cmrr("cmrr"),
        "ro": magnitud("ro"),
        "ota_ro": magnitud("ota_ro"),
        "ota_gbw": magnitud("ota_gbw"),
        "ota_sr": magnitud("ota_sr"),
        "ota_vsat": magnitud("ota_vsat"),
        "q_inj": magnitud("q_inj"),
        "optimiza_bordes": si("optimiza_bordes"),
        "serie_optima": si("serie_optima"),
        "serie_global": si("serie_global"),
        "retardo": magnitud("retardo") if respuesta == "paso_todo" else None,
        "distribucion": texto("distribucion", "uniforme") or "uniforme",
        "tol_g": _numero(campos.get("tol_g"), "5", "la tolerancia") / Decimal(100),
    }
    if (campos.get("r0") or "").strip():
        extras["r0"] = magnitud("r0")
    if (campos.get("vin_pico") or "").strip():
        extras["vin_pico"] = magnitud("vin_pico")
    if (campos.get("monte_carlo") or "").strip():
        extras["monte_carlo"] = _numero(campos.get("monte_carlo"), "0", "las muestras")
        extras["semilla"] = int(_numero(campos.get("semilla"), "1", "la semilla"))
    return extras


@dataclass(frozen=True)
class FiltroView:
    """Un filtro del 10.11 (cinco respuestas): orden, etapas, Bode y valores reales."""

    estado: str
    tipo: str = ""
    respuesta: str = ""
    orden: int = 0
    ap_real: Decimal | None = None
    as_real: Decimal | None = None
    ganancia: Decimal | None = None
    filas: tuple = ()
    bode: tuple = ()
    etapas: tuple = ()
    metricas: object = None
    verificacion: tuple = ()
    pasos: tuple = ()
    convencion: str = ""
    motivo: str = ""
    sensibilidades: tuple = ()


@dataclass(frozen=True)
class OsciladorView:
    """Un oscilador o temporizador del 10.10: frecuencia, condicion y forma."""

    estado: str
    tipo: str = ""
    f0: Decimal | None = None
    periodo: Decimal | None = None
    ganancia_minima: Decimal | None = None
    ganancia: Decimal | None = None
    margen: Decimal | None = None
    t_alto: Decimal | None = None
    t_bajo: Decimal | None = None
    duty: Decimal | None = None
    amplitud: Decimal | None = None
    amplitud_salida: Decimal | None = None
    filas: tuple = ()
    verificacion: tuple = ()
    pasos: tuple = ()
    convencion: str = ""
    armonicos: tuple = ()
    thd: Decimal | None = None
    motivo: str = ""

    @property
    def omega0(self) -> Decimal | None:
        """Pulsacion de ``f0`` (rad/s), si el diseno la tiene."""
        if self.f0 is None:
            return None
        from academic_core.domain.circuits.math.trig import decimal_pi
        return Decimal(2) * decimal_pi() * self.f0

    @property
    def magnitudes(self) -> dict:
        return {fila[0]: fila[1] for fila in self.filas}


@dataclass(frozen=True)
class VerificacionOsciladorView:
    """Transitorio, FFT y Monte Carlo de un oscilador del 10.10."""

    estado: str
    tipo: str = ""
    f_formula: Decimal | None = None
    f_cruces: Decimal | None = None
    f_fft: Decimal | None = None
    error_cruces: Decimal | None = None
    error_fft: Decimal | None = None
    thd_fft: Decimal | None = None
    thd_teorica: Decimal | None = None
    armonicos_fft: tuple = ()
    pulso: Decimal | None = None
    mc_nominal: Decimal | None = None
    mc_media: Decimal | None = None
    mc_desviacion: Decimal | None = None
    mc_minimo: Decimal | None = None
    mc_maximo: Decimal | None = None
    mc_dentro_5: Decimal | None = None
    mc_histograma: tuple = ()
    mc_muestras: int = 0
    mc_semilla: int = 0
    mc_tolerancia: Decimal | None = None
    filas: tuple = ()
    verificacion: tuple = ()
    pasos: tuple = ()
    convencion: str = ""
    motivo: str = ""

    @property
    def magnitudes(self) -> dict:
        return {fila[0]: fila[1] for fila in self.filas}


@dataclass(frozen=True)
class LaserView:
    """Un laser: el umbral, la pendiente y la potencia de salida."""

    estado: str
    lam_um: Decimal | None = None
    d_lam_um: Decimal | None = None
    alpha_m: Decimal | None = None
    g_th: Decimal | None = None
    n_th: Decimal | None = None
    i_th: Decimal | None = None
    eta_d: Decimal | None = None
    pendiente: Decimal | None = None
    potencia: Decimal | None = None
    encendido: bool = False
    pasos: tuple = ()
    convencion: str = ""
    motivo: str = ""


@dataclass(frozen=True)
class CelulaSolarView:
    """Una celula solar: la I-V, el punto de maxima potencia y el FF."""

    estado: str
    isc: Decimal | None = None
    voc: Decimal | None = None
    v_mpp: Decimal | None = None
    i_mpp: Decimal | None = None
    p_mpp: Decimal | None = None
    ff: Decimal | None = None
    ff_green: Decimal | None = None
    eficiencia: Decimal | None = None
    pasos: tuple = ()
    convencion: str = ""
    motivo: str = ""


@dataclass(frozen=True)
class ConmutacionBJTView:
    """El encendido y el apagado de un BJT por control de carga ✓."""

    estado: str                        # SOLVED | INVALID_INPUT
    td: Decimal | None = None          # el tiempo de retardo ✓
    tr: Decimal | None = None          # el de subida ✓
    ts: Decimal | None = None          # el de almacenamiento ✓
    tf: Decimal | None = None          # el de caida ✓
    tau_b: Decimal | None = None
    q_sat: Decimal | None = None
    q_x: Decimal | None = None
    pasos: tuple = ()                  # (fase, t, q, i_c) ✓
    verificacion: str = ""
    desviacion: Decimal | None = None
    convencion_subida: str = ""
    convencion_caida: str = ""
    motivo: str = ""


@dataclass(frozen=True)
class TrazadorView:
    """El trazador de curvas (§8.10): la familia, la hipérbola y la verificación."""

    estado: str                        # SOLVED | UNVERIFIED | INVALID_INPUT
    dispositivo: str = ""
    eje_x: str = ""
    eje_y: str = ""
    curvas: tuple = ()                 # ((parámetro, ((x, y), ...), corte|None), ...)
    hiperbola: tuple = ()              # ((x, y), ...) de I = P_max/V
    p_max: Decimal | None = None
    verificacion: tuple = ()           # ((comprobación, valor, ¿cumple?), ...)
    avisos: tuple = ()
    convencion: str = ""
    motivo: str = ""


@dataclass(frozen=True)
class ParametrosSView:
    """Los parámetros S del circuito frente a la frecuencia (§17.5)."""

    estado: str                        # SOLVED | UNVERIFIED | UNSUPPORTED | INVALID_INPUT
    z0: Decimal | None = None
    puntos: tuple = ()                 # ((f, s11, s12, s21, s22, segundo, desviación), ...)
    fallidos: tuple = ()               # ((f, motivo), ...)
    reciproca: bool = False
    avisos: tuple = ()
    convencion: str = ""
    motivo: str = ""


@dataclass(frozen=True)
class _InformeNoLineal:
    """El punto de trabajo de un circuito no lineal (Newton amortiguado del MNA) con la
    misma cara que el informe del resolvedor con pasos: ``texto()`` y las tensiones."""

    estado: str
    nodos: tuple = ()
    diagnostico: str = ""

    @classmethod
    def de(cls, circuito) -> "_InformeNoLineal":
        from academic_core.domain.circuits.mna.nonlinear import solve_nonlinear_dc
        r = solve_nonlinear_dc(circuito)
        return cls(r.status.value, tuple(r.node_voltages), "; ".join(r.diagnostics))

    def texto(self) -> str:
        lineas = ["objetivo: punto de trabajo · método: Newton amortiguado (MNA no lineal, "
                  f"sin pasos) · estado: {self.estado}"]
        lineas += [f"  V({nv.node}) = {nv.voltage.to_base()}" for nv in self.nodos]
        if self.diagnostico:
            lineas.append(f"  {self.diagnostico}")
        return "\n".join(lineas)


@dataclass(frozen=True)
class PuntoQView:
    """El punto de trabajo y los parametros incrementales, en cadenas planas ✓."""

    estado: str                        # SOLVED | UNSUPPORTED | INVALID_INPUT
    dispositivos: tuple = ()           # (ref, tipo, zona, v1, v2, i, gm, r) ✓
    nodos: tuple = ()                  # (nodo, tension en continua) ✓
    motivo: str = ""
    #: §7.8 «dispositivo fuera de límites tras el OP»: líneas del DRC (vacío = nada
    #: que decir o ninguna pieza con límites)
    limites: tuple = ()


@dataclass(frozen=True)
class HipotesisView:
    """El panel de hipotesis del circuito, en cadenas planas ✓."""

    estado: str                        # SOLVED | UNSUPPORTED | INVALID_INPUT
    lineas: tuple = ()                # (ref, estado, veredicto, alternativa) ✓
    motivo: str = ""
    consistente: tuple = ()           # el estado que el motor confirmo ✓


@dataclass(frozen=True)
class MasonView:
    """Los terminos de la regla de Mason, en cadenas planas."""

    estado: str                        # SOLVED | LIMIT_EXCEEDED | UNSUPPORTED
    motivo: str = ""
    terminos: dict = None              # el to_dict() del dominio


@dataclass(frozen=True)
class IvView:
    """La caracteristica I-V con su recta de carga, en cadenas planas."""

    estado: str                        # SOLVED | UNSUPPORTED | INVALID_INPUT
    detalle: str = ""
    solucion: object = None            # la SolucionCaracteristica del dominio
    operacion: str = ""                # el punto de operacion, en texto


@dataclass(frozen=True)
class BarridoView:
    """El barrido de `|H(jω)|∠φ` (§4.12, ola 15): cadenas planas, sin fasores."""
    estado: str                        # SOLVED | UNSUPPORTED | INVALID_INPUT
    h_texto: str = ""                  # la H(s) que se barre
    puntos: tuple = ()                 # ((f, "|H(jω)|∠φ rad" | motivo, ok), ...)
    comprobacion: str = ""             # el veredicto del contraste con el motor de CA

    @property
    def ok(self) -> bool:
        return self.estado == "SOLVED"


def _barrido_view(r) -> BarridoView:
    """El informe del barrido, en cadenas planas (fila = frecuencia, valor, ok)."""
    filas = []
    for p in r.puntos:
        valor = f"{p.modulo}∠{p.fase} rad" if p.modulo else p.nota
        filas.append((p.frecuencia, valor, p.coincide))
    return BarridoView(estado=r.estado, h_texto=r.h_texto,
                       puntos=tuple(filas), comprobacion=r.comprobacion)


@dataclass(frozen=True)
class LaplaceView:
    """Respuesta temporal por Laplace (§4.8): cadenas planas, sin el racional."""
    estado: str              # SOLVED | UNSUPPORTED | LIMIT_EXCEEDED | INVALID_INPUT
    nodo: str = ""           # el nodo cuya tensión se antitransforma
    vs_texto: str = ""       # V_nodo(s) exacta
    polos: str = ""          # el denominador en factores
    xt_texto: str = ""       # x(t) por la tabla
    inicial: str = ""        # x(0⁺) por el teorema del valor inicial
    final: str = ""          # x(∞) por el del valor final
    comprobacion: str = ""   # el segundo camino (MNA en s real + recombinación)
    motivo: str = ""         # por qué no se resolvió, cuando no se resolvió
    sello: str = ""          # el veredicto §4.12 en una línea
    pasos: tuple = ()        # la traza §4.8 (transformar, resolver, antitransformar…)

    @property
    def ok(self) -> bool:
        return self.estado == "SOLVED"


def _laplace_view(r) -> LaplaceView:
    return LaplaceView(
        estado=r.estado, nodo=r.nodo, vs_texto=r.vs_texto, polos=r.polos,
        xt_texto=r.xt_texto, inicial=r.inicial, final=r.final,
        comprobacion=r.comprobacion, motivo=r.motivo,
        sello=r.sello.linea() if r.sello is not None else "",
        pasos=tuple(p.linea() for p in r.traza.pasos))


_DOCX_ANCHO_EMU = 14 * 360_000          # 14 cm (1 cm = 360 000 EMU)
_DOCX_REL_ESQUEMA = "rIdEsquema"
_DOCX_P_H2 = '<w:p><w:pPr><w:pStyle w:val="Heading2"/></w:pPr>'


def _docx_dibujo_png(ancho_px: int, alto_px: int) -> str:
    """El párrafo con la imagen en línea (DrawingML), 14 cm de ancho y la proporción del PNG."""
    cx = _DOCX_ANCHO_EMU
    cy = max(1, round(cx * alto_px / ancho_px))
    return (
        '<w:p><w:r><w:drawing><wp:inline distT="0" distB="0" distL="0" distR="0">'
        f'<wp:extent cx="{cx}" cy="{cy}"/><wp:docPr id="1" name="Esquema"/>'
        '<wp:cNvGraphicFramePr><a:graphicFrameLocks noChangeAspect="1"/></wp:cNvGraphicFramePr>'
        '<a:graphic><a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/picture">'
        '<pic:pic><pic:nvPicPr><pic:cNvPr id="0" name="esquema.png"/><pic:cNvPicPr/></pic:nvPicPr>'
        f'<pic:blipFill><a:blip r:embed="{_DOCX_REL_ESQUEMA}"/><a:stretch><a:fillRect/></a:stretch>'
        '</pic:blipFill><pic:spPr><a:xfrm><a:off x="0" y="0"/>'
        f'<a:ext cx="{cx}" cy="{cy}"/></a:xfrm><a:prstGeom prst="rect"><a:avLst/></a:prstGeom>'
        '</pic:spPr></pic:pic></a:graphicData></a:graphic></wp:inline></w:drawing></w:r></w:p>')


def _docx_con_esquema(datos: bytes, png: bytes) -> bytes:
    """Inserta «Esquema» + la imagen antes del primer encabezado de segundo nivel.

    Solo biblioteca estándar (CI-16): antes usaba `python-docx`, que es el extra opcional
    ``reports`` y no está en ``requirements-lock.txt``; sin él, «Guardar informe» en DOCX
    lanzaba `ModuleNotFoundError`. Trabaja sobre el paquete que escribe
    `documents/render_docx` (sus partes y su párrafo ``Heading2``) y conserva su
    determinismo: mismo orden de miembros y la misma fecha fija del ZIP.
    """
    import io
    import struct
    import zipfile
    from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
    from academic_core.domain.circuits.circuits.salidas import _valida_png
    png = bytes(png)
    _valida_png(png)
    if len(png) < 24 or png[12:16] != b"IHDR":
        raise EntradaInvalida("el esquema no es un PNG (falta la cabecera IHDR)")
    ancho_px, alto_px = struct.unpack(">II", png[16:24])
    if ancho_px == 0 or alto_px == 0:
        raise EntradaInvalida("el esquema no es un PNG (dimensiones nulas)")
    with zipfile.ZipFile(io.BytesIO(datos)) as z:
        miembros = [(i, z.read(i.filename)) for i in z.infolist()]
    partes = {i.filename: b for i, b in miembros}
    doc = partes["word/document.xml"].decode("utf-8")
    pos = doc.find(_DOCX_P_H2)
    if pos < 0:
        raise EntradaInvalida("el informe no tiene secciones donde situar el esquema")
    titulo = _DOCX_P_H2 + '<w:r><w:t xml:space="preserve">Esquema</w:t></w:r></w:p>'
    doc = doc[:pos] + titulo + _docx_dibujo_png(ancho_px, alto_px) + doc[pos:]
    espacios = (' xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"'
                ' xmlns:wp="http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing"'
                ' xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"'
                ' xmlns:pic="http://schemas.openxmlformats.org/drawingml/2006/picture"')
    doc = doc.replace("<w:document ", "<w:document" + espacios + " ", 1)
    rels = partes["word/_rels/document.xml.rels"].decode("utf-8").replace(
        "</Relationships>",
        f'<Relationship Id="{_DOCX_REL_ESQUEMA}" Type="http://schemas.openxmlformats.org/'
        'officeDocument/2006/relationships/image" Target="media/esquema.png"/></Relationships>', 1)
    tipos = partes["[Content_Types].xml"].decode("utf-8").replace(
        "<Default Extension=\"xml\"",
        '<Default Extension="png" ContentType="image/png"/><Default Extension="xml"', 1)
    nuevos = {"word/document.xml": doc.encode("utf-8"),
              "word/_rels/document.xml.rels": rels.encode("utf-8"),
              "[Content_Types].xml": tipos.encode("utf-8")}
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for info, cuerpo in miembros:
            nuevo = zipfile.ZipInfo(info.filename, info.date_time)
            nuevo.compress_type = zipfile.ZIP_DEFLATED
            z.writestr(nuevo, nuevos.get(info.filename, cuerpo))
        foto = zipfile.ZipInfo("word/media/esquema.png", miembros[0][0].date_time)
        foto.compress_type = zipfile.ZIP_STORED
        z.writestr(foto, png)
    return out.getvalue()


class CircuitsService(CircuitsPersistence, CircuitsArchivos):
    def __init__(self, repo, authoring_store=None):
        self.repo = repo
        self.authoring_store = authoring_store
        self.backend: S.SimulationBackend = S.NullSimulationBackend()
        self._ngspice = None  # se descubre la primera vez que se contrasta (§B.6, CI-5)

    # -- 2026-11-30: entrada única para resolver ejercicios y consultar teoría -------------
    def resolver_ejercicio(self, circuito, pide, simbolos: dict | None = None, **kw) -> dict:
        """Resuelve lo pedido de un circuito (netlist SPICE o ``Circuit``): ``{"respuestas", "pasos", "teoria",
        "avisos", "texto"}``. Pedidos: ``V(n)``, ``V(a,b)``, ``I(R1)``, ``P(R1)``, ``Thevenin(a,b)``,
        ``Norton(a,b)``, ``H(in,out)``, ``Z(a,b)``, ``EDO(in,out)``, ``Q`` (ver ``circuits.resolutor``)."""
        from academic_core.domain.circuits.circuits import resolutor as R
        r = R.resolver(circuito, pide, simbolos, **kw)
        return {"respuestas": dict(r.respuestas), "pasos": list(r.pasos), "teoria": list(r.teoria),
                "avisos": list(r.avisos), "texto": r.texto()}

    def analisis_posibles(self, circuito) -> dict:
        """Reconoce el circuito (netlist o ``Circuit``) y propone qué calcular: ``{"resumen", "tipo", "opciones":
        [(grupo, descripción, pedido)…]}``, desde V(n) hasta ``PequenaSenal(entrada,salida)``."""
        from academic_core.domain.circuits.circuits import resolutor as R
        return R.analisis_posibles(circuito)

    def resolver_enunciado(self, texto: str, conexiones: str, **kw) -> dict:
        """El enunciado en texto (valores y lo que se pide) más las conexiones del esquema (``R1 a b``…)."""
        from academic_core.domain.circuits.circuits import resolutor as R
        r = R.resolver_enunciado(texto, conexiones, **kw)
        return {"respuestas": dict(r.respuestas), "pasos": list(r.pasos), "teoria": list(r.teoria),
                "avisos": list(r.avisos), "texto": r.texto()}

    def teoria(self, tema: str, maximo: int = 6) -> list[dict]:
        """Teoría del laboratorio sobre un tema o pregunta: ``[{titulo, explicacion, formula, validez,
        comprobacion, origen}]``."""
        from academic_core.domain.circuits.circuits import resolutor as R
        return [vars(e).copy() if hasattr(e, "__dict__") else {
            "titulo": e.titulo, "explicacion": e.explicacion, "formula": e.formula, "validez": e.validez,
            "comprobacion": e.comprobacion, "origen": e.origen} for e in R.teoria(tema, maximo)]

    def teoria_texto(self, tema: str, maximo: int = 6) -> str:
        from academic_core.domain.circuits.circuits import resolutor as R
        return R.teoria_texto(tema, maximo)

    def calculadoras(self, consulta: str = "") -> list[tuple]:
        """``[(id, título, entradas)]`` de las calculadoras que encajan con la consulta."""
        from academic_core.domain.circuits.circuits import resolutor as R
        return R.calculadoras(consulta)

    def calcular(self, consulta: str, **datos):
        """Ejecuta una calculadora por id o por tema (una sola coincidencia)."""
        from academic_core.domain.circuits.circuits import resolutor as R
        return R.calcular(consulta, **datos)

    # -- F15 UI helpers: widgets must not import domain.circuit (AI-002) ---
    def new_circuit(self, name: str) -> Circuit:
        return Circuit(name)

    def component_pins(self, ctype: str) -> tuple:
        from academic_core.domain.circuits.circuit import COMPONENT_PINS
        try:
            return tuple(COMPONENT_PINS[str(ctype).upper()])
        except KeyError:
            raise ValueError(f"unknown component type: {ctype}") from None

    def component_types(self) -> list[tuple[str, str]]:
        """``[(type, name)]`` in the order the picker shows them."""
        return [(t, sp.name) for t, sp in COMPONENT_SPECS.items()]

    def component_spec(self, ctype: str) -> ComponentSpec:
        try:
            return COMPONENT_SPECS[str(ctype).upper()]
        except KeyError:
            raise ValueError(f"unknown component type: {ctype}") from None

    def next_ref(self, circuit: Circuit | None, ctype: str) -> str:
        """First free reference for a type: R1, R2, ..."""
        used = {c.ref.upper() for c in (circuit.components if circuit else [])}
        n = 1
        while f"{ctype.upper()}{n}" in used:
            n += 1
        return f"{ctype.upper()}{n}"

    def make_parameters(self, ctype: str, raw: dict) -> dict:
        """Turn the text the student typed into the typed parameters the engine requires."""
        from academic_core.domain.circuits.mna.analysis import KP_DIM, LAMBDA_DIM
        from academic_core.domain.circuits.units import Unit
        out: dict = {}
        specs = self.component_spec(ctype).params
        if str(ctype).upper() == "M":
            # solo los parámetros del modelo elegido: el nivel 1 no lleva «Model» (el
            # motor exige exactamente sus seis) y el EKV no lleva λ, Φ ni γ
            ekv = str(raw.get("Model", "") or "L1").strip().upper() == "EKV"
            if str(raw.get("Model", "") or "L1").strip().upper() not in ("L1", "EKV"):
                raise ValueError("Model: L1 o EKV")
            fuera = {"Lambda", "Phi", "Gamma"} if ekv else {"Model", "N", "Ut"}
            specs = tuple(p for p in specs if p.key not in fuera)
        for p in specs:
            text = str(raw.get(p.key, "") or "").strip()
            if not text:
                raise ValueError(f"falta el parámetro {p.key}")
            if p.kind in ("text", "net", "ref"):
                out[p.key] = text.upper() if p.kind == "ref" else text
            elif p.kind in ("kp", "lambda"):
                number = parse_quantity(text).value  # a plain number: the unit is fixed by the parameter
                unit = Unit("A/V2", "A", "", KP_DIM, Decimal(1)) if p.kind == "kp" \
                    else Unit("1/V", "V", "", LAMBDA_DIM, Decimal(1))
                out[p.key] = Quantity(number, unit)
            elif p.key == "N" and str(ctype).upper() == "M":
                from academic_core.domain.circuits.units import DIMENSIONLESS
                out[p.key] = Quantity(parse_quantity(text).value,
                                      Unit("1", "1", "", DIMENSIONLESS, Decimal(1)))
            else:
                out[p.key] = parse_quantity(text)
        if "Model" in out:
            out["Model"] = out["Model"].upper()
        return out

    def circuit_warnings(self, circuit: Circuit) -> list[str]:
        return circuit.validate()

    def one_port(self, circuit: Circuit, positive: str, negative: str) -> OnePortView:
        """Thevenin + Norton equivalents seen from two nets, from the certified F8-C engine.

        Circuits with C, L, diodes or transistors are outside its linear-DC domain: the engine
        answers ``unsupported`` with the reason and that is what the caller shows.
        """
        from academic_core.domain.circuits.thevenin.analysis import analyze_one_port
        from academic_core.domain.circuits.thevenin.errors import InvalidPortError
        from academic_core.domain.circuits.thevenin.port import TheveninPort
        try:
            port = TheveninPort(positive, negative)
        except InvalidPortError as exc:
            return OnePortView("invalid_port", diagnostics=(str(exc),))
        r = analyze_one_port(circuit, port)
        t, n = r.thevenin, r.norton

        def fmt(q):
            return q.format() if q is not None else ""

        loads = tuple(getattr(t, "load_verifications", ()) or ())
        return OnePortView(
            status=t.status.value, v_th=fmt(t.v_th), r_th=fmt(t.r_th) or t.resistance_kind.value,
            i_n=fmt(n.i_n), r_n=fmt(n.r_n) or n.resistance_kind.value, equivalent=bool(r.is_equivalent),
            loads_passed=sum(1 for v in loads if v.passed), loads_total=len(loads),
            diagnostics=tuple(t.diagnostics or r.diagnostics or ()))

    def _simbolos(self, circuito: Circuit) -> dict:
        """Cada elemento con valor lleva su propio símbolo: ``R1`` → ``R1``.

        Incluye las **ganancias** de las fuentes dependientes (E/G/H/F): así un
        amplificador op-amp sale con `R1`, `R2`… y un VCVS con su ganancia `E1`.
        """
        return {c.ref: c.ref for c in circuito.components
                if c.type.upper() in ("R", "L", "C", "E", "G", "H", "F")
                and c.value is not None}

    def equivalente_simbolico(self, project: str, circuit_name: str,
                              positive: str, negative: str) -> SimbolicoView:
        """La impedancia equivalente entre dos nodos, en símbolos (§4.11).

        Reduce serie/paralelo una red pasiva (fuentes anuladas) y escribe el
        resultado en formato UPC (`R1//R2+R3`, `R+s*L`, `1/(s*C)//R`),
        contrastándolo con el motor exacto. Lo que no se reduzca —un puente— lo
        resuelve el **MNA simbólico** como razón exacta de polinomios; solo lo
        que tampoco entre en su alcance se declara `UNSUPPORTED`; no se aproxima.
        """
        from academic_core.domain.circuits.circuits.simbolico import (
            equivalente_simbolico,
        )
        circuito, _biblioteca = self._circuito_y_biblioteca(project, circuit_name)
        if _tiene_no_lineales(circuito):
            # Con un diodo, la impedancia se pide **en el punto de operación**:
            # el circuito incremental (el diodo por su rd) es lineal ✓ y lo
            # resuelve el MNA simbólico ✓.
            from academic_core.domain.circuits.circuits.simbolico_incremental \
                import equivalente_simbolico_incremental
            r = equivalente_simbolico_incremental(
                circuito, positive, negative, self._simbolos(circuito))
        else:
            r = equivalente_simbolico(circuito, positive, negative,
                                      self._simbolos(circuito))
        return _simbolico_view(r)

    def funcion_transferencia(self, project: str, circuit_name: str, entrada: str,
                              salida: str, comun: str) -> SimbolicoView:
        """``H(s) = V_salida/V_entrada`` de un divisor, en símbolos (§4.12).

        Reduce `Z(entrada→salida)` y `Z(salida→común)` y escribe
        `H(s) = Z2/(Z1+Z2)`, contrastándolo con el MNA exacto excitado por una
        fuente de prueba de 1 V. Si la red no es un divisor, la resuelve el
        **MNA simbólico**; solo si tampoco entra en su alcance se declara.
        """
        from academic_core.domain.circuits.circuits.simbolico import (
            funcion_transferencia,
        )
        circuito, _biblioteca = self._circuito_y_biblioteca(project, circuit_name)
        if _tiene_no_lineales(circuito):
            # Con un diodo, la H(s) se pide **en el punto de operación** ✓.
            from academic_core.domain.circuits.circuits.simbolico_incremental \
                import funcion_transferencia_incremental
            r = funcion_transferencia_incremental(
                circuito, entrada, salida, comun, self._simbolos(circuito))
        else:
            r = funcion_transferencia(circuito, entrada, salida, comun,
                                      self._simbolos(circuito))
        return _simbolico_view(r)

    def contraste_frecuencia(self, project: str, circuit_name: str, entrada: str,
                             salida: str, comun: str,
                             frecuencia: str) -> SimbolicoView:
        """`H(s)` en `s = jω`, contra el motor de CA (§4.12, tercer camino).

        Evalúa la `H(s)` simbólica del divisor en `s = jω` (con el mismo π y el
        mismo `DecimalComplex` que el motor) y la contrasta con el MNA complejo
        del motor de CA a esa frecuencia. Devuelve `|H(jω)|∠φ` y el veredicto;
        lo que no sea comparable se declara.
        """
        from academic_core.domain.circuits.circuits.simbolico import (
            contraste_frecuencia,
        )
        circuito, _biblioteca = self._circuito_y_biblioteca(project, circuit_name)
        r = contraste_frecuencia(circuito, entrada, salida, comun, frecuencia,
                                 self._simbolos(circuito))
        return _simbolico_view(r)

    def barrido_frecuencia(self, project: str, circuit_name: str, entrada: str,
                           salida: str, comun: str, desde: str,
                           por_decada: str = "10", decadas: str = "3") -> BarridoView:
        """`|H(jω)|∠φ` de `H(s)` sobre un grid logarítmico (§4.12, ola 15).

        Reutiliza el contraste a `s = jω`: arma el grid con ``ac.bode.log_frequencies``
        (`desde` con `por_decada` puntos por década durante `decadas` décadas) y barre
        la `H(s)` simbólica contra el motor de CA **una sola vez** con toda la lista.
        Solo es `SOLVED` si **todos** los puntos coinciden; lo que no entre se declara.
        """
        from academic_core.domain.circuits.ac.bode import log_frequencies
        from academic_core.domain.circuits.circuits.simbolico import (
            barrido_frecuencia,
        )
        circuito, _biblioteca = self._circuito_y_biblioteca(project, circuit_name)
        try:
            ppd, dec = int(str(por_decada).strip()), int(str(decadas).strip())
            frecuencias = log_frequencies(desde, ppd, ppd * dec + 1)
        except Exception as exc:  # grid imposible: se declara, no se falla
            return BarridoView(estado="INVALID_INPUT", comprobacion=str(exc))
        r = barrido_frecuencia(circuito, entrada, salida, comun, frecuencias,
                               self._simbolos(circuito))
        return _barrido_view(r)

    def respuesta_laplace(self, project: str, circuit_name: str, nodo: str,
                          condiciones: dict | None = None,
                          previo: bool = False) -> LaplaceView:
        """La tensión de un nodo en el tiempo, por Laplace (§4.8, ola 10).

        Resuelve el **circuito transformado** (`L → s·L`, `C → 1/(s·C)`, con las
        condiciones iniciales como fuentes), descompone `V_nodo(s)` en fracciones
        parciales y antitransforma con la tabla. Con ``previo`` las condiciones
        salen del régimen permanente anterior (un solo almacenador). Verifica con
        el MNA exacto en `s` real y la recombinación; lo que no cubre lo declara.
        """
        from academic_core.domain.circuits.circuits.laplace_circuito import (
            condiciones_previas, resolver_laplace,
        )
        circuito, _biblioteca = self._circuito_y_biblioteca(project, circuit_name)
        iniciales = condiciones
        if previo:
            iniciales = condiciones_previas(circuito)
        r = resolver_laplace(circuito, nodo, iniciales)
        return _laplace_view(r)

    def backend_status_lines(self) -> list[str]:
        lines = [f"null: detected={self.backend.detect()} (NOT IMPLEMENTED, F7)"]
        if isinstance(self.backend, S.MockSimulationBackend):
            lines.append("mock: active (prefixed results, tests only)")
        return lines

    # -- projects --------------------------------------------------------------
    def create_project(self, name: str, subject_id: str = "",
                       topic_id: str = "", description: str = "") -> EngineeringProject:
        p = EngineeringProject(name.strip(), subject_id, topic_id, description)
        if self.repo.get_project(p.name) is not None:
            raise ValueError(f"project exists: {p.name}")
        self.repo.save_project(p)
        return p

    def use_mock_backend(self, payload: dict | None = None) -> None:
        self.backend = S.MockSimulationBackend(payload)

    # -- circuits ------------------------------------------------------------------
    def save_circuit(self, project: str, circuit: Circuit, notes: str = "",
                     bloques: str | None = None) -> list[str]:
        if self.repo.get_project(project) is None:
            raise ValueError(f"unknown project: {project}")
        warnings = circuit.validate()
        self.repo.save_circuit(project, circuit, notes, bloques)
        return warnings

    def load_bloques(self, project: str, circuit_name: str):
        """The block library of a circuit, decoded (``{}`` when it has none)."""
        from academic_core.domain.circuits.circuits.bloques import (
            biblioteca_de_json,
        )
        return biblioteca_de_json(self.repo.load_bloques(project, circuit_name))

    def build_component(self, ctype: str, ref: str, value: str,
                        pins: dict, parameters: dict | None = None) -> Component:
        """A component from the editor form; no persistence (also usable inside a sheet)."""
        qty = parse_quantity(value) if str(value).strip() else None
        return Component(str(ref).strip().upper(), str(ctype).strip().upper(),
                         qty, dict(pins), dict(parameters or {}))

    def add_component(self, project: str, circuit_name: str, type: str, ref: str,
                      value: str, pins: dict, parameters: dict | None = None) -> Circuit:
        circuit = self.repo.load_circuit(project, circuit_name)
        if circuit is None:
            circuit = Circuit(circuit_name)
        circuit.add(self.build_component(type, ref, value, pins, parameters))
        self.repo.save_circuit(project, circuit)
        return circuit

    def netlist(self, project: str, circuit_name: str) -> str:
        circuit = self.repo.load_circuit(project, circuit_name)
        if circuit is None:
            raise ValueError(f"unknown circuit: {circuit_name}")
        return circuit.to_netlist()

    # -- SPICE de subconjunto (§B.6, CI-5) -----------------------------------------------
    def spice_netlist(self, project: str, circuit_name: str, variante: str = "ngspice") -> str:
        """El circuito como netlist SPICE: lo que lee un simulador de fuera.

        `variante` es `ngspice` (canónico), `ltspice` o `pspice` (§7.6.3)."""
        from academic_core.domain.circuits.circuits.spice import (
            genera_spice_informe,
            genera_spice_jerarquico,
        )
        circuito, biblioteca = self._circuito_y_biblioteca(project, circuit_name)
        if any(c.type.upper() == "X" for c in circuito.components):
            # §7.6.3: cada hoja como `.subckt` (antes se aplanaba y antes aún el
            # bloque salía como comentario y su contenido se perdía)
            texto, avisos = genera_spice_jerarquico(circuito, biblioteca, variante)
        else:
            texto, avisos = genera_spice_informe(circuito, variante)
        if avisos:
            # lo que el netlist no reproduce va en el propio fichero, visible
            cabecera, resto = texto.split("\n", 1)
            texto = "\n".join([cabecera] + [f"* AVISO: {a}" for a in avisos] + [resto])
        from academic_core.domain.circuits.circuits.salidas import a_ascii
        return a_ascii(texto)            # LTspice y PSpice no leen UTF-8 (CI-16 B4)

    def arbol_texto(self, project: str, circuit_name: str) -> str:
        """La jerarquía del circuito (piezas y hojas de cada bloque), §7.2."""
        from academic_core.domain.circuits.circuits.editor_ayudas import arbol
        circuito, biblioteca = self._circuito_y_biblioteca(project, circuit_name)
        return "\n".join(arbol(circuito, biblioteca)) + "\n"

    def circuitikz_texto(self, project: str, circuit_name: str, estilo: str = "iec") -> str:
        """El esquema como documento LaTeX `circuitikz` (§7.2 «Salida»)."""
        from academic_core.application.circuitikz import circuitikz
        circuito, _biblioteca = self._circuito_y_biblioteca(project, circuit_name)
        return circuitikz(circuito, estilo)

    #: formato de importación → (nombre por defecto, nota de la versión guardada)
    _IMPORTADORES: ClassVar[dict[str, tuple[str, str]]] = {
        "spice": ("importado", "Importado de SPICE"),
        "kicad": ("kicad", "Importado de KiCad"),
        "ltspice": ("ltspice", "Importado de LTspice"),
        "falstad": ("falstad", "Importado de Falstad/CircuitJS"),
    }

    def analiza_importacion(self, formato: str, datos, nombre: str = "") -> tuple:
        """CI-16 E10: la parte **sin escrituras** de una importación: el fichero traducido a
        circuito. Devuelve ``(circuito, informe)``: el informe de SPICE o la lista de avisos de
        los demás. No toca el proyecto, así que puede correr en otro hilo y cortarse (plazo o
        «Cancelar») sin dejar nada a medias; lo guarda después `guarda_importado`."""
        if formato not in self._IMPORTADORES:
            raise ValueError(f"formato de importación desconocido: {formato}")
        defecto = nombre or self._IMPORTADORES[formato][0]
        if formato == "spice":
            from academic_core.domain.circuits.circuits.spice import parse_spice
            return parse_spice(datos, defecto)
        if formato == "kicad":
            from academic_core.domain.circuits.circuits.importa_kicad import (
                importa_kicad,
            )
            imp = importa_kicad(datos, defecto)
        elif formato == "ltspice":
            from academic_core.domain.circuits.circuits.importa_ltspice import (
                importa_ltspice,
            )
            imp = importa_ltspice(datos, defecto)
        else:
            from academic_core.domain.circuits.circuits.importa_falstad import (
                importa_falstad,
            )
            imp = importa_falstad(datos, defecto)
        return imp.circuito, imp.avisos

    def guarda_importado(self, project: str, formato: str, circuito) -> str:
        """Guarda como circuito **nuevo** un circuito importado: el nombre se desambigua con
        ``(2)``, ``(3)``… si ya existe. Devuelve el nombre con el que quedó."""
        base_defecto, notas = self._IMPORTADORES[formato]
        existentes = set(self.repo.circuits_of(project))
        base = (circuito.name or base_defecto).strip() or base_defecto
        nombre_final, n = base, 2
        while nombre_final in existentes:
            nombre_final, n = f"{base} ({n})", n + 1
        circuito.name = nombre_final
        self.save_circuit(project, circuito, notes=notas)
        return nombre_final

    def _importa(self, formato: str, project: str, datos, nombre: str) -> tuple:
        circuito, informe = self.analiza_importacion(formato, datos, nombre)
        return self.guarda_importado(project, formato, circuito), informe

    def importar_spice(self, project: str, texto: str, nombre: str = "") -> tuple:
        """Trae un netlist SPICE como circuito **nuevo** del proyecto (§B.6).

        Devuelve ``(nombre, informe)``: el nombre con el que quedó el circuito
        (el título del netlist o el que se pida, desambiguado con ``(2)``, ``(3)``…
        si ya existe) y el informe de lo que la importación no pudo traer.
        """
        return self._importa("spice", project, texto, nombre)

    def importar_kicad(self, project: str, texto: str, nombre: str = "") -> tuple:
        """Trae un esquema de KiCad (``.kicad_sch``) como circuito **nuevo** del
        proyecto (ola 46, §18.2, D12). Falla cerrado (``EntradaInvalida``) si hay
        algo que no sabe traducir. Devuelve ``(nombre, avisos)``."""
        return self._importa("kicad", project, texto, nombre)

    def importar_ltspice(self, project: str, datos, nombre: str = "") -> tuple:
        """Trae un esquema de LTspice (``.asc``, texto o bytes en UTF-16/Latin-1) como
        circuito **nuevo** del proyecto (ola 48, §18.2, D12). Falla cerrado
        (``EntradaInvalida``) con lo que no sabe traducir. Devuelve ``(nombre, avisos)``."""
        return self._importa("ltspice", project, datos, nombre)

    def importar_falstad(self, project: str, datos, nombre: str = "") -> tuple:
        """Trae un circuito de Falstad/CircuitJS (formato de texto, «Export As Text»)
        como circuito **nuevo** del proyecto (ola 49, §18.2, D12). Falla cerrado
        (``EntradaInvalida``) con lo que no sabe traducir. Devuelve ``(nombre, avisos)``."""
        return self._importa("falstad", project, datos, nombre)

    # -- CI-9 (olas 32–36): dispositivos y analógico -----------------------------
    def calculo_ci9(self, clave: str, **campos: str):
        """Un cálculo de CI-9 por su clave (`application.ci9_lab.CALCULOS`)."""
        from academic_core.application.ci9_lab import calcula
        return calcula(clave, campos)

    def ruido_de_circuito(self, project: str, circuit_name: str, salida: str,
                          f_lo: str, f_hi: str, *, temperatura: str = "300",
                          opamps: str = "", entrada: str = "", f_ref: str = ""):
        """Análisis de ruido (§10.12) de un circuito guardado.

        `opamps`: «O1: en=10e-9, in=1e-12, fc=100; O2: …» para sus op-amps `O`.
        """
        from academic_core.application.ci9_lab import CalculoView, vista_de_ruido
        from academic_core.domain.circuits.circuits.ruido_circuito import analiza_ruido
        try:
            circuito, _biblioteca = self._circuito_y_biblioteca(project, circuit_name)
            especificacion = {}
            for trozo in (opamps or "").split(";"):
                if not trozo.strip():
                    continue
                ref, _, resto = trozo.partition(":")
                datos = {}
                for par in resto.split(","):
                    if par.strip():
                        k, _, v = par.partition("=")
                        datos[k.strip()] = v.strip()
                especificacion[ref.strip()] = datos
            analisis = analiza_ruido(circuito, salida.strip(), f_lo, f_hi,
                                     temperatura=temperatura or "300",
                                     opamps=especificacion,
                                     entrada=entrada.strip() or None,
                                     f_ref=f_ref.strip() or None)
        except Exception as exc:  # noqa: BLE001 - la vista explica el motivo
            return CalculoView("INVALID_INPUT", "Ruido del circuito (§10.12)", motivo=str(exc))
        return vista_de_ruido(analisis)

    def contraste_ngspice(self, project: str, circuit_name: str) -> tuple:
        """Punto de trabajo exacto del circuito y el veredicto independiente de ngspice.

        Devuelve ``(informe, veredicto)``: el `InformeDC` del motor nuevo y el
        `OracleView` de ngspice (``unavailable`` si no está instalado, sin fallar).
        """
        from academic_core.application import oracle
        from academic_core.domain.circuits.circuits.solver import resolver_dc
        from academic_core.domain.circuits.mna.errors import UnsupportedElementError
        circuito, _biblioteca = self._circuito_y_biblioteca(project, circuit_name)
        try:
            informe = resolver_dc(circuito)
            nodos = oracle.nodos_de_solucion(informe.solucion)
        except UnsupportedElementError:
            # diodos y transistores: el resolvedor con pasos no los admite, el
            # Newton certificado sí; ngspice los contrasta igual (D y Q).
            informe = _InformeNoLineal.de(circuito)
            nodos = informe.nodos
        if self._ngspice is None:
            from academic_core.infrastructure.ngspice import NgSpiceBackend
            self._ngspice = NgSpiceBackend("")
        veredicto = oracle.compare_op(circuito, nodos, self._ngspice)
        return informe, veredicto

    # -- versionado ligero (§7.12) -------------------------------------------------
    def snapshot_circuit(self, project: str, circuit_name: str, label: str = "",
                         keep: int = 50) -> int:
        """Freeze the current circuit — netlist, notes and block library — as a version."""
        circuit = self.repo.load_circuit(project, circuit_name)
        if circuit is None:
            raise ValueError(f"unknown circuit: {circuit_name}")
        # las notas están en la fila, no en el modelo (`circuit.notes` sale vacío): antes la
        # versión no las guardaba y restaurarla **borraba** las notas actuales
        fila = self.repo.get_circuit_row(project, circuit_name)
        notas = (fila["notes"] or "") if fila else ""
        return self.repo.save_version(
            project, circuit_name, circuit.to_storage(), notas,
            self.repo.load_bloques(project, circuit_name), str(label),
            datetime.now(timezone.utc).replace(microsecond=0).isoformat(), keep=keep)

    def list_versions(self, project: str, circuit_name: str) -> list[dict]:
        """``[{version, label, timestamp, componentes, hojas}]``, newest first."""
        from academic_core.domain.circuits.circuits.bloques import (
            biblioteca_de_json,
        )
        out: list[dict] = []
        for row in self.repo.list_versions(project, circuit_name):
            try:
                n = len(Circuit.from_storage(row["netlist"], circuit_name).components)
            except Exception:
                n = 0
            out.append({"version": row["version"], "label": row["label"],
                        "timestamp": row["timestamp"], "componentes": n,
                        "hojas": len(biblioteca_de_json(row["bloques"] or "[]"))})
        return out

    def restore_version(self, project: str, circuit_name: str, version: int) -> Circuit:
        """Make a stored version the current circuit again (notes and library included)."""
        row = self.repo.get_version(project, circuit_name, version)
        if row is None:
            raise ValueError(f"unknown version: {version}")
        circuit = Circuit.from_storage(row["netlist"], circuit_name)
        notas = row["notes"] or ""
        if not notas:
            # las versiones anteriores a la corrección no guardaban las notas (salían vacías):
            # restaurar una no puede borrar las que hay ahora
            actual = self.repo.get_circuit_row(project, circuit_name)
            notas = (actual["notes"] or "") if actual else ""
        self.repo.save_circuit(project, circuit, notas, row["bloques"] or "[]")
        return circuit

    def compare_version(self, project: str, circuit_name: str, version: int) -> tuple[str, ...]:
        """Differences between a stored version and the current circuit, in plain words."""
        from academic_core.domain.circuits.circuits.bloques import compara_circuitos
        row = self.repo.get_version(project, circuit_name, version)
        if row is None:
            raise ValueError(f"unknown version: {version}")
        viejo = Circuit.from_storage(row["netlist"], circuit_name)
        actual = self.repo.load_circuit(project, circuit_name)
        if actual is None:
            raise ValueError(f"unknown circuit: {circuit_name}")
        fila = self.repo.get_circuit_row(project, circuit_name)
        actual.notes = (fila["notes"] or "") if fila else ""
        # las notas viven en la fila; una versión **sin notas guardadas** (las anteriores a la
        # corrección no las guardaban) no se compara en notas: no se puede saber si cambiaron
        viejo.notes = row["notes"] or actual.notes
        return compara_circuitos(viejo, actual)

    def compare_versions(self, project: str, circuit_name: str, a: int, b: int) -> tuple[str, ...]:
        """Differences between two stored versions (from ``a`` to ``b``), in plain words."""
        from academic_core.domain.circuits.circuits.bloques import compara_circuitos
        ra = self.repo.get_version(project, circuit_name, a)
        rb = self.repo.get_version(project, circuit_name, b)
        if ra is None:
            raise ValueError(f"unknown version: {a}")
        if rb is None:
            raise ValueError(f"unknown version: {b}")
        ca = Circuit.from_storage(ra["netlist"], circuit_name)
        cb = Circuit.from_storage(rb["netlist"], circuit_name)
        # las notas viven en la fila; una versión sin notas guardadas no se compara en notas
        ca.notes, cb.notes = ra["notes"] or "", rb["notes"] or ""
        if not ca.notes or not cb.notes:
            ca.notes = cb.notes = ""
        return compara_circuitos(ca, cb)

    def version_changes(self, project: str, circuit_name: str, a: int, b: int) -> tuple:
        """``((op, texto), …)`` de la versión ``a`` a la ``b``; 0 es el circuito de ahora."""
        from academic_core.domain.circuits.circuits.bloques import cambios_circuitos

        def load(n: int) -> Circuit:
            row = (self.repo.get_version(project, circuit_name, n) if n
                   else self.repo.get_circuit_row(project, circuit_name))
            if row is None:
                raise ValueError(f"unknown version: {n}" if n else f"unknown circuit: {circuit_name}")
            circuit = Circuit.from_storage(row["netlist"], circuit_name)
            circuit.notes = row["notes"] or ""
            return circuit

        ca, cb = load(a), load(b)
        if not ca.notes or not cb.notes:  # las versiones antiguas no guardaban las notas
            ca.notes = cb.notes = ""
        return cambios_circuitos(ca, cb)

    # -- biblioteca de bloques compartida (§7.7) -----------------------------------
    def load_biblioteca(self, project: str) -> dict:
        """La biblioteca de hojas compartida del proyecto (``{}`` si aún no tiene)."""
        from academic_core.domain.circuits.circuits.bloques import biblioteca_de_json
        return biblioteca_de_json(self.repo.load_project_bloques(project))

    def save_biblioteca(self, project: str, biblioteca: dict) -> None:
        """Guarda la biblioteca compartida del proyecto."""
        from academic_core.domain.circuits.circuits.bloques import biblioteca_a_json
        self.repo.save_project_bloques(project, biblioteca_a_json(biblioteca))

    def _biblioteca_efectiva(self, project: str, circuit_name: str) -> dict:
        """Las hojas que el circuito puede usar: la del proyecto más la suya (gana la suya)."""
        comun = self.load_biblioteca(project)
        comun.update(self.load_bloques(project, circuit_name))
        return comun

    def compartir_bloques(self, project: str, circuit_name: str) -> list[str]:
        """Publica las hojas del circuito en la biblioteca del proyecto; devuelve las nuevas.

        Lo que ya estaba se **reemplaza** por la versión del circuito: compartir es
        publicar la copia que se está editando.
        """
        del_circuito = self.load_bloques(project, circuit_name)
        comun = self.load_biblioteca(project)
        nuevas = [n for n in del_circuito if n not in comun]
        comun.update(del_circuito)
        self.save_biblioteca(project, comun)
        return sorted(nuevas)

    def usar_bloques(self, project: str, circuit_name: str) -> list[str]:
        """Trae a este circuito las hojas del proyecto que aún no tiene; devuelve las nuevas.

        Las hojas que el circuito ya tiene **no** se tocan (una copia local puede
        estar a medias a propósito).
        """
        from academic_core.domain.circuits.circuits.bloques import biblioteca_a_json
        del_circuito = self.load_bloques(project, circuit_name)
        comun = self.load_biblioteca(project)
        nuevas = [n for n in comun if n not in del_circuito]
        if not nuevas:
            return []
        circuito = self.repo.load_circuit(project, circuit_name)
        if circuito is None:
            raise ValueError(f"unknown circuit: {circuit_name}")
        del_circuito.update({n: comun[n] for n in nuevas})
        self.repo.save_circuit(project, circuito, circuito.notes or "",
                               biblioteca_a_json(del_circuito))
        return sorted(nuevas)

    # -- catálogo de hojas del circuito (§7.7) -------------------------------------
    def catalogo_bloques(self, project: str, circuit_name: str) -> list[dict]:
        """Las hojas del circuito con lo que se usan, para el catálogo del editor.

        Cada fila es ``{nombre, pines, usos, donde}``: ``usos`` cuenta las
        instancias (del circuito de arriba y de dentro de otras hojas) y
        ``donde`` las nombra en lenguaje llano.
        """
        from academic_core.domain.circuits.circuits.bloques import (
            catalogo, usan_hoja,
        )
        libro = self.load_bloques(project, circuit_name)
        circuito = self.repo.load_circuit(project, circuit_name)
        if circuito is None:
            raise ValueError(f"unknown circuit: {circuit_name}")
        filas = []
        for fila in catalogo(libro):
            usos = usan_hoja(libro, fila["nombre"], circuito)
            filas.append({"nombre": fila["nombre"], "pines": fila["pines"],
                          "usos": len(usos),
                          "donde": [ref if not amb else f"{ref} en {amb}"
                                    for amb, ref in usos]})
        return filas

    def renombrar_hoja(self, project: str, circuit_name: str, viejo: str,
                       nuevo: str) -> None:
        """Renombra una hoja de la biblioteca del circuito y todos sus usos.

        El nombre se cambia en la hoja y en los bloques que la instancian —los
        del circuito y los de dentro de otras hojas—, así que nada queda
        apuntando al nombre viejo.
        """
        from academic_core.domain.circuits.circuits.bloques import (
            biblioteca_a_json, renombra_hoja, renombra_hoja_en_circuito,
        )
        libro = renombra_hoja(self.load_bloques(project, circuit_name), viejo, nuevo)
        circuito = self.repo.load_circuit(project, circuit_name)
        if circuito is None:
            raise ValueError(f"unknown circuit: {circuit_name}")
        circuito = renombra_hoja_en_circuito(circuito, viejo, nuevo)
        self.repo.save_circuit(project, circuito, circuito.notes or "",
                               biblioteca_a_json(libro))

    def borrar_hoja(self, project: str, circuit_name: str, nombre: str) -> None:
        """Quita una hoja de la biblioteca del circuito si no la usa nadie.

        Se niega (y lo explica) si la hoja está en uso por el circuito o por
        otra hoja: borrarla dejaría una instancia apuntando al vacío.
        """
        from academic_core.domain.circuits.circuits.bloques import (
            biblioteca_a_json, borra_hoja,
        )
        libro = self.load_bloques(project, circuit_name)
        circuito = self.repo.load_circuit(project, circuit_name)
        if circuito is None:
            raise ValueError(f"unknown circuit: {circuit_name}")
        libro = borra_hoja(libro, nombre, circuito)
        self.repo.save_circuit(project, circuito, circuito.notes or "",
                               biblioteca_a_json(libro))

    # -- salidas e informes (§7.9) -------------------------------------------------
    # -- §7.3: biblioteca de componentes (de serie + la del proyecto) --------------------
    def biblioteca_componentes(self, project: str):
        """La biblioteca del proyecto (`circuit-library/1`), validada; vacía si no hay."""
        from academic_core.domain.circuits.circuits.biblioteca_componentes import (
            ComponentLibrary,
        )
        texto = self.repo.load_project_componentes(project)
        if not texto:
            return ComponentLibrary(f"{project} (usuario)", [])
        return ComponentLibrary.from_json(texto)

    def piezas_disponibles(self, project: str) -> list:
        """Las de serie («Genéricos de aula») y después las del proyecto."""
        from academic_core.domain.circuits.circuits.biblioteca_componentes import SERIE_AULA
        return [*SERIE_AULA.items, *self.biblioteca_componentes(project).items]

    def importar_componentes(self, project: str, texto: str) -> list[str]:
        """Añade a la del proyecto las piezas de un JSON `circuit-library/1` (validado).

        Rechaza entero si hay un fallo de forma o de procedencia, o si un id
        choca con una pieza de serie o con una distinta que ya existe; una pieza
        idéntica a la que ya hay se ignora. Devuelve los ids añadidos.
        """
        return self.guarda_componentes(project, self.analiza_componentes(texto))

    @staticmethod
    def analiza_componentes(texto: str):
        """CI-16 E10: leer y validar la forma de un `circuit-library/1`, sin escribir."""
        from academic_core.domain.circuits.circuits.biblioteca_componentes import (
            ComponentLibrary,
        )

        return ComponentLibrary.from_json(texto)

    def guarda_componentes(self, project: str, nueva) -> list[str]:
        """Añade a la del proyecto las piezas ya leídas (`analiza_componentes`). Ids añadidos."""
        from academic_core.domain.circuits.circuits.biblioteca_componentes import (
            SERIE_AULA,
        )

        actual = self.biblioteca_componentes(project)
        de_serie = {i.id for i in SERIE_AULA.items}
        ya = {i.id: i for i in actual.items}
        anadidos = []
        for i in nueva.items:
            if i.id in de_serie:
                raise ValueError(f"{i.id}: ese id es de una pieza de serie")
            if i.id in ya:
                if ya[i.id] != i:
                    raise ValueError(f"{i.id}: ya hay una pieza distinta con ese id")
                continue
            actual.items.append(i)
            anadidos.append(i.id)
        fallos = actual.valida()
        if fallos:
            raise ValueError("; ".join(fallos))
        self.repo.save_project_componentes(project, actual.to_json())
        return anadidos

    def exportar_componentes(self, project: str) -> str:
        return self.biblioteca_componentes(project).to_json()

    def importar_lib(self, project: str, texto: str, fichero: str, origen: str):
        """§7.3: un `.lib` de fabricante a la biblioteca del proyecto.

        Cada `.MODEL` que el motor simula pasa a pieza de «modelo de fabricante»
        con el origen declarado y el SHA-256 del fichero. Devuelve
        `(ids añadidos, informe)`; el informe lista lo que no se ha convertido.
        """
        from academic_core.domain.circuits.circuits.importa_lib import importa_lib
        lib, informe = importa_lib(texto, fichero, origen)
        if not lib.items:
            return [], informe
        return self.importar_componentes(project, lib.to_json()), informe

    def banco_componente(self, item):
        """§7.3: las curvas de continua de una pieza con el motor (asistente)."""
        from academic_core.domain.circuits.circuits.banco_caracterizacion import (
            caracteriza_item,
        )
        return caracteriza_item(item)

    def guardar_componente(self, project: str, item) -> list[str]:
        """Guarda en la biblioteca del proyecto una pieza del asistente (validada)."""
        from academic_core.domain.circuits.circuits.biblioteca_componentes import (
            ComponentLibrary,
        )
        return self.importar_componentes(project, ComponentLibrary("asistente", [item]).to_json())

    def _circuito_y_biblioteca(self, project: str, circuit_name: str):
        circuito = self.repo.load_circuit(project, circuit_name)
        if circuito is None:
            raise ValueError(f"unknown circuit: {circuit_name}")
        return circuito, self._biblioteca_efectiva(project, circuit_name)

    def bom(self, project: str, circuit_name: str, aplanar: bool = True) -> list:
        """La lista de materiales del circuito (aplanada por defecto: piezas reales)."""
        from academic_core.domain.circuits.circuits.salidas import bom
        circuito, biblioteca = self._circuito_y_biblioteca(project, circuit_name)
        return bom(circuito, biblioteca, aplanar_jerarquia=aplanar)

    def bom_csv(self, project: str, circuit_name: str, aplanar: bool = True) -> str:
        from academic_core.domain.circuits.circuits.salidas import bom, bom_csv
        circuito, biblioteca = self._circuito_y_biblioteca(project, circuit_name)
        return bom_csv(bom(circuito, biblioteca, aplanar_jerarquia=aplanar))

    def netlist_jerarquico(self, project: str, circuit_name: str) -> str:
        """El netlist de arriba más un `.subckt` por cada hoja que alcanza."""
        from academic_core.domain.circuits.circuits.salidas import a_ascii, netlist_jerarquico
        circuito, biblioteca = self._circuito_y_biblioteca(project, circuit_name)
        return a_ascii(netlist_jerarquico(circuito, biblioteca))   # .cir/.net: ASCII (B4)

    def sellos_del_circuito(self, project: str, circuit_name: str) -> list[tuple[str, str]]:
        """Los sellos del informe (§18.2): huella del contenido, huella del motor y, por cada
        resultado guardado, su digest con el estado de la reproducción (se **reejecuta**)."""
        from academic_core.domain.circuits.mna.analysis import circuit_digest
        circuito = self.repo.load_circuit(project, circuit_name)
        if circuito is None:
            raise ValueError(f"unknown circuit: {circuit_name}")
        sellos = [("Circuito (contenido guardado)", self.circuit_digest(project, circuit_name)),
                  ("Circuito (huella del motor)", circuit_digest(circuito))]
        for fila in self.repo.results_of(project, circuit_name):
            v = self.verifica_resultado(fila["digest"])
            try:
                tipo = json.loads(fila["analisis"]).get("tipo", "?")
            except ValueError:
                tipo = "?"
            sellos.append((f"Resultado {tipo}", f"{fila['digest']} · {v.estado}"))
        return sellos

    def metodo_de_resolucion(self, project: str, circuit_name: str) -> str:
        """El texto de «Método» del informe, **tomado de la traza real** de la resolución DC.

        Dice el método que el selector eligió y por qué, qué descartó, la hipótesis de
        linealidad y el veredicto del segundo camino. Si el circuito no se puede resolver
        por la tubería DC (no lineal, singular, vacío…) devuelve ``""``: no se afirma un
        método que no se ejecutó.
        """
        from academic_core.domain.circuits.circuits.solver import resolver_dc
        circuito = self.repo.load_circuit(project, circuit_name)
        if circuito is None:
            raise ValueError(f"unknown circuit: {circuit_name}")
        try:
            r = resolver_dc(circuito)
        except Exception:  # noqa: BLE001 — sin resolución no hay método que contar
            return ""
        elegido = next((p for p in r.traza.pasos if p.fase == "CHOOSE_METHOD"), None)
        partes = [f"Punto de trabajo en continua por el método {r.metodo}."]
        if elegido is not None and elegido.motivo:
            partes.append(f"Elegido porque {elegido.motivo}.")
        if elegido is not None and elegido.sustitucion:
            partes.append(f"Descartados: {elegido.sustitucion}.")
        partes.append("Hipótesis: " + "; ".join(h.linea() for h in r.hipotesis) + ".")
        if r.sello is not None:
            partes.append(f"Verificación por un segundo camino: {r.sello.linea()}.")
        partes.append(f"Huella de la resolución: {r.digest}.")
        return " ".join(partes)

    def resolucion_para_informe(self, project: str, circuit_name: str):
        """``(pasos, resultados)`` de la resolución DC **real** del circuito, para el informe.

        ``pasos`` = una línea por paso de la traza; ``resultados`` = pares ``(magnitud, valor)``
        de cada tensión de nodo y corriente de rama exactas. Si no se puede resolver, vacíos:
        no se inventa nada.
        """
        from academic_core.domain.circuits.circuits.metodo_comun import fmt_frac
        from academic_core.domain.circuits.circuits.solver import resolver_dc
        circuito = self.repo.load_circuit(project, circuit_name)
        if circuito is None:
            raise ValueError(f"unknown circuit: {circuit_name}")
        try:
            r = resolver_dc(circuito)
        except Exception:  # noqa: BLE001 — sin resolución no hay pasos ni resultados
            return [], []
        pasos = [p.linea() for p in r.traza.pasos]
        res = [(f"V({n})", fmt_frac(v, "V")) for n, v in sorted(r.solucion.tensiones.items())]
        res += [(f"I({k})", fmt_frac(v, "A")) for k, v in sorted(r.solucion.corrientes.items())]
        return pasos, res

    def _documento_informe(self, project: str, circuit_name: str, *, titulo, enunciado,
                           hipotesis, notas, metodo, convenciones, con_sellos,
                           pasos=(), resultados=()):
        from academic_core.domain.circuits.circuits.salidas import informe_practica
        circuito, biblioteca = self._circuito_y_biblioteca(project, circuit_name)
        if not notas:                    # las notas del circuito están en la fila, no en el modelo
            fila = self.repo.get_circuit_row(project, circuit_name)
            notas = (fila["notes"] or "") if fila else ""
        return informe_practica(
            circuito, biblioteca, titulo=titulo, enunciado=enunciado, hipotesis=hipotesis,
            notas=notas, metodo=metodo, convenciones=convenciones,
            pasos=pasos, resultados=resultados,
            sellos=self.sellos_del_circuito(project, circuit_name) if con_sellos else ())

    def documento_practica(self, project: str, circuit_name: str, *, metodo: bool = True,
                           convenciones: bool = False, sellos: bool = False):
        """El informe de práctica como `Document`, con los pasos y resultados **reales** de la
        resolución DC (vacíos si el circuito no se resuelve por esa vía)."""
        pasos, resultados = self.resolucion_para_informe(project, circuit_name)
        return self._documento_informe(
            project, circuit_name, titulo="", enunciado="", hipotesis="", notas="",
            metodo=self.metodo_de_resolucion(project, circuit_name) if metodo else "",
            convenciones="supuestas" if convenciones else None, con_sellos=sellos,
            pasos=pasos, resultados=resultados)

    def informe_practica(self, project: str, circuit_name: str, formato: str = "md",
                         *, titulo: str = "", enunciado: str = "", hipotesis: str = "",
                         notas: str = "", metodo: str = "", convenciones=None,
                         con_sellos: bool = False, esquema_png: bytes | None = None,
                         pasos=(), resultados=(), nombre_imagen: str = "esquema.png") -> str:
        """El informe de práctica (§7.9) como Markdown, HTML o LaTeX.

        CI-15: ``metodo``, ``convenciones`` (``"supuestas"`` o pares) y ``con_sellos`` añaden
        sus secciones; ``esquema_png`` incrusta la imagen del esquema en HTML.
        """
        from academic_core.domain.circuits.circuits.salidas import render_informe
        doc = self._documento_informe(project, circuit_name, titulo=titulo, enunciado=enunciado,
                                      hipotesis=hipotesis, notas=notas, metodo=metodo,
                                      convenciones=convenciones, con_sellos=con_sellos,
                                      pasos=pasos, resultados=resultados)
        return render_informe(doc, formato, esquema_png=esquema_png, nombre_imagen=nombre_imagen)

    def informe_practica_docx(self, project: str, circuit_name: str, *, titulo: str = "",
                              enunciado: str = "", hipotesis: str = "", notas: str = "",
                              metodo: str = "", convenciones=None, con_sellos: bool = False,
                              esquema_png: bytes | None = None, pasos=(), resultados=()) -> bytes:
        """El informe de práctica (§7.9) como DOCX (bytes deterministas).

        Con ``esquema_png`` el esquema va como imagen tras el título (python-docx); sin él,
        los bytes son los del renderizador de `documents/` sin tocar.
        """
        from academic_core.documents import render_docx
        doc = self._documento_informe(project, circuit_name, titulo=titulo, enunciado=enunciado,
                                      hipotesis=hipotesis, notas=notas, metodo=metodo,
                                      convenciones=convenciones, con_sellos=con_sellos,
                                      pasos=pasos, resultados=resultados)
        datos = render_docx.render(doc)
        return datos if not esquema_png else _docx_con_esquema(datos, esquema_png)

    def simulate_circuit(self, project: str, circuit_name: str,
                         analyses: tuple[Any, ...] = ("op",),
                         backend: S.SimulationBackend | None = None) -> S.SimulationResult:
        circuit = self.repo.load_circuit(project, circuit_name)
        if circuit is None:
            raise ValueError(f"unknown circuit: {circuit_name}")
        b = backend or self.backend
        netlist = circuit.to_netlist()
        return b.simulate(netlist, analyses=analyses)

    # -- calculations ------------------------------------------------------------------
    def calculate(self, inputs: dict[str, str], source: str, project: str = "",
                  circuit: str = "", name: str = "") -> C.CalculationResult:
        qtys = {k: parse_quantity(v) for k, v in inputs.items()}
        result = C.calculate(qtys, source)
        self.repo.save_calculation(result, project, circuit)
        return result

    def library(self) -> dict:
        return dict(C.LIBRARY)

    def calculate_library(self, key: str, inputs: dict[str, str],
                          project: str = "") -> C.CalculationResult:
        entry = C.LIBRARY.get(key)
        if entry is None:
            raise ValueError(f"unknown library entry: {key}")
        return self.calculate(inputs, entry["source"], project, entry["dim"])

    # -- authoring links -------------------------------------------------------------------
    def link_to_document(self, resource_id: str, kind: str, ref: str) -> None:
        if self.authoring_store is None:
            raise ValueError("authoring store not wired")
        if kind not in ("calculation", "circuit"):
            raise ValueError(f"engineering link kind: {kind}")
        if not ref:
            raise ValueError("empty link reference")
        self.authoring_store.add_link(resource_id, kind, ref)

    # -- measurement uncertainty (GUM) --------------------------------------------
    def evaluate_measurement_uncertainty(
        self,
        model: G.MeasurementModel,
        inputs: dict[str, G.InputQuantity],
        correlation: G.CorrelationMatrix | None = None,
        coverage_probability: float = 0.95,
        explicit_k: float | Decimal | None = None,
        cas_store: Any | None = None,
    ) -> G.GUMResult:
        return G.evaluate_gum(
            model=model,
            inputs=inputs,
            correlation=correlation,
            coverage_probability=coverage_probability,
            explicit_k=explicit_k,
            cas_store=cas_store,
        )

    # -- CI-7: la caracteristica I-V con su recta de carga -------------------------
    def caracteristica_i_v(self, project: str, circuit_name: str,
                           ref_entrada: str, ref_salida: str,
                           valores: tuple, puerto: tuple | None = None,
                           v_gamma: str = "0.7") -> IvView:
        """La caracteristica I-V del circuito con diodos y su recta de carga.

        El barrido es en la **corriente de la fuente** ``ref_entrada`` y la
        salida se lee en ``ref_salida`` ✓.  La recta de carga sale del
        equivalente de Thevenin de la red que rodea al diodo ✓ (sin la fuente
        de excitacion y sin los diodos ✓) y el punto de operacion es donde se
        cortan ✓.

        El modelo del diodo es el **VGAMMA** con el ``Vγ`` indicado ✓ (una
        simplificacion declarada ✓: el diodo idealizado, no el de Shockley ✓).
        """
        from academic_core.domain.circuits.circuits.tramos import (
            ModeloDiodo,
            caracteristica_i_v,
        )
        circuito, _biblioteca = self._circuito_y_biblioteca(project, circuit_name)
        modelos = {c.ref: ModeloDiodo(ref=c.ref, kind="VGAMMA",
                                      vgamma=Fraction(Decimal(v_gamma)))
                   for c in circuito.components if c.type.upper() == "D"}
        if not modelos:
            return IvView("UNSUPPORTED", "el circuito no tiene diodos")
        try:
            solucion = caracteristica_i_v(
                circuito, modelos, ref_entrada, ref_salida,
                [Decimal(str(v)) for v in valores], puerto=puerto)
        except Exception as exc:  # noqa: BLE001 — el motor explica su error
            return IvView("INVALID_INPUT", str(exc))
        if solucion.status != "SOLVED":
            return IvView(solucion.status, solucion.detalle)
        operacion = ""
        if solucion.interseccion:
            i_op, v_op = solucion.interseccion
            operacion = f"i = {i_op} A, v = {v_op} V"
        return IvView("SOLVED", solucion.detalle, solucion, operacion)

    # -- CI-9: el punto de trabajo y la pequena senal (9.3) ----------------------
    def punto_de_trabajo(self, project: str, circuit_name: str,
                         frecuencia: str = "1 kHz") -> PuntoQView:
        """El punto de trabajo del circuito y los parametros incrementales ✓.

        Lo calcula el motor certificado de pequena senal ✓ (que resuelve el
        punto de trabajo con Newton ✓ y linealiza cada dispositivo ✓) y aqui
        solo se aplana para la vista ✓.
        """
        from academic_core.domain.circuits.ac.small_signal import (
            solve_small_signal_ac,
        )
        from academic_core.domain.circuits.ac.solution import ACStatus
        circuito, _biblioteca = self._circuito_y_biblioteca(project, circuit_name)
        try:
            resultado = solve_small_signal_ac(circuito, frecuencia)
        except Exception as exc:  # noqa: BLE001 — el motor explica su error
            return PuntoQView("UNSUPPORTED", (), (), str(exc))
        if resultado.status != ACStatus.SOLVED:
            return PuntoQView("UNSUPPORTED", (), (),
                              "; ".join(resultado.diagnostics) or str(resultado.status))
        dispositivos = []
        for d in resultado.diode_parameters:
            dispositivos.append((d.ref, "diodo", d.kind, d.v_d0, "", d.i_d0,
                                 d.g_d, d.r_d))
        for b in resultado.bjt_parameters:
            dispositivos.append((b.ref, "BJT " + b.polarity, "", b.v_be0,
                                 b.v_ce0, b.i_c0, b.g_m, b.r_pi))
        for m in resultado.mosfet_parameters:
            dispositivos.append((m.ref, "MOSFET " + m.polarity, m.region,
                                 m.v_gs0, m.v_ds0, m.i_d0, m.g_m, ""))
        for j in resultado.jfet_parameters:
            # El JFET no tiene r_pi (su entrada es la puerta) ✓: la ultima
            # columna lleva g_ds (la conductancia de salida ✓).
            dispositivos.append((j.ref, "JFET " + j.polarity, j.region,
                                 j.v_gs0, j.v_ds0, j.i_d0, j.g_m, j.g_ds))
        nodos = []
        dc = resultado.dc_operating_point
        limites: tuple = ()
        if dc is not None and getattr(dc, "node_voltages", None):
            for nv in dc.node_voltages:
                nodos.append((nv.node, str(nv.voltage.to_base())))
            from academic_core.domain.circuits.circuits.biblioteca_componentes import (
                fuera_de_limites,
            )
            limites = tuple(h.linea() for h in fuera_de_limites(circuito, dc))
        return PuntoQView("SOLVED", tuple(dispositivos), tuple(nodos), limites=limites)

    # -- CI-9: la conmutacion por control de carga (9.4) -----------------------
    def conmutacion(self, i_f: str, i_r: str, tau_f: str, r: str,
                    c_j: str) -> ConmutacionView:
        """El apagado de un diodo por control de carga ✓ (§9.2.2 ✓).

        Da el **tiempo de almacenamiento** ✓ y el **de caida** ✓, la solucion
        analitica **paso a paso** ✓ y la verificacion por el motor de
        transitorios ✓ (el segundo camino ✓).
        """
        from academic_core.domain.circuits.circuits.contrato import (
            EntradaInvalida,
        )
        from academic_core.domain.circuits.circuits.control_carga import (
            solve_conmutacion,
        )
        from academic_core.domain.circuits.units import parse_quantity
        try:
            valores = [parse_quantity(v).to_base()
                       for v in (i_f, i_r, tau_f, r, c_j)]
        except Exception as exc:  # noqa: BLE001 — la unidad se explica
            return ConmutacionView("INVALID_INPUT", motivo=str(exc))
        try:
            solucion = solve_conmutacion(*valores)
        except EntradaInvalida as exc:
            return ConmutacionView("INVALID_INPUT", motivo=str(exc))
        verificacion = solucion.verificacion
        return ConmutacionView(
            "SOLVED",
            t_s=solucion.t_s,
            t_f=solucion.t_f,
            t_sw=solucion.t_sw,
            q0=solucion.q0,
            pasos=tuple((p.t, p.q, p.i) for p in solucion.pasos),
            verificacion=(verificacion.estado if verificacion else ""),
            desviacion=(verificacion.desviacion_maxima if verificacion
                        else None),
            convencion=solucion.convencion,
        )

    # -- CI-9: la optoelectronica (9.7) ---------------------------------------
    def heterounion(self, eg1: str, chi1: str, eg2: str, chi2: str,
                    delta1: str = "0", delta2: str = "0") -> HeterounionView:
        """Los saltos de banda y el potencial interno (\u00a79.7).

        Los gaps y las afinidades van en eV (sin unidad, como los pide el
        libro) y los niveles de Fermi ``delta1``/``delta2`` tambien.
        """
        from academic_core.domain.circuits.circuits.contrato import (
            EntradaInvalida,
        )
        from academic_core.domain.circuits.circuits.optoelectronica import (
            heterounion,
        )
        from academic_core.domain.circuits.units import parse_quantity
        try:
            valores = [parse_quantity(v).to_base()
                       for v in (eg1, chi1, eg2, chi2, delta1, delta2)]
        except Exception as exc:  # noqa: BLE001 - la unidad se explica
            return HeterounionView("INVALID_INPUT", motivo=str(exc))
        try:
            union = heterounion(valores[0], valores[1], valores[2], valores[3],
                                delta1=valores[4], delta2=valores[5])
        except EntradaInvalida as exc:
            return HeterounionView("INVALID_INPUT", motivo=str(exc))
        return HeterounionView(
            "SOLVED", d_ec=union.d_ec, d_ev=union.d_ev, d_eg=union.d_eg,
            vbi=union.vbi, comprobacion=union.comprobacion,
            pasos=tuple(union.pasos), convencion=union.convencion)

    def led(self, eg_ev: str, tau_r: str, tau_nr: str, extraccion: str,
            i_f: str, v_f: str, vs: str) -> LedView:
        """El LED: el color, las eficiencias, la potencia y la resistencia."""
        from academic_core.domain.circuits.circuits.contrato import (
            EntradaInvalida,
        )
        from academic_core.domain.circuits.circuits.optoelectronica import (
            solve_led,
        )
        from academic_core.domain.circuits.units import parse_quantity
        try:
            eg = parse_quantity(eg_ev).to_base()
            tau_r_val = parse_quantity(tau_r).to_base()
            tau_nr_val = parse_quantity(tau_nr).to_base()
            extraccion_val = parse_quantity(extraccion).to_base()
            i_f_val = parse_quantity(i_f).to_base()
            v_f_val = parse_quantity(v_f).to_base()
            vs_val = parse_quantity(vs).to_base()
        except Exception as exc:  # noqa: BLE001 - la unidad se explica
            return LedView("INVALID_INPUT", motivo=str(exc))
        try:
            led = solve_led(eg, tau_r_val, tau_nr_val, extraccion_val, i_f_val,
                            v_f_val, vs_val)
        except EntradaInvalida as exc:
            return LedView("INVALID_INPUT", motivo=str(exc))
        return LedView(
            "SOLVED", lam_um=led.lam_um, eta_int=led.eta_int,
            eta_ext=led.eta_ext, potencia=led.potencia,
            r_limitadora=led.r_limitadora, pasos=tuple(led.pasos),
            convencion=led.convencion)

    # -- CI-9: el fotodetector y la celula solar (9.7) -------------------------
    def fotodetector(self, eta: str, lam: str, p_opt: str, i_s: str,
                     n: str = "1", t: str = "300 K", r_carga: str = "1 kohm",
                     b: str = "1 MHz") -> FotodetectorView:
        """La responsividad, ISC/VOC, el ruido y el NEP (§9.7)."""
        from academic_core.domain.circuits.circuits.contrato import (
            EntradaInvalida,
        )
        from academic_core.domain.circuits.circuits.optoelectronica import (
            fotodiodo,
            nep as nep_del_dominio,
            ruido_shot,
            ruido_termico,
            voltaje_termico,
        )
        from academic_core.domain.circuits.units import parse_quantity
        try:
            eta_val = parse_quantity(eta).to_base()
            lam_val = parse_quantity(lam).to_base() * Decimal(1_000_000)
            p_val = parse_quantity(p_opt).to_base()
            i_s_val = parse_quantity(i_s).to_base()
            n_val = parse_quantity(n).to_base()
            t_val = parse_quantity(t).to_base()
            r_val = parse_quantity(r_carga).to_base()
            b_val = parse_quantity(b).to_base()
        except Exception as exc:  # noqa: BLE001 - la unidad se explica
            return FotodetectorView("INVALID_INPUT", motivo=str(exc))
        try:
            vt = voltaje_termico(t_val)
            foto = fotodiodo(eta_val, lam_val, p_val, i_s_val,
                             n_val * vt)
            shot = ruido_shot(foto.i_l, b_val)
            termico = ruido_termico(r_val, b_val, t_val)
            ruido = shot + termico
            nepp = nep_del_dominio(foto.responsividad, ruido, b_val)
        except EntradaInvalida as exc:
            return FotodetectorView("INVALID_INPUT", motivo=str(exc))
        return FotodetectorView(
            "SOLVED", responsividad=foto.responsividad, isc=foto.isc, voc=foto.voc,
            i_shot=shot, i_thermal=termico, nep=nepp,
            pasos=tuple(foto.pasos), convencion=foto.convencion)

    def celula_solar(self, i_l: str, i_s: str, n: str, area: str,
                     irradiancia: str) -> CelulaSolarView:
        """La celula solar: ISC/VOC, el MPP, el factor de forma y el η.

        El voltaje termico es el de 300 K (declarado). La superficie va como
        **numero en cm²** y la irradiancia como **numero en mW/cm²**: el
        registro de unidades no tiene superficie ni densidad de potencia ✓
        (se declara ✓, no se inventa una unidad ✗).
        """
        from academic_core.domain.circuits.circuits.contrato import (
            EntradaInvalida,
        )
        from academic_core.domain.circuits.circuits.optoelectronica import (
            celula_solar as celula_del_dominio,
            voltaje_termico,
        )
        from academic_core.domain.circuits.units import parse_quantity
        try:
            i_l_val = parse_quantity(i_l).to_base()
            i_s_val = parse_quantity(i_s).to_base()
            n_val = parse_quantity(n).to_base()
            area_val = parse_quantity(area).to_base()
            irr_val = parse_quantity(irradiancia).to_base()
        except Exception as exc:  # noqa: BLE001 - la unidad se explica
            return CelulaSolarView("INVALID_INPUT", motivo=str(exc))
        try:
            celula = celula_del_dominio(i_l_val, i_s_val, n_val,
                                        voltaje_termico(), area_val, irr_val)
        except EntradaInvalida as exc:
            return CelulaSolarView("INVALID_INPUT", motivo=str(exc))
        return CelulaSolarView(
            "SOLVED", isc=celula.isc, voc=celula.voc, v_mpp=celula.v_mpp,
            i_mpp=celula.i_mpp, p_mpp=celula.p_mpp, ff=celula.ff,
            ff_green=celula.ff_green, eficiencia=celula.eficiencia,
            pasos=tuple(celula.pasos), convencion=celula.convencion)

    # -- CI-9: la realimentacion y la estabilidad (10.7) -----------------------
    def realimentacion(self, a: str, beta: str, mezcla: str, muestreo: str,
                       ri: str = "", ro: str = "",
                       bw: str = "") -> RealimentacionView:
        """El lazo de realimentacion: Af, el error, las impedancias y el BW.

        `a` y `beta` van sin unidad; `ri`/`ro` en ohmios y `bw` en hercios
        (vacios = no se calculan).
        """
        from academic_core.domain.circuits.circuits.contrato import (
            EntradaInvalida,
        )
        from academic_core.domain.circuits.circuits.realimentacion import (
            solve_realimentacion,
        )
        from academic_core.domain.circuits.units import parse_quantity

        def _opcional(texto):
            texto = (texto or "").strip()
            return None if not texto else parse_quantity(texto).to_base()

        try:
            a_val = parse_quantity(a).to_base()
            beta_val = parse_quantity(beta).to_base()
            ri_val = _opcional(ri)
            ro_val = _opcional(ro)
            bw_val = _opcional(bw)
        except Exception as exc:  # noqa: BLE001 - la unidad se explica
            return RealimentacionView("INVALID_INPUT", motivo=str(exc))
        try:
            lazo = solve_realimentacion(a_val, beta_val, mezcla, muestreo,
                                        ri=ri_val, ro=ro_val, bw=bw_val)
        except EntradaInvalida as exc:
            return RealimentacionView("INVALID_INPUT", motivo=str(exc))
        return RealimentacionView(
            "SOLVED", topologia=lazo.topologia, nombre=lazo.nombre, a=lazo.a,
            beta=lazo.beta, t=lazo.t, af=lazo.af, af_ideal=lazo.af_ideal,
            error=lazo.error, sensibilidad=lazo.sensibilidad, rif=lazo.rif,
            rof=lazo.rof, bw_f=lazo.bw_f, pasos=tuple(lazo.pasos),
            convencion=lazo.convencion)

    # -- CI-9: la estabilidad del lazo (10.8) ----------------------------------
    def estabilidad(self, k: str, polos: str, ceros: str = "") -> EstabilidadView:
        """Routh, márgenes, LGR y escalón de `T(s)=K·Π(1+s/ωz)/Π(1+s/ωp)`.

        `k` es la ganancia de continua; `polos` y `ceros` son listas de
        frecuencias separadas por comas (admiten unidad: `1 kHz, 1 MHz`).
        """
        import re

        from academic_core.domain.circuits.circuits.contrato import (
            EntradaInvalida,
        )
        from academic_core.domain.circuits.circuits.estabilidad import (
            solve_estabilidad,
        )
        from academic_core.domain.circuits.units import parse_quantity

        def _lista(texto):
            texto = (texto or "").strip()
            if not texto:
                return ()
            partes = (re.split(r"[,;]", texto) if ("," in texto or ";" in texto)
                      else texto.split())
            return tuple(parse_quantity(parte.strip()).to_base()
                         for parte in partes if parte.strip())

        try:
            k_val = parse_quantity(k).to_base()
            polos_val = _lista(polos)
            ceros_val = _lista(ceros)
            lazo = solve_estabilidad(k_val, polos_val, ceros_val)
        except (EntradaInvalida, ValueError) as exc:
            return EstabilidadView("INVALID_INPUT", motivo=str(exc))
        except Exception as exc:  # noqa: BLE001 - el motor declara su límite
            return EstabilidadView("INVALID_INPUT", motivo=str(exc))
        return EstabilidadView(
            "SOLVED", diagnostico=lazo.diagnostico,
            polos_cerrados=lazo.polos_cerrados,
            routh_veredicto=lazo.routh_veredicto,
            routh_cambios=lazo.routh_cambios, routh_tabla=lazo.routh_tabla,
            margen_fase=lazo.margen_fase,
            margen_ganancia=lazo.margen_ganancia,
            margen_ganancia_db=lazo.margen_ganancia_db,
            omega_cruce_ganancia=lazo.omega_cruce_ganancia,
            omega_cruce_fase=lazo.omega_cruce_fase,
            k_critico=lazo.k_critico, k_critico_bode=lazo.k_critico_bode,
            rango_k=lazo.rango_k, cruces=lazo.cruces,
            asintotas=lazo.asintotas, rupturas=lazo.rupturas,
            zeta=lazo.zeta, zeta_mf=lazo.zeta_mf,
            sobreimpulso=lazo.sobreimpulso,
            sobreimpulso_teorico=lazo.sobreimpulso_teorico,
            asentamiento=lazo.asentamiento,
            verificacion=lazo.verificacion, pasos=tuple(lazo.pasos),
            convencion=lazo.convencion)

    # -- CI-9: la compensacion del lazo (10.8, ola 12) -------------------------
    def compensacion(self, tipo: str, **campos: str) -> CompensacionView:
        """Disena una red de compensacion del 10.8 a partir de sus campos.

        `tipo` es uno de `adelanto`, `retardo`, `polo_dominante`,
        `cero_realimentacion`, `carga_capacitiva` o `doble_polo`. Las
        magnitudes fisicas admiten unidad (`1 kHz`, `10 pF`, `1 Mohm`); los
        angulos y las ganancias adimensionales van como numeros. Los campos
        opcionales vacios dejan que el dominio disene (`cc`, `cf`, `fz`).
        """
        from academic_core.domain.circuits.circuits.compensacion import (
            disena_adelanto,
            disena_carga_capacitiva,
            disena_cero_realimentacion,
            disena_doble_polo,
            disena_polo_dominante,
            disena_retardo,
        )
        from academic_core.domain.circuits.circuits.contrato import (
            EntradaInvalida,
        )
        from academic_core.domain.circuits.units import parse_quantity

        def _q(texto, defecto=None):
            texto = (texto or "").strip()
            if not texto:
                if defecto is None:
                    raise EntradaInvalida("falta un valor")
                texto = defecto
            texto = (texto.replace("Ω", "ohm").replace("Ohm", "ohm")
                     .replace("OHM", "ohm"))
            return parse_quantity(texto).to_base()

        def _opcional(texto):
            texto = (texto or "").strip()
            if not texto:
                return None
            texto = (texto.replace("Ω", "ohm").replace("Ohm", "ohm")
                     .replace("OHM", "ohm"))
            return parse_quantity(texto).to_base()

        def _grados(texto, defecto):
            texto = (texto or "").replace("°", "").strip() or defecto
            return parse_quantity(texto).to_base()

        try:
            t = (tipo or "").strip().lower()
            if t == "adelanto":
                red = disena_adelanto(
                    _grados(campos.get("phi_m"), "45"),
                    _q(campos.get("f_m"), "1 kHz"),
                    _q(campos.get("c"), "10 nF"))
            elif t == "retardo":
                red = disena_retardo(
                    _q(campos.get("beta"), "10"),
                    _q(campos.get("f_p"), "100 Hz"),
                    _q(campos.get("c"), "1 uF"))
            elif t == "polo_dominante":
                red = disena_polo_dominante(
                    _q(campos.get("gm1"), "0.1 mS"),
                    _q(campos.get("gm2"), "1 mS"),
                    _q(campos.get("r1"), "10 Mohm"),
                    _q(campos.get("r2"), "1 Mohm"),
                    _q(campos.get("cl"), "10 pF"),
                    _grados(campos.get("pm_obj"), "60"),
                    _opcional(campos.get("cc")))
            elif t == "cero_realimentacion":
                red = disena_cero_realimentacion(
                    _q(campos.get("rf"), "1 Mohm"),
                    _q(campos.get("cin"), "10 pF"),
                    _q(campos.get("gbw"), "10 MHz"),
                    _grados(campos.get("pm_obj"), "45"),
                    _opcional(campos.get("cf")))
            elif t == "carga_capacitiva":
                red = disena_carga_capacitiva(
                    _q(campos.get("gbw"), "10 MHz"),
                    _q(campos.get("ro"), "50 ohm"),
                    _q(campos.get("cl"), "1 nF"),
                    _q(campos.get("riso"), "0 ohm"),
                    _grados(campos.get("pm_obj"), "45"))
            elif t == "doble_polo":
                red = disena_doble_polo(
                    _q(campos.get("f_dp"), "1 MHz"),
                    _q(campos.get("k"), "10"),
                    _grados(campos.get("pm_obj"), "45"),
                    _opcional(campos.get("fz")))
            else:
                return CompensacionView(
                    "INVALID_INPUT",
                    motivo=f"tipo de compensacion desconocido: {tipo!r}")
        except (EntradaInvalida, ValueError, KeyError, TypeError) as exc:
            return CompensacionView("INVALID_INPUT", motivo=str(exc))
        except Exception as exc:  # noqa: BLE001 - la unidad se explica
            return CompensacionView("INVALID_INPUT", motivo=str(exc))
        return CompensacionView(
            "SOLVED", tipo=red.tipo, filas=red.filas, mf=red.mf,
            mg_db=red.mg_db, omega_c=red.omega_c,
            verificacion=red.verificacion, pasos=tuple(red.pasos),
            convencion=red.convencion)

    # -- CI-9: filtros activos (10.11, olas 13 y 16) -------------------------
    def filtro(self, tipo: str, **campos: str) -> FiltroView:
        """Disena un filtro del 10.11 a partir de sus campos.

        `tipo` es `butterworth`, `chebyshev1`, `chebyshev2`, `eliptico` o
        `bessel`. `respuesta` es `paso_bajo` (por defecto), `paso_alto`,
        `paso_banda`, `rechazo_banda` o `paso_todo`. `fp` y `fs` son
        frecuencias (Hz); en paso banda y rechazo `fp`/`fp2` son los bordes
        de paso y `fs`/`fs2` los de rechazo. `ap_db` y `as_db` son
        atenuaciones (dB); `n` es el orden del prototipo, opcional salvo en
        Bessel y paso todo. Opcionales: `gbw` (y `a0`) para la regla 20·f0·Q
        y el MNA con op-amps de un polo; `c`, la capacidad de referencia;
        `alta_q` (`mfb`, `khn` o `tow-thomas`) para 10 < Q <= 50;
        `serie_r`/`serie_c` (E6, E12, E24, E48, E96) y `tol_r`/`tol_c`
        (en %) para los valores reales. Olas 21–29: `tecnologia` (`rc`,
        `ota`, `gic`, `sc`), `fclk` y `sc_modo` (`bilineal`/`equivalente`),
        `lc` («si») y `r0`, `f2`, `vin_pico`, `sr` (admite `V/us`), `vsat`,
        `vos`, `ib`, `en` (V/√Hz), `in_noise` (A/√Hz), `cmrr` (cociente o
        `dB`), `ro`, `ota_ro`, `ota_gbw`, `ota_sr` (admite `V/us`) y
        `ota_vsat`, `optimiza_bordes`, `serie_optima` y
        `serie_global` («si»), `retardo`, `monte_carlo` (muestras), `semilla`,
        `distribucion` y `tol_g` (%). Ola 28: en `sc`, `q_inj` (carga por
        interruptor, admite `pC`) añade la inyección de carga y `gbw` pasa a
        limitar el asentamiento de cada fase en vez de ser un polo continuo.
        Ola 29: con `ota`, `ota_sr` y `ota_vsat` verifican slew y excursión;
        `sr`/`vsat` y el offset/ruido de entrada no se admiten con `ota`.
        Las magnitudes admiten unidad (`1 kHz`, `10 nF`); las atenuaciones se
        escriben como numeros o con `dB`.
        """
        from academic_core.domain.circuits.circuits.filtros import (
            RESPUESTAS, disena_filtro,
        )
        from academic_core.domain.circuits.circuits.contrato import (
            EntradaInvalida,
        )
        from academic_core.domain.circuits.units import parse_quantity

        def _q(texto, defecto=None):
            texto = (texto or "").strip()
            if not texto:
                if defecto is None:
                    raise EntradaInvalida("falta un valor")
                texto = defecto
            texto = (texto.replace("Ω", "ohm").replace("Ohm", "ohm")
                     .replace("OHM", "ohm"))
            return parse_quantity(texto).to_base()

        def _numero(texto, defecto, que):
            texto = (texto or "").replace("dB", "").replace("db", "")
            texto = texto.replace("%", "").strip()
            if not texto:
                texto = defecto
            try:
                return Decimal(texto.replace(",", "."))
            except Exception as exc:  # noqa: BLE001 - el numero se explica
                raise EntradaInvalida(
                    f"{que} no es un numero: {texto!r}") from exc

        def _opcional(texto):
            texto = (texto or "").strip()
            if not texto:
                return None
            return parse_quantity(texto).to_base()

        def _serie(texto):
            texto = (texto or "").strip().upper()
            return None if texto in ("", "NINGUNA", "-") else texto

        try:
            t = ((tipo or "").strip().lower().replace("-", "")
                 .replace("_", "").replace(" ", ""))
            if t not in ("butterworth", "chebyshev", "chebyshev1",
                         "chebyshevi", "cheby1", "chebyshev2", "chebyshevii",
                         "cheby2", "eliptico", "elíptico", "cauer", "bessel",
                         "besselthomson"):
                return FiltroView(
                    "INVALID_INPUT",
                    motivo=f"tipo de filtro desconocido: {tipo!r}")
            n = (campos.get("n") or "").strip()
            respuesta = (campos.get("respuesta") or "paso_bajo").strip()
            r = respuesta.lower().replace(" ", "_").replace("-", "_")
            if r not in RESPUESTAS:
                return FiltroView(
                    "INVALID_INPUT",
                    motivo=f"respuesta desconocida: {respuesta!r} (las "
                           f"admitidas son {', '.join(RESPUESTAS)})")
            # Valores por defecto de cada respuesta (fp, fs, fp2, fs2): el
            # ejemplo del temario en paso bajo y su espejo en paso alto; en
            # paso banda y rechazo, bordes geometricamente simetricos.
            defectos = {
                "paso_bajo": ("1 kHz", "2 kHz", None, None),
                "paso_alto": ("2 kHz", "1 kHz", None, None),
                "paso_banda": ("900 Hz", "600 Hz", "1100 Hz", "1650 Hz"),
                "rechazo_banda": ("600 Hz", "900 Hz", "1650 Hz", "1100 Hz"),
                "paso_todo": ("1 kHz", "2 kHz", None, None),
            }[r]
            dos_bordes = r in ("paso_banda", "rechazo_banda")
            por_retardo = r == "paso_todo" and (campos.get("retardo") or "").strip()
            filtro = disena_filtro(
                t, None if por_retardo else _q(campos.get("fp"), defectos[0]),
                _numero(campos.get("ap_db"), "1", "la atenuacion"),
                _q(campos.get("fs"), defectos[1]),
                _numero(campos.get("as_db"), "40", "la atenuacion"),
                n=(Decimal(n.replace(",", ".")) if n else None),
                gbw=_opcional(campos.get("gbw")),
                c=_q(campos.get("c"), "10 nF"),
                respuesta=r,
                fp2=_q(campos.get("fp2"), defectos[2]) if dos_bordes else None,
                fs2=_q(campos.get("fs2"), defectos[3]) if dos_bordes else None,
                alta_q=(campos.get("alta_q") or "mfb").strip().lower(),
                serie_r=_serie(campos.get("serie_r")),
                serie_c=_serie(campos.get("serie_c")),
                tol_r=_numero(campos.get("tol_r"), "1", "la tolerancia")
                / Decimal(100),
                tol_c=_numero(campos.get("tol_c"), "5", "la tolerancia")
                / Decimal(100),
                a0=_numero(campos.get("a0"), "100000", "A0"),
                **_extras_filtro(campos, r, _opcional, _numero))
        except (EntradaInvalida, ValueError, KeyError, TypeError) as exc:
            return FiltroView("INVALID_INPUT", motivo=str(exc))
        except Exception as exc:  # noqa: BLE001 - la unidad se explica
            return FiltroView("INVALID_INPUT", motivo=str(exc))
        return FiltroView(
            "SOLVED", tipo=filtro.tipo, respuesta=filtro.respuesta,
            orden=filtro.orden,
            ap_real=filtro.ap_real, as_real=filtro.as_real,
            ganancia=filtro.ganancia, filas=filtro.filas, bode=filtro.bode,
            etapas=filtro.etapas, metricas=filtro.metricas,
            verificacion=filtro.verificacion, pasos=tuple(filtro.pasos),
            convencion=filtro.convencion,
            sensibilidades=filtro.sensibilidades)

    # -- CI-9: osciladores y temporizadores (10.10) --------------------------
    def _oscilador_dominio(self, tipo: str, **campos: str):
        """Disena un oscilador o temporizador del 10.10.

        `tipo` es `wien`, `cuadratura`, `desfase_rc`, `colpitts`, `hartley`,
        `cristal`, `schmitt`, `triangular`, `555_astable` o
        `555_monostable`. Las magnitudes admiten unidad (`10 kohm`,
        `16 nF`, `10 uH`, `1 MHz`); las ganancias, `M` y `Av` van como
        numeros. Los campos opcionales vacios dejan que el dominio aplique
        su defecto o declare la condicion sin comprobarla.
        """
        from academic_core.domain.circuits.circuits.contrato import (
            EntradaInvalida,
        )
        from academic_core.domain.circuits.circuits.osciladores import (
            disena_555_astable, disena_555_monostable, disena_colpitts,
            disena_cristal, disena_cuadratura, disena_desfase_rc,
            disena_hartley, disena_schmitt, disena_triangular, disena_wien,
        )
        from academic_core.domain.circuits.units import parse_quantity

        def _q(texto, defecto=None):
            texto = (texto or "").strip()
            if not texto:
                if defecto is None:
                    raise EntradaInvalida("falta un valor")
                texto = defecto
            texto = (texto.replace("Ω", "ohm").replace("Ohm", "ohm")
                     .replace("OHM", "ohm"))
            # El parser no conoce V/us; el slew-rate sí es una magnitud
            # física y se convierte aquí, sin dejar que la UI escriba un
            # número en unidades que el dominio no entiende.
            bajo = texto.lower().replace("µ", "u").replace("\u03bc", "u").replace(" ", "")
            if bajo.endswith("v/us"):
                factor = bajo[:-4] or "1"
                try:
                    return (Decimal(factor.replace(",", "."))
                            * Decimal(1_000_000))
                except Exception as exc:  # noqa: BLE001
                    raise EntradaInvalida(
                        f"el slew-rate no es un numero: {texto!r}") from exc
            return parse_quantity(texto).to_base()

        def _opcional(texto):
            texto = (texto or "").strip()
            if not texto:
                return None
            return _q(texto)

        try:
            t = ((tipo or "").strip().lower().replace("-", "")
                 .replace("_", "").replace(" ", ""))
            if t in ("wien", "puentewien"):
                osc = disena_wien(
                    _q(campos.get("r"), "10 kohm"),
                    _q(campos.get("c"), "16 nF"),
                    _q(campos.get("rg"), "10 kohm"),
                    _opcional(campos.get("rf")))
            elif t in ("cuadratura", "quadrature"):
                osc = disena_cuadratura(
                    _q(campos.get("r"), "10 kohm"),
                    _q(campos.get("c"), "10 nF"),
                    _q(campos.get("av"), "1"))
            elif t in ("desfaserc", "rc", "desfase"):
                osc = disena_desfase_rc(
                    _q(campos.get("r"), "10 kohm"),
                    _q(campos.get("c"), "10 nF"),
                    _q(campos.get("av"), "29"))
            elif t in ("colpitts",):
                osc = disena_colpitts(
                    _q(campos.get("l"), "10 uH"),
                    _q(campos.get("c1"), "1 nF"),
                    _q(campos.get("c2"), "1 nF"),
                    _opcional(campos.get("gm")),
                    _opcional(campos.get("r")))
            elif t in ("hartley",):
                osc = disena_hartley(
                    _q(campos.get("l1"), "100 uH"),
                    _q(campos.get("l2"), "100 uH"),
                    _q(campos.get("c"), "100 pF"),
                    _q(campos.get("m"), "0"),
                    _opcional(campos.get("gm")),
                    _opcional(campos.get("r")))
            elif t in ("cristal", "crystal"):
                osc = disena_cristal(
                    _q(campos.get("ls"), "1 H"),
                    _q(campos.get("cs"), "0.01 pF"),
                    _q(campos.get("c0"), "5 pF"),
                    _opcional(campos.get("rs")),
                    _opcional(campos.get("cl")))
            elif t in ("schmitt", "astableschmitt"):
                osc = disena_schmitt(
                    _q(campos.get("r"), "10 kohm"),
                    _q(campos.get("c"), "10 nF"),
                    _q(campos.get("r1"), "10 kohm"),
                    _q(campos.get("r2"), "20 kohm"),
                    _opcional(campos.get("vsat")),
                    _opcional(campos.get("sr")))
            elif t in ("triangular", "triangularcuadrada"):
                osc = disena_triangular(
                    _q(campos.get("r"), "10 kohm"),
                    _q(campos.get("c"), "10 nF"),
                    _q(campos.get("r1"), "10 kohm"),
                    _q(campos.get("r2"), "20 kohm"),
                    _opcional(campos.get("vsat")),
                    _opcional(campos.get("sr")))
            elif t in ("555astable", "astable555"):
                osc = disena_555_astable(
                    _q(campos.get("ra"), "4.7 kohm"),
                    _q(campos.get("rb"), "10 kohm"),
                    _q(campos.get("c"), "10 nF"),
                    _opcional(campos.get("vcc")))
            elif t in ("555monostable", "monostable555", "monoestable"):
                osc = disena_555_monostable(
                    _q(campos.get("r"), "10 kohm"),
                    _q(campos.get("c"), "10 uF"))
            else:
                raise EntradaInvalida(
                    f"tipo de oscilador desconocido: {tipo!r}")
        except (EntradaInvalida, ValueError, KeyError, TypeError) as exc:
            raise EntradaInvalida(str(exc)) from exc
        except Exception as exc:  # noqa: BLE001 - la unidad se explica
            raise EntradaInvalida(str(exc)) from exc
        return osc

    def oscilador(self, tipo: str, **campos: str) -> OsciladorView:
        """Disena un oscilador o temporizador del 10.10."""
        try:
            osc = self._oscilador_dominio(tipo, **campos)
        except Exception as exc:  # noqa: BLE001
            return OsciladorView("INVALID_INPUT", motivo=str(exc))
        return OsciladorView(
            "SOLVED", tipo=osc.tipo, f0=osc.f0, periodo=osc.periodo,
            ganancia_minima=osc.ganancia_minima, ganancia=osc.ganancia,
            margen=osc.margen, t_alto=osc.t_alto, t_bajo=osc.t_bajo,
            duty=osc.duty, amplitud=osc.amplitud,
            amplitud_salida=osc.amplitud_salida, filas=osc.filas,
            verificacion=osc.verificacion, pasos=tuple(osc.pasos),
            convencion=osc.convencion, armonicos=osc.armonicos,
            thd=osc.thd, motivo=osc.motivo)

    def verifica_oscilador(self, tipo: str,
                           **campos: str) -> VerificacionOsciladorView:
        """Verifica un oscilador por transitorio, FFT y Monte Carlo (10.10)."""
        from academic_core.domain.circuits.circuits.osciladores_verificacion import (
            verifica_oscilador as _verifica,
        )
        try:
            muestras = int(campos.pop("muestras", 256) or 256)
            ciclos = int(campos.pop("ciclos", 10) or 10)
            semilla = int(campos.pop("semilla", 20261023) or 20261023)
            mc_muestras = int(campos.pop("mc_muestras", 200) or 200)
            tolerancia = Decimal(
                str(campos.pop("tolerancia", "0.05") or "0.05").replace(",", "."))
            osc = self._oscilador_dominio(tipo, **campos)
            ver = _verifica(
                osc, muestras=muestras, ciclos=ciclos,
                tolerancia=tolerancia, semilla=semilla,
                mc_muestras=mc_muestras)
        except Exception as exc:  # noqa: BLE001
            return VerificacionOsciladorView("INVALID_INPUT", motivo=str(exc))
        filas = [("f fórmula", str(ver.f_formula))]
        if ver.f_cruces is not None:
            filas.append(("f por cruces", str(ver.f_cruces)))
        if ver.f_fft is not None:
            filas.append(("f por FFT", str(ver.f_fft)))
        if ver.error_cruces is not None:
            filas.append(("error de cruces", f"{ver.error_cruces * Decimal(100)} %"))
        if ver.thd_fft is not None:
            filas.append(("THD FFT", f"{ver.thd_fft * Decimal(100)} %"))
        if ver.thd_teorica is not None:
            filas.append(("THD teórica", f"{ver.thd_teorica * Decimal(100)} %"))
        if ver.pulso is not None:
            filas.append(("anchura del pulso", f"{ver.pulso} s"))
        for k, amplitud in ver.armonicos_fft:
            filas.append((f"armónico {k}", f"{amplitud * Decimal(100)} %"))
        mc = ver.montecarlo
        if mc is not None:
            filas.extend([
                ("MC media", str(mc.media)),
                ("MC desviación", str(mc.desviacion)),
                ("MC mínimo", str(mc.minimo)),
                ("MC máximo", str(mc.maximo)),
                ("MC dentro del 5 %", f"{mc.dentro_5 * Decimal(100)} %"),
                ("MC muestras", str(mc.muestras)),
                ("MC semilla", str(mc.semilla)),
            ])
        return VerificacionOsciladorView(
            "SOLVED", tipo=ver.tipo, f_formula=ver.f_formula,
            f_cruces=ver.f_cruces, f_fft=ver.f_fft,
            error_cruces=ver.error_cruces, error_fft=ver.error_fft,
            thd_fft=ver.thd_fft, thd_teorica=ver.thd_teorica,
            armonicos_fft=ver.armonicos_fft, pulso=ver.pulso,
            mc_nominal=mc.nominal if mc is not None else None,
            mc_media=mc.media if mc is not None else None,
            mc_desviacion=mc.desviacion if mc is not None else None,
            mc_minimo=mc.minimo if mc is not None else None,
            mc_maximo=mc.maximo if mc is not None else None,
            mc_dentro_5=mc.dentro_5 if mc is not None else None,
            mc_histograma=mc.histograma if mc is not None else (),
            mc_muestras=mc.muestras if mc is not None else 0,
            mc_semilla=mc.semilla if mc is not None else 0,
            mc_tolerancia=mc.tolerancia if mc is not None else None,
            filas=tuple(filas), verificacion=ver.verificacion,
            pasos=ver.pasos, convencion=ver.convencion,
            motivo=ver.motivo)

    # -- CI-9: el laser de semiconductor (9.7) --------------------------------
    def laser(self, n: str, L_um: str, m: str, r1: str, r2: str,
              alpha_i: str, gamma: str, a: str, n_tr: str, tau: str,
              eta_i: str, w: str, d: str, i: str) -> LaserView:
        """El laser: umbral, eficiencia diferencial y potencia (§9.7).

        La cavidad, la anchura y el espesor van en unidades de longitud
        (se pasan a micrometros); `alpha_i` en cm⁻¹, `a` en cm², `n_tr` en
        cm⁻³ y `tau` en segundos, todos como numeros (declarado).
        """
        from academic_core.domain.circuits.circuits.contrato import (
            EntradaInvalida,
        )
        from academic_core.domain.circuits.circuits.optoelectronica import (
            solve_laser,
        )
        from academic_core.domain.circuits.units import parse_quantity
        try:
            um = Decimal(1_000_000)
            n_val = parse_quantity(n).to_base()
            L_val = parse_quantity(L_um).to_base() * um
            m_val = parse_quantity(m).to_base()
            r1_val = parse_quantity(r1).to_base()
            r2_val = parse_quantity(r2).to_base()
            alpha_val = parse_quantity(alpha_i).to_base()
            gamma_val = parse_quantity(gamma).to_base()
            a_val = parse_quantity(a).to_base()
            n_tr_val = parse_quantity(n_tr).to_base()
            tau_val = parse_quantity(tau).to_base()
            eta_val = parse_quantity(eta_i).to_base()
            w_val = parse_quantity(w).to_base() * um
            d_val = parse_quantity(d).to_base() * um
            i_val = parse_quantity(i).to_base()
        except Exception as exc:  # noqa: BLE001 - la unidad se explica
            return LaserView("INVALID_INPUT", motivo=str(exc))
        try:
            laser = solve_laser(n_val, L_val, m_val, r1_val, r2_val, alpha_val,
                                gamma_val, a_val, n_tr_val, tau_val, eta_val,
                                w_val, d_val, i_val)
        except EntradaInvalida as exc:
            return LaserView("INVALID_INPUT", motivo=str(exc))
        return LaserView(
            "SOLVED", lam_um=laser.lam_um, d_lam_um=laser.d_lam_um,
            alpha_m=laser.alpha_m, g_th=laser.g_th, n_th=laser.n_th,
            i_th=laser.i_th, eta_d=laser.eta_d, pendiente=laser.pendiente,
            potencia=laser.potencia, encendido=laser.encendido,
            pasos=tuple(laser.pasos), convencion=laser.convencion)

    # -- CI-9: la conmutacion del BJT (9.4) ------------------------------------
    def conmutacion_bjt(self, v_i: str, v_be_on: str, r_b: str, c_be: str,
                        i_b1: str, i_b2: str, i_cs: str, beta: str,
                        tau_f: str) -> ConmutacionBJTView:
        """Los cuatro tiempos del BJT por control de carga ✓ (§9.4.1 ✓).

        Da el retardo ✓, la subida ✓, el almacenamiento ✓ y la caida ✓,
        la carga de base de cada fase ✓ y la verificacion por el motor de
        transitorios ✓ (el segundo camino ✓).
        """
        from academic_core.domain.circuits.circuits.contrato import (
            EntradaInvalida,
        )
        from academic_core.domain.circuits.circuits.control_carga import (
            solve_conmutacion_bjt,
        )
        from academic_core.domain.circuits.units import parse_quantity
        try:
            valores = [parse_quantity(v).to_base()
                       for v in (v_i, v_be_on, r_b, c_be, i_b1, i_b2, i_cs,
                                 beta, tau_f)]
        except Exception as exc:  # noqa: BLE001 — la unidad se explica
            return ConmutacionBJTView("INVALID_INPUT", motivo=str(exc))
        try:
            solucion = solve_conmutacion_bjt(*valores)
        except EntradaInvalida as exc:
            return ConmutacionBJTView("INVALID_INPUT", motivo=str(exc))
        verificacion = solucion.verificacion
        return ConmutacionBJTView(
            "SOLVED",
            td=solucion.td,
            tr=solucion.tr,
            ts=solucion.ts,
            tf=solucion.tf,
            tau_b=solucion.tau_b,
            q_sat=solucion.q_sat,
            q_x=solucion.q_x,
            pasos=tuple((p.fase, p.t, p.q, p.i_c) for p in solucion.pasos),
            verificacion=(verificacion.estado if verificacion else ""),
            desviacion=(verificacion.desviacion_maxima if verificacion
                        else None),
            convencion_subida=solucion.convencion_subida,
            convencion_caida=solucion.convencion_caida,
        )

    # -- CI-7: el trazador de curvas (§8.10) ------------------------------------
    def trazador(self, dispositivo: str, campos: dict) -> TrazadorView:
        """Las características de un diodo, un BJT o un MOSFET (§8.10).

        ``campos`` trae cadenas con unidad («1e-14 A», «10 V»); los escalones
        de la familia van separados por comas («10 uA, 20 uA»). El límite de
        potencia vacío quiere decir sin límite.
        """
        from academic_core.domain.circuits.circuits import trazador as T
        from academic_core.domain.circuits.circuits.contrato import (
            EntradaInvalida,
        )
        from academic_core.domain.circuits.units import parse_quantity

        def q(clave):
            return parse_quantity(str(campos[clave])).to_base()

        def lista(clave):
            return tuple(parse_quantity(t.strip()).to_base()
                         for t in str(campos[clave]).split(",") if t.strip())

        def p_max():
            texto = str(campos.get("p_max", "") or "").strip()
            return parse_quantity(texto).to_base() if texto else None

        def n(clave, defecto):
            texto = str(campos.get(clave, "") or "").strip()
            return int(texto) if texto else defecto

        try:
            if dispositivo == "diodo":
                r = T.traza_diodo(q("i_s"), q("n"), q("vt"), q("v_min"), q("v_max"),
                                  n("puntos", 101), p_max())
            elif dispositivo == "bjt":
                r = T.traza_bjt(campos.get("polaridad", "NPN"), q("i_s"), q("beta_f"),
                                q("beta_r"), q("n_f"), q("n_r"), q("vt"), q("x_max"),
                                lista("escalones"), n("puntos", 61), p_max())
            elif dispositivo == "mosfet":
                r = T.traza_mosfet(campos.get("polaridad", "NMOS"), q("kp"), q("vto"),
                                   q("lambda"), q("x_max"), lista("escalones"),
                                   n("puntos", 81), p_max())
            else:
                return TrazadorView("INVALID_INPUT",
                                    motivo=f"dispositivo {dispositivo!r}: diodo, bjt o mosfet")
        except KeyError as exc:
            return TrazadorView("INVALID_INPUT", motivo=f"falta el campo {exc}")
        except EntradaInvalida as exc:
            return TrazadorView("INVALID_INPUT", motivo=str(exc))
        except Exception as exc:  # noqa: BLE001 — la unidad mal escrita se explica
            return TrazadorView("INVALID_INPUT", motivo=str(exc))
        return TrazadorView(
            r.status, dispositivo=r.dispositivo, eje_x=r.eje_x, eje_y=r.eje_y,
            curvas=tuple((c.parametro, c.puntos, c.corte) for c in r.curvas),
            hiperbola=r.hiperbola, p_max=r.p_max, verificacion=r.verificacion,
            avisos=r.avisos, convencion=r.convencion)

    # -- CI-7: los parámetros S (§17.5) -----------------------------------------
    def parametros_s(self, project: str, circuit_name: str, puerta1: tuple,
                     puerta2: tuple, f_inicio: str, puntos_por_decada: int,
                     n_puntos: int, z0: str = "50 ohm") -> ParametrosSView:
        """S(f) entre dos puertas del circuito guardado, con su segundo camino."""
        from academic_core.domain.circuits.ac.bode import log_frequencies
        from academic_core.domain.circuits.circuits.contrato import (
            EntradaInvalida,
        )
        from academic_core.domain.circuits.circuits.parametros_s import (
            parametros_s,
        )
        from academic_core.domain.circuits.units import parse_quantity
        try:
            circuito, _biblioteca = self._circuito_y_biblioteca(project, circuit_name)
            frecuencias = [f.to_base() if hasattr(f, "to_base") else f
                           for f in log_frequencies(f_inicio, int(puntos_por_decada),
                                                    int(n_puntos))]
            r = parametros_s(circuito, tuple(puerta1), tuple(puerta2), frecuencias,
                             parse_quantity(z0).to_base())
        except EntradaInvalida as exc:
            return ParametrosSView("INVALID_INPUT", motivo=str(exc))
        except Exception as exc:  # noqa: BLE001 — la entrada mal escrita se explica
            return ParametrosSView("INVALID_INPUT", motivo=str(exc))
        return ParametrosSView(
            r.status, z0=r.z0,
            puntos=tuple((p.frecuencia, p.s11, p.s12, p.s21, p.s22, p.segundo,
                          p.desviacion) for p in r.puntos),
            fallidos=r.puntos_fallidos, reciproca=r.reciproca, avisos=r.avisos,
            convencion=r.convencion)

    # -- CI-9: la etapa con transistor y su respuesta (9.7) ----------------------
    def etapa(self, project: str, circuit_name: str, entrada: str, salida: str,
              frecuencia: str = "1 kHz") -> EtapaView:
        """La ganancia de la etapa en alterna y los parametros incrementales ✓.

        El motor resuelve la etapa alrededor del punto de trabajo ✓ (con el
        modelo incremental de cada dispositivo ✓) y aqui se lee la ganancia
        ``V_salida / V_entrada`` ✓ con su modulo en dB ✓ y su fase ✓.
        """
        from academic_core.domain.circuits.ac.small_signal import (
            solve_small_signal_ac,
        )
        from academic_core.domain.circuits.ac.solution import ACStatus
        from academic_core.domain.circuits.math.logarithm import decimal_log10
        from academic_core.domain.circuits.math.trig import make_context
        circuito, _biblioteca = self._circuito_y_biblioteca(project, circuit_name)
        try:
            resultado = solve_small_signal_ac(circuito, frecuencia)
        except Exception as exc:  # noqa: BLE001 — el motor explica su error
            return EtapaView("UNSUPPORTED", motivo=str(exc))
        if resultado.status != ACStatus.SOLVED:
            return EtapaView("UNSUPPORTED",
                              "; ".join(resultado.diagnostics) or str(resultado.status))
        v_in = resultado.voltage_of(entrada)
        v_out = resultado.voltage_of(salida)
        if v_in is None or v_out is None:
            return EtapaView("UNSUPPORTED", motivo=(
                "no se pudo leer la tension en la entrada o en la salida"))
        if v_in.is_zero_exact():
            return EtapaView("UNSUPPORTED", motivo=(
                f"la tension de alterna en {entrada} es nula: no hay excitacion"))
        try:
            ganancia = v_out / v_in
        except ZeroDivisionError:
            return EtapaView("UNSUPPORTED", motivo=(
                "la ganancia no se puede calcular: la entrada es nula"))
        if ganancia.is_zero_exact():
            return EtapaView("UNSUPPORTED", motivo="la ganancia es cero")
        ctx = make_context()
        magnitud = ganancia.modulus()
        ganancia_db = Decimal(20) * decimal_log10(magnitud, ctx)
        fase = ganancia.phase() * Decimal(180) / Decimal("3.14159265358979323846264338327950288")
        dispositivos = []
        for b in resultado.bjt_parameters:
            # La salida del BJT la fija la Early: r_o = 1/g_F ✓.
            r_salida = (Decimal(1) / b.g_F) if b.g_F > 0 else ""
            dispositivos.append((b.ref, "BJT " + b.polarity, b.r_pi, b.g_m,
                                 r_salida))
        for m in resultado.mosfet_parameters:
            # La puerta no drena corriente: su resistencia de entrada es infinita ✓.
            r_salida = (Decimal(1) / m.g_ds) if m.g_ds > 0 else ""
            dispositivos.append((m.ref, "MOSFET " + m.polarity, "inf", m.g_m,
                                 r_salida))
        return EtapaView("SOLVED", ganancia_db, fase, str(frecuencia),
                          tuple(dispositivos))

    # -- CI-9: el panel de hipotesis (4.6) ---------------------------------------
    def panel_hipotesis(self, project: str, circuit_name: str,
                        v_gamma: str = "0.7") -> HipotesisView:
        """Las hipotesis sobre los diodos y lo que el motor dice de cada una ✓.

        El modelo por defecto es el **VGAMMA** con el ``Vγ`` indicado ✓ (una
        simplificacion declarada ✓): el ideal daria infinitas soluciones ✓.
        """
        from academic_core.domain.circuits.circuits.tramos import (
            ModeloDiodo,
            panel_hipotesis,
        )
        from fractions import Fraction as _F
        circuito, _biblioteca = self._circuito_y_biblioteca(project, circuit_name)
        diodos = [c for c in circuito.components if c.type.upper() == "D"]
        if not diodos:
            return HipotesisView("UNSUPPORTED", (), "el circuito no tiene diodos")
        modelos = {c.ref: ModeloDiodo(ref=c.ref, kind="VGAMMA",
                                     vgamma=_F(v_gamma)) for c in diodos}
        try:
            lineas, consistente = panel_hipotesis(circuito, modelos)
        except Exception as exc:  # noqa: BLE001 — el motor explica su error
            return HipotesisView("UNSUPPORTED", (), str(exc))
        return HipotesisView(
            "SOLVED",
            tuple((h.ref, h.estado, h.veredicto, h.alternativa) for h in lineas),
            "",
            tuple(sorted(consistente.items())))

    def prueba_hipotesis(self, project: str, circuit_name: str, estado: dict,
                         v_gamma: str = "0.7") -> HipotesisView:
        """Prueba una hipotesis **concreta** (el boton "probar el otro estado") ✓."""
        from academic_core.domain.circuits.circuits.tramos import (
            ModeloDiodo,
            prueba_estado,
        )
        from fractions import Fraction as _F
        circuito, _biblioteca = self._circuito_y_biblioteca(project, circuit_name)
        diodos = [c for c in circuito.components if c.type.upper() == "D"]
        modelos = {c.ref: ModeloDiodo(ref=c.ref, kind="VGAMMA",
                                      vgamma=_F(Decimal(v_gamma)))
                   for c in diodos}
        try:
            ok, motivo, _inf, _sust = prueba_estado(circuito, modelos, dict(estado))
        except Exception as exc:  # noqa: BLE001 — el motor explica su error
            return HipotesisView("UNSUPPORTED", (), str(exc))
        lineas = tuple((ref, est, "confirmada" if ok else "refutada", "")
                       for ref, est in sorted(dict(estado).items()))
        return HipotesisView("SOLVED" if ok else "UNSUPPORTED", lineas, motivo,
                             tuple(sorted(dict(estado).items())))

    # -- CI-7: las asintotas del Bode (17.5) --------------------------------------
    def asintotas_bode(self, circuito, entrada: str, salida: str,
                       comun: str, simbolos: dict | None = None) -> IvView:
        """Las asintotas de la magnitud del circuito, en cadenas planas.

        El dominio encadena el puente circuito -> H(s) con las esquinas y la
        magnitud asintotica ya certificadas ✓; aqui solo se aplana ✓.
        """
        from academic_core.domain.circuits.circuits.asintotas import (
            asintotas_de_circuito,
        )
        try:
            resultado = asintotas_de_circuito(circuito, entrada, salida, comun,
                                              simbolos)
        except Exception as exc:  # noqa: BLE001 — el motor explica su error
            return IvView("UNSUPPORTED", str(exc))
        pendientes = sorted({a.pendiente for a in resultado.asintotas})
        return IvView("SOLVED", resultado.detalle, resultado,
                      " · ".join(f"pendiente {p:+d} dB/dec" for p in pendientes))

    # -- CI-7: la regla de Mason (CI-CT-15) ----------------------------------------
    def mason(self, project: str, circuit_name: str, entrada: str,
              salida: str) -> MasonView:
        """Los terminos de la regla de Mason del circuito, en cadenas planas.

        El dominio enumera los **caminos directos**, los **lazos** y sus
        **cofactores**, y da ``T = (Σ P_k·Δ_k)/Δ`` ✓; aqui solo se aplana para
        la vista ✓.
        """
        from academic_core.domain.circuits.circuits.diagrama_bloques import (
            construye_bloques,
            mason_terminos,
        )
        circuito, _biblioteca = self._circuito_y_biblioteca(project, circuit_name)
        try:
            diagrama = construye_bloques(circuito, entrada=entrada, salida=salida)
            terminos = mason_terminos(diagrama, entrada, salida)
        except Exception as exc:  # noqa: BLE001 — el motor explica su error
            return MasonView("UNSUPPORTED", str(exc))
        return MasonView(terminos.estado, terminos.motivo, terminos.to_dict())

    # -- structural circuit analysis (F7-B8) --------------------------------------
    def analyze_circuit_structure(
        self,
        project: str,
        circuit_name: str,
        target_terminals: tuple[str, str] | None = None,
        at: str | None = None,
    ):
        circuit = self.repo.load_circuit(project, circuit_name)
        if circuit is None:
            raise ValueError(f"unknown circuit: {circuit_name}")
        from academic_core.domain.circuits.structural import StructuralCircuitAnalyzer
        analyzer = StructuralCircuitAnalyzer()
        return analyzer.analyze(circuit, target_terminals=target_terminals, at=at)

    def analyze_circuit(
        self,
        circuit: Circuit,
        target_terminals: tuple[str, str] | None = None,
        at: str | None = None,
    ):
        from academic_core.domain.circuits.structural import StructuralCircuitAnalyzer
        analyzer = StructuralCircuitAnalyzer()
        return analyzer.analyze(circuit, target_terminals=target_terminals, at=at)

    # -- electronics knowledge recognition (F8-A) ---------------------------------
    def recognize_electronics_concepts(
        self,
        circuit: Circuit,
        target_terminals: tuple[str, str] | None = None,
        at: str | None = None,
    ):
        """B8 structural plan -> deterministic electronics concept candidates.

        Adapter only: builds on `analyze_circuit`'s certified B8 plan, never
        re-derives or modifies structural recognition.
        """
        from academic_core.domain.electronics import ElectronicsConceptRecognizer
        plan = self.analyze_circuit(circuit, target_terminals=target_terminals, at=at)
        candidates = ElectronicsConceptRecognizer().recognize(plan)
        return plan, candidates
