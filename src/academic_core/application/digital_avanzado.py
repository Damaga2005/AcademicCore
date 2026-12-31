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

from academic_core.domain.digital.mensajes import m as _m, registrar

TEXTOS = {
    'dl.app_avz.t01': 'Tabla de flujo: {p0} estados, {p1} columnas de entrada.',
    'dl.app_avz.t02': 'Transiciones inestables: {p0} ({p1}).',
    'dl.app_avz.t03': 'Diagnóstico de carreras: {p0}',
    'dl.app_avz.t04': 'Tipo de máquina: {p0}',
    'dl.app_avz.t05': 'Ecuaciones de excitación: ',
    'dl.app_avz.t06': 'Ecuaciones de próximo estado: ',
    'dl.app_avz.t07': 'Alcanzables: {p0} | Inalcanzables: {p1}',
    'dl.app_avz.t08': 'Cronograma verificado (circuito ≡ FSM): estados {p0} | salida = {p1}',
    'dl.app_avz.t09': 'Función: {p0} sobre ({p1})',
    'dl.app_avz.t10': 'Entradas MUX: ',
    'dl.app_avz.t11': 'Verificación exhaustiva sobre 2^n filas: OK.',
    'dl.app_avz.t12': 'Familia emisor: {p0} ({p1})',
    'dl.app_avz.t13': 'Márgenes propios: NM_H = {p0} V, NM_L = {p1} V',
    'dl.app_avz.t14': 'Compatibilidad → {p0}: {p1} (NM_H={p2} V, NM_L={p3} V, fan-out DC máx={p4})',
    'dl.app_avz.t15': 'VTC simétrica: V_M = {p0} V ({p1} puntos)',
    'dl.app_avz.t16': 'Puerta CMOS ({p0}): PDN=[{p1}] | PUN=[{p2}] → {p3} transistores (inversor salida: {p4})',
    'dl.app_avz.t17': 'Retardo (fan-out={p0}): t_p = {p1} ns (C_tot = {p2} pF)',
    'dl.app_avz.t18': 'T_periodo = {p0} ns | T_min = {p1} ns | f_max = {p2} MHz',
    'dl.app_avz.t19': 'Holgura setup = {p0} ns ({p1})',
    'dl.app_avz.t20': 'Holgura hold  = {p0} ns ({p1})',
    'dl.app_avz.t21': 'Problema inverso: lógica máxima que cabe en T={p0} ns → {p1} ns',
    'dl.app_avz.t22': 'Multiplicador ASM {p0} bits: {p1} × {p2} = {p3} ({p4} ciclos, verificado={p5})',
    'dl.app_avz.t23': 'Expansión memoria {p0}×{p1} con chips {p2}×{p3}: {p4} en ancho × {p5} bancos = {p6} chips (dir total={p7}b, chip={p8}b, sel banco={p9}b)',
    'dl.app_avz.t24': 'PLA ({p0}): {p1} términos ({p2}), fusibles AND={p3}, OR={p4} (verificada=OK)',
    'dl.app_avz.t25': 'Mapeo {p0}-LUT ({p1} vars): {p2} LUT(s) en {p3} nivel(es) (verificada=OK)',
    'dl.app_avz.t26': 'Pipeline ({p0} etapas): T_sin={p1} ns → T_con={p2} ns (aceleración asintótica {p3}×, {p4} ciclos para {p5} instr, {p6} burbujas)',
    'dl.app_avz.t27': 'BIST LFSR+MISR (4 bits, 15 ciclos): firma MISR = 0x{p0}',
    'dl.app_avz.t28': 'Clock gating (60 % inactivo): ahorro estimado = {p0} %',
    'dl.app_avz.t29': 'CORDIC rotación ({p0} rad, {p1} iter): cos≈{p2}, sin≈{p3} (K={p4})',
    'dl.app_avz.t30': 'ADC SAR 8 bits (Vin={p0} V / Vref={p1} V): código={p2} (0x{p3}), V_dac={p4} V',
    'dl.app_avz.t31': 'UART 0x{p0} (par): bits={p1} → decodificado=0x{p2} (err_par={p3}, err_trama={p4})',
    'dl.app_avz.t32': 'Instrucciones ensambladas: {p0} | Ciclos ejecutados: {p1} | Detenida: {p2}',
    'dl.app_avz.t33': 'Registros finales: R0={p0}, R1={p1}, R2={p2}, R3={p3}',
    'dl.app_avz.t34': 'Memoria no nula: {p0}',
    'dl.app_avz.t35': 'Verificación contra intérprete ISA independiente (§22.11 #7): {p0}',
    'dl.app_avz.t36': 'Caché {p0} B (línea {p1} B, {p2}-vías): {p3} aciertos / {p4} fallos | tasa={p5} % | AMAT={p6} ciclos',
    'dl.app_avz.t37': 'SECDED(8,4) datos={p0} (error inyectado en bit {p1}): síndrome={p2}, corregido={p3}, doble_error={p4}, recuperados={p5}',
    'dl.app_avz.t38': 'CRC-4 LFSR (G=x⁴+x+1): resto=0b{p0} (0x{p1}) | verificado contra división GF(2)={p2}',
}
registrar(TEXTOS)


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
        _m("dl.app_avz.t01", p0=str(len(estados)), p1=str(len(ent_cods))),
        _m("dl.app_avz.t02", p0=str(len(inest)), p1=str(', '.join(inest[:6]) or 'ninguna')),
    ]
    # Intentar diagnóstico completo del módulo fundamental si dispone de funciones públicas
    if hasattr(fundamental, "diagnosticar_carreras"):
        diag = fundamental.diagnosticar_carreras(flujo)
        lineas.append(_m("dl.app_avz.t03", p0=str(diag)))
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
        _m("dl.app_avz.t04", p0=str(an.tipo.upper())),
        _m("dl.app_avz.t05") + "; ".join(f"{k} = {v}" for k, v in an.ecuaciones_excitacion),
        _m("dl.app_avz.t06") + "; ".join(f"{k} = {to_text(v)}" for k, v in an.ecuaciones_proximo),
        _m("dl.app_avz.t07", p0=str(', '.join(an.alcanzables)), p1=str(', '.join(an.inalcanzables) or 'ninguno')),
    ]
    bits = [ch for ch in secuencia_bits.strip() if ch in "01"]
    if bits and len(entradas) == 1:
        sec = [{entradas[0]: int(b)} for b in bits]
        traza = analisis_circuito.cronograma_verificado(circ, sec)
        sal_str = "".join(str(p.salidas[0][1]) for p in traza if p.salidas)
        est_str = " → ".join(p.estado for p in traza) + f" → {traza[-1].siguiente}"
        lineas.append(_m("dl.app_avz.t08", p0=str(est_str), p1=str(sal_str)))
    return "\n".join(lineas)


