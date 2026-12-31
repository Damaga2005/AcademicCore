# SPDX-License-Identifier: MIT
"""DL-20 (§22.6): realización hardware de procesado digital de señal y protocolos serie.

Incluye (100 % dominio puro con ``int`` y ``Decimal``, cero ``float``):
- Coma fija ``Qm.n`` con redondeo/truncamiento, saturación/desbordamiento y SQNR teórico.
- Realización hardware de filtros FIR (estructura directa y transpuesta) cuantizados frente a
  referencia exacta.
- **CORDIC** en modo rotación y modo vectorial paso a paso (tabla exacta ``atan(2^-i)``).
- Lado digital de **ADC/DAC**: codificador de prioridad flash y FSM del registro **SAR**.
- Generador y decodificador de tramas **UART** (paridad y error de trama), **SPI** y **I2C**.
- Paso hardware MAC de filtro adaptativo **LMS** en coma fija.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from decimal import ROUND_FLOOR, ROUND_HALF_UP, Decimal

from academic_core.errors import ValidationError

from academic_core.domain.digital.mensajes import m as _m, registrar

TEXTOS = {
    'dl.dsp_hw.t01': 'INVALID_DSP: bits debe ser >= 1',
    'dl.dsp_hw.t02': 'INVALID_DSP: formato Qm.n inválido',
    'dl.dsp_hw.t03': "INVALID_DSP: estructura debe ser 'directa' o 'transpuesta'",
    'dl.dsp_hw.t04': 'INVALID_DSP: se requiere al menos un coeficiente',
    'dl.dsp_hw.t05': 'INVALID_DSP: iteraciones CORDIC fuera de rango 1..16',
    'dl.dsp_hw.t06': 'INVALID_DSP: comparadores debe ser una secuencia de 0/1',
    'dl.dsp_hw.t07': 'INVALID_DSP: parámetros SAR fuera de rango',
    'dl.dsp_hw.t08': 'INVALID_DSP: parámetros UART inválidos',
    'dl.dsp_hw.t09': 'INVALID_DSP: longitud o bits de trama UART inválidos',
    'dl.dsp_hw.t10': 'INVALID_DSP: bits SPI debe estar entre 1 y 16',
    'dl.dsp_hw.t11': 'INVALID_DSP: dirección (7 bits) o dato (8 bits) I2C fuera de rango',
    'dl.dsp_hw.t12': 'INVALID_DSP: pesos y x_ventana deben tener igual longitud > 0',
}
registrar(TEXTOS)


# Tabla exacta de atan(2^-i) en radianes para i = 0..15 (precisión 20 decimales)
_ATAN_TABLA: tuple[Decimal, ...] = (
    Decimal("0.78539816339744830962"),  # atan(1)
    Decimal("0.46364760900080611621"),  # atan(1/2)
    Decimal("0.24497866312686415417"),  # atan(1/4)
    Decimal("0.12435499454676143503"),  # atan(1/8)
    Decimal("0.06241880999595734847"),  # atan(1/16)
    Decimal("0.03123983343026827625"),  # atan(1/32)
    Decimal("0.01562372862047683080"),  # atan(1/64)
    Decimal("0.00781234106010111130"),  # atan(1/128)
    Decimal("0.00390623013196697183"),  # atan(1/256)
    Decimal("0.00195312251647881869"),  # atan(1/512)
    Decimal("0.00097656218955931943"),  # atan(1/1024)
    Decimal("0.00048828121119489828"),  # atan(1/2048)
    Decimal("0.00024414062014936176"),  # atan(1/4096)
    Decimal("0.00012207031189367020"),  # atan(1/8192)
    Decimal("0.00006103515617420877"),  # atan(1/16384)
    Decimal("0.00003051757811552610"),  # atan(1/32768)
)


@dataclass(frozen=True)
class ValorQmn:
    m: int
    n: int
    entero: int
    valor: Decimal
    error: Decimal
    desbordamiento: bool


@dataclass(frozen=True)
class PasoCORDIC:
    iteracion: int
    x: Decimal
    y: Decimal
    z: Decimal
    di: int


@dataclass(frozen=True)
class ResultadoCORDIC:
    modo: str
    x_final: Decimal
    y_final: Decimal
    z_final: Decimal
    ganancia_k: Decimal
    pasos: tuple[PasoCORDIC, ...]


@dataclass(frozen=True)
class ResultadoSAR:
    codigo_binario: int
    codigo_offset: int
    codigo_c2: int
    v_dac_final: Decimal
    ensayos: tuple[tuple[int, int, Decimal, int], ...]  # (bit_idx, peso, v_dac, comp)


@dataclass(frozen=True)
class TramaUART:
    dato: int
    bits: tuple[int, ...]
    paridad: str
    bits_stop: int


@dataclass(frozen=True)
class DecodificacionUART:
    dato: int
    error_paridad: bool
    error_trama: bool


def sqnr_teorico_db(bits: int) -> Decimal:
    """``SQNR ≈ 6,02·N + 1,76 dB`` para cuantizador uniforme de ``N`` bits."""
    if bits < 1:
        raise ValidationError(_m("dl.dsp_hw.t01"))
    return Decimal("6.02") * Decimal(bits) + Decimal("1.76")


def cuantizar_qmn(
    valor: Decimal | str,
    m: int,
    n: int,
    *,
    redondeo: bool = True,
    saturar: bool = True,
) -> ValorQmn:
    """Cuantiza ``valor`` en complemento a 2 formato ``Qm.n`` (1 bit signo + m-1 enteros + n frac)."""
    if m < 1 or n < 0 or m + n > 32:
        raise ValidationError(_m("dl.dsp_hw.t02"))
    v = Decimal(str(valor))
    escala = Decimal(1 << n)
    q_raw = v * escala
    modo = ROUND_HALF_UP if redondeo else ROUND_FLOOR
    entero = int(q_raw.to_integral_value(rounding=modo))
    min_i = -(1 << (m + n - 1))
    max_i = (1 << (m + n - 1)) - 1
    desb = entero < min_i or entero > max_i
    if desb:
        if saturar:
            entero = max(min_i, min(max_i, entero))
        else:
            ancho = 1 << (m + n)
            entero = ((entero - min_i) % ancho) + min_i
    rec = Decimal(entero) / escala
    return ValorQmn(m, n, entero, rec, rec - v, desb)


def fir_hardware(
    entrada: Sequence[Decimal | str],
    coeficientes: Sequence[Decimal | str],
    m: int,
    n: int,
    *,
    estructura: str = "directa",
) -> tuple[tuple[Decimal, ...], tuple[Decimal, ...]]:
    """Simula un filtro FIR en ``Qm.n`` (directa o transpuesta) y devuelve ``(salida_hw, ref_exacta)``."""
    if estructura not in ("directa", "transpuesta"):
        raise ValidationError(_m("dl.dsp_hw.t03"))
    if not coeficientes:
        raise ValidationError(_m("dl.dsp_hw.t04"))
    xs = [Decimal(str(x)) for x in entrada]
    hs = [Decimal(str(h)) for h in coeficientes]
    hs_q = [cuantizar_qmn(h, m, n).valor for h in hs]
    xs_q = [cuantizar_qmn(x, m, n).valor for x in xs]
    orden = len(hs)

    # Referencia exacta sin cuantización
    ref: list[Decimal] = []
    for k in range(len(xs)):
        acc = Decimal("0")
        for j in range(orden):
            if k - j >= 0:
                acc += hs[j] * xs[k - j]
        ref.append(acc)

    sal_hw: list[Decimal] = []
    if estructura == "directa":
        for k in range(len(xs_q)):
            acc = Decimal("0")
            for j in range(orden):
                if k - j >= 0:
                    acc += hs_q[j] * xs_q[k - j]
            sal_hw.append(cuantizar_qmn(acc, m, n).valor)
    else:
        # Estructura transpuesta: registros de retardo suman h[j]*x[k]
        regs = [Decimal("0")] * orden
        for xk in xs_q:
            y = regs[0] + hs_q[0] * xk
            sal_hw.append(cuantizar_qmn(y, m, n).valor)
            nuevos = [Decimal("0")] * orden
            for j in range(orden - 1):
                nuevos[j] = regs[j + 1] + hs_q[j + 1] * xk
            regs = nuevos
    return tuple(sal_hw), tuple(ref)


def _ganancia_cordic(iteraciones: int) -> Decimal:
    prod = Decimal("1")
    for i in range(iteraciones):
        pot = Decimal(1) / Decimal(1 << (2 * i))
        prod *= (Decimal("1") + pot).sqrt()
    return prod


def cordic_rotacion(
    x0: Decimal | str,
    y0: Decimal | str,
    angulo_rad: Decimal | str,
    *,
    iteraciones: int = 12,
) -> ResultadoCORDIC:
    """CORDIC en modo rotación (``z → 0``): gira ``(x0, y0)`` un ángulo ``angulo_rad``."""
    if not (1 <= iteraciones <= len(_ATAN_TABLA)):
        raise ValidationError(_m("dl.dsp_hw.t05"))
    k_g = _ganancia_cordic(iteraciones)
    x = Decimal(str(x0)) / k_g
    y = Decimal(str(y0)) / k_g
    z = Decimal(str(angulo_rad))
    pasos: list[PasoCORDIC] = []
    for i in range(iteraciones):
        di = 1 if z >= 0 else -1
        shift = Decimal(1 << i)
        nx = x - Decimal(di) * (y / shift)
        ny = y + Decimal(di) * (x / shift)
        nz = z - Decimal(di) * _ATAN_TABLA[i]
        x, y, z = nx, ny, nz
        pasos.append(PasoCORDIC(i, x, y, z, di))
    return ResultadoCORDIC("rotacion", x, y, z, k_g, tuple(pasos))


def cordic_vectorial(
    x0: Decimal | str,
    y0: Decimal | str,
    *,
    iteraciones: int = 12,
) -> ResultadoCORDIC:
    """CORDIC en modo vectorial (``y → 0``): calcula módulo ``x_final`` y ángulo ``z_final``."""
    if not (1 <= iteraciones <= len(_ATAN_TABLA)):
        raise ValidationError(_m("dl.dsp_hw.t05"))
    k_g = _ganancia_cordic(iteraciones)
    x = Decimal(str(x0))
    y = Decimal(str(y0))
    z = Decimal("0")
    pasos: list[PasoCORDIC] = []
    for i in range(iteraciones):
        di = -1 if y >= 0 else 1
        shift = Decimal(1 << i)
        nx = x - Decimal(di) * (y / shift)
        ny = y + Decimal(di) * (x / shift)
        nz = z - Decimal(di) * _ATAN_TABLA[i]
        x, y, z = nx, ny, nz
        pasos.append(PasoCORDIC(i, x, y, z, di))
    return ResultadoCORDIC("vectorial", x / k_g, y / k_g, z, k_g, tuple(pasos))


def codificador_prioridad_flash(comparadores: Sequence[int]) -> int:
    """Codificador de prioridad de un ADC flash (código termómetro → binario)."""
    if not comparadores or any(c not in (0, 1) for c in comparadores):
        raise ValidationError(_m("dl.dsp_hw.t06"))
    for idx in range(len(comparadores) - 1, -1, -1):
        if comparadores[idx] == 1:
            return idx + 1
    return 0


def registro_sar(v_in: Decimal | str, v_ref: Decimal | str, bits: int) -> ResultadoSAR:
    """Simula la FSM de aproximaciones sucesivas (SAR) bit a bit de MSB a LSB."""
    vin = Decimal(str(v_in))
    vref = Decimal(str(v_ref))
    if bits < 1 or bits > 16 or vref <= 0 or vin < 0 or vin > vref:
        raise ValidationError(_m("dl.dsp_hw.t07"))
    codigo = 0
    ensayos: list[tuple[int, int, Decimal, int]] = []
    denom = Decimal(1 << bits)
    for b in range(bits - 1, -1, -1):
        peso = 1 << b
        prueba = codigo | peso
        v_dac = vref * Decimal(prueba) / denom
        comp = 1 if vin >= v_dac else 0
        if comp:
            codigo = prueba
        ensayos.append((b, peso, v_dac, comp))
    mitad = 1 << (bits - 1)
    v_final = vref * Decimal(codigo) / denom
    return ResultadoSAR(
        codigo_binario=codigo,
        codigo_offset=codigo ^ mitad,
        codigo_c2=codigo - mitad,
        v_dac_final=v_final,
        ensayos=tuple(ensayos),
    )


def codificar_trama_uart(dato: int, *, paridad: str = "par", bits_stop: int = 1) -> TramaUART:
    """Genera trama UART (start=0, 8 bits LSB primero, paridad opcional, stop=1)."""
    if not (0 <= dato <= 255) or paridad not in ("ninguna", "par", "impar") or bits_stop not in (1, 2):
        raise ValidationError(_m("dl.dsp_hw.t08"))
    datos_bits = [(dato >> i) & 1 for i in range(8)]
    trama = [0] + datos_bits
    if paridad != "ninguna":
        unos = sum(datos_bits)
        p_bit = (unos % 2) if paridad == "par" else (1 - (unos % 2))
        trama.append(p_bit)
    trama.extend([1] * bits_stop)
    return TramaUART(dato, tuple(trama), paridad, bits_stop)


def decodificar_trama_uart(bits: Sequence[int], *, paridad: str = "par", bits_stop: int = 1) -> DecodificacionUART:
    """Decodifica una trama UART y señala errores de paridad o de trama (start/stop)."""
    esperado_len = 1 + 8 + (0 if paridad == "ninguna" else 1) + bits_stop
    if len(bits) != esperado_len or any(b not in (0, 1) for b in bits):
        raise ValidationError(_m("dl.dsp_hw.t09"))
    err_trama = (bits[0] != 0) or any(b != 1 for b in bits[-bits_stop:])
    datos_bits = list(bits[1:9])
    dato = sum(b << i for i, b in enumerate(datos_bits))
    err_par = False
    if paridad != "ninguna":
        p_rec = bits[9]
        unos = sum(datos_bits)
        p_esp = (unos % 2) if paridad == "par" else (1 - (unos % 2))
        err_par = (p_rec != p_esp)
    return DecodificacionUART(dato, err_par, err_trama)


def simular_trama_spi(tx_master: int, tx_slave: int, *, bits: int = 8) -> tuple[int, int]:
    """Intercambio full-duplex SPI MSB primero: devuelve ``(rx_master, rx_slave)``."""
    if bits < 1 or bits > 16:
        raise ValidationError(_m("dl.dsp_hw.t10"))
    rx_m = 0
    rx_s = 0
    for i in range(bits - 1, -1, -1):
        mosi = (tx_master >> i) & 1
        miso = (tx_slave >> i) & 1
        rx_s = (rx_s << 1) | mosi
        rx_m = (rx_m << 1) | miso
    return rx_m, rx_s


def construir_trama_i2c(direccion_7b: int, lectura: bool, dato: int, *, ack_dir: bool = True, ack_dato: bool = True) -> tuple[str, ...]:
    """Construye la secuencia simbólica de una transacción I2C (START, DIR, R/W, ACK, DATO, ACK, STOP)."""
    if not (0 <= direccion_7b <= 127) or not (0 <= dato <= 255):
        raise ValidationError(_m("dl.dsp_hw.t11"))
    return (
        "START",
        f"ADDR=0x{direccion_7b:02X}",
        "R" if lectura else "W",
        "ACK" if ack_dir else "NACK",
        f"DATA=0x{dato:02X}",
        "ACK" if ack_dato else "NACK",
        "STOP",
    )


def paso_lms_hw(
    pesos: Sequence[Decimal | str],
    x_ventana: Sequence[Decimal | str],
    deseado: Decimal | str,
    mu: Decimal | str,
    m: int,
    n: int,
) -> tuple[Decimal, Decimal, tuple[Decimal, ...]]:
    """Un ciclo MAC hardware de LMS en coma fija ``Qm.n``: devuelve ``(y, error, nuevos_pesos)``."""
    if len(pesos) != len(x_ventana) or not pesos:
        raise ValidationError(_m("dl.dsp_hw.t12"))
    ws = [cuantizar_qmn(w, m, n).valor for w in pesos]
    xs = [cuantizar_qmn(x, m, n).valor for x in x_ventana]
    d = cuantizar_qmn(deseado, m, n).valor
    mu_d = Decimal(str(mu))
    y = cuantizar_qmn(sum((w * x for w, x in zip(ws, xs)), Decimal("0")), m, n).valor
    err = cuantizar_qmn(d - y, m, n).valor
    nuevos = tuple(cuantizar_qmn(w + mu_d * err * x, m, n).valor for w, x in zip(ws, xs))
    return y, err, nuevos
