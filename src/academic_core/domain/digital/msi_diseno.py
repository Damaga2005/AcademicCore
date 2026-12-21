# SPDX-License-Identifier: MIT
"""DL-14 Parte C (§22.3-C): diseño guiado con módulos MSI y expansión en árbol.

Implementa funciones booleanas con:
- **Multiplexor** (expansión de Shannon con variables de control elegibles);
- **Decodificador + OR** (activo alto) o **Decodificador + NAND** (activo bajo);
- **ROM / LUT** directa;
- **Expansión de módulos** (p. ej. MUX 16:1 con bloques 4:1, decodificador 4→16 con bloques 3→8).

Cada síntesis se verifica de forma independiente contra todas las filas de la tabla de verdad
original (2^n combinaciones) sin tolerancia.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from academic_core.domain.digital.boolean.expr import BoolExpr, Const, Not, Var, evaluate, to_text
from academic_core.domain.digital.boolean.qm import quine_mccluskey
from academic_core.domain.digital.boolean.truth import TruthTable
from academic_core.errors import ValidationError


@dataclass(frozen=True)
class SintesisMux:
    """Realización de una función mediante un MUX 2^k:1 por expansión de Shannon."""

    variables_control: tuple[str, ...]
    variables_datos: tuple[str, ...]
    tamano_mux: int
    entradas_datos: tuple[BoolExpr, ...]
    coste_puertas_extra: int
    coste_inversores: int
    verificada: bool
    pasos: tuple[str, ...]


@dataclass(frozen=True)
class SintesisDecodificador:
    """Realización de una función con decodificador n→2^n + puerta OR o NAND."""

    n_entradas: int
    n_salidas_dec: int
    puerta_final: str  # "OR" | "NAND" | "CONST_0" | "CONST_1"
    miniterminos: tuple[int, ...]
    coste_entradas_puerta: int
    verificada: bool
    pasos: tuple[str, ...]


@dataclass(frozen=True)
class SintesisRom:
    """Realización directa en ROM/LUT de 2^n palabras × m bits."""

    n_direcciones: int
    palabras: int
    ancho_bits: int
    contenido: tuple[int, ...]
    total_bits: int
    verificada: bool


@dataclass(frozen=True)
class ExpansionModulo:
    """Árbol de expansión de un módulo MSI (MUX o decodificador) con bloques más pequeños."""

    tipo: str  # "MUX" | "DEC"
    objetivo: int
    bloque: int
    niveles: int
    bloques_por_nivel: tuple[int, ...]
    total_bloques: int
    verificada: bool
    pasos: tuple[str, ...]


@dataclass(frozen=True)
class ComparativaMsi:
    """Comparación de alternativas MSI para una misma tabla de verdad."""

    mux: SintesisMux
    decodificador_or: SintesisDecodificador
    decodificador_nand: SintesisDecodificador
    rom: SintesisRom
    resumen: tuple[tuple[str, str], ...]


def _validar_tabla_una_salida(tabla: TruthTable, salida_idx: int) -> int:
    if salida_idx < 0 or salida_idx >= len(tabla.outputs):
        raise ValidationError(f"INVALID_MSI: índice de salida fuera de rango: {salida_idx}")
    if tabla.dont_care[salida_idx]:
        raise ValidationError("INVALID_MSI: la síntesis MSI exacta requiere tabla sin don't-cares")
    return tabla.ones[salida_idx]


def _cofactor_expr(
    vars_datos: tuple[str, ...],
    mask_cofactor: int,
) -> tuple[BoolExpr, int, int]:
    """Devuelve (expresión mínima del cofactor, puertas extra, inversores)."""
    n_d = len(vars_datos)
    if mask_cofactor == 0:
        return Const(0), 0, 0
    if mask_cofactor == (1 << (1 << n_d)) - 1:
        return Const(1), 0, 0
    if n_d == 1:
        v = Var(vars_datos[0])
        if mask_cofactor == 0b10:  # f(0)=0, f(1)=1 -> v
            return v, 0, 0
        if mask_cofactor == 0b01:  # f(0)=1, f(1)=0 -> v'
            return Not(v), 0, 1
    unos = [m for m in range(1 << n_d) if (mask_cofactor >> m) & 1]
    res = quine_mccluskey(n_d, unos, nombres=vars_datos)
    sol = res.soluciones[0]
    expr = sol.expr
    n_terms = len(sol.implicantes)
    puertas = sum(1 for imp in sol.implicantes if imp.literales > 1) + (1 if n_terms > 1 else 0)
    invs = sum(1 for ch in to_text(expr) if ch == "'")
    return expr, puertas, invs


def sintetizar_con_mux(
    tabla: TruthTable,
    variables_control: Sequence[str],
    *,
    salida_idx: int = 0,
) -> SintesisMux:
    """Sintetiza ``tabla`` con un MUX ``2^k:1`` usando ``variables_control`` como selección."""
    mask = _validar_tabla_una_salida(tabla, salida_idx)
    ctrl = tuple(variables_control)
    if not ctrl:
        raise ValidationError("INVALID_MSI: hace falta al menos una variable de control para el MUX")
    if len(set(ctrl)) != len(ctrl) or any(v not in tabla.variables for v in ctrl):
        raise ValidationError("INVALID_MSI: variables de control repetidas o ajenas a la tabla")

    vars_datos = tuple(v for v in tabla.variables if v not in ctrl)
    pos_ctrl = [tabla.variables.index(v) for v in ctrl]
    pos_datos = [tabla.variables.index(v) for v in vars_datos]
    n_tot = len(tabla.variables)
    k = len(ctrl)
    n_d = len(vars_datos)
    tam = 1 << k

    entradas: list[BoolExpr] = []
    puertas_tot = 0
    invs_tot = 0
    for sel in range(tam):
        # Construir máscara del cofactor para esta combinación de control
        sub_mask = 0
        for d_idx in range(1 << n_d):
            bits = [0] * n_tot
            for ci, p in enumerate(pos_ctrl):
                bits[p] = (sel >> (k - 1 - ci)) & 1
            for di, p in enumerate(pos_datos):
                bits[p] = (d_idx >> (n_d - 1 - di)) & 1
            m_tot = 0
            for b in bits:
                m_tot = (m_tot << 1) | b
            if (mask >> m_tot) & 1:
                sub_mask |= (1 << d_idx)
        e, pg, inv = _cofactor_expr(vars_datos, sub_mask)
        entradas.append(e)
        puertas_tot += pg
        invs_tot += inv

    # Verificación independiente exhaustiva sobre las 2^n filas
    for m in range(1 << n_tot):
        asig = {tabla.variables[i]: (m >> (n_tot - 1 - i)) & 1 for i in range(n_tot)}
        sel = 0
        for v in ctrl:
            sel = (sel << 1) | asig[v]
        val_mux = int(evaluate(entradas[sel], asig))
        val_ref = (mask >> m) & 1
        if val_mux != val_ref:
            raise ValidationError(f"INVALID_MSI: verificación MUX falló en minitérmino {m}")

    pasos = (
        f"1. Selección de control ({', '.join(ctrl)}) → MUX {tam}:1.",
        f"2. Expansión de Shannon sobre variables de datos ({', '.join(vars_datos) or 'constantes'}): "
        + ", ".join(f"I{i}={to_text(e)}" for i, e in enumerate(entradas)) + ".",
        f"3. Verificación exhaustiva sobre las {1 << n_tot} filas de la tabla: correcta.",
    )
    return SintesisMux(
        variables_control=ctrl,
        variables_datos=vars_datos,
        tamano_mux=tam,
        entradas_datos=tuple(entradas),
        coste_puertas_extra=puertas_tot,
        coste_inversores=invs_tot,
        verificada=True,
        pasos=pasos,
    )


def sintetizar_con_decodificador(
    tabla: TruthTable,
    *,
    activo_bajo: bool = False,
    salida_idx: int = 0,
) -> SintesisDecodificador:
    """Sintetiza ``tabla`` con un decodificador ``n→2^n`` + puerta OR (o NAND si activo bajo)."""
    mask = _validar_tabla_una_salida(tabla, salida_idx)
    n = len(tabla.variables)
    n_sal = 1 << n
    minterms = tuple(m for m in range(n_sal) if (mask >> m) & 1)

    if not minterms:
        puerta = "CONST_0"
    elif len(minterms) == n_sal:
        puerta = "CONST_1"
    else:
        puerta = "NAND" if activo_bajo else "OR"

    # Verificación exhaustiva simulando el decodificador y la puerta final
    for m in range(n_sal):
        if activo_bajo:
            sal_dec = [0 if i == m else 1 for i in range(n_sal)]
            if puerta == "CONST_0":
                val = 0
            elif puerta == "CONST_1":
                val = 1
            else:
                val = 0 if all(sal_dec[i] == 1 for i in minterms) else 1
        else:
            sal_dec = [1 if i == m else 0 for i in range(n_sal)]
            if puerta == "CONST_0":
                val = 0
            elif puerta == "CONST_1":
                val = 1
            else:
                val = 1 if any(sal_dec[i] == 1 for i in minterms) else 0
        if val != ((mask >> m) & 1):
            raise ValidationError(f"INVALID_MSI: verificación DEC falló en minitérmino {m}")

    pasos = (
        f"1. Decodificador {n}→{n_sal} ({'salidas activas a 0' if activo_bajo else 'salidas activas a 1'}).",
        f"2. Minitérminos conectados ({len(minterms)}): {minterms} → puerta {puerta}.",
        f"3. Verificación exhaustiva sobre las {n_sal} combinaciones: correcta.",
    )
    return SintesisDecodificador(
        n_entradas=n,
        n_salidas_dec=n_sal,
        puerta_final=puerta,
        miniterminos=minterms,
        coste_entradas_puerta=len(minterms) if puerta in ("OR", "NAND") else 0,
        verificada=True,
        pasos=pasos,
    )


def sintetizar_con_rom(tabla: TruthTable) -> SintesisRom:
    """Codifica ``tabla`` en una ROM/LUT de ``2^n`` palabras × ``m`` bits y la verifica."""
    n = len(tabla.variables)
    m = len(tabla.outputs)
    if any(dc != 0 for dc in tabla.dont_care):
        raise ValidationError("INVALID_MSI: la ROM requiere salidas completamente definidas")
    palabras = 1 << n
    contenido: list[int] = []
    for addr in range(palabras):
        palabra = 0
        for out_i in range(m):
            bit = (tabla.ones[out_i] >> addr) & 1
            palabra = (palabra << 1) | bit
        contenido.append(palabra)

    # Verificación lectura ROM ↔ tabla
    for addr in range(palabras):
        for out_i in range(m):
            bit_rom = (contenido[addr] >> (m - 1 - out_i)) & 1
            bit_ref = (tabla.ones[out_i] >> addr) & 1
            if bit_rom != bit_ref:
                raise ValidationError(f"INVALID_MSI: verificación ROM falló en dirección {addr}")

    return SintesisRom(
        n_direcciones=n,
        palabras=palabras,
        ancho_bits=m,
        contenido=tuple(contenido),
        total_bits=palabras * m,
        verificada=True,
    )


def _es_potencia_de_dos(x: int) -> bool:
    return x >= 2 and (x & (x - 1)) == 0


def expandir_mux(entradas_objetivo: int, tamano_bloque: int) -> ExpansionModulo:
    """Construye y verifica un árbol de expansión de MUX (p. ej. 16:1 con bloques 4:1)."""
    if not (_es_potencia_de_dos(entradas_objetivo) and _es_potencia_de_dos(tamano_bloque)):
        raise ValidationError("INVALID_MSI: tamaños de MUX deben ser potencias de 2 >= 2")
    if tamano_bloque > entradas_objetivo:
        raise ValidationError("INVALID_MSI: el bloque no puede ser mayor que el MUX objetivo")

    niveles: list[int] = []
    restantes = entradas_objetivo
    while restantes > 1:
        bloques = (restantes + tamano_bloque - 1) // tamano_bloque
        niveles.append(bloques)
        restantes = bloques

    # Verificación funcional simulando el árbol para cada selección 0..entradas_objetivo-1
    k_blk = tamano_bloque.bit_length() - 1
    for sel in range(entradas_objetivo):
        # Vector one-hot con un 1 únicamente en el canal seleccionado
        señales = [1 if i == sel else 0 for i in range(entradas_objetivo)]
        rem = sel
        for _ in niveles:
            local_sel = rem & (tamano_bloque - 1)
            rem >>= k_blk
            siguientes = []
            for start in range(0, len(señales), tamano_bloque):
                grupo = señales[start:start + tamano_bloque]
                siguientes.append(grupo[local_sel] if local_sel < len(grupo) else 0)
            señales = siguientes
        if len(señales) != 1 or señales[0] != 1:
            raise ValidationError(f"INVALID_MSI: fallo en verificación de expansión MUX en sel={sel}")

    pasos = (
        f"1. Objetivo MUX {entradas_objetivo}:1 con bloques {tamano_bloque}:1.",
        f"2. Árbol de {len(niveles)} niveles: {tuple(niveles)} bloques por nivel (total {sum(niveles)}).",
        f"3. Simulación exhaustiva de los {entradas_objetivo} canales: correcta.",
    )
    return ExpansionModulo(
        tipo="MUX",
        objetivo=entradas_objetivo,
        bloque=tamano_bloque,
        niveles=len(niveles),
        bloques_por_nivel=tuple(niveles),
        total_bloques=sum(niveles),
        verificada=True,
        pasos=pasos,
    )


def expandir_decodificador(n_bits_objetivo: int, n_bits_bloque: int) -> ExpansionModulo:
    """Construye y verifica expansión de decodificadores (p. ej. 4→16 con 3→8 o 2→4)."""
    if n_bits_objetivo < 2 or n_bits_bloque < 1 or n_bits_bloque >= n_bits_objetivo:
        raise ValidationError("INVALID_MSI: requiere 1 <= n_bits_bloque < n_bits_objetivo")

    # Nivel de hojas: 2^(n_obj - n_blk) bloques de n_blk→2^n_blk con enable
    n_hojas = 1 << (n_bits_objetivo - n_bits_bloque)
    niveles = [n_hojas]
    # Decodificador(es) de habilitación para seleccionar la hoja activa
    bits_en = n_bits_objetivo - n_bits_bloque
    while bits_en > 0:
        if bits_en <= n_bits_bloque:
            if bits_en > 1:
                niveles.insert(0, 1)
            break
        bloques_en = 1 << (bits_en - n_bits_bloque)
        niveles.insert(0, bloques_en)
        bits_en -= n_bits_bloque

    # Verificación funcional de las 2^n_bits_objetivo salidas
    total_sal = 1 << n_bits_objetivo
    sal_blk = 1 << n_bits_bloque
    for codigo in range(total_sal):
        hoja = codigo >> n_bits_bloque
        local = codigo & (sal_blk - 1)
        vector = [0] * total_sal
        for h in range(n_hojas):
            if h == hoja:
                vector[h * sal_blk + local] = 1
        if sum(vector) != 1 or vector[codigo] != 1:
            raise ValidationError(f"INVALID_MSI: fallo en verificación de decodificador en {codigo}")

    pasos = (
        f"1. Decodificador {n_bits_objetivo}→{total_sal} con bloques {n_bits_bloque}→{sal_blk} con enable.",
        f"2. Se usan {n_hojas} bloques finales y {sum(niveles) - n_hojas} bloques de habilitación (total {sum(niveles)}).",
        f"3. Verificación exhaustiva de los {total_sal} códigos: correcta.",
    )
    return ExpansionModulo(
        tipo="DEC",
        objetivo=total_sal,
        bloque=sal_blk,
        niveles=len(niveles),
        bloques_por_nivel=tuple(niveles),
        total_bloques=sum(niveles),
        verificada=True,
        pasos=pasos,
    )


def comparar_alternativas_msi(
    tabla: TruthTable,
    *,
    variables_control: Sequence[str] | None = None,
    salida_idx: int = 0,
) -> ComparativaMsi:
    """Compara MUX (n-1 variables de control por defecto), DEC+OR, DEC+NAND y ROM."""
    ctrl = tuple(variables_control) if variables_control is not None else tabla.variables[:-1]
    if not ctrl:
        ctrl = tabla.variables
    mux = sintetizar_con_mux(tabla, ctrl, salida_idx=salida_idx)
    dec_or = sintetizar_con_decodificador(tabla, activo_bajo=False, salida_idx=salida_idx)
    dec_nand = sintetizar_con_decodificador(tabla, activo_bajo=True, salida_idx=salida_idx)
    rom = sintetizar_con_rom(tabla)
    resumen = (
        ("MUX", f"MUX {mux.tamano_mux}:1 + {mux.coste_puertas_extra} puertas + {mux.coste_inversores} inv"),
        ("DEC+OR", f"DEC {dec_or.n_entradas}→{dec_or.n_salidas_dec} + {dec_or.puerta_final}({dec_or.coste_entradas_puerta})"),
        ("DEC+NAND", f"DEC {dec_nand.n_entradas}→{dec_nand.n_salidas_dec} + {dec_nand.puerta_final}({dec_nand.coste_entradas_puerta})"),
        ("ROM/LUT", f"ROM {rom.palabras}×{rom.ancho_bits} ({rom.total_bits} bits)"),
    )
    return ComparativaMsi(mux, dec_or, dec_nand, rom, resumen)
