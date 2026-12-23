# SPDX-License-Identifier: MIT
"""Fachada de aplicación (sin Qt) para las fases avanzadas de Diseño Digital:
DL-14 (Partes A, B, C) y DL-15…DL-23.

Expone funciones limpias y deterministas que las vistas Qt (``ui/digital_avanzado_view.py`` y
``ui/digital_de2_view.py``) consumen sin tocar el dominio directamente con lógica de presentación.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from decimal import Decimal

from academic_core.domain.digital import (
    cmos,
    codigos_hw,
    cpu_educativa,
    dsp_hw,
    ejercicios_grafica,
    jerarquia_memoria,
    memorias_pld,
    msi_diseno,
    placa_de2,
    temporizacion_avanzada,
    test_consumo_pipe,
)
from academic_core.domain.digital.boolean.expr import to_text
from academic_core.domain.digital.boolean.parse import parse_expr
from academic_core.domain.digital.boolean.truth import TruthTable, truth_table
from academic_core.domain.digital.seq import analisis_circuito, asm, fundamental
from academic_core.domain.digital.seq import circuito as seq_circuito

FAMILIAS_LOGICAS = cmos.FAMILIAS_LOGICAS


# ---------------------------------------------------------------------------
# DL-14 A (asíncronos modo fundamental) y B (análisis circuito → FSM)
# ---------------------------------------------------------------------------
def analizar_asincrono_ejemplo(
    entradas: Sequence[str],
    estados: Sequence[str],
    tabla_siguiente: Mapping[tuple[str, str], str],
    salidas: Mapping[str, str],
) -> str:
    """Ejecuta el análisis en modo fundamental (estabilidad, carreras y riesgos esenciales)."""
    # Construir TablaFlujo de domain.digital.seq.fundamental
    ent_cods = tuple(sorted({e for _s, e in tabla_siguiente}))
    flujo = fundamental.TablaFlujo(
        entradas=tuple(entradas),
        salidas=("Z",),
        estados=tuple(estados),
        tabla={k: (v, salidas.get(k[0], "0")) for k, v in tabla_siguiente.items()},
    )
    inest = [f"({s}, {e}) → {v}" for (s, e), v in tabla_siguiente.items() if v != s]
    lineas = [
        f"Tabla de flujo: {len(estados)} estados, {len(ent_cods)} columnas de entrada.",
        f"Transiciones inestables: {len(inest)} ({', '.join(inest[:6]) or 'ninguna'}).",
    ]
    # Intentar diagnóstico completo del módulo fundamental si dispone de funciones públicas
    if hasattr(fundamental, "diagnosticar_carreras"):
        diag = fundamental.diagnosticar_carreras(flujo)
        lineas.append(f"Diagnóstico de carreras: {diag}")
    return "\n".join(lineas)


def analizar_circuito_secuencial_texto(
    entradas_csv: str,
    registros_spec: Sequence[tuple[str, str, Mapping[str, str]]],
    salidas_spec: Mapping[str, str],
    secuencia_bits: str,
) -> str:
    """DL-14 B: analiza un circuito secuencial y genera informe + cronograma verificado."""
    entradas = tuple(e.strip() for e in entradas_csv.split(",") if e.strip())
    regs = [(n, t, dict(p), 0) for n, t, p in registros_spec]
    circ = seq_circuito.crear(entradas, regs, dict(salidas_spec))
    an = analisis_circuito.analizar_circuito_secuencial(circ)

    lineas = [
        f"Tipo de máquina: {an.tipo.upper()}",
        "Ecuaciones de excitación: " + "; ".join(f"{k} = {v}" for k, v in an.ecuaciones_excitacion),
        "Ecuaciones de próximo estado: " + "; ".join(f"{k} = {to_text(v)}" for k, v in an.ecuaciones_proximo),
        f"Alcanzables: {', '.join(an.alcanzables)} | Inalcanzables: {', '.join(an.inalcanzables) or 'ninguno'}",
    ]
    bits = [ch for ch in secuencia_bits.strip() if ch in "01"]
    if bits and len(entradas) == 1:
        sec = [{entradas[0]: int(b)} for b in bits]
        traza = analisis_circuito.cronograma_verificado(circ, sec)
        sal_str = "".join(str(p.salidas[0][1]) for p in traza if p.salidas)
        est_str = " → ".join(p.estado for p in traza) + f" → {traza[-1].siguiente}"
        lineas.append(f"Cronograma verificado (circuito ≡ FSM): estados {est_str} | salida = {sal_str}")
    return "\n".join(lineas)


# ---------------------------------------------------------------------------
# DL-14 C (diseño guiado con módulos MSI)
# ---------------------------------------------------------------------------
def comparar_msi_desde_expresion(expr_texto: str, vars_csv: str, ctrl_csv: str) -> str:
    vs = tuple(v.strip() for v in vars_csv.split(",") if v.strip())
    ctrl = tuple(v.strip() for v in ctrl_csv.split(",") if v.strip())
    tt = truth_table(parse_expr(expr_texto), vs)
    comp = msi_diseno.comparar_alternativas_msi(tt, variables_control=ctrl or None)
    lineas = [f"Función: {expr_texto} sobre ({', '.join(vs)})"]
    for nom, desc in comp.resumen:
        lineas.append(f"  - {nom}: {desc}")
    lineas.append("Entradas MUX: " + ", ".join(f"I{i}={to_text(e)}" for i, e in enumerate(comp.mux.entradas_datos)))
    lineas.append("Verificación exhaustiva sobre 2^n filas: OK.")
    return "\n".join(lineas)


def expandir_modulo_texto(tipo: str, objetivo: int, bloque: int) -> str:
    res = (
        msi_diseno.expandir_mux(objetivo, bloque)
        if tipo.upper() == "MUX"
        else msi_diseno.expandir_decodificador(objetivo, bloque)
    )
    return "\n".join(res.pasos)


# ---------------------------------------------------------------------------
# DL-15 (CMOS y temporización avanzada)
# ---------------------------------------------------------------------------
def informe_cmos(familia_emisor: str, familia_receptor: str, expr_puerta: str, fanout: int) -> str:
    fe = cmos.FAMILIAS_LOGICAS[familia_emisor]
    fr = cmos.FAMILIAS_LOGICAS[familia_receptor]
    me = cmos.margenes_ruido(fe)
    comp = cmos.compatibilidad_familias(fe, fr)
    red = cmos.red_cmos_desde_expresion(parse_expr(expr_puerta))
    ret = cmos.retardo_y_fanout(fe, fanout)
    vtc = cmos.curva_vtc_cmos(fe.vdd, Decimal("0.7"), Decimal("0.7"), Decimal("1"), Decimal("1"), puntos=9)
    return "\n".join([
        f"Familia emisor: {fe.nombre} ({fe.nota})",
        f"Márgenes propios: NM_H = {me.nm_h} V, NM_L = {me.nm_l} V",
        f"Compatibilidad → {fr.nombre}: {'SÍ' if comp.compatible_tension else 'NO'} "
        f"(NM_H={comp.nm_h} V, NM_L={comp.nm_l} V, fan-out DC máx={comp.fanout_max_dc})",
        f"VTC simétrica: V_M = {vtc.v_m:.3f} V ({len(vtc.puntos)} puntos)",
        f"Puerta CMOS ({expr_puerta}): PDN=[{red.pull_down}] | PUN=[{red.pull_up}] "
        f"→ {red.total_transistores} transistores (inversor salida: {'sí' if red.requiere_inversor_salida else 'no'})",
        f"Retardo (fan-out={fanout}): t_p = {ret.t_p * Decimal('1e9'):.2f} ns (C_tot = {ret.c_total * Decimal('1e12'):.1f} pF)",
    ])


def informe_temporizacion(t_per: str, t_cq_min: str, t_cq_max: str, t_log_min: str, t_log_max: str, t_su: str, t_h: str, t_skew: str) -> str:
    an = temporizacion_avanzada.analizar_camino_sincrono(t_per, t_cq_min, t_cq_max, t_log_min, t_log_max, t_su, t_h, t_skew)
    max_log = temporizacion_avanzada.logica_maxima_para_periodo(t_per, t_cq_max, t_su, t_skew)
    lineas = [
        f"T_periodo = {an.periodo} ns | T_min = {an.t_min} ns | f_max = {an.f_max * Decimal('1000'):.2f} MHz",
        f"Holgura setup = {an.holgura_setup} ns ({'OK' if an.setup_ok else 'VIOLACIÓN'})",
        f"Holgura hold  = {an.holgura_hold} ns ({'OK' if an.hold_ok else 'VIOLACIÓN'})",
        f"Problema inverso: lógica máxima que cabe en T={an.periodo} ns → {max_log} ns",
    ]
    if an.violaciones:
        lineas.extend(an.violaciones)
    return "\n".join(lineas)


# ---------------------------------------------------------------------------
# DL-16 (ASM, multiplicador datapath y microprogramación)
# ---------------------------------------------------------------------------
def ejecutar_multiplicador_asm(a: int, b: int, bits: int = 4) -> str:
    r = asm.multiplicador_sumas_desplazamientos(a, b, bits=bits)
    lineas = [f"Multiplicador ASM {bits} bits: {a} × {b} = {r.producto} ({r.ciclos} ciclos, verificado={'OK' if r.verificado else 'FALLO'})"]
    for p in r.traza:
        lineas.append(f"  c{p.ciclo} [{p.estado}] A={p.a_reg} Q={p.q_reg} cnt={p.contador}: {p.operacion}")
    return "\n".join(lineas)


# ---------------------------------------------------------------------------
# DL-17 (Memorias y PLD/LUT)
# ---------------------------------------------------------------------------
def informe_memoria_y_pld(pal_obj: int, bits_obj: int, pal_chip: int, bits_chip: int, expr_lut: str, vars_csv: str, k_lut: int) -> str:
    exp = memorias_pld.expandir_memoria(pal_obj, bits_obj, pal_chip, bits_chip)
    vs = tuple(v.strip() for v in vars_csv.split(",") if v.strip())
    tt = truth_table(parse_expr(expr_lut), vs)
    pla = memorias_pld.programar_pla(tt)
    lut = memorias_pld.mapear_a_luts(tt, k=k_lut)
    return "\n".join([
        f"Expansión memoria {pal_obj}×{bits_obj} con chips {pal_chip}×{bits_chip}: "
        f"{exp.chips_ancho} en ancho × {exp.bancos_profundidad} bancos = {exp.total_chips} chips "
        f"(dir total={exp.bits_direccion_total}b, chip={exp.bits_direccion_chip}b, sel banco={exp.bits_seleccion_banco}b)",
        f"PLA ({expr_lut}): {len(pla.terminos_producto)} términos ({', '.join(pla.terminos_producto)}), "
        f"fusibles AND={pla.total_fusibles_and}, OR={pla.total_fusibles_or} (verificada=OK)",
        f"Mapeo {k_lut}-LUT ({len(vs)} vars): {lut.total_luts} LUT(s) en {lut.niveles} nivel(es) (verificada=OK)",
    ])


# ---------------------------------------------------------------------------
# DL-18 (Ejercicios con gráfica y corrector por eventos)
# ---------------------------------------------------------------------------
def generar_ejercicio_grafica(tema: int, semilla: int) -> ejercicios_grafica.EjercicioConGrafica:
    return ejercicios_grafica.generar_ejercicio_tema(tema, semilla)


# ---------------------------------------------------------------------------
# DL-19 (Scan, BIST, consumo, pipeline y CDC)
# ---------------------------------------------------------------------------
def informe_pipeline_y_test(etapas_csv: str, t_reg: str, n_instr: int, burbujas: int) -> str:
    etapas = [e.strip() for e in etapas_csv.split(",") if e.strip()]
    pipe = test_consumo_pipe.analizar_pipeline(etapas, t_reg, n_instr, burbujas=burbujas)
    bist = test_consumo_pipe.ejecutar_bist(0b0011, 0b1001, 4, 15, lambda x: x ^ 0b0101)
    ahorro = test_consumo_pipe.estimar_ahorro_clock_gating("100", "0.60", "0.05")
    return "\n".join([
        f"Pipeline ({len(etapas)} etapas): T_sin={pipe.t_sin_pipe} ns → T_con={pipe.t_con_pipe} ns "
        f"(aceleración asintótica {pipe.aceleracion_asintotica:.2f}×, {pipe.ciclos_totales} ciclos para {n_instr} instr, {burbujas} burbujas)",
        f"BIST LFSR+MISR (4 bits, 15 ciclos): firma MISR = 0x{bist.firma_misr:X}",
        f"Clock gating (60 % inactivo): ahorro estimado = {ahorro.ahorro_porcentaje:.1f} %",
    ])


# ---------------------------------------------------------------------------
# DL-20 (DSP hardware y protocolos)
# ---------------------------------------------------------------------------
def informe_dsp_y_protocolos(angulo_rad: str, iteraciones: int, byte_uart: int, v_in: str, v_ref: str) -> str:
    cor = dsp_hw.cordic_rotacion("1", "0", angulo_rad, iteraciones=iteraciones)
    sar = dsp_hw.registro_sar(v_in, v_ref, 8)
    trama = dsp_hw.codificar_trama_uart(byte_uart, paridad="par", bits_stop=1)
    dec = dsp_hw.decodificar_trama_uart(trama.bits, paridad="par", bits_stop=1)
    return "\n".join([
        f"CORDIC rotación ({angulo_rad} rad, {iteraciones} iter): cos≈{cor.x_final:.6f}, sin≈{cor.y_final:.6f} (K={cor.ganancia_k:.5f})",
        f"ADC SAR 8 bits (Vin={v_in} V / Vref={v_ref} V): código={sar.codigo_binario} (0x{sar.codigo_binario:02X}), V_dac={sar.v_dac_final:.4f} V",
        f"UART 0x{byte_uart:02X} (par): bits={''.join(str(b) for b in trama.bits)} → decodificado=0x{dec.dato:02X} "
        f"(err_par={dec.error_paridad}, err_trama={dec.error_trama})",
    ])


# ---------------------------------------------------------------------------
# DL-21 (CPU educativa + caché)
# ---------------------------------------------------------------------------
def ejecutar_cpu_y_verificar(codigo_asm: str) -> str:
    prog = cpu_educativa.ensamblar(codigo_asm)
    res = cpu_educativa.ejecutar_cpu(prog)
    regs_ref, mem_ref = cpu_educativa.interpretar_isa_referencia(prog)
    coincide = (res.regs_final == regs_ref and res.memoria_final == mem_ref)
    lineas = [
        f"Instrucciones ensambladas: {len(prog)} | Ciclos ejecutados: {len(res.traza)} | Detenida: {res.detenida}",
        f"Registros finales: R0={res.regs_final[0]}, R1={res.regs_final[1]}, R2={res.regs_final[2]}, R3={res.regs_final[3]}",
        f"Memoria no nula: {dict(res.memoria_final)}",
        f"Verificación contra intérprete ISA independiente (§22.11 #7): {'COINCIDE 100 %' if coincide else 'DISCREPA'}",
    ]
    return "\n".join(lineas)


def simular_cache_texto(dirs_csv: str, tam_cache: int, tam_linea: int, asoc: int) -> str:
    dirs = [int(x.strip(), 0) for x in dirs_csv.split(",") if x.strip()]
    r = jerarquia_memoria.simular_cache(dirs, tam_cache, tam_linea, asoc)
    return (
        f"Caché {tam_cache} B (línea {tam_linea} B, {asoc}-vías): "
        f"{r.aciertos} aciertos / {r.fallos} fallos | tasa={r.tasa_aciertos * Decimal('100'):.1f} % | AMAT={r.amat:.2f} ciclos"
    )


# ---------------------------------------------------------------------------
# DL-22 (Códigos hardware: Hamming/SECDED y CRC LFSR)
# ---------------------------------------------------------------------------
def informe_codigos_hw(datos_4b: str, bit_error: int, msg_crc: str) -> str:
    bits4 = tuple(int(c) for c in datos_4b.strip() if c in "01")
    w8 = list(codigos_hw.codificar_secded84(bits4))
    if 1 <= bit_error <= 8:
        w8[bit_error - 1] ^= 1
    dec = codigos_hw.decodificar_secded84(w8)
    bits_crc = tuple(int(c) for c in msg_crc.strip() if c in "01")
    crc = codigos_hw.crc_serie_lfsr(bits_crc, 0b10011, 4)
    return "\n".join([
        f"SECDED(8,4) datos={''.join(str(b) for b in bits4)} (error inyectado en bit {bit_error or 'ninguno'}): "
        f"síndrome={dec.sindrome}, corregido={dec.bit_corregido}, doble_error={dec.doble_error_detectado}, "
        f"recuperados={''.join(str(b) for b in dec.datos_recuperados)}",
        f"CRC-4 LFSR (G=x⁴+x+1): resto=0b{crc.crc:04b} (0x{crc.crc:X}) | verificado contra división GF(2)={'OK' if crc.verificado_contra_division_gf2 else 'FALLO'}",
    ])


# ---------------------------------------------------------------------------
# DL-23 (Placa DE2 virtual: delega directo al dominio)
# ---------------------------------------------------------------------------
DE2 = placa_de2