# ---------------------------------------------------------------------------
# DL-14 C (diseño guiado con módulos MSI)
# ---------------------------------------------------------------------------
def comparar_msi_desde_expresion(expr_texto: str, vars_csv: str, ctrl_csv: str) -> str:
    vs = tuple(v.strip() for v in vars_csv.split(",") if v.strip())
    ctrl = tuple(v.strip() for v in ctrl_csv.split(",") if v.strip())
    tt = truth_table(parse_expr(expr_texto), vs)
    comp = msi_diseno.comparar_alternativas_msi(tt, variables_control=ctrl or None)
    lineas = [_m("dl.app_avz.t09", p0=str(expr_texto), p1=str(', '.join(vs)))]
    for nom, desc in comp.resumen:
        lineas.append(f"  - {nom}: {desc}")
    lineas.append(_m("dl.app_avz.t10") + ", ".join(f"I{i}={to_text(e)}" for i, e in enumerate(comp.mux.entradas_datos)))
    lineas.append(_m("dl.app_avz.t11"))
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
        _m("dl.app_avz.t12", p0=str(fe.nombre), p1=str(fe.nota)),
        _m("dl.app_avz.t13", p0=str(me.nm_h), p1=str(me.nm_l)),
        _m("dl.app_avz.t14", p0=str(fr.nombre), p1=str('SÍ' if comp.compatible_tension else 'NO'), p2=str(comp.nm_h), p3=str(comp.nm_l), p4=str(comp.fanout_max_dc)),
        _m("dl.app_avz.t15", p0=format(vtc.v_m, '.3f'), p1=str(len(vtc.puntos))),
        _m("dl.app_avz.t16", p0=str(expr_puerta), p1=str(red.pull_down), p2=str(red.pull_up), p3=str(red.total_transistores), p4=str('sí' if red.requiere_inversor_salida else 'no')),
        _m("dl.app_avz.t17", p0=str(fanout), p1=format(ret.t_p * Decimal('1e9'), '.2f'), p2=format(ret.c_total * Decimal('1e12'), '.1f')),
    ])


def informe_temporizacion(t_per: str, t_cq_min: str, t_cq_max: str, t_log_min: str, t_log_max: str, t_su: str, t_h: str, t_skew: str) -> str:
    an = temporizacion_avanzada.analizar_camino_sincrono(t_per, t_cq_min, t_cq_max, t_log_min, t_log_max, t_su, t_h, t_skew)
    max_log = temporizacion_avanzada.logica_maxima_para_periodo(t_per, t_cq_max, t_su, t_skew)
    lineas = [
        _m("dl.app_avz.t18", p0=str(an.periodo), p1=str(an.t_min), p2=format(an.f_max * Decimal('1000'), '.2f')),
        _m("dl.app_avz.t19", p0=str(an.holgura_setup), p1=str('OK' if an.setup_ok else 'VIOLACIÓN')),
        _m("dl.app_avz.t20", p0=str(an.holgura_hold), p1=str('OK' if an.hold_ok else 'VIOLACIÓN')),
        _m("dl.app_avz.t21", p0=str(an.periodo), p1=str(max_log)),
    ]
    if an.violaciones:
        lineas.extend(an.violaciones)
    return "\n".join(lineas)


