# SPDX-License-Identifier: MIT
"""Leer lo que mandan una línea **UART**, un bus **SPI** o uno **I²C** a partir de sus cambios, y dibujar una trama.

Las líneas no van muestreadas: son instantes de cambio exactos (``Decimal``). Todo lo que se devuelve son códigos y
números; los textos los pone quien lo enseña.

- UART: reposo a 1, arranque a 0, de 5 a 9 bits con el de menos peso primero, paridad opcional y 1 o 2 paradas. Cada
  bit se mira en su centro, contado desde el flanco de arranque, como un receptor de verdad.
- SPI: los cuatro modos (CPOL, CPHA), palabras de 4 a 32 bits, con o sin línea de selección.
- I²C: direcciones de 7 y 10 bits, inicio repetido, ACK y NACK. No interpreta PEC ni alta velocidad (Hs).
"""

from __future__ import annotations

from bisect import bisect_left, bisect_right
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from decimal import Decimal
from itertools import pairwise
from statistics import median_low

#: Velocidades habituales de UART, en baudios.
HABITUALES = (300, 600, 1200, 2400, 4800, 9600, 14400, 19200, 28800, 38400, 57600, 76800, 115200, 230400, 250000, 460800, 500000, 921600, 1000000, 2000000, 3000000)
PARIDADES = ("ninguna", "par", "impar")


@dataclass(frozen=True)
class Linea:
    """Un cable: ``cambios`` son (instante, valor desde ahí), el primero en el principio."""

    cambios: tuple[tuple[Decimal, str], ...]
    fin: Decimal
    _t: tuple[Decimal, ...] = field(init=False, repr=False, compare=False)

    def __post_init__(self) -> None:
        limpios = [c for i, c in enumerate(self.cambios) if i == 0 or c[1] != self.cambios[i - 1][1]]
        object.__setattr__(self, "cambios", tuple(limpios))
        object.__setattr__(self, "_t", tuple(t for t, _v in limpios))

    def en(self, t: Decimal) -> str:
        """El valor en ``t``; en un cambio, el de después."""
        return self.cambios[max(0, bisect_right(self._t, t) - 1)][1]

    def antes(self, t: Decimal) -> str:
        """El valor justo antes de ``t``."""
        return self.cambios[max(0, bisect_left(self._t, t) - 1)][1]

    def flancos(self, a: str, b: str) -> list[Decimal]:
        return [y[0] for x, y in pairwise(self.cambios) if x[1] == a and y[1] == b]

    def siguiente(self, desde: Decimal, valor: str) -> Decimal | None:
        """Cuándo vale ``valor`` a partir de ``desde``."""
        if self.en(desde) == valor:
            return desde
        for t, v in self.cambios[bisect_right(self._t, desde):]:
            if v == valor:
                return t
        return None

    def negada(self) -> Linea:
        return Linea(tuple((t, {"0": "1", "1": "0"}.get(v, v)) for t, v in self.cambios), self.fin)


@dataclass(frozen=True)
class Trozo:
    """Una parte de la trama. ``tipo``: arranque, dato, paridad, parada, inicio, repetido, final, direccion, ack, nack o roto."""

    desde: Decimal
    hasta: Decimal
    tipo: str
    valor: int | None = None
    bien: bool = True
    linea: str = ""
    lee: bool | None = None                                 # en una dirección I²C: el bit R/W


@dataclass(frozen=True)
class Lectura:
    trozos: tuple[Trozo, ...]
    avisos: tuple[tuple[str, tuple], ...] = ()              # (código, datos)
    bit: Decimal | None = None                              # UART: lo que dura un bit
    estimado: bool = False

    @property
    def datos(self) -> tuple[Trozo, ...]:
        return tuple(t for t in self.trozos if t.tipo == "dato")

    @property
    def fallos(self) -> int:
        return sum(not t.bien for t in self.trozos)


def _entero(bits: Iterable[str]) -> int | None:
    """El número de unos bits, el de más peso primero; ninguno si hay alguno sin definir."""
    bits = "".join(bits)
    return int(bits, 2) if bits and not set(bits) - {"0", "1"} else None


# -- UART

