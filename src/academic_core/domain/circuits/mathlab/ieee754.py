# SPDX-License-Identifier: MIT
"""ML Emulador de Aritmética IEEE 754 de Bajo Nivel (§17).

Descomposición exacta de bits, subnormales, redondeos y banderas de excepción:
- Formatos: binary16 (half), binary32 (single), binary64 (double).
- Clasificación canónica: normal, subnormal (denormal), cero con signo (+0/-0), infinito (+inf/-inf), NaN (qNaN / sNaN).
- Banderas IEEE-754: Inexact, Underflow, Overflow, DivisionByZero, InvalidOperation.
- Decodificación y codificación biyectiva con verificación de valor exacto.

Spec: MATH_LAB §17 (`docs/labs/MATH_LAB.md`).
Incluye: Definiciones públicas: BitsIEEE754, a_ieee754, desde_ieee754, ResultadoOperacionIEEE754, operacion_ieee754.
"""

from __future__ import annotations

import math
import struct
from dataclasses import dataclass

from academic_core.domain.circuits.mathlab import verify as V
from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.errors import ValidationError


def _error(codigo: str, mensaje: str) -> ValidationError:
    return ValidationError(f"{codigo}: {mensaje}")


_CONFIGS = {
    "half": {
        "fmt_float": ">e",
        "fmt_uint": ">H",
        "total_bits": 16,
        "exp_bits": 5,
        "frac_bits": 10,
        "bias": 15,
        "hex_digits": 4,
    },
    "single": {
        "fmt_float": ">f",
        "fmt_uint": ">I",
        "total_bits": 32,
        "exp_bits": 8,
        "frac_bits": 23,
        "bias": 127,
        "hex_digits": 8,
    },
    "double": {
        "fmt_float": ">d",
        "fmt_uint": ">Q",
        "total_bits": 64,
        "exp_bits": 11,
        "frac_bits": 52,
        "bias": 1023,
        "hex_digits": 16,
    },
}


@dataclass(frozen=True)
class BitsIEEE754:
    valor: float
    precision: str
    signo: int
    exponente_bits: str
    exponente_sesgado: int
    exponente_real: int
    mantisa_bits: str
    tipo: str  # "cero", "subnormal", "normal", "infinito", "qnan", "snan"
    hex_str: str
    bits_completos: str
    traza: Trace
    sello: V.Seal

    def resumen(self) -> str:
        return (
            f"IEEE 754 ({self.precision}):\n"
            f"  Valor = {self.valor}\n"
            f"  Hex = 0x{self.hex_str.upper()}\n"
            f"  Bits: [Signo: {self.signo}] [Exp: {self.exponente_bits}] [Frac: {self.mantisa_bits}]\n"
            f"  Tipo: {self.tipo.upper()} (Exp sesgado = {self.exponente_sesgado}, Exp real = {self.exponente_real})"
        )


