"""Inventario ítem a ítem de las familias C-01 a C-13 de Circuitos.

Cada viñeta de ``docs/labs/COVERAGE_CATALOG.md`` §4 (familias ``C-01`` a
``C-13``) se asocia aquí a **referencias**:

* ids ``CI-<FAM>-<n>`` de la matriz trazable (``tests/circuits_matriz_datos.py``),
  que ya enlazan símbolos de código, pruebas y límites declarados; o
* símbolos directos ``prefijo.modulo:nombre`` con los mismos prefijos que la
  matriz, cuando ningún ítem ``CI-*`` cubre la viñeta.

Es un **enlace**, no una certificación (AGENTS.md, reglas 1-3):

* sin referencias, la viñeta queda ``SIN_ENLACE``: no se ha identificado código
  que la implemente (no equivale a demostrar que no exista);
* ``parcial=True`` declara que las referencias cubren solo una parte de la
  viñeta; el motivo va en la nota;
* que una viñeta esté enlazada **no** prueba que esté completa ni correcta.

La puerta ``tests/test_circuits_inventario_familias.py`` falla si una viñeta
del catálogo no está aquí, si sobra una, si una referencia no existe o si el
documento generado no coincide.

Mapeo hecho a mano el 2026-12-08 leyendo los títulos de los ítems ``CI-*``
y los módulos de ``domain/circuits``; es revisable.
"""

from __future__ import annotations