def _tramas(linea: Linea, bit: Decimal, bits: int, paridad: str, paradas: int) -> Lectura:
    con = paridad != "ninguna"
    medio, total = bit / 2, 1 + bits + con + paradas
    trozos: list[Trozo] = []
    avisos: list[tuple[str, tuple]] = []
    t = linea.siguiente(linea.cambios[0][0], "1")
    if t is not None and t > linea.cambios[0][0]:
        avisos.append(("empieza_baja", ()))
    while t is not None and (a := linea.siguiente(t, "0")) is not None:
        if linea.en(a + medio) != "0":                      # un pico, no un arranque
            trozos.append(Trozo(a, a + medio, "roto", bien=False))
            avisos.append(("pico", (a,)))
            t = linea.siguiente(a, "1")
            continue
        if a + total * bit - medio > linea.fin:
            avisos.append(("cortada", (a,)))
            break
        visto = [linea.en(a + bit * k + medio) for k in range(total)]
        borde = [a + bit * k for k in range(total + 1)]
        valor = _entero(reversed(visto[1:1 + bits]))
        trozos.append(Trozo(a, borde[1], "arranque"))
        trozos.append(Trozo(borde[1], borde[1 + bits], "dato", valor, valor is not None))
        if con:
            p = visto[1 + bits]
            unos = sum(x == "1" for x in visto[1:1 + bits]) + (p == "1")
            bien = p in "01" and valor is not None and unos % 2 == (paridad == "impar")
            trozos.append(Trozo(borde[1 + bits], borde[2 + bits], "paridad", int(p) if p in "01" else None, bien))
        parada = visto[1 + bits + con:]
        trozos.append(Trozo(borde[1 + bits + con], borde[total], "parada", bien=set(parada) == {"1"}))
        t = a + bit * total - medio
        if set(parada) != {"1"}:
            avisos.append(("corte", (a,)) if set(visto) == {"0"} else ("parada", (a,)))
            t = linea.siguiente(t, "1")
    return Lectura(tuple(trozos), tuple(avisos), bit)


def habitual(baudios: Decimal, margen: Decimal = Decimal("0.03")) -> int | None:
    """La velocidad habitual que se queda a menos de ``margen``."""
    cerca = min(HABITUALES, key=lambda b: abs(b - baudios))
    return cerca if abs(cerca - baudios) <= margen * cerca else None


def uart(linea: Linea, por_segundo: Decimal, baudios: Decimal | None = None, bits: int = 8, paridad: str = "ninguna", paradas: int = 1, invertida: bool = False) -> Lectura:
    """``por_segundo``: cuántas unidades de tiempo hay en un segundo. Sin ``baudios`` se estiman con el pulso más corto."""
    if not 5 <= bits <= 9 or paridad not in PARIDADES or paradas not in (1, 2) or baudios is not None and baudios <= 0:
        raise ValueError("uart")
    linea = linea.negada() if invertida else linea
    if baudios is not None:
        return _tramas(linea, por_segundo / baudios, bits, paridad, paradas)
    tramos = [b[0] - a[0] for a, b in pairwise(linea.cambios[1:])]
    if not tramos:
        return Lectura((), (("sin_cambios", ()),))
    corto, mejor = min(tramos), None
    for k in (1, 2, 3):                                     # el pulso más corto puede ser de dos o tres bits
        v = habitual(por_segundo * k / corto)
        r = _tramas(linea, por_segundo / v if v else corto / k, bits, paridad, paradas)
        if r.datos and (mejor is None or r.fallos + len(r.avisos) < mejor.fallos + len(mejor.avisos)):
            mejor = r
    if mejor is None:
        return Lectura((), (("sin_tramas", ()),))
    return Lectura(mejor.trozos, mejor.avisos, mejor.bit, True)


def onda_uart(datos: Sequence[int], bit: Decimal, bits: int = 8, paridad: str = "ninguna", paradas: int = 1, hueco: int = 2) -> Linea:
    """La línea que manda ``datos``, con ``hueco`` bits de reposo entre tramas."""
    t, cambios = bit * 3, [(Decimal(0), "1")]
    for d in datos:
        cuerpo = [d >> k & 1 for k in range(bits)]
        trama = [0, *cuerpo, *([sum(cuerpo) % 2 ^ (paridad == "impar")] if paridad != "ninguna" else []), *[1] * paradas]
        cambios += [(t + bit * k, str(b)) for k, b in enumerate(trama)]
        t += bit * (len(trama) + hueco)
    return Linea(tuple(cambios), t + bit)


