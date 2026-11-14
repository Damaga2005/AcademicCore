# SPDX-License-Identifier: MIT
"""CI-7 ola 41 (§8.9.1): entradas digitales **independientes** del osciloscopio
(sondas lógicas y bus), como en un osciloscopio de señal mixta.

La ola 37 hizo un carril digital **derivado** de un canal analógico (Schmitt).
Aquí las entradas lógicas son propias: cada una es una sonda sobre una red del
circuito (o una columna de un CSV de vectores), no ocupa un canal analógico y
se lee con los umbrales de una **familia lógica**:

* :data:`FAMILIAS`: ``V_IL`` y ``V_IH`` nominales de entrada (declarados). Por
  debajo o igual a ``V_IL`` el nivel es ``0``; por encima o igual a ``V_IH``,
  ``1``; **entre los dos, ``X``** (indefinido). Esto es distinto del comparador
  con histéresis de la ola 37, que esconde la banda: aquí se ve.
* :func:`nivel_logico`: los tramos ``(t_ini, t_fin, nivel)`` de una traza. Entre
  muestras la señal es la **recta** que las une (la que se dibuja), así que los
  instantes de cambio son los cruces exactos de ``V_IL`` y ``V_IH`` sobre esa
  recta. Un punto que toca un umbral pertenece al nivel definido (la banda X es
  abierta). Fuera de la traza no hay datos.
* :func:`bus`: agrupa canales (el primero es el bit 0, LSB) en un valor entero
  por tramo; si algún bit es ``X`` el tramo es ``None`` (no se inventa valor).
* :func:`importa_logico_csv`: vectores ``t, D0, D1, …`` con ``0``, ``1`` o
  ``X``/``Z`` (``Z`` se lee como ``X``: la entrada no sabe distinguirla). Cada
  fila fija el nivel **desde** su instante hasta la fila siguiente (retención de
  orden cero, como un VCD); la última fila marca el final y no abre tramo.

Aritmética ``Decimal`` con 50 cifras; ``float`` se rechaza (P1 del contrato).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal, localcontext

from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from academic_core.domain.circuits.circuits.cursores import _dec, _muestras

_PRECISION = 50

#: Familias lógicas: (V_IL, V_IH, descripción). Valores nominales de entrada de
#: las hojas de datos típicas; una pieza concreta puede ser más estricta.
FAMILIAS = {
    "TTL (5 V)": (Decimal("0.8"), Decimal("2.0"), "TTL/LSTTL: V_IL 0,8 V, V_IH 2,0 V"),
    "CMOS 5 V": (Decimal("1.5"), Decimal("3.5"), "CMOS a 5 V: 0,3·VDD y 0,7·VDD"),
    "LVCMOS 3,3 V": (Decimal("0.8"), Decimal("2.0"), "LVCMOS/LVTTL a 3,3 V (JESD8C)"),
    "LVCMOS 2,5 V": (Decimal("0.7"), Decimal("1.7"), "LVCMOS a 2,5 V (JESD8-5)"),
    "LVCMOS 1,8 V": (Decimal("0.63"), Decimal("1.17"), "LVCMOS a 1,8 V: 0,35·VDD y 0,65·VDD"),
}

NIVELES = ("0", "1", "X")


@dataclass(frozen=True)
class Logico:
    """Los tramos de un canal lógico: ``((t_ini, t_fin, nivel), ...)``."""

    tramos: tuple
    avisos: tuple = field(default_factory=tuple)

    @property
    def transiciones(self) -> tuple:
        """``((t, antes, después), ...)`` entre tramos consecutivos."""
        return tuple((b[0], a[2], b[2]) for a, b in zip(self.tramos, self.tramos[1:]))

    def nivel_en(self, t):
        """El nivel en ``t`` (en un cambio, el del tramo que empieza), o ``None``
        fuera de la traza."""
        t = _dec(t, "t")
        if not self.tramos or t < self.tramos[0][0] or t > self.tramos[-1][1]:
            return None
        for a, b, nivel in reversed(self.tramos):
            if a <= t:
                return nivel
        return None  # pragma: no cover


def umbrales(familia: str, vil=None, vih=None) -> tuple:
    """``(V_IL, V_IH)`` de una familia o de la familia ``"personalizada"``."""
    if familia == "personalizada":
        a, b = _dec(vil, "V_IL"), _dec(vih, "V_IH")
    elif familia in FAMILIAS:
        a, b = FAMILIAS[familia][:2]
    else:
        raise EntradaInvalida(f"familia lógica {familia!r}: usa {', '.join(FAMILIAS)} "
                              "o «personalizada»")
    if a >= b:
        raise EntradaInvalida("V_IL tiene que ser menor que V_IH")
    return a, b


def _clase(v, vil, vih) -> str:
    if v <= vil:
        return "0"
    if v >= vih:
        return "1"
    return "X"


def _junta(tramos) -> tuple:
    salida = []
    for a, b, n in tramos:
        if salida and salida[-1][2] == n:
            salida[-1] = (salida[-1][0], b, n)
        elif b > a or not salida:
            salida.append((a, b, n))
    return tuple(salida)


def nivel_logico(puntos, vil, vih) -> Logico:
    """Los tramos lógicos de una traza ``(t, v)`` con los umbrales dados."""
    xs, ys = _muestras(puntos)
    vil, vih = _dec(vil, "V_IL"), _dec(vih, "V_IH")
    if vil >= vih:
        raise EntradaInvalida("V_IL tiene que ser menor que V_IH")
    if not xs:
        return Logico((), ("no hay traza",))
    if len(xs) == 1:
        return Logico(((xs[0], xs[0], _clase(ys[0], vil, vih)),))
    tramos = []
    with localcontext() as ctx:
        ctx.prec = _PRECISION
        for i in range(1, len(xs)):
            t0, t1, v0, v1 = xs[i - 1], xs[i], ys[i - 1], ys[i]
            if t1 == t0:              # salto: el cambio cae en esa abscisa
                continue
            cortes = [t0]
            for u in (vil, vih):
                if (v0 - u) * (v1 - u) < 0:
                    cortes.append(t0 + (u - v0) * (t1 - t0) / (v1 - v0))
            cortes = sorted(set(cortes)) + [t1]
            for a, b in zip(cortes, cortes[1:]):
                vm = v0 + (v1 - v0) * ((a + b) / 2 - t0) / (t1 - t0)
                # un tramo que solo toca un umbral en un extremo es del nivel de dentro
                tramos.append((a, b, _clase(vm, vil, vih)))
    if not tramos:                     # todas las muestras en la misma abscisa
        return Logico(((xs[0], xs[0], _clase(ys[-1], vil, vih)),))
    return Logico(_junta(tramos))


@dataclass(frozen=True)
class TramoBus:
    t_ini: Decimal
    t_fin: Decimal
    valor: object                      # int | None (algún bit X)
    bits: str                          # MSB a la izquierda, con X


def bus(canales) -> tuple:
    """Tramos del bus formado por ``canales`` (secuencia de ``Logico``; el
    primero es el bit 0). Solo el intervalo común a todos."""
    canales = tuple(canales)
    if not canales or any(not c.tramos for c in canales):
        return ()
    ini = max(c.tramos[0][0] for c in canales)
    fin = min(c.tramos[-1][1] for c in canales)
    if ini > fin:
        return ()
    cortes = {ini, fin}
    for c in canales:
        for a, b, _n in c.tramos:
            for t in (a, b):
                if ini < t < fin:
                    cortes.add(t)
    cortes = sorted(cortes)
    if len(cortes) == 1:
        cortes = cortes * 2
    salida = []
    with localcontext() as ctx:
        ctx.prec = _PRECISION
        for a, b in zip(cortes, cortes[1:]):
            m = (a + b) / 2
            niveles = [c.nivel_en(m) for c in canales]
            bits = "".join(reversed(niveles))
            valor = None if "X" in bits else int(bits, 2)
            if salida and salida[-1].bits == bits:
                salida[-1] = TramoBus(salida[-1].t_ini, b, valor, bits)
            else:
                salida.append(TramoBus(a, b, valor, bits))
    return tuple(salida)


def formatea(tramo: TramoBus, base: str = "hex") -> str:
    """El valor del tramo en ``hex``, ``dec`` o ``bin`` (``X`` si indefinido)."""
    n = len(tramo.bits)
    if base == "bin":
        return tramo.bits
    if tramo.valor is None:
        return "X"
    if base == "hex":
        return f"0x{tramo.valor:0{max(1, (n + 3) // 4)}X}"
    if base == "dec":
        return str(tramo.valor)
    raise EntradaInvalida(f"base {base!r}: usa hex, dec o bin")


def importa_logico_csv(texto: str) -> tuple:
    """``(nombres, canales)`` de un CSV ``t, D0, D1, …`` (cabecera obligatoria;
    coma, punto y coma o tabulador). ``canales`` es una tupla de ``Logico``."""
    import csv
    import io
    lineas = [l for l in texto.splitlines() if l.strip() and not l.lstrip().startswith("#")]
    if len(lineas) < 3:
        raise EntradaInvalida("hacen falta una cabecera y al menos dos filas")
    try:
        dialecto = csv.Sniffer().sniff(lineas[0], delimiters=",;\t")
        delim = dialecto.delimiter
    except csv.Error:
        delim = ","
    filas = list(csv.reader(io.StringIO("\n".join(lineas)), delimiter=delim))
    cabecera = [c.strip() for c in filas[0]]
    if len(cabecera) < 2:
        raise EntradaInvalida("hace falta la columna de tiempo y al menos un canal")
    nombres = tuple(cabecera[1:])
    if len(set(nombres)) != len(nombres):
        raise EntradaInvalida("nombres de canal repetidos en la cabecera")
    tiempos, valores = [], []
    for k, fila in enumerate(filas[1:], start=2):
        if len(fila) != len(cabecera):
            raise EntradaInvalida(f"fila {k}: tiene {len(fila)} columnas y la cabecera {len(cabecera)}")
        t = _dec(fila[0], f"tiempo de la fila {k}")
        if tiempos and t < tiempos[-1]:
            raise EntradaInvalida(f"fila {k}: el tiempo no puede bajar")
        niveles = []
        for c in fila[1:]:
            c = c.strip().upper()
            if c == "Z":
                c = "X"
            if c not in NIVELES:
                raise EntradaInvalida(f"fila {k}: nivel «{c}»: usa 0, 1, X o Z")
            niveles.append(c)
        tiempos.append(t)
        valores.append(niveles)
    canales = []
    for j in range(len(nombres)):
        tramos = [(tiempos[i], tiempos[i + 1], valores[i][j]) for i in range(len(tiempos) - 1)]
        canales.append(Logico(_junta(tramos)))
    return nombres, tuple(canales)


def parsea_asignaciones(texto: str) -> tuple:
    """``"D0=in, D1=out"`` → ``(("D0", "in"), ("D1", "out"))``. Nombres únicos."""
    salida = []
    for parte in (texto or "").replace(";", ",").split(","):
        parte = parte.strip()
        if not parte:
            continue
        if "=" not in parte:
            raise EntradaInvalida(f"«{parte}»: escribe nombre=red (p. ej. D0=out)")
        nombre, red = (s.strip() for s in parte.split("=", 1))
        if not nombre or not red:
            raise EntradaInvalida(f"«{parte}»: falta el nombre o la red")
        if any(n == nombre for n, _r in salida):
            raise EntradaInvalida(f"la entrada «{nombre}» está repetida")
        salida.append((nombre, red))
    return tuple(salida)


__all__ = ["FAMILIAS", "Logico", "TramoBus", "bus", "formatea", "importa_logico_csv",
           "nivel_logico", "parsea_asignaciones", "umbrales"]