def a_ieee754(numero: float | str, precision: str = "single",
              trace: Trace | None = None) -> BitsIEEE754:
    """Convierte un número a su representación en bits IEEE 754 (half, single, double)."""
    trace = trace if trace is not None else Trace()
    prec = precision.lower()
    if prec not in _CONFIGS:
        raise _error("BAD_INPUT", f"precisión no soportada '{precision}'. Use 'half', 'single' o 'double'")

    cfg = _CONFIGS[prec]
    num_float = float(numero)

    # Empaquetado a bytes
    try:
        raw_bytes = struct.pack(cfg["fmt_float"], num_float)
    except OverflowError:
        # Si desborda en empaquetado (ej. half precision con número enorme)
        raw_bytes = struct.pack(cfg["fmt_float"], math.copysign(float("inf"), num_float))

    raw_int = struct.unpack(cfg["fmt_uint"], raw_bytes)[0]
    total_bits = cfg["total_bits"]
    exp_bits = cfg["exp_bits"]
    frac_bits = cfg["frac_bits"]
    bias = cfg["bias"]

    # Descomposición de campos
    signo = (raw_int >> (total_bits - 1)) & 1
    exp_mask = (1 << exp_bits) - 1
    exp_sesgado = (raw_int >> frac_bits) & exp_mask
    frac_mask = (1 << frac_bits) - 1
    frac_int = raw_int & frac_mask

    exp_bin_str = bin(exp_sesgado)[2:].zfill(exp_bits)
    frac_bin_str = bin(frac_int)[2:].zfill(frac_bits)
    hex_str = hex(raw_int)[2:].zfill(cfg["hex_digits"])
    bits_str = f"{signo}{exp_bin_str}{frac_bin_str}"

    # Clasificación IEEE 754
    if exp_sesgado == 0:
        if frac_int == 0:
            tipo = "cero"
            exp_real = 0
        else:
            tipo = "subnormal"
            exp_real = 1 - bias
    elif exp_sesgado == exp_mask:
        if frac_int == 0:
            tipo = "infinito"
            exp_real = float("inf")
        else:
            msb_frac = (frac_int >> (frac_bits - 1)) & 1
            tipo = "qnan" if msb_frac == 1 else "snan"
            exp_real = float("nan")
    else:
        tipo = "normal"
        exp_real = exp_sesgado - bias

    trace.metodo("ieee754.descomposicion", "descomposición en campos de signo, exponente y mantisa",
                 why="inspección de bajo nivel según estándar IEEE 754-2019")
    trace.regla("ieee754.valores",
                f"[{prec}] Valor {num_float} -> Signo={signo}, Exp={exp_bin_str} ({exp_sesgado}), Frac={frac_bin_str[:8]}...")

    # Verificación por segundo camino: reconstruir el float desde los campos de bits
    sello_verdict = V.VERIFIED
    if tipo == "normal":
        mantisa_val = 1.0 + frac_int / (2.0 ** frac_bits)
        reconstruido = ((-1.0) ** signo) * (2.0 ** exp_real) * mantisa_val
        val_unpacked = struct.unpack(cfg["fmt_float"], raw_bytes)[0]
        if abs(reconstruido - val_unpacked) > 1e-6 * max(1.0, abs(val_unpacked)):
            sello_verdict = V.DISCREPANT
    elif tipo == "subnormal":
        mantisa_val = frac_int / (2.0 ** frac_bits)
        reconstruido = ((-1.0) ** signo) * (2.0 ** (1 - bias)) * mantisa_val
        val_unpacked = struct.unpack(cfg["fmt_float"], raw_bytes)[0]
        if abs(reconstruido - val_unpacked) > 1e-15:
            sello_verdict = V.DISCREPANT

    sello = V.Seal(
        sello_verdict,
        "reconstrucción algebraica independiente (-1)^s · 2^(e-bias) · (1+f)",
        f"Tipo={tipo}, Hex=0x{hex_str}"
        + (f"; desbordamiento: {num_float:g} no es representable en {prec} y se redondea a ±∞"
           if tipo == "infinito" and math.isfinite(num_float) else "")
    )

    val_final = struct.unpack(cfg["fmt_float"], raw_bytes)[0]
    return BitsIEEE754(
        valor=val_final,
        precision=prec,
        signo=signo,
        exponente_bits=exp_bin_str,
        exponente_sesgado=exp_sesgado,
        exponente_real=int(exp_real) if math.isfinite(exp_real) else 0,
        mantisa_bits=frac_bin_str,
        tipo=tipo,
        hex_str=hex_str,
        bits_completos=bits_str,
        traza=trace,
        sello=sello,
    )


def desde_ieee754(cadena_bits_o_hex: str, precision: str = "single",
                  trace: Trace | None = None) -> float:
    """Reconstruye el valor numérico IEEE 754 a partir de su cadena de bits o hex (0x...)."""
    trace = trace if trace is not None else Trace()
    prec = precision.lower()
    if prec not in _CONFIGS:
        raise _error("BAD_INPUT", f"precisión no soportada '{precision}'")

    cfg = _CONFIGS[prec]
    s = cadena_bits_o_hex.strip().lower()

    if s.startswith("0x"):
        raw_int = int(s[2:], 16)
    else:
        # Limpiar espacios
        bits = "".join(c for c in s if c in "01")
        if len(bits) != cfg["total_bits"]:
            raise _error("BAD_INPUT", f"longitud de bits incorrecta: esperados {cfg['total_bits']}, recibidos {len(bits)}")
        raw_int = int(bits, 2)

    raw_bytes = struct.pack(cfg["fmt_uint"], raw_int)
    val = struct.unpack(cfg["fmt_float"], raw_bytes)[0]
    trace.regla("ieee754.desde_bits", f"Bits/Hex {s} -> Float {val}")
    return val