# -- SPI

def spi(reloj: Linea, lineas: dict[str, Linea], seleccion: Linea | None = None, modo: int = 0, bits: int = 8, alto_primero: bool = True, activa: str = "0") -> Lectura:
    """``lineas``: las de datos, por su nombre. Cada palabra sale una vez por línea."""
    if modo not in (0, 1, 2, 3) or not 4 <= bits <= 32 or activa not in ("0", "1"):
        raise ValueError("spi")
    reposo, subida = "1" if modo & 2 else "0", modo in (0, 3)
    flancos = reloj.flancos("0", "1") if subida else reloj.flancos("1", "0")
    avisos: list[tuple[str, tuple]] = []
    if seleccion is None:
        pasos = [b - a for a, b in pairwise(flancos)]
        pausa = median_low(pasos) * 4 if pasos else Decimal(0)
        grupos: list[list[Decimal]] = []
        for t in flancos:
            if grupos and t - grupos[-1][-1] <= pausa:
                grupos[-1].append(t)
            else:
                grupos.append([t])
        if reloj.cambios[0][1] in "01" and reloj.cambios[0][1] != reposo:
            avisos.append(("reposo", (reposo,)))
    else:
        grupos, dentro = [], []
        for (a, v), (b, _w) in pairwise([*seleccion.cambios, (seleccion.fin, "")]):
            if v == activa:
                dentro.append((a, b))
        for a, b in dentro:
            grupos.append([t for t in flancos if a < t <= b])
            if reloj.en(a) in "01" and reloj.en(a) != reposo and not any(c == "reposo" for c, _d in avisos):
                avisos.append(("reposo", (reposo,)))
        if not dentro:
            avisos.append(("sin_seleccion", ()))
    trozos, justo = [], False
    for g in grupos:
        for i in range(0, len(g) - bits + 1, bits):
            suyos = g[i:i + bits]
            paso = (suyos[-1] - suyos[0]) / (bits - 1) / 2
            for nombre, linea in lineas.items():
                visto = [linea.antes(t) for t in suyos]
                justo = justo or any(linea.antes(t) != linea.en(t) for t in suyos)
                valor = _entero(visto if alto_primero else reversed(visto))
                trozos.append(Trozo(max(Decimal(0), suyos[0] - paso), min(suyos[-1] + paso, reloj.fin), "dato", valor, valor is not None, nombre))
        if len(g) % bits:
            avisos.append(("sobran", (len(g) % bits, g[len(g) - len(g) % bits])))
    if justo:
        avisos.append(("justo", ()))
    if not flancos:
        avisos.append(("sin_reloj", ()))
    return Lectura(tuple(trozos), tuple(avisos))


def onda_spi(datos: dict[str, Sequence[int]], bit: Decimal, modo: int = 0, bits: int = 8, alto_primero: bool = True) -> dict[str, Linea]:
    """``CLK``, ``CS`` y una línea por cada nombre de ``datos``, todas con las mismas palabras."""
    polo, fase, m = modo >> 1, modo & 1, bit / 2
    n = len(next(iter(datos.values())))
    t0 = bit * 2
    reloj, lineas = [(Decimal(0), str(polo))], {k: [(Decimal(0), "0")] for k in datos}
    t = t0 + m
    for i in range(n):
        for b in range(bits):
            for k, palabras in datos.items():
                v = palabras[i] >> (bits - 1 - b if alto_primero else b) & 1
                lineas[k].append((t + m * fase, str(v)))
            reloj += [(t + m, str(1 - polo)), (t + bit, str(polo))]
            t += bit
        t += bit / 2
    fin = t + bit * 2
    return {"CLK": Linea(tuple(reloj), fin), "CS": Linea(((Decimal(0), "1"), (t0, "0"), (t + m, "1")), fin), **{k: Linea(tuple(v), fin) for k, v in lineas.items()}}


# -- I²C

