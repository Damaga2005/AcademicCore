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
        "reciprocidad": (("rf.networks:reciprocal",), True,
                         "solo como propiedad de un dos puertas (z/y/ABCD); no hay teorema de reciprocidad sobre un circuito con pasos"),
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
        "convenciones RMS/pico": (("c.calc_tiempo:calc_valor_eficaz", "CI-PW-01"), True,
                                  "valor eficaz de ondas y convención «pico, e^+jωt» declarada en las calculadoras de alterna; no hay conversión de convención como operación propia"),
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
        "filtros pasivos/activos": (("CI-AC-40", "CI-AN-44"), False, ""),
    },
    "C-09": {
        "unión PN": (("CI-DEV-07", "CI-DEV-08"), False, ""),
        "diodo": (("CI-DEV-10", "CI-CCE-18"), False, ""),
        "Zener": (("CI-CCE-17", "CI-DEV-19"), False, ""),
        "rectificación": (("CI-DEV-17", "CI-AC-21"), False, ""),
        "BJT": (("CI-DEV-22", "CI-CCE-20"), False, ""),
        "MOSFET": (("CI-AC-04", "CI-DEV-31"), True,
                   "nivel 1 con umbral con signo (vaciamiento, Vto ≤ 0) desde 2026-12-08, contrastado con ngspice en 4 circuitos; el EKV sigue solo de acumulación; las regiones del MOS no se enumeran junto a diodos/BJT a tramos (Newton: un circuito biestable puede tener soluciones no encontradas)"),
        "JFET": (("CI-DEV-36",), True,
                 "autopolarización; JFET con diodo por tramos y diseño inverso no soportados (INFORME_CONSOLIDADO.md de CI-9)"),
        "regiones": (("CI-DEV-22", "CI-AC-13"), False, ""),
        "polarización": (("CI-DEV-23", "CI-DEV-32"), False, ""),
        "punto Q": (("CI-CCE-20", "CI-AC-04"), False, ""),
        "pequeña señal": (("CI-AC-03", "CI-DEV-26", "CI-DEV-35"), False, ""),
        "modelos": (("CI-AC-01", "CI-AC-03", "c.tramos_bjt:solve_piecewise_bjt", "c.tramos_bjt:caracteristica_bjt", "c.inverso_tramos:despeja_fuentes", "c.inverso_tramos:identifica_parametros", "c.tramos_bjt:consumo_estatico", "c.tramos_bjt:fan_out", "c.tramos_bjt:tabla_verdad", "c.tramos_bjt:intervalos_regiones"), True,
                    "BJT a tramos (VBEon, β, VCEsat) con diodos Vγ en tramos_bjt desde 2026-12-08, y MOS de nivel 1 (también de vaciamiento) en el mismo circuito por el OP no lineal (no exacto); problemas inversos desde 2026-12-09 (despeje exacto de fuentes a partir de medidas, validado con UMA-DE3-01, 08 y 11; identificación de parámetros del modelo a partir de niveles lógicos por Newton, validada con UMA-12 y UMA-DE3-02 y 09, una solución sin prueba de unicidad; consumo estático y fan-out de puertas a tramos, el fan-out con las cargas en el mismo estado); en el BJT a tramos siguen sin modelo el efecto Early y, sin `beta_r`, la activa inversa (con `beta_r` la activa inversa a tramos existe desde 2026-12-10, sin ejercicio oficial); el Gummel-Poon del OP no lineal sí admite Early (`Vaf`/`Var`), alta inyección y fugas desde 2026-12-11, validado contra ngspice sin ejercicio oficial; con MOS no hay característica por tramos (INFORME_CONSOLIDADO.md de CI-9)"),
        "límites": ((), False,
                    "no se ha identificado una operación de límites de operación del dispositivo (potencia máxima, tensiones de ruptura del BJT, área de operación segura)"),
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
        "PLL": (("CI-AN-50",), True,
                "lazo de segundo orden; síntesis con divisores, filtro PI, captura y error de fase no soportados (INFORME_CONSOLIDADO.md de CI-9)"),
        "ADC/DAC": (("CI-AN-51", "CI-AN-52", "CI-AN-53", "CI-AN-54"), True,
                    "análisis; el diseño inverso (bits↔resolución, Vref, reloj del SAR) no está soportado (INFORME_CONSOLIDADO.md de CI-9)"),
    },
    "C-11": {
        "líneas": (("CI-RF-03", "CI-RF-04"), False, ""),
        "impedancia característica": (("CI-RF-03",), False, ""),
        "reflexión": (("CI-RF-06",), False, ""),
        "VSWR": (("CI-RF-06",), False, ""),
        "Smith": (("CI-RF-09",), False, ""),
        "adaptación": (("CI-RF-10", "CI-RF-11", "CI-RF-12", "CI-RF-13", "CI-RF-14"), False, ""),
        "S": (("CI-RF-15", "CI-RF-16"), False, ""),
        "ABCD": (("CI-RF-15",), False, ""),
        "ruido": (("CI-RF-22",), False, ""),
        "Friis": (("CI-RF-22",), False, ""),
        "guías": (("CI-RF-24",), False, ""),
        "pérdidas": (("CI-RF-03", "CI-RF-04"), False, ""),
        "potencia": (("CI-RF-01", "CI-RF-02"), False, ""),
    },
    "C-12": {
        "fuentes": (("CI-AN-49", "CI-PW-10"), False, ""),
        "convertidores": (("CI-PW-05", "CI-PW-06", "CI-PW-07", "CI-PW-08", "CI-PW-11", "CI-PW-12"), False, ""),
        "rectificadores": (("CI-PW-02", "CI-PW-03"), False, ""),
        "regulación": (("CI-PW-10", "CI-AN-49"), False, ""),
        "eficiencia": (("CI-PW-09",), False, ""),
        "térmica": (("CI-PW-19",), False, ""),
        "disipación": (("CI-PW-18", "CI-PW-10"), False, ""),
        "cables": (("c.rebt:intensidad_admisible", "c.rebt:caida_maxima"), True,
                   "tablas del REBT (ITC-BT-07/19) con límites declarados en CIRCUITS_FUENTES_PENDIENTES_Y_LIMITES.md: la Tabla 1 de la ITC-BT-19 y la ITC-BT-06 están fuera"),
        "transformadores": (("CI-PW-16",), False, ""),
        "magnetismo": (("CI-PW-15", "CI-PW-17"), False, ""),
    },
    "C-13": {
        "GUM": (("CI-ME-01", "CI-ME-02"), False, ""),
        "incertidumbre": (("CI-ME-01", "CI-ME-02", "CI-ME-03"), False, ""),
        "propagación": (("CI-ME-01",), False, ""),
        "calibración": (("CI-ME-04", "CI-ME-15"), True,
                        "corrección aditiva de sesgo y ajuste de la curva; no hay un procedimiento de calibración con patrón ni su incertidumbre propia"),
        "ajuste": (("CI-ME-04", "CI-ME-05"), False, ""),
        "sensores": (("CI-ME-06", "CI-ME-07", "CI-ME-08"), False, ""),
        "instrumentación": (("CI-ME-11", "CI-ME-13", "CI-AN-18"), False, ""),
        "valores aberrantes": (("CI-ME-14",), False, ""),
        "trazabilidad metrológica": ((), False,
                                     "no se ha identificado una operación de cadena de trazabilidad metrológica"),
    },
}