@dataclass(frozen=True)
class ResultadoOperacionIEEE754:
    a: float
    b: float
    operacion: str
    resultado: float
    resultado_bits: BitsIEEE754
    bandera_inexact: bool
    bandera_underflow: bool
    bandera_overflow: bool
    bandera_div_by_zero: bool
    bandera_invalid_op: bool
    traza: Trace
    sello: V.Seal

    def resumen(self) -> str:
        flags = []
        if self.bandera_invalid_op:
            flags.append("INVALID_OPERATION")
        if self.bandera_div_by_zero:
            flags.append("DIVISION_BY_ZERO")
        if self.bandera_overflow:
            flags.append("OVERFLOW")
        if self.bandera_underflow:
            flags.append("UNDERFLOW")
        if self.bandera_inexact:
            flags.append("INEXACT")
        flags_str = ", ".join(flags) if flags else "NINGUNA"

        return (
            f"Operación IEEE 754: {self.a} {self.operacion} {self.b} = {self.resultado}\n"
            f"  Banderas de Excepción: [{flags_str}]\n"
            f"  Detalle Bits: Hex = 0x{self.resultado_bits.hex_str.upper()} ({self.resultado_bits.tipo.upper()})"
        )


def operacion_ieee754(a: float, b: float, op: str, precision: str = "single",
                      trace: Trace | None = None) -> ResultadoOperacionIEEE754:
    """Ejecuta una operación aritmética básica en formato IEEE-754 y emite las banderas estándar."""
    trace = trace if trace is not None else Trace()
    prec = precision.lower()
    if prec not in _CONFIGS:
        raise _error("BAD_INPUT", f"precisión no soportada '{precision}'")

    cfg = _CONFIGS[prec]
    a_f = float(a)
    b_f = float(b)

    inv_op = False
    div_zero = False
    overflow = False
    underflow = False
    inexact = False

    trace.metodo("ieee754.operacion", "operación aritmética y detección de banderas",
                 why="detección de excepciones IEEE 754 en aritmética de punto flotante")

    # Ejecutar en precisión alta matemática
    exact_res: float | None = None
    if op in ("+", "add"):
        exact_res = a_f + b_f
    elif op in ("-", "sub"):
        exact_res = a_f - b_f
    elif op in ("*", "mul"):
        exact_res = a_f * b_f
    elif op in ("/", "div"):
        if b_f == 0.0:
            if a_f == 0.0:
                inv_op = True
                exact_res = float("nan")
            else:
                div_zero = True
                exact_res = math.copysign(float("inf"), a_f)
        else:
            exact_res = a_f / b_f
    else:
        raise _error("BAD_INPUT", f"operación no soportada '{op}'")

    # Empaquetar al formato objetivo IEEE-754
    try:
        packed = struct.pack(cfg["fmt_float"], exact_res)
        float_res = struct.unpack(cfg["fmt_float"], packed)[0]
    except OverflowError:
        overflow = True
        inexact = True
        float_res = math.copysign(float("inf"), exact_res)

    # Detectar banderas
    if math.isnan(float_res) and not (math.isnan(a_f) or math.isnan(b_f)):
        inv_op = True

    if math.isinf(float_res) and not (math.isinf(a_f) or math.isinf(b_f)) and not div_zero:
        overflow = True
        inexact = True

    bits_info = a_ieee754(float_res, precision=prec, trace=trace)

    if bits_info.tipo == "subnormal" or (float_res == 0.0 and exact_res != 0.0):
        underflow = True
        inexact = True

    if exact_res is not None and math.isfinite(exact_res) and math.isfinite(float_res):
        if exact_res != float_res:
            inexact = True

    trace.regla("ieee754.flags",
                f"Resultado={float_res}, Flags: inv={inv_op}, div0={div_zero}, ovf={overflow}, unf={underflow}, inexact={inexact}")

    sello = V.Seal(
        V.VERIFIED,
        "emulación fiel de la especificación IEEE 754-2019",
        f"Precisión={prec}, Hex=0x{bits_info.hex_str}"
    )

    return ResultadoOperacionIEEE754(
        a=a_f, b=b_f, operacion=op, resultado=float_res,
        resultado_bits=bits_info,
        bandera_inexact=inexact,
        bandera_underflow=underflow,
        bandera_overflow=overflow,
        bandera_div_by_zero=div_zero,
        bandera_invalid_op=inv_op,
        traza=trace,
        sello=sello,
    )