# familia -> viñeta (texto tal cual en el catálogo, sin «- » ni «;»/«.»)
#         -> (referencias, parcial, nota)
INVENTARIO: dict[str, dict[str, tuple[tuple[str, ...], bool, str]]] = {
    "C-01": {
        "clasificación del circuito": (("CI-CCE-32",), False, ""),
        "KCL/KVL": (("CI-CCE-01",), False, ""),
        "nodos": (("CI-CCE-05",), False, ""),
        "supernodos": (("CI-CCE-05",), False, ""),
        "mallas": (("CI-CCE-06",), False, ""),
        "supermallas": (("CI-CCE-06",), False, ""),
        "MNA": (("c.metodo_mna:ejecuta",), False, ""),
        "fuentes dependientes": (("CI-CCE-05", "CI-AC-24", "c.mna_simbolico:equivalente_mna"), False, ""),
        "transformación de fuentes": (("CI-CCE-04",), False, ""),
        "Millman": (("c.metodo_millman:ejecuta", "c.calc_dc:calc_millman"), False, ""),
        "reciprocidad": (("rf.networks:reciprocal", "c.reciprocidad:calc_reciprocidad"), False,
                         "teorema de reciprocidad con pasos en redes lineales DC (corriente→tensión y tensión→corriente) más propiedad de dos puertos"),
        "Tellegen": (("CI-CCE-31",), False, ""),
        "selección y justificación de método": (("CI-CCE-07",), False, ""),
    },
    "C-02": {
        "Thévenin": (("CI-CCE-09",), False, ""),
        "Norton": (("CI-CCE-09",), False, ""),
        "fuente de prueba": (("c.mna_simbolico:equivalente_mna",), False, ""),
        "máxima transferencia": (("CI-CCE-10",), False, ""),
        "equivalentes con dependientes": (("c.mna_simbolico:equivalente_mna",), False, ""),
        "reducción": (("CI-CCE-02",), False, ""),
        "verificación independiente": (("c.verificacion:verifica",), False, ""),
    },
    "C-03": {
        "resistivo": (("CI-CCE-01", "CI-CCE-02"), False, ""),
        "divisores": (("CI-CCE-03",), False, ""),
        "potencia": (("CI-CCE-01",), False, ""),
        "energía": (("c.transitorio_metricas:balance_energia",), False,
                    "`transitorio_metricas.energia_almacenada` existe pero ninguna prueba la nombra"),
        "conservación": (("CI-CCE-01", "CI-CCE-31"), False, ""),
        "superposición": (("CI-CCE-08",), False, ""),
        "tolerancias": (("CI-CCE-34", "CI-PW-26"), False, ""),
    },
    "C-04": {
        "impedancias": (("CI-AC-32",), False, ""),
        "admitancias": (("CI-AC-32", "ac.impedance:branch_admittance", "ac.impedance:operating_admittance"), False, ""),
        "fasores": (("CI-AC-32",), False, ""),
        "potencia activa/reactiva/aparente": (("CI-AC-33",), False, ""),
        "factor de potencia": (("CI-AC-33", "CI-PW-04"), False, ""),
        "resonancia": (("CI-AC-34",), False, ""),
        "frecuencia": (("CI-AC-36",), False, ""),
        "convenciones RMS/pico": (("c.calc_tiempo:calc_valor_eficaz", "CI-PW-01", "c.convenciones_ac:calc_convencion_rms_pico"), False,
                                  "conversión explícita RMS/pico/pp/medio/dBV/dBu/dBm y fase fasorial (cos↔sin, e^{+jωt}↔e^{−jωt}) en convenciones_ac.py"),
    },
    "C-05": {
        "RC": (("CI-AC-14",), False, ""),
        "RL": (("CI-AC-14", "CI-AC-17"), False, ""),
        "RLC": (("c.calc_tiempo:calc_rlc_2orden",), False, ""),
        "primer/segundo orden": (("CI-AC-14", "CI-AC-26", "c.calc_tiempo:calc_rlc_2orden"), False, ""),
        "condiciones iniciales": (("CI-AC-16", "CI-AC-23"), False, ""),
        "conmutación": (("CI-AC-15", "CI-AC-18"), False, ""),
        "eventos": (("CI-AC-19", "CI-AC-22"), False, ""),
        "continuidad": (("CI-AC-19",), False, ""),
        "estabilidad": (("CI-AC-30",), False, ""),
        "energía": (("c.transitorio_metricas:balance_energia",), False,
                    "`transitorio_metricas.energia_almacenada` existe pero ninguna prueba la nombra"),
    },
    "C-06": {
        "H(s)": (("CI-AC-24",), False, ""),
        "polos/ceros": (("CI-AC-25", "CI-AC-37"), False, ""),
        "fracciones parciales": (("CI-AC-23",), False, ""),
        "respuesta impulsional": (("CI-AC-28",), False, ""),
        "escalón": (("CI-AC-28",), False, ""),
        "convolución": (("CI-AC-31",), False, ""),
        "cascadas": (("CI-CT-15", "c.amplificacion:cascada"), False, ""),
        "carga": (("CI-CCE-11",), False, ""),
        "condiciones iniciales": (("CI-AC-23",), False, ""),
    },
    "C-07": {
        "z/y/h/g/ABCD": (("CI-AC-44",), False, ""),
        "conversiones": (("CI-AC-44",), False, ""),
        "cascada": (("CI-RF-15",), False, ""),
        "terminación": (("CI-AC-12", "CI-AC-07"), False, ""),
        "ganancia": (("CI-AC-07",), False, ""),
        "impedancias de entrada/salida": (("CI-AC-07",), False, ""),
        "reciprocidad/simetría": (("rf.networks:reciprocal", "rf.networks:symmetric", "CI-RF-16"), False, ""),
    },
    "C-08": {
        "forma factorizada": (("CI-AC-25", "CI-AC-36"), False, ""),
        "magnitud": (("CI-AC-36",), False, ""),
        "fase": (("CI-AC-36",), False, ""),
        "aproximación": (("CI-AC-36",), False, ""),
        "errores de aproximación": (("c.bode:errores",), False, ""),
        "pasa-bajo/alto/banda/rechaza-banda": (("CI-AC-40", "CI-AN-43", "CI-AN-45", "CI-AC-39"), False, ""),
        "Q": (("CI-AC-34", "CI-AC-40"), False, ""),
        "resonancia": (("CI-AC-34",), False, ""),
        "filtros pasivos/activos": (("CI-AC-40", "CI-AN-44", "c.sc_no_ideal:calc_sc_no_ideal"), False, ""),
    },
    "C-09": {
        "unión PN": (("CI-DEV-07", "CI-DEV-08"), False, ""),
        "diodo": (("CI-DEV-10", "CI-CCE-18"), False, ""),
        "Zener": (("CI-CCE-17", "CI-DEV-19"), False, ""),
        "rectificación": (("CI-DEV-17", "CI-AC-21"), False, ""),
        "BJT": (("CI-DEV-22", "CI-CCE-20"), False, ""),
        "MOSFET": (("CI-AC-04", "CI-DEV-31", "c.tramos_fet:calc_regiones_fet", "c.tramos_fet:calc_caracteristica_fet"), False,
                   "nivel 1 y EKV con umbral con signo (enriquecimiento y vaciamiento Vto <= 0), contrastados; enumeración exhaustiva de regiones CORTE/SATURACION/TRIODO y característica de transferencia en tramos_fet (etapa individual con λ=0); en redes multi-MOS generales con diodos/BJT sigue OP no lineal en tramos_bjt"),
        "JFET": (("CI-DEV-36", "c.tramos_bjt:solve_piecewise_bjt", "c.tramos_fet:calc_regiones_fet", "c.tramos_fet:calc_caracteristica_fet"), False,
                 "autopolarización, diseño inverso (calc_jfet_diseno), enumeración exhaustiva de regiones CORTE/SATURACION/TRIODO y característica de transferencia en tramos_fet (etapa individual con λ=0), y JFET con diodos/BJT en tramos_bjt"),
        "regiones": (("CI-DEV-22", "CI-AC-13"), False, ""),
        "polarización": (("CI-DEV-23", "CI-DEV-32"), False, ""),
        "punto Q": (("CI-CCE-20", "CI-AC-04"), False, ""),
        "pequeña señal": (("CI-AC-03", "CI-DEV-26", "CI-DEV-35"), False, ""),
        "modelos": (("CI-AC-01", "CI-AC-03", "c.tramos_bjt:solve_piecewise_bjt", "c.tramos_bjt:caracteristica_bjt", "c.tramos_fet:calc_regiones_fet", "c.tramos_fet:calc_caracteristica_fet", "c.inverso_tramos:despeja_fuentes", "c.inverso_tramos:identifica_parametros", "c.tramos_bjt:consumo_estatico", "c.tramos_bjt:fan_out", "c.tramos_bjt:tabla_verdad", "c.tramos_bjt:intervalos_regiones"), False,
                    "BJT a tramos (VBEon, β, VCEsat, beta_r y ro opcionales) con diodos Vγ en tramos_bjt; enumeración de regiones y característica de transferencia MOS/JFET en tramos_fet; híbrido-π y modelo T con r_b, r_c, C_π, C_μ opcionales (f_T, f_β); inverso_tramos certifica unicidad local vía det(J) exacto en Fraction (sin prueba global)"),
        "límites": (("c.limites_dispositivos:calc_limites_soa",), False,
                    "SOA DC estacionario y pulsado (Z_θ transitorio, tensión de ruptura / avalancha BV_CEO, corriente máxima, derrateo térmico, puerta MOSFET y segunda ruptura opcional en BJT)"),
        "térmica": (("CI-DEV-29", "CI-DEV-11"), False, ""),
    },
    "C-10": {
        "amplificadores": (("CI-AN-01",), False, ""),
        "etapas": (("CI-AN-02", "CI-AN-04", "CI-AN-05", "CI-AN-06"), False, ""),
        "op-amp": (("CI-CCE-13", "CI-AN-16"), False, ""),
        "ideal/no ideal": (("CI-AN-20", "CI-AN-21", "CI-AN-22", "CI-AN-23"), False, ""),
        "realimentación": (("CI-AN-25", "CI-AN-26"), False, ""),
        "estabilidad": (("CI-AN-27", "CI-AN-28", "CI-AN-29", "CI-AN-30"), False, ""),
        "osciladores": (("CI-AN-36", "CI-AN-37", "CI-AN-38", "CI-AN-39", "CI-AN-40", "CI-AN-41"), False, ""),
        "filtros": (("CI-AN-42", "CI-AN-43", "CI-AN-44", "CI-AN-45"), False, ""),
        "ruido": (("CI-AN-46", "CI-AN-47"), False, ""),
        "referencias": (("CI-AN-48",), False, ""),
        "PLL": (("CI-AN-50", "c.pll_sintesis:calc_pll_sintesis"), False,
                "lazo de segundo orden + síntesis con divisores R/N, mezclador, filtro PI o atraso-adelanto, error de fase y estimación de tiempo de captura; sin simulación no lineal completa de pull-in"),
        "ADC/DAC": (("CI-AN-51", "CI-AN-52", "CI-AN-53", "CI-AN-54", "c.convertidores_datos:calc_diseno_adc_dac"), False,
                    "análisis y diseño inverso (bits↔resolución/SQNR, V_ref y reloj SAR) en convertidores_datos.py"),
    },
    "C-11": {
        "líneas": (("CI-RF-03", "CI-RF-04", "c.rf_dispersion:calc_microstrip_dispersion"), False, ""),
        "impedancia característica": (("CI-RF-03",), False, ""),
        "reflexión": (("CI-RF-06",), False, ""),
        "VSWR": (("CI-RF-06",), False, ""),
        "Smith": (("CI-RF-09",), False, ""),
        "adaptación": (("CI-RF-10", "CI-RF-11", "CI-RF-12", "CI-RF-13", "CI-RF-14"), False, ""),
        "S": (("CI-RF-15", "CI-RF-16"), False, ""),
        "ABCD": (("CI-RF-15",), False, ""),
        "ruido": (("CI-RF-22",), False, ""),
        "Friis": (("CI-RF-22",), False, ""),
        "guías": (("CI-RF-24", "c.rf_dispersion:calc_guia_dispersion"), False, ""),
        "pérdidas": (("CI-RF-03", "CI-RF-04"), False, ""),
        "potencia": (("CI-RF-01", "CI-RF-02"), False, ""),
    },
    "C-12": {
        "fuentes": (("CI-AN-49", "CI-PW-10"), False, ""),
        "convertidores": (("CI-PW-05", "CI-PW-06", "CI-PW-07", "CI-PW-08", "CI-PW-11", "CI-PW-12", "c.potencia_avanzada:calc_cuk_sepic_real", "c.potencia_avanzada:calc_compensador_dcdc", "c.potencia_avanzada:calc_aislado_no_ideal"), False, ""),
        "rectificadores": (("CI-PW-02", "CI-PW-03"), False, ""),
        "regulación": (("CI-PW-10", "CI-AN-49"), False, ""),
        "eficiencia": (("CI-PW-09",), False, ""),
        "térmica": (("CI-PW-19",), False, ""),
        "disipación": (("CI-PW-18", "CI-PW-10"), False, ""),
        "cables": (("c.rebt:intensidad_admisible", "c.rebt:caida_maxima"), True,
                   "tablas del REBT (ITC-BT-07/19) con límites declarados en CIRCUITS_FUENTES_PENDIENTES_Y_LIMITES.md: la Tabla 1 de la ITC-BT-19 y la ITC-BT-06 están fuera"),
        "transformadores": (("CI-PW-16",), False, ""),
        "magnetismo": (("CI-PW-15", "CI-PW-17", "c.potencia_avanzada:calc_saturacion_suave"), False, ""),
    },
    "C-13": {
        "GUM": (("CI-ME-01", "CI-ME-02"), False, ""),
        "incertidumbre": (("CI-ME-01", "CI-ME-02", "CI-ME-03"), False, ""),
        "propagación": (("CI-ME-01",), False, ""),
        "calibración": (("CI-ME-04", "CI-ME-15", "c.trazabilidad_metrologica:calc_calibracion_patron"), False,
                        "procedimiento de calibración con patrón certificado e incertidumbre propia (tipo A/B, Welch–Satterthwaite, E_n y EMP) en trazabilidad_metrologica.py"),
        "ajuste": (("CI-ME-04", "CI-ME-05"), False, ""),
        "sensores": (("CI-ME-06", "CI-ME-07", "CI-ME-08"), False, ""),
        "instrumentación": (("CI-ME-11", "CI-ME-13", "CI-AN-18"), False, ""),
        "valores aberrantes": (("CI-ME-14",), False, ""),
        "trazabilidad metrológica": (("c.trazabilidad_metrologica:calc_trazabilidad_metrologica",), False,
                                     "cadena completa instrumento → calibración (eslabones certificados hasta SI) → dato → incertidumbre → informe en trazabilidad_metrologica.py"),
    },
}