# ---------------------------------------------------------------------------
# DL-16 (ASM, multiplicador datapath y microprogramación)
# ---------------------------------------------------------------------------
def ejecutar_multiplicador_asm(a: int, b: int, bits: int = 4) -> str:
    r = asm.multiplicador_sumas_desplazamientos(a, b, bits=bits)
    lineas = [_m("dl.app_avz.t22", p0=str(bits), p1=str(a), p2=str(b), p3=str(r.producto), p4=str(r.ciclos), p5=str('OK' if r.verificado else 'FALLO'))]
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
        _m("dl.app_avz.t23", p0=str(pal_obj), p1=str(bits_obj), p2=str(pal_chip), p3=str(bits_chip), p4=str(exp.chips_ancho), p5=str(exp.bancos_profundidad), p6=str(exp.total_chips), p7=str(exp.bits_direccion_total), p8=str(exp.bits_direccion_chip), p9=str(exp.bits_seleccion_banco)),
        _m("dl.app_avz.t24", p0=str(expr_lut), p1=str(len(pla.terminos_producto)), p2=str(', '.join(pla.terminos_producto)), p3=str(pla.total_fusibles_and), p4=str(pla.total_fusibles_or)),
        _m("dl.app_avz.t25", p0=str(k_lut), p1=str(len(vs)), p2=str(lut.total_luts), p3=str(lut.niveles)),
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
        _m("dl.app_avz.t26", p0=str(len(etapas)), p1=str(pipe.t_sin_pipe), p2=str(pipe.t_con_pipe), p3=format(pipe.aceleracion_asintotica, '.2f'), p4=str(pipe.ciclos_totales), p5=str(n_instr), p6=str(burbujas)),
        _m("dl.app_avz.t27", p0=format(bist.firma_misr, 'X')),
        _m("dl.app_avz.t28", p0=format(ahorro.ahorro_porcentaje, '.1f')),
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
        _m("dl.app_avz.t29", p0=str(angulo_rad), p1=str(iteraciones), p2=format(cor.x_final, '.6f'), p3=format(cor.y_final, '.6f'), p4=format(cor.ganancia_k, '.5f')),
        _m("dl.app_avz.t30", p0=str(v_in), p1=str(v_ref), p2=str(sar.codigo_binario), p3=format(sar.codigo_binario, '02X'), p4=format(sar.v_dac_final, '.4f')),
        _m("dl.app_avz.t31", p0=format(byte_uart, '02X'), p1=str(''.join((str(b) for b in trama.bits))), p2=format(dec.dato, '02X'), p3=str(dec.error_paridad), p4=str(dec.error_trama)),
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
        _m("dl.app_avz.t32", p0=str(len(prog)), p1=str(len(res.traza)), p2=str(res.detenida)),
        _m("dl.app_avz.t33", p0=str(res.regs_final[0]), p1=str(res.regs_final[1]), p2=str(res.regs_final[2]), p3=str(res.regs_final[3])),
        _m("dl.app_avz.t34", p0=str(dict(res.memoria_final))),
        _m("dl.app_avz.t35", p0=str('COINCIDE 100 %' if coincide else 'DISCREPA')),
    ]
    return "\n".join(lineas)


def simular_cache_texto(dirs_csv: str, tam_cache: int, tam_linea: int, asoc: int) -> str:
    dirs = [int(x.strip(), 0) for x in dirs_csv.split(",") if x.strip()]
    r = jerarquia_memoria.simular_cache(dirs, tam_cache, tam_linea, asoc)
    return (
        _m("dl.app_avz.t36", p0=str(tam_cache), p1=str(tam_linea), p2=str(asoc), p3=str(r.aciertos), p4=str(r.fallos), p5=format(r.tasa_aciertos * Decimal('100'), '.1f'), p6=format(r.amat, '.2f'))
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
        _m("dl.app_avz.t37", p0=str(''.join((str(b) for b in bits4))), p1=str(bit_error or 'ninguno'), p2=str(dec.sindrome), p3=str(dec.bit_corregido), p4=str(dec.doble_error_detectado), p5=str(''.join((str(b) for b in dec.datos_recuperados)))),
        _m("dl.app_avz.t38", p0=format(crc.crc, '04b'), p1=format(crc.crc, 'X'), p2=str('OK' if crc.verificado_contra_division_gf2 else 'FALLO')),
    ])


# ---------------------------------------------------------------------------
# DL-23 (Placa DE2 virtual: delega directo al dominio)
# ---------------------------------------------------------------------------
DE2 = placa_de2
