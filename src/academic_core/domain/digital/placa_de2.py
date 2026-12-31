# SPDX-License-Identifier: MIT
"""DL-23 (§22.13 y §22.14): placa Terasic DE2 virtual (Cyclone II EP2C35F672C6),
cronogramas estilo Quartus y ejemplos dorados de las Prácticas 0, 1, 2 y 3 (sin HDL, D11).

Datos reales del manual de la DE2 (§22.14-A):
- 18 interruptores ``SW[17..0]`` (abajo = 0, arriba = 1).
- 4 pulsadores ``KEY[3..0]`` (activos a nivel bajo: reposo = 1, pulsado = 0).
- 18 LED rojos ``LEDR[17..0]``, 9 LED verdes ``LEDG[8..0]``.
- 8 displays de 7 segmentos ``HEX0..HEX7`` (segmentos 0..6, **activos a nivel bajo**: 0 enciende,
  1 apaga; sin punto decimal).
- Osciladores ``CLOCK_50`` (50 MHz) y ``CLOCK_27`` (27 MHz).
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from decimal import Decimal

from academic_core.errors import ValidationError

from academic_core.domain.digital.mensajes import m as _m, registrar

TEXTOS = {
    'dl.de2.t01': 'INVALID_DE2: dígito 7-seg fuera de 0..15: {p0}',
    'dl.de2.t02': 'INVALID_DE2: parámetros de divisor inválidos',
    'dl.de2.t03': 'INVALID_DE2: SW debe ser un entero de 18 bits',
    'dl.de2.t04': 'INVALID_DE2: coordenadas fuera de 0..7',
    'dl.de2.t05': 'INVALID_DE2: fitxa debe ser 0 (alfil) o 1 (torre)',
    'dl.de2.t06': 'INVALID_DE2: tecla no válida para calc: {p0}',
    'dl.de2.t07': 'INVALID_DE2: semilla LFSR debe ser > 0',
    'dl.de2.t08': 'INVALID_DE2: el intento debe estar entre 0 y 99',
    'dl.de2.t09': 'INVALID_DE2: t_final_ns debe ser múltiplo positivo de rejilla_ns',
    'dl.de2.t10': 'INVALID_DE2: periodo inválido para {p0}',
}
registrar(TEXTOS)


CLOCK_50_HZ = 50_000_000
CLOCK_27_HZ = 27_000_000

# Pines del manual de la DE2 (DE2 User Manual, tablas 4.1 a 4.4), del bit 0 en adelante
_PINES: dict[str, str] = {
    "SW": "N25 N26 P25 AE14 AF14 AD13 AC13 C13 B13 A13 N1 P1 P2 T7 U3 U4 V1 V2",
    "KEY": "G26 N23 P23 W26",
    "LEDR": "AE23 AF23 AB21 AC22 AD22 AD23 AD21 AC21 AA14 Y13 AA13 AC14 AD15 AE15 AF13 AE13 AE12 AD12",
    "LEDG": "AE22 AF22 W19 V18 U18 U17 AA20 Y18 Y12",
    "HEX0": "AF10 AB12 AC12 AD11 AE11 V14 V13", "HEX1": "V20 V21 W21 Y22 AA24 AA23 AB24",
    "HEX2": "AB23 V22 AC25 AC26 AB26 AB25 Y24", "HEX3": "Y23 AA25 AA26 Y26 Y25 U22 W24",
    "HEX4": "U9 U1 U2 T4 R7 R6 T3", "HEX5": "T2 P6 P7 T9 R5 R4 R3",
    "HEX6": "R2 P4 P3 M2 M3 M5 M4", "HEX7": "L3 L2 L9 L6 L7 P9 N9",
}
# Ampliables vía importar_pines_csv
PINES_DE2_BASE: dict[str, str] = {
    **{f"{grupo}[{i}]": f"PIN_{p}" for grupo, pines in _PINES.items() for i, p in enumerate(pines.split())},
    "CLOCK_50": "PIN_N2", "CLOCK_27": "PIN_D13",
}

# Tabla BCD/hex (0..15) -> 7 segmentos activos a nivel bajo (bit i = segmento i, 0=encendido, 1=apagado)
# Segmentos: 0=a (arriba), 1=b (arriba-der), 2=c (abajo-der), 3=d (abajo), 4=e (abajo-izq), 5=f (arriba-izq), 6=g (centro)
_SEG7_ACTIVO_ALTO: dict[int, int] = {
    0x0: 0b0111111, 0x1: 0b0000110, 0x2: 0b1011011, 0x3: 0b1001111,
    0x4: 0b1100110, 0x5: 0b1101101, 0x6: 0b1111101, 0x7: 0b0000111,
    0x8: 0b1111111, 0x9: 0b1101111, 0xA: 0b1110111, 0xB: 0b1111100,
    0xC: 0b0111001, 0xD: 0b1011110, 0xE: 0b1111001, 0xF: 0b1110001,
}
HEX_APAGADO = 0b1111111


def bcd_a_7seg_activo_bajo(digito: int | None) -> int:
    """Convierte dígito 0..15 (o ``None`` para apagado) a patrón de 7 bits activo a nivel bajo."""
    if digito is None:
        return HEX_APAGADO
    if not (0 <= digito <= 15):
        raise ValidationError(_m("dl.de2.t01", p0=str(digito)))
    return (~_SEG7_ACTIVO_ALTO[digito]) & 0x7F


def importar_pines_csv(texto_csv: str) -> dict[str, str]:
    """Importa una tabla de asignación de pines ``To,Location`` (formato Quartus/DE2)."""
    pines: dict[str, str] = {}
    for raw in texto_csv.splitlines():
        ln = raw.strip()
        if not ln or ln.lower().startswith(("to,", "node", "#")):
            continue
        partes = [p.strip() for p in ln.split(",")]
        if len(partes) >= 2 and partes[0] and partes[1]:
            pines[partes[0]] = partes[1]
    return pines


@dataclass(frozen=True)
class EstadoPlacaDE2:
    sw: int = 0                    # 18 bits
    key: int = 0b1111              # 4 bits (reposo=1, activo bajo)
    ledr: int = 0                  # 18 bits
    ledg: int = 0                  # 9 bits
    hex_displays: tuple[int, ...] = (HEX_APAGADO,) * 8


def divisor_frecuencia_de2(f_in_hz: int = CLOCK_50_HZ, bits_contador: int = 16) -> Decimal:
    """Calcula la frecuencia exacta de ``f_div``: ``f_in / 2^bits_contador``."""
    if f_in_hz <= 0 or bits_contador < 1:
        raise ValidationError(_m("dl.de2.t02"))
    return Decimal(f_in_hz) / Decimal(1 << bits_contador)


# ---------------------------------------------------------------------------
# Práctica 0 (§22.13-D): MUX 2:1 de 4 bits + 3 convertidores BCD -> 7 seg.
# ---------------------------------------------------------------------------
def practica0_mux4_bcd(sw: int) -> EstadoPlacaDE2:
    """Simula la Práctica 0: ``SW[17..14]`` (A), ``SW[13..10]`` (B), ``SW[0]`` (sel) → HEX6, HEX4, HEX0."""
    if not (0 <= sw < (1 << 18)):
        raise ValidationError(_m("dl.de2.t03"))
    a = (sw >> 14) & 0xF
    b = (sw >> 10) & 0xF
    sel = sw & 1
    out = b if sel else a
    hexs = [HEX_APAGADO] * 8
    hexs[6] = bcd_a_7seg_activo_bajo(a)
    hexs[4] = bcd_a_7seg_activo_bajo(b)
    hexs[0] = bcd_a_7seg_activo_bajo(out)
    return EstadoPlacaDE2(sw=sw, ledr=sw, ledg=out, hex_displays=tuple(hexs))


# ---------------------------------------------------------------------------
# Práctica 1 (§22.14-B): Nucli_P1 — validador de movimientos de ajedrez
# ---------------------------------------------------------------------------
def delta_abs(a: int, b: int) -> int:
    """Bloque ``DELTA``: diferencia absoluta de dos coordenadas de 3 bits (0..7)."""
    if not (0 <= a <= 7 and 0 <= b <= 7):
        raise ValidationError(_m("dl.de2.t04"))
    return a - b if a >= b else b - a


def dcsr_ajedrez(dx: int, dy: int, fitxa: int) -> tuple[int, int, int]:
    """Bloque ``DCSR``: devuelve ``(A_OK, T_OK, MOK)``; ``fitxa=0`` alfil, ``fitxa=1`` torre."""
    if fitxa not in (0, 1):
        raise ValidationError(_m("dl.de2.t05"))
    mov_no_nulo = (dx != 0) or (dy != 0)
    a_ok = 1 if (mov_no_nulo and dx == dy) else 0
    t_ok = 1 if (mov_no_nulo and (dx == 0 or dy == 0)) else 0
    mok = t_ok if fitxa else a_ok
    return a_ok, t_ok, mok


def nucli_p1_bloques(xi: int, yi: int, xf: int, yf: int, fitxa: int) -> int:
    """Realización por bloques ``DELTA`` + ``DCSR`` de ``Nucli_P1``."""
    dx = delta_abs(xi, xf)
    dy = delta_abs(yi, yf)
    return dcsr_ajedrez(dx, dy, fitxa)[2]


def es_movimiento_ajedrez_referencia(xi: int, yi: int, xf: int, yf: int, fitxa: int) -> int:
    """Especificación independiente de reglas del tablero de ajedrez (alfil=0, torre=1)."""
    if (xi, yi) == (xf, yf):
        return 0
    if fitxa == 0:  # alfil: misma diagonal
        return 1 if abs(xf - xi) == abs(yf - yi) else 0
    # torre: misma fila o columna
    return 1 if (xf == xi or yf == yi) else 0


def verificar_nucli_p1_exhaustivo() -> tuple[bool, int, tuple[int, ...] | None]:
    """Comprueba ``Nucli_P1`` contra la referencia en las **8 192 combinaciones** (2^13)."""
    total = 0
    for fitxa in (0, 1):
        for xi in range(8):
            for yi in range(8):
                for xf in range(8):
                    for yf in range(8):
                        total += 1
                        if nucli_p1_bloques(xi, yi, xf, yf, fitxa) != es_movimiento_ajedrez_referencia(xi, yi, xf, yf, fitxa):
                            return False, total, (xi, yi, xf, yf, fitxa)
    return True, total, None


def tabla_2d_6vars(func_dx_dy) -> tuple[tuple[int, ...], ...]:
    """Construye la tabla de verdad bidimensional 8×8 de 6 variables (DX[2:0] × DY[2:0], EP5/EP6)."""
    return tuple(tuple(int(func_dx_dy(dx, dy)) for dy in range(8)) for dx in range(8))


# ---------------------------------------------------------------------------
# Práctica 2 (§22.14-C): Calculadora con teclado hexadecimal (calc)
# ---------------------------------------------------------------------------
class CalculadoraDE2:
    """Modelo secuencial de la Práctica 2 (``*`` borra/espera, dígitos, ``#`` multiplica)."""

    def __init__(self) -> None:
        self.estado = "ESPERA"
        self.reg_a = 0
        self.reg_b = 0
        self.resultado = 0
        self.mostrando_resultado = False

    def pulsar(self, tecla: str) -> EstadoPlacaDE2:
        t = tecla.strip().upper()
        if t == "*":
            self.estado = "ENTRADA"
            self.reg_a = 0
            self.reg_b = 0
            self.resultado = 0
            self.mostrando_resultado = False
        elif t == "#":
            self.estado = "RESULTADO"
            self.resultado = self.reg_a * self.reg_b
            self.mostrando_resultado = True
        elif t in "0123456789":
            if self.estado in ("ESPERA", "ENTRADA"):
                self.estado = "ENTRADA"
                self.reg_a = self.reg_b
                self.reg_b = int(t)
                self.mostrando_resultado = False
        else:
            raise ValidationError(_m("dl.de2.t06", p0=repr(tecla)))
        return self.estado_placa()

    def estado_placa(self) -> EstadoPlacaDE2:
        hexs = [HEX_APAGADO] * 8
        if self.mostrando_resultado:
            decenas = (self.resultado // 10) % 10
            unidades = self.resultado % 10
            hexs[1] = bcd_a_7seg_activo_bajo(decenas)
            hexs[0] = bcd_a_7seg_activo_bajo(unidades)
            ledg = 0
            ledr = 0b1111  # 4 rojos: no acepta datos
        else:
            hexs[1] = bcd_a_7seg_activo_bajo(self.reg_a)
            hexs[0] = bcd_a_7seg_activo_bajo(self.reg_b)
            ledg = 0b1111  # 4 verdes: se pueden introducir datos
            ledr = 0
        return EstadoPlacaDE2(ledr=ledr, ledg=ledg, hex_displays=tuple(hexs))


# ---------------------------------------------------------------------------
# Práctica 3 (§22.14-D): Juego de adivinar un número (jocDE2)
# ---------------------------------------------------------------------------
class JuegoDE2:
    """Modelo determinista de ``jocDE2`` con secreto sembrado y patrón de 8 LEDs verdes."""

    LED_MENOR = 0b11110000     # 4 de la izquierda
    LED_ACERTADO = 0b00111100  # 4 del centro
    LED_MAYOR = 0b00001111     # 4 de la derecha

    def __init__(self, semilla: int = 0x5A) -> None:
        if semilla <= 0:
            raise ValidationError(_m("dl.de2.t07"))
        self._lfsr = semilla & 0xFF
        self.secreto = self._siguiente_secreto()
        self.intento = 0
        self.indicacion = "INICIO"

    def _siguiente_secreto(self) -> int:
        # LFSR determinista de 8 bits (x^8 + x^6 + x^5 + x^4 + 1) -> 0..99
        bit = ((self._lfsr >> 7) ^ (self._lfsr >> 5) ^ (self._lfsr >> 4) ^ (self._lfsr >> 3)) & 1
        self._lfsr = ((self._lfsr << 1) & 0xFF) | bit
        return self._lfsr % 100

    def reiniciar(self) -> EstadoPlacaDE2:
        self.secreto = self._siguiente_secreto()
        self.intento = 0
        self.indicacion = "INICIO"
        return EstadoPlacaDE2(ledg=0)

    def probar(self, numero: int) -> EstadoPlacaDE2:
        if not (0 <= numero <= 99):
            raise ValidationError(_m("dl.de2.t08"))
        self.intento = numero
        if numero < self.secreto:
            self.indicacion = "MENOR"
            ledg = self.LED_MENOR
        elif numero > self.secreto:
            self.indicacion = "MAYOR"
            ledg = self.LED_MAYOR
        else:
            self.indicacion = "ACERTADO"
            ledg = self.LED_ACERTADO
        hexs = [HEX_APAGADO] * 8
        hexs[1] = bcd_a_7seg_activo_bajo(numero // 10)
        hexs[0] = bcd_a_7seg_activo_bajo(numero % 10)
        return EstadoPlacaDE2(ledg=ledg, hex_displays=tuple(hexs))


# ---------------------------------------------------------------------------
# Cronograma estilo Quartus (§22.13-C)
# ---------------------------------------------------------------------------
def cronograma_quartus(
    t_final_ns: int,
    rejilla_ns: int,
    relojes_periodo_ns: Mapping[str, int],
) -> tuple[tuple[int, dict[str, int]], ...]:
    """Genera muestras sobre la rejilla ``0, rejilla, ..., t_final - rejilla`` con relojes de periodo dado."""
    if t_final_ns <= 0 or rejilla_ns <= 0 or t_final_ns % rejilla_ns != 0:
        raise ValidationError(_m("dl.de2.t09"))
    muestras: list[tuple[int, dict[str, int]]] = []
    for t in range(0, t_final_ns, rejilla_ns):
        vals: dict[str, int] = {}
        for nom, per in relojes_periodo_ns.items():
            if per <= 0:
                raise ValidationError(_m("dl.de2.t10", p0=str(nom)))
            mitad = per // 2
            vals[nom] = 0 if (t % per) < mitad else 1
        muestras.append((t, vals))
    return tuple(muestras)
