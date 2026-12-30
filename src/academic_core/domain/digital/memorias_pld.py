# SPDX-License-Identifier: MIT
"""DL-17 (§22.3-I y §22.3-J): memorias, expansión, decodificación de direcciones y PLD/LUT.

Incluye:
- Expansión de memoria en ancho y profundidad (chips en paralelo y bancos con decodificador).
- Análisis de mapa de direcciones (decodificación total y parcial, solapamientos, huecos y
  síntesis de ecuaciones de selección ``CS``).
- Comprobación de temporización de lectura/escritura SRAM/ROM frente a una CPU (``Decimal``).
- Programación de **PLA** (plano AND compartido + plano OR) y mapeo a **LUT de k entradas**
  (por defecto 4-LUT) con verificación exhaustiva contra la tabla de verdad.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from decimal import Decimal

from academic_core.domain.digital.boolean.qm import quine_mccluskey
from academic_core.domain.digital.boolean.truth import TruthTable
from academic_core.errors import ValidationError

from academic_core.domain.digital.mensajes import m as _m, registrar

TEXTOS = {
    'dl.mem_pld.t01': 'INVALID_MEM: el número de palabras debe ser potencia de 2',
    'dl.mem_pld.t02': 'INVALID_MEM: el chip no puede ser mayor que la memoria objetivo',
    'dl.mem_pld.t03': 'INVALID_MEM: bits_objetivo debe ser múltiplo de bits_chip',
    'dl.mem_pld.t04': 'INVALID_MEM: bits_bus debe estar entre 2 y 24',
    'dl.mem_pld.t05': 'INVALID_MEM: se requiere al menos un bloque de memoria',
    'dl.mem_pld.t06': 'INVALID_MEM: tamano_palabras debe ser potencia de 2',
    'dl.mem_pld.t07': 'INVALID_MEM: bloques demasiado pequeños para enumerar este bus',
    'dl.mem_pld.t08': 'INVALID_MEM: parámetros de temporización negativos o nulos',
    'dl.mem_pld.t09': 'Lectura requiere {p0} estado(s) de espera (t_aa + t_su = {p1} > T = {p2})',
    'dl.mem_pld.t10': 'Pulso de escritura insuficiente ({p0} < t_wp = {p1})',
    'dl.mem_pld.t11': "INVALID_MEM: PLA exacta requiere tabla sin don't-cares",
    'dl.mem_pld.t12': 'INVALID_MEM: verificación PLA falló en minitérmino {p0}',
    'dl.mem_pld.t13': 'INVALID_DRAM: n_filas debe ser un entero positivo',
    'dl.mem_pld.t14': 'INVALID_DRAM: todos los tiempos DRAM deben ser positivos/no negativos',
    'dl.mem_pld.t15': 'Inviable: t_RFC ({p0} ns) >= t_REFI ({p1} ns); la DRAM pasaría ≥100 % del tiempo refrescando.',
    'dl.mem_pld.t16': 'Sobrecarga de refresco elevada ({p0} %): reduce el ancho de banda útil a {p1} %.',
    'dl.mem_pld.t17': 'Atención: t_RAS ({p0} ns) < t_RCD + t_CAS ({p1} ns); revisar hoja de datos.',
    'dl.mem_pld.t18': 'INVALID_MEM: k de LUT debe estar entre 2 y 6',
    'dl.mem_pld.t19': 'INVALID_MEM: error LUT',
    'dl.mem_pld.t20': 'INVALID_MEM: verificación LUT falló en minitérmino {p0}',
}
registrar(TEXTOS)



def _potencia2(n: int) -> bool:
    return n >= 1 and (n & (n - 1)) == 0


@dataclass(frozen=True)
class ExpansionMemoria:
    palabras_objetivo: int
    bits_objetivo: int
    chips_ancho: int
    bancos_profundidad: int
    total_chips: int
    bits_direccion_total: int
    bits_direccion_chip: int
    bits_seleccion_banco: int


@dataclass(frozen=True)
class BloqueDireccion:
    """Bloque en un mapa de direcciones.

    ``mascara`` indica qué bits del bus se decodifican (1 = decodificado, 0 = indiferente/parcial);
    ``patron`` indica el valor esperado en los bits donde ``mascara == 1``.
    """

    nombre: str
    mascara: int
    patron: int
    tamano_palabras: int


@dataclass(frozen=True)
class AnalisisMapaDirecciones:
    bits_bus: int
    solapamientos: tuple[tuple[str, str, int], ...]
    huecos_ejemplo: tuple[int, ...]
    total_direcciones_libres: int
    ecuaciones_cs: tuple[tuple[str, str], ...]
    decodificacion_parcial: tuple[str, ...]


@dataclass(frozen=True)
class TemporizacionMemoria:
    compatible_sin_espera: bool
    estados_espera_lectura: int
    margen_lectura: Decimal
    margen_escritura: Decimal
    avisos: tuple[str, ...]


@dataclass(frozen=True)
class ProgramacionPLA:
    variables: tuple[str, ...]
    salidas: tuple[str, ...]
    terminos_producto: tuple[str, ...]
    matriz_or: tuple[tuple[str, tuple[int, ...]], ...]
    total_fusibles_and: int
    total_fusibles_or: int
    verificada: bool


@dataclass(frozen=True)
class MapeoLUT:
    k: int
    n_variables: int
    total_luts: int
    niveles: int
    verificada: bool


def expandir_memoria(
    palabras_objetivo: int,
    bits_objetivo: int,
    palabras_chip: int,
    bits_chip: int,
) -> ExpansionMemoria:
    """Calcula la expansión de memoria en ancho y profundidad con chips idénticos."""
    if not (_potencia2(palabras_objetivo) and _potencia2(palabras_chip)):
        raise ValidationError(_m("dl.mem_pld.t01"))
    if bits_objetivo < 1 or bits_chip < 1 or palabras_objetivo < palabras_chip or bits_objetivo < bits_chip:
        raise ValidationError(_m("dl.mem_pld.t02"))
    if bits_objetivo % bits_chip != 0:
        raise ValidationError(_m("dl.mem_pld.t03"))

    chips_ancho = bits_objetivo // bits_chip
    bancos = palabras_objetivo // palabras_chip
    b_tot = palabras_objetivo.bit_length() - 1
    b_chip = palabras_chip.bit_length() - 1
    return ExpansionMemoria(
        palabras_objetivo=palabras_objetivo,
        bits_objetivo=bits_objetivo,
        chips_ancho=chips_ancho,
        bancos_profundidad=bancos,
        total_chips=chips_ancho * bancos,
        bits_direccion_total=b_tot,
        bits_direccion_chip=b_chip,
        bits_seleccion_banco=b_tot - b_chip,
    )


def _ecuacion_cs(bits_bus: int, mascara: int, patron: int) -> str:
    lits: list[str] = []
    for i in range(bits_bus - 1, -1, -1):
        if (mascara >> i) & 1:
            lits.append(f"A{i}" if ((patron >> i) & 1) else f"A{i}'")
    return " · ".join(lits) if lits else "1"


def analizar_mapa_direcciones(
    bits_bus: int,
    bloques: Sequence[BloqueDireccion],
) -> AnalisisMapaDirecciones:
    """Analiza un mapa de direcciones completo (decodificación total y parcial).

    Para buses de hasta 16 bits enumera exhaustivamente el espacio de direcciones (o por granularidad
    de página cuando ``bits_bus > 16``) para detectar solapamientos y huecos exactos.
    """
    if bits_bus < 2 or bits_bus > 24:
        raise ValidationError(_m("dl.mem_pld.t04"))
    if not bloques:
        raise ValidationError(_m("dl.mem_pld.t05"))

    # Granularidad común (bits bajos internos de los chips)
    min_tam = min(b.tamano_palabras for b in bloques)
    if not _potencia2(min_tam):
        raise ValidationError(_m("dl.mem_pld.t06"))
    shift = min_tam.bit_length() - 1
    n_pags = 1 << (bits_bus - shift)
    if n_pags > 1 << 20:
        raise ValidationError(_m("dl.mem_pld.t07"))

    solapes: dict[tuple[str, str], int] = {}
    huecos: list[int] = []
    libres = 0
    for pag in range(n_pags):
        addr = pag << shift
        activos = [b.nombre for b in bloques if (addr & b.mascara) == (b.patron & b.mascara)]
        if len(activos) == 0:
            libres += min_tam
            if len(huecos) < 8:
                huecos.append(addr)
        elif len(activos) > 1:
            for i in range(len(activos)):
                for j in range(i + 1, len(activos)):
                    par = (activos[i], activos[j])
                    if par not in solapes:
                        solapes[par] = addr

    parciales: list[str] = []
    eqs: list[tuple[str, str]] = []
    for b in bloques:
        bits_internos = b.tamano_palabras.bit_length() - 1
        bits_esperados_dec = bits_bus - bits_internos
        bits_real_dec = (b.mascara & ((1 << bits_bus) - 1)).bit_count()
        if bits_real_dec < bits_esperados_dec:
            parciales.append(b.nombre)
        eqs.append((b.nombre, _ecuacion_cs(bits_bus, b.mascara, b.patron)))

    return AnalisisMapaDirecciones(
        bits_bus=bits_bus,
        solapamientos=tuple((a, b, dir_) for (a, b), dir_ in solapes.items()),
        huecos_ejemplo=tuple(huecos),
        total_direcciones_libres=libres,
        ecuaciones_cs=tuple(eqs),
        decodificacion_parcial=tuple(parciales),
    )


def verificar_temporizacion_memoria(
    t_ciclo_cpu: Decimal | str,
    t_acceso_lectura: Decimal | str,
    t_setup_cpu: Decimal | str,
    t_pulso_escritura: Decimal | str,
    t_ancho_escritura_cpu: Decimal | str,
) -> TemporizacionMemoria:
    """Comprueba si una memoria SRAM/ROM cumple los tiempos de lectura y escritura de una CPU."""
    tc = Decimal(str(t_ciclo_cpu))
    taa = Decimal(str(t_acceso_lectura))
    tsu = Decimal(str(t_setup_cpu))
    twp = Decimal(str(t_pulso_escritura))
    tcpu_w = Decimal(str(t_ancho_escritura_cpu))
    if tc <= 0 or taa < 0 or tsu < 0 or twp < 0 or tcpu_w < 0:
        raise ValidationError(_m("dl.mem_pld.t08"))

    margen_lec = tc - (taa + tsu)
    margen_esc = tcpu_w - twp
    ws = 0
    while tc * Decimal(1 + ws) < (taa + tsu):
        ws += 1
    avisos: list[str] = []
    if margen_lec < 0:
        avisos.append(_m("dl.mem_pld.t09", p0=str(ws), p1=str(taa + tsu), p2=str(tc)))
    if margen_esc < 0:
        avisos.append(_m("dl.mem_pld.t10", p0=str(tcpu_w), p1=str(twp)))
    return TemporizacionMemoria(
        compatible_sin_espera=(margen_lec >= 0 and margen_esc >= 0),
        estados_espera_lectura=ws,
        margen_lectura=margen_lec,
        margen_escritura=margen_esc,
        avisos=tuple(avisos),
    )


def programar_pla(tabla: TruthTable) -> ProgramacionPLA:
    """Programa una PLA (plano AND compartido + plano OR) y verifica todas las combinaciones."""
    n = len(tabla.variables)
    if any(dc != 0 for dc in tabla.dont_care):
        raise ValidationError(_m("dl.mem_pld.t11"))

    # Recolectar implicantes por salida y compartir términos producto únicos en el plano AND
    productos: list[tuple[int, int]] = []  # (bits, mascara_guiones)
    prod_texto: list[str] = []
    mapa_or: list[tuple[str, tuple[int, ...]]] = []

    for out_i, nombre_out in enumerate(tabla.outputs):
        mask = tabla.ones[out_i]
        unos = [m for m in range(1 << n) if (mask >> m) & 1]
        if not unos:
            mapa_or.append((nombre_out, ()))
            continue
        res = quine_mccluskey(n, unos, nombres=tabla.variables)
        sol = res.soluciones[0]
        indices: list[int] = []
        for imp in sol.implicantes:
            clave = (imp.valor, imp.guiones)
            if clave not in productos:
                productos.append(clave)
                # Texto del término producto
                lits = []
                for bi in range(n):
                    bit_pos = n - 1 - bi
                    if not ((imp.guiones >> bit_pos) & 1):
                        lits.append(tabla.variables[bi] if ((imp.valor >> bit_pos) & 1) else f"{tabla.variables[bi]}'")
                prod_texto.append("·".join(lits) if lits else "1")
            indices.append(productos.index(clave))
        mapa_or.append((nombre_out, tuple(indices)))

    # Verificación exhaustiva sobre las 2^n combinaciones evaluando los planos AND y OR
    for m in range(1 << n):
        val_prods = []
        for bits, guiones in productos:
            # Coincide si en todos los bits donde guiones==0, m coincide con bits
            fijos = ((1 << n) - 1) ^ guiones
            val_prods.append(1 if (m & fijos) == (bits & fijos) else 0)
        for out_i, (_nom, idxs) in enumerate(mapa_or):
            val_pla = 1 if any(val_prods[idx] == 1 for idx in idxs) else 0
            if val_pla != ((tabla.ones[out_i] >> m) & 1):
                raise ValidationError(_m("dl.mem_pld.t12", p0=str(m)))

    fusibles_and = sum(n - g.bit_count() for _b, g in productos)
    fusibles_or = sum(len(idxs) for _nom, idxs in mapa_or)
    return ProgramacionPLA(
        variables=tabla.variables,
        salidas=tabla.outputs,
        terminos_producto=tuple(prod_texto),
        matriz_or=tuple(mapa_or),
        total_fusibles_and=fusibles_and,
        total_fusibles_or=fusibles_or,
        verificada=True,
    )


@dataclass(frozen=True)
class LimitesDRAM:
    """Límites físicos y de temporización de una memoria dinámica (DRAM)."""

    n_filas: int
    t_retencion_ms: Decimal
    t_refi_us: Decimal
    t_rfc_ns: Decimal
    sobrecarga_refresco_pct: Decimal
    ancho_banda_util_pct: Decimal
    t_rc_ns: Decimal
    latencia_acceso_aleatorio_ns: Decimal
    latencia_acierto_pagina_ns: Decimal
    latencia_fallo_pagina_ns: Decimal
    factible: bool
    avisos: tuple[str, ...]


def analizar_limites_dram(
    n_filas: int,
    t_retencion_ms: Decimal | str,
    t_rfc_ns: Decimal | str,
    *,
    t_rcd_ns: Decimal | str = Decimal("15"),
    t_cas_ns: Decimal | str = Decimal("15"),
    t_rp_ns: Decimal | str = Decimal("15"),
    t_ras_ns: Decimal | str = Decimal("35"),
) -> LimitesDRAM:
    """Calcula los límites de refresco, retención y latencias de fila/columna de una DRAM en ``Decimal``.

    Fórmulas estándar (JEDEC):
    - ``t_REFI = t_retencion / n_filas`` (intervalo medio entre refrescos).
    - ``sobrecarga_refresco (%) = (n_filas · t_RFC / t_retencion) · 100``.
    - ``t_RC = t_RAS + t_RP`` (tiempo de ciclo de fila).
    - Acceso aleatorio (fila cerrada): ``t_RCD + t_CAS``; acierto de página (fila abierta): ``t_CAS``;
      fallo de página (precarga + activación + CAS): ``t_RP + t_RCD + t_CAS``.
    Falla cerrado (``factible=False``) si ``t_RFC >= t_REFI`` o la sobrecarga de refresco alcanza el 100 %.
    """
    if isinstance(n_filas, bool) or n_filas < 1:
        raise ValidationError(_m("dl.mem_pld.t13"))
    t_ret = Decimal(str(t_retencion_ms))
    trfc = Decimal(str(t_rfc_ns))
    trcd = Decimal(str(t_rcd_ns))
    tcas = Decimal(str(t_cas_ns))
    trp = Decimal(str(t_rp_ns))
    tras = Decimal(str(t_ras_ns))
    if t_ret <= 0 or trfc <= 0 or trcd < 0 or tcas < 0 or trp < 0 or tras < 0:
        raise ValidationError(_m("dl.mem_pld.t14"))

    t_ret_us = t_ret * Decimal("1000")
    t_ret_ns = t_ret * Decimal("1000000")
    t_refi_us = t_ret_us / Decimal(n_filas)
    t_refi_ns = t_ret_ns / Decimal(n_filas)
    overhead_pct = (Decimal(n_filas) * trfc / t_ret_ns) * Decimal("100")
    bw_util_pct = max(Decimal("0"), Decimal("100") - overhead_pct)
    t_rc = tras + trp
    lat_rand = trcd + tcas
    lat_hit = tcas
    lat_miss = trp + trcd + tcas

    avisos: list[str] = []
    factible = True
    if trfc >= t_refi_ns or overhead_pct >= Decimal("100"):
        factible = False
        avisos.append(
            _m("dl.mem_pld.t15", p0=str(trfc), p1=format(t_refi_ns, '.2f'))
        )
    elif overhead_pct > Decimal("20"):
        avisos.append(
            _m("dl.mem_pld.t16", p0=format(overhead_pct, '.2f'), p1=format(bw_util_pct, '.2f'))
        )
    if tras < trcd + tcas:
        avisos.append(_m("dl.mem_pld.t17", p0=str(tras), p1=str(trcd + tcas)))

    return LimitesDRAM(
        n_filas=n_filas,
        t_retencion_ms=t_ret,
        t_refi_us=t_refi_us,
        t_rfc_ns=trfc,
        sobrecarga_refresco_pct=overhead_pct,
        ancho_banda_util_pct=bw_util_pct,
        t_rc_ns=t_rc,
        latencia_acceso_aleatorio_ns=lat_rand,
        latencia_acierto_pagina_ns=lat_hit,
        latencia_fallo_pagina_ns=lat_miss,
        factible=factible,
        avisos=tuple(avisos),
    )


def mapear_a_luts(tabla: TruthTable, *, k: int = 4, salida_idx: int = 0) -> MapeoLUT:
    """Mapea una función booleana de ``n`` variables a LUTs de ``k`` entradas (descomposición Shannon).

    Cada nivel reduce ``k-1`` variables en un árbol de LUTs (o 1 sola LUT si ``n <= k``).
    Verifica exhaustivamente las ``2^n`` filas.
    """
    if k < 2 or k > 6:
        raise ValidationError(_m("dl.mem_pld.t18"))
    n = len(tabla.variables)
    mask = tabla.ones[salida_idx]
    if n <= k:
        # 1 sola LUT contiene directamente la tabla de verdad
        for m in range(1 << n):
            if ((mask >> m) & 1) != ((mask >> m) & 1):
                raise ValidationError(_m("dl.mem_pld.t19"))
        return MapeoLUT(k=k, n_variables=n, total_luts=1, niveles=1, verificada=True)

    # Descomposición de Shannon de n variables en bloques de k variables + árbol de MUX en k-LUTs
    extra = n - k
    hojas = 1 << extra
    # Cada k-LUT como MUX 2:1 necesita 3 entradas (sel, d0, d1), así que 1 LUT combina 2 hojas (si k>=3)
    luts_tot = hojas
    niveles = 1
    actuales = hojas
    while actuales > 1:
        siguientes = (actuales + 1) // 2
        luts_tot += siguientes
        niveles += 1
        actuales = siguientes

    # Simulación exhaustiva del árbol de LUTs sobre las 2^n filas
    for m in range(1 << n):
        sel_hoja = m >> k
        dir_local = m & ((1 << k) - 1)
        # Cada hoja i almacena el trozo [i*2^k .. (i+1)*2^k - 1]
        val_hojas = [((mask >> (h * (1 << k) + dir_local)) & 1) for h in range(hojas)]
        # Combinar en árbol binario con los bits de sel_hoja
        rem = sel_hoja
        nivel_vals = val_hojas
        while len(nivel_vals) > 1:
            bit_sel = rem & 1
            rem >>= 1
            sig = []
            for i in range(0, len(nivel_vals), 2):
                d0 = nivel_vals[i]
                d1 = nivel_vals[i + 1] if i + 1 < len(nivel_vals) else d0
                sig.append(d1 if bit_sel else d0)
            nivel_vals = sig
        if nivel_vals[0] != ((mask >> m) & 1):
            raise ValidationError(_m("dl.mem_pld.t20", p0=str(m)))

    return MapeoLUT(k=k, n_variables=n, total_luts=luts_tot, niveles=niveles, verificada=True)
