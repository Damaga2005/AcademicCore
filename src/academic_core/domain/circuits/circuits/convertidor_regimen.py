# SPDX-License-Identifier: MIT
"""Un convertidor DC-DC en régimen permanente: formas de onda, esfuerzos, pérdidas y pequeña señal.

Las ondas salen de la solución periódica exacta de ``convertidores`` (exponencial de matriz por tramos), con la
resistencia de la bobina, del interruptor, del diodo y del condensador dentro del circuito. El balance de energía
(lo que entra, lo que sale y lo que disipa cada pieza) se comprueba aparte: no se usa para calcular nada.

``carga`` es el camino aproximado de los libros (corrientes triangulares): sirve para recorrer muchas cargas de una vez.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal

from academic_core.domain.circuits.circuits.contrato import EntradaInvalida, con_precision
from academic_core.domain.circuits.circuits.convertidores import (
    _aplica, _kcrit, _m_ideal, _mapa, _modos_ccm, _periodico,
)
from academic_core.domain.circuits.control.discrete import matrix_exponential
from academic_core.domain.circuits.math.trig import decimal_sqrt

D0, D1 = Decimal(0), Decimal(1)
DOS_ESTADOS = ("buck", "boost", "buckboost")
TOPOLOGIAS = (*DOS_ESTADOS, "cuk", "sepic")
#: Pasos por tramo: con ellos la regla de Simpson cierra el balance de energía mejor que 1e-6.
PASOS = 60


@dataclass(frozen=True)
class Convertidor:
    top: str
    vg: Decimal
    f: Decimal
    l: Decimal
    c: Decimal
    r: Decimal
    rl: Decimal = D0          # de la bobina
    ron: Decimal = D0         # del interruptor
    vf: Decimal = D0          # del diodo
    rd: Decimal = D0          # en serie con el diodo, o la del MOSFET que lo sustituye
    esr: Decimal = D0         # del condensador de salida
    sincrono: bool = False
    l2: Decimal = D0
    c1: Decimal = D0

    def __post_init__(self) -> None:
        if self.top not in TOPOLOGIAS:
            raise EntradaInvalida("topología: buck, boost, buckboost, cuk o sepic")
        if min(self.vg, self.f, self.l, self.c, self.r) <= 0 or min(self.rl, self.ron, self.vf, self.rd, self.esr) < 0:
            raise EntradaInvalida("V_g, f, L, C y R tienen que ser mayores que cero, y las resistencias parásitas no negativas")
        if self.top not in DOS_ESTADOS:
            if min(self.l2, self.c1) <= 0:
                raise EntradaInvalida("hacen falta L_2 y C_1 mayores que cero")
            if max(self.rl, self.ron, self.vf, self.rd, self.esr) > 0:
                raise EntradaInvalida("en Ćuk y SEPIC el motor solo tiene el modelo sin pérdidas")

    @property
    def p(self) -> dict:
        return {"Vg": self.vg, "L": self.l, "C": self.c, "R": self.r, "RL": self.rl, "Ron": self.ron, "VF": self.vf, "RD": self.rd, "ESR": self.esr, "L2": self.l2, "C1": self.c1}

    @property
    def inductancia(self) -> Decimal:
        """La que decide el modo: en Ćuk y SEPIC, las dos en paralelo."""
        return self.l if self.top in DOS_ESTADOS else self.l * self.l2 / (self.l + self.l2)

    @property
    def k(self) -> Decimal:
        return 2 * self.inductancia * self.f / self.r


def k_critica(top: str, d: Decimal) -> Decimal:
    return _kcrit("buckboost" if top in ("cuk", "sepic") else top, d)


def ganancia(top: str, d: Decimal, k: Decimal) -> tuple[Decimal, str]:
    """M(D, K) sin pérdidas y el modo en que trabaja."""
    if k >= k_critica(top, d):
        return _m_ideal(top, d), "CCM"
    if top == "buck":
        return 2 / (1 + decimal_sqrt(1 + 4 * k / (d * d))), "DCM"
    if top == "boost":
        return (1 + decimal_sqrt(1 + 4 * d * d / k)) / 2, "DCM"
    return d / decimal_sqrt(k), "DCM"


@dataclass
class Regimen:
    """Las ondas de un periodo y lo que se mide en ellas. ``ondas``: t, iL, vL, vQ, iQ, iD, iC, iG y vo; en Ćuk y SEPIC, también iL2."""

    d: Decimal
    modo: str
    d2: Decimal
    ondas: dict[str, list[Decimal]] = field(default_factory=dict)
    medias: dict[str, Decimal] = field(default_factory=dict)
    eficaces: dict[str, Decimal] = field(default_factory=dict)
    picos: dict[str, tuple[Decimal, Decimal]] = field(default_factory=dict)
    perdidas: dict[str, Decimal] = field(default_factory=dict)       # bobina, interruptor, diodo, condensador
    p_entrada: Decimal = D0
    p_salida: Decimal = D0
    descuadre: Decimal = D0                                          # |entra − sale − se pierde| / entra
    i_encender: Decimal = D0                                         # la del interruptor al cerrarse y al abrirse
    i_apagar: Decimal = D0
    v_corte: Decimal = D0                                            # la que aguanta recién abierto


def _ondas(cv: Convertidor, x, m, fase: str) -> dict[str, Decimal]:
    """Todo lo que se puede medir en un instante, a partir del estado y de las ecuaciones del tramo."""
    a, b = m
    dx = [sum((a[i][j] * x[j] for j in range(len(x))), D0) + b[i] for i in range(len(x))]
    top, vg = cv.top, cv.vg
    if top in DOS_ESTADOS:
        i, vc = x
        llega = i if fase == "off" or top == "buck" else D0
        ic = cv.c * dx[1]
        vo = vc + cv.esr * ic
        iq, id_ = (i, D0) if fase == "on" else (D0, i if fase == "off" else D0)
        arriba = {"buck": vg, "boost": vo, "buckboost": vg + vo}[top]
        vq = cv.ron * i if fase == "on" else arriba + cv.vf + cv.rd * i if fase == "off" else {"buck": vg - vo, "boost": vg, "buckboost": vg}[top]
        return {"iL": i, "vL": cv.l * dx[0], "vQ": vq, "iQ": iq, "iD": id_, "iC": ic, "iG": i if top == "boost" else iq, "vo": vo, "_llega": llega}
    i1, i2, vc1, vo = x
    ambos = i1 + i2
    iq, id_ = (ambos, D0) if fase == "on" else (D0, ambos)
    return {"iL": i1, "iL2": i2, "vL": cv.l * dx[0], "vQ": D0 if fase == "on" else vc1 + (vo if top == "sepic" else D0), "iQ": iq, "iD": id_, "iC": cv.c * dx[3], "iG": i1, "vo": vo}


def _simpson(ys: list[Decimal], h: Decimal) -> Decimal:
    return h / 3 * (ys[0] + ys[-1] + 4 * sum(ys[1:-1:2], D0) + 2 * sum(ys[2:-1:2], D0))


def _avanza(a, b, tau, x) -> list[Decimal]:
    e = matrix_exponential([[*a[0], b[0]], [*a[1], b[1]], [D0, D0, D0]], tau)
    return [e[i][0] * x[0] + e[i][1] * x[1] + e[i][2] for i in range(2)]


def _discontinuo(cv: Convertidor, d: Decimal, modos, reposo) -> tuple[list[Decimal], Decimal]:
    """Estado de partida y duración del segundo tramo, el que acaba con ``i_L = 0``.

    Dos incógnitas y dos secantes, una dentro de otra, que arrancan de la solución de los libros: pocas exponenciales.
    """
    t = 1 / cv.f
    (a1, b1, t1), (a2, b2, resto) = modos
    v = ganancia(cv.top, d, min(cv.k, k_critica(cv.top, d) * Decimal("0.999")))[0] * cv.vg
    memoria = [min(resto, d * t * {"buck": cv.vg / v - 1, "boost": cv.vg / (v - cv.vg) if v > cv.vg else D1, "buckboost": cv.vg / v}[cv.top])]

    def vuelta(vc: Decimal) -> Decimal:
        x1 = _avanza(a1, b1, t1, [D0, vc])
        tau = memoria[0]
        for _ in range(40):
            x2 = _avanza(a2, b2, tau, x1)
            cae = a2[0][0] * x2[0] + a2[0][1] * x2[1] + b2[0]
            if cae >= 0:
                raise EntradaInvalida("la corriente de la bobina no llega a anularse: no hay régimen periódico con estos datos")
            paso = x2[0] / cae
            tau -= paso
            if tau <= 0:
                tau = (tau + paso) / 2
            elif abs(paso) <= t * Decimal("1e-25"):
                break
        else:
            raise EntradaInvalida("no se ha encontrado el instante en que se anula la corriente")
        memoria[0] = tau
        x2 = _avanza(a2, b2, tau, x1)
        return _avanza(*reposo, t - t1 - tau, [D0, x2[1]])[1] - vc

    a, b = v * Decimal("0.999"), v
    ya, yb = vuelta(a), vuelta(b)
    for _ in range(40):
        if abs(yb) <= abs(b) * Decimal("1e-24") or ya == yb:
            break
        a, b, ya = b, b - yb * (b - a) / (yb - ya), yb
        yb = vuelta(b)
    if abs(yb) > abs(b) * Decimal("1e-20") or not 0 < memoria[0] <= resto:
        raise EntradaInvalida("no hay régimen periódico con estos datos")
    return [D0, b], memoria[0]


def _tramos(cv: Convertidor, d: Decimal) -> tuple[list, list, str]:
    """``[(fase, A, b, τ)]``, el estado de partida y el modo."""
    t = 1 / cv.f
    modos = _modos_ccm(cv.top, cv.p, d, t)
    x0, mapas = _periodico(modos)
    if cv.sincrono or sum(x0[:len(x0) // 2], D0) >= 0:
        return [("on", *modos[0]), ("off", *modos[1])], x0, "CCM"
    if cv.top not in DOS_ESTADOS:
        raise EntradaInvalida("con esta carga y estas bobinas la corriente del diodo se anula (DCM), y en Ćuk y SEPIC el motor solo resuelve la conducción continua")
    reposo = ([[D0, D0], [D0, -1 / ((cv.r + cv.esr) * cv.c)]], [D0, D0])
    x, t2 = _discontinuo(cv, d, modos, reposo)
    return [("on", *modos[0]), ("off", *modos[1][:2], t2), ("idle", *reposo, t - modos[0][2] - t2)], x, "DCM"


def tension(cv: Convertidor, d: Decimal) -> Decimal:
    """La V_o media exacta con ese ciclo."""
    tramos, x, _ = _tramos(cv, d)
    area = D0
    for _, a, b, tau in tramos:
        x, ix = _aplica(_mapa(a, b, tau), x)
        area += ix[-1]
    return area * cv.f                       # en régimen permanente la ESR no lleva corriente media


def regimen(cv: Convertidor, d: Decimal) -> Regimen:
    if not 0 < d < 1:
        raise EntradaInvalida("el ciclo de trabajo tiene que estar entre 0 y 1")
    with con_precision():
        tramos, x, modo = _tramos(cv, d)
        out = Regimen(d, modo, tramos[1][3] * cv.f)
        t = D0
        media: dict[str, Decimal] = {}
        cuadrado: dict[str, Decimal] = {}
        for fase, a, b, tau in tramos:
            if tau <= 0:
                continue
            h, paso = tau / PASOS, _mapa(a, b, tau / PASOS)
            filas = [_ondas(cv, x, (a, b), fase)]
            for _ in range(PASOS):
                x, _ix = _aplica(paso, x)
                filas.append(_ondas(cv, x, (a, b), fase))
            if fase == "off" and modo == "DCM":              # el tramo acaba justo ahí: el resto es del redondeo
                x = [D0, x[1]]
                filas[-1] = _ondas(cv, x, (a, b), fase)
            if fase == "on":
                out.i_encender, out.i_apagar = filas[0]["iQ"], filas[-1]["iQ"]
            elif fase == "off":
                out.v_corte = filas[0]["vQ"]
            for nombre in filas[0]:
                if nombre.startswith("_"):
                    continue
                ys = [f[nombre] for f in filas]
                out.ondas.setdefault(nombre, []).extend(ys)
                media[nombre] = media.get(nombre, D0) + _simpson(ys, h) * cv.f
                cuadrado[nombre] = cuadrado.get(nombre, D0) + _simpson([y * y for y in ys], h) * cv.f
            out.ondas.setdefault("t", []).extend(t + h * k for k in range(PASOS + 1))
            t += tau
        out.medias = media
        out.eficaces = {k: decimal_sqrt(max(v, D0)) for k, v in cuadrado.items()}
        out.picos = {k: (min(v), max(v)) for k, v in out.ondas.items() if k != "t"}
        out.p_entrada, out.p_salida = cv.vg * media["iG"], cuadrado["vo"] / cv.r
        out.perdidas = {"bobina": cv.rl * cuadrado["iL"], "interruptor": cv.ron * cuadrado["iQ"], "diodo": cv.vf * media["iD"] + cv.rd * cuadrado["iD"], "condensador": cv.esr * cuadrado["iC"]}
        out.descuadre = abs(out.p_entrada - out.p_salida - sum(out.perdidas.values(), D0)) / out.p_entrada if out.p_entrada > 0 else D1
        return out


# --------------------------------------------------------------------------- promediado

def _promedio(cv: Convertidor, d: Decimal):
    """``(A, b, c)`` medios y las diferencias entre los dos tramos, con las pérdidas dentro."""
    (a1, b1, _), (a2, b2, _) = _modos_ccm(cv.top, cv.p, d, 1 / cv.f)
    g = cv.r / (cv.r + cv.esr)
    c2 = [g * cv.esr, g]
    c1 = c2 if cv.top == "buck" else [D0, g]
    e = 1 - d
    A = [[d * a1[i][j] + e * a2[i][j] for j in range(2)] for i in range(2)]
    return A, [d * b1[i] + e * b2[i] for i in range(2)], [d * c1[i] + e * c2[i] for i in range(2)], (a1, b1, c1), (a2, b2, c2)


def _punto(A, B) -> tuple[Decimal, Decimal, Decimal]:
    det = A[0][0] * A[1][1] - A[0][1] * A[1][0]
    return (A[0][1] * B[1] - A[1][1] * B[0]) / det, (A[1][0] * B[0] - A[0][0] * B[1]) / det, det


def ganancia_con_perdidas(cv: Convertidor, d: Decimal) -> Decimal:
    """V_o/V_g del modelo promediado en conducción continua."""
    with con_precision():
        A, B, c, *_ = _promedio(cv, d)
        i, v, _ = _punto(A, B)
        return (c[0] * i + c[1] * v) / cv.vg


@dataclass(frozen=True)
class PequenaSenal:
    """``G_vd(s) = (n0 + n1·s + n2·s²)/(d0 + d1·s + s²)``, de menor a mayor grado."""

    num: tuple[Decimal, Decimal, Decimal]
    den: tuple[Decimal, Decimal, Decimal]

    @property
    def continua(self) -> Decimal:
        return self.num[0] / self.den[0]

    @property
    def w0(self) -> Decimal:
        return decimal_sqrt(self.den[0])

    @property
    def q(self) -> Decimal:
        return self.w0 / self.den[1]

    def ceros(self) -> list[Decimal]:
        """Los reales, en rad/s: negativos los de siempre, positivos los del semiplano derecho."""
        c, b, a = self.num
        tope = max(abs(self.num[0]), D1) * Decimal("1e-30")
        if abs(a) * self.w0 ** 2 <= tope:
            return [-c / b] if abs(b) * self.w0 > tope else []
        disc = b * b - 4 * a * c
        if disc < 0:
            return []
        raiz = decimal_sqrt(disc)
        return sorted([(-b - raiz) / (2 * a), (-b + raiz) / (2 * a)], key=abs)


def pequena_senal(cv: Convertidor, d: Decimal) -> PequenaSenal:
    """Del ciclo de trabajo a la salida, en CCM, por promediado en el espacio de estados. Con ESR aparece su cero."""
    if cv.top not in DOS_ESTADOS:
        raise EntradaInvalida("el modelo de pequeña señal está para buck, boost y buck-boost")
    with con_precision():
        A, B, c, (a1, b1, c1), (a2, b2, c2) = _promedio(cv, d)
        i, v, det = _punto(A, B)
        x = (i, v)
        bd = [sum(((a1[k][j] - a2[k][j]) * x[j] for j in range(2)), D0) + b1[k] - b2[k] for k in range(2)]
        e = sum(((c1[j] - c2[j]) * x[j] for j in range(2)), D0)
        tr = A[0][0] + A[1][1]
        # c·adj(sI − A)·bd + e·det(sI − A)
        n1 = c[0] * bd[0] + c[1] * bd[1]
        n0 = c[0] * (A[0][1] * bd[1] - A[1][1] * bd[0]) + c[1] * (A[1][0] * bd[0] - A[0][0] * bd[1])
        return PequenaSenal((n0 + e * det, n1 - e * tr, e), (det, -tr, D1))


# --------------------------------------------------------------------------- hallar D y recorrer la carga

def _ciclo_ideal(top: str, m: Decimal, k: Decimal) -> Decimal:
    d = {"buck": m, "boost": 1 - 1 / m}.get(top, m / (1 + m))
    if 0 < d < 1 and k < k_critica(top, d):
        d = decimal_sqrt(k * (m * m / (1 - m) if top == "buck" else m * (m - 1) if top == "boost" else m * m))
    return d


def ciclo_para(cv: Convertidor, vo: Decimal) -> Decimal:
    """El ciclo que da esa V_o media, con las pérdidas contadas."""
    with con_precision():
        m = vo / cv.vg
        if vo <= 0 or cv.top == "buck" and m >= 1 or cv.top == "boost" and m <= 1:
            raise EntradaInvalida({"buck": "un buck solo baja la tensión: V_o tiene que ser menor que V_g", "boost": "un boost solo la sube: V_o tiene que ser mayor que V_g"}.get(cv.top, "V_o se escribe en valor absoluto y mayor que cero"))
        d = _ciclo_ideal(cv.top, m, D1 * 10 ** 9 if cv.sincrono else cv.k)
        if cv.top not in DOS_ESTADOS:
            return d
        if cv.sincrono or cv.k >= k_critica(cv.top, d):
            # el promediado da el arranque y el techo: con pérdidas, subir D deja de subir V_o
            red = [(Decimal(j) / 200, ganancia_con_perdidas(cv, Decimal(j) / 200)) for j in range(1, 200)]
            techo = max(red, key=lambda q: q[1])
            if techo[1] < m:
                raise EntradaInvalida(f"con estas pérdidas no se llega a esa V_o: el máximo es de unos {techo[1] * cv.vg:.4g} V, con D = {techo[0]:.2g}")
            lo, hi = D0 + Decimal("1e-6"), next(q[0] for q in red if q[1] >= m)
            for _ in range(40):
                d = (lo + hi) / 2
                lo, hi = (d, hi) if ganancia_con_perdidas(cv, d) < m else (lo, d)
        a, b = d * Decimal("0.999"), d
        ya, yb = tension(cv, a) - vo, tension(cv, b) - vo
        for _ in range(12):
            if abs(yb) <= vo * Decimal("1e-12") or ya == yb:
                break
            a, b, ya = b, b - yb * (b - a) / (yb - ya), yb
            if not 0 < b < 1:
                raise EntradaInvalida("esa V_o no se alcanza con esta topología y estas pérdidas")
            yb = tension(cv, b) - vo
        if abs(yb) > vo * Decimal("1e-9"):
            raise EntradaInvalida("no se ha encontrado un ciclo de trabajo que dé esa V_o")
        return b


@dataclass(frozen=True)
class Punto:
    """Una carga por el camino de los libros: corrientes triangulares y V_o fija."""

    io: Decimal
    d: Decimal
    modo: str
    perdidas: dict[str, Decimal]
    i_encender: Decimal
    i_apagar: Decimal


def carga(cv: Convertidor, vo: Decimal, io: Decimal) -> Punto:
    """Lo que disipa cada pieza con la salida regulada a ``vo`` y la carga en ``io``."""
    with con_precision():
        top, vg, t = cv.top, cv.vg, 1 / cv.f
        if top not in DOS_ESTADOS:
            raise EntradaInvalida("solo buck, boost y buck-boost")
        sube, baja = {"buck": (vg - vo, vo), "boost": (vg, vo - vg), "buckboost": (vg, vo)}[top]
        d, il = D0, D0
        baja += cv.vf
        for _ in range(12):                                      # las caídas resistivas mueven D, y D mueve la corriente
            on, off = sube - il * (cv.rl + cv.ron), baja + il * (cv.rl + cv.rd)
            if on <= 0:
                raise EntradaInvalida("con esa carga las caídas se comen la tensión de entrada")
            d = off / (on + off)
            il = io if top == "buck" else io / (1 - d)
        rizo = on * d * t / cv.l
        if cv.sincrono or il >= rizo / 2:
            valle, pico, d2, modo = il - rizo / 2, il + rizo / 2, 1 - d, "CCM"
        else:
            # I_o = (V_on·D·T/L)·(D + D₂)/2 o ·D₂/2, con D₂ = D·V_on/V_off
            q = sube / baja
            d = decimal_sqrt(2 * io * cv.l / (t * sube * ((1 + q) if top == "buck" else q)))
            valle, pico, d2, modo = D0, sube * d * t / cv.l, d * q, "DCM"
        cuad = (valle * valle + valle * pico + pico * pico) / 3
        media_d = d2 * (valle + pico) / 2
        llega = cuad * (d + d2) if top == "buck" else cuad * d2
        perdidas = {"bobina": cv.rl * cuad * (d + d2), "interruptor": cv.ron * cuad * d, "diodo": cv.vf * media_d + cv.rd * cuad * d2, "condensador": cv.esr * max(D0, llega - io * io)}
        return Punto(io, d, modo, perdidas, valle, pico)


__all__ = ["Convertidor", "DOS_ESTADOS", "PASOS", "PequenaSenal", "Punto", "Regimen", "TOPOLOGIAS", "carga", "ciclo_para", "ganancia", "ganancia_con_perdidas", "k_critica", "pequena_senal", "regimen", "tension"]