def i2c(scl: Linea, sda: Linea) -> Lectura:
    trozos: list[Trozo] = []
    avisos: list[tuple[str, tuple]] = []
    dentro = False
    bits: list[tuple[Decimal, str]] = []
    pendiente: tuple[Decimal, str] | None = None
    cuantos = 0                                             # octetos desde el último inicio
    lee = larga = False

    def cierra(hasta: Decimal) -> None:
        """Con nueve bits hay un octeto y su respuesta."""
        nonlocal cuantos, lee, larga, bits
        if len(bits) < 9:
            return
        a, ultimo = bits[0][0], bits[8][0]
        valor = _entero(v for _t, v in bits[:8])
        if cuantos == 0:
            larga = valor is not None and valor >> 3 == 0b11110
            lee = bool(valor is not None and valor & 1)
            trozos.append(Trozo(a, ultimo, "direccion", None if valor is None else (valor >> 1 & 3) << 8 if larga else valor >> 1, valor is not None, lee=lee))
        elif cuantos == 1 and larga and not lee and valor is not None:
            alta = next(k for k in range(len(trozos) - 1, -1, -1) if trozos[k].tipo == "direccion")
            trozos.append(Trozo(a, ultimo, "direccion", trozos[alta].valor | valor, lee=False))
        else:
            trozos.append(Trozo(a, ultimo, "dato", valor, valor is not None, lee=lee))
        r = bits[8][1]
        trozos.append(Trozo(ultimo, hasta, "ack" if r == "0" else "nack" if r == "1" else "roto", bien=r == "0" or r == "1" and lee and trozos[-1].tipo == "dato"))
        cuantos += 1
        bits = []

    momentos = sorted({t for t, _v in scl.cambios[1:]} | {t for t, _v in sda.cambios[1:]})
    for t in momentos:
        c0, c1, d0, d1 = scl.antes(t), scl.en(t), sda.antes(t), sda.en(t)
        if c0 == c1 == "1" and d0 != d1 and {d0, d1} == {"0", "1"}:
            pendiente = None
            if bits:
                avisos.append(("a_medias", (len(bits), t)))
            bits = []
            if d1 == "0":
                trozos.append(Trozo(t, t, "repetido" if dentro else "inicio"))
                dentro, cuantos, larga = True, 0, False
            else:
                if dentro:
                    trozos.append(Trozo(t, t, "final"))
                else:
                    avisos.append(("final_suelto", (t,)))
                dentro = False
        elif c0 != "1" and c1 == "1" and dentro:
            pendiente = (t, d1)
        elif c0 == "1" and c1 != "1" and pendiente:
            bits.append(pendiente)
            pendiente = None
            cierra(t)
    if dentro:
        avisos.append(("sin_final", ()))
    if not trozos:
        avisos.append(("sin_inicio", ()))
    return Lectura(tuple(trozos), tuple(avisos))


def onda_i2c(mensajes: Sequence[tuple[int, bool, Sequence[int]]], bit: Decimal, responde: bool = True) -> dict[str, Linea]:
    """``mensajes``: (dirección de 7 bits, si se lee, octetos). Entre uno y otro, inicio repetido. Al leer, el último octeto lleva NACK."""
    q = bit / 4
    scl, sda, t = [(Decimal(0), "1")], [(Decimal(0), "1")], bit * 2

    def uno(v: int) -> None:
        nonlocal t
        sda.append((t + q, str(v)))
        scl.extend([(t + 2 * q, "1"), (t + 4 * q, "0")])
        t += bit
    for i, (direccion, leer, octetos) in enumerate(mensajes):
        if i:                                               # SDA y SCL arriba antes del inicio repetido
            sda.append((t + q, "1"))
            scl.append((t + 2 * q, "1"))
            t += bit
        sda.append((t, "0"))
        scl.append((t + q, "0"))
        t += q
        filas = [((direccion << 1 | leer), not responde), *((o, leer and k == len(octetos) - 1) for k, o in enumerate(octetos))]
        for valor, no in filas:
            for b in range(8):
                uno(valor >> (7 - b) & 1)
            uno(int(no))
            if no and valor == filas[0][0] and not responde:
                break
    sda.append((t + q, "0"))
    scl.append((t + 2 * q, "1"))
    sda.append((t + 3 * q, "1"))
    fin = t + 3 * bit
    return {"SCL": Linea(tuple(scl), fin), "SDA": Linea(tuple(sda), fin)}


__all__ = ["HABITUALES", "PARIDADES", "Lectura", "Linea", "Trozo", "habitual", "i2c", "onda_i2c", "onda_spi", "onda_uart", "spi", "uart"]
