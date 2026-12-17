# SPDX-License-Identifier: MIT
"""Fachada de las calculadoras de DL-6 (§10): registro, formularios declarativos e historial.

Cada calculadora se describe con un :class:`Calc` (id, título, grupo, campos y función); la
pestaña «Calculadoras» construye el formulario a partir de los campos, llama a
:func:`calcular` y guarda cada resultado en un :class:`Historial`. Los resultados que son
bits se pueden **enviar al circuito** (como patrón de estímulo de una entrada nueva) y los
que son expresiones, **al álgebra**.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field

from academic_core.domain.digital.calc import (
    bases,
    codigos,
    enteros,
    ieee754,
    lineas,
    varias,
)
from academic_core.domain.digital.calc import multiplicacion as mult
from academic_core.domain.digital.calc.comun import Resultado, error
from academic_core.domain.digital.mensajes import campo as _campo
from academic_core.domain.digital.mensajes import junto as _junto
from academic_core.domain.digital.mensajes import lineas as _lineas
from academic_core.domain.digital.mensajes import m as _m
from academic_core.domain.digital.mensajes import registrar
from academic_core.domain.digital.mensajes import valor as _vm

#: errores de la fachada (DL-13 corte 19); las etiquetas de los formularios se traducen con
#: ``TX.tr`` donde se muestran (están en el catálogo)
TEXTOS = {
    "app.calc.resultado_traza": "Resultado: {r}",
    "app.calc.e.retardo": "retardo «{par}»: escribe TIPO=valor",
    "app.calc.e.desconocida": "calculadora desconocida «{cid}»",
    "app.calc.e.circuito": "esta calculadora trabaja sobre el circuito del editor",
    "app.calc.e.diseno": "el diseño no es el de la traza",
    # añadidas con el convertidor (DL-13 corte 21)
    "app.calc.c21.mas_cercano_empates_lejos": "al más cercano, empates lejos de 0",
    "app.calc.c21.partes_fraccionarias_periodo_exacto": "Partes fraccionarias con periodo exacto: 0.1 → 0.0(0011)",
    "app.calc.c21.enteros_signo": "Enteros con signo",
    "app.calc.c21.enteros_signo_2": "Enteros con signo",
    "app.calc.c21.todas_representaciones": "Todas las representaciones",
    "app.calc.c21.enteros_signo_3": "Enteros con signo",
    "app.calc.c21.enteros_signo_4": "Enteros con signo",
    "app.calc.c21.enteros_signo_5": "Enteros con signo",
    "app.calc.c21.enteros_signo_6": "Enteros con signo",
    "app.calc.c21.lista_reflejada_n_bits": "lista reflejada de n bits",
    "app.calc.c21.paridad_filas_columnas": "Paridad por filas y columnas",
    "app.calc.c21.polinomio_sin_bit_alto": "Polinomio sin el bit alto (a medida, hex)",
    "app.calc.c21.division_polinomios_mod_2": "División de polinomios mod 2 (comprobar una trama)",
    "app.calc.c21.sin_anadir_ceros_resto": "Sin añadir ceros: resto 0 ⇔ la trama es múltiplo del generador (sin error "
                                           "detectado).",
    "app.calc.c21.binario_punto": "a (binario con punto)",
    "app.calc.c21.b_binario_punto": "b (binario con punto)",
    "app.calc.c21.bits_fraccionarios_cociente": "Bits fraccionarios del cociente (÷)",
    "app.calc.c21.suma_resta_bits_fraccionarios": "Suma y resta: los bits fraccionarios del mayor; producto: la suma; "
                                                  "división: x, truncando hacia cero. Bits enteros: los mínimos para "
                                                  "el resultado exacto.",
    "app.calc.c21.nan_entrada_propaga_su": " Un NaN de entrada se propaga con su carga (el de a si hay dos).",
    "app.calc.c21.bytes_hex_texto_saltando": "bytes (hex) → texto, saltando los bytes inválidos",
    "app.calc.c21.bits_palabra": "Bits por palabra",
    "app.calc.c21.transferencias_ciclo": "Transferencias por ciclo",
    "app.calc.c21.costes_circuito_editor": "Costes del circuito del editor",
    "app.calc.c21.circuito_editor": "Circuito del editor",
    "app.calc.c21.camino_critico_circuito_editor": "Camino crítico del circuito del editor",
    "app.calc.c21.circuito_editor_2": "Circuito del editor",
    "app.calc.c21.retardos_tipo_p_ej": "Retardos por tipo (p. ej. AND=2 OR=2 XOR=3; vacío: 1)",
    "app.calc.c21.t_cd_tipo_opcional": "t_cd por tipo (opcional: da el camino más rápido)",
    "app.calc.c21.t_subida_tipo_opcional": "t_subida por tipo (opcional)",
    "app.calc.c21.salidas_estables_menos_opcional": "Salidas estables al menos (opcional, con t_cd)",
    # añadidas con el convertidor (DL-13 corte 21)
    "app.calc.a.traza_e0_verificacion_reproduccion": "Traza E0 {operation} · {v}… · verificación {value} · "
                                                     "reproducción {rep}",
}
registrar(TEXTOS)

#: (clave, etiqueta, tipo, valor por defecto[, opciones]) — tipo: texto, entero, opcion, si_no
Campo = tuple


@dataclass(frozen=True)
class Calc:
    id: str
    titulo: str
    grupo: str
    campos: tuple[Campo, ...]
    fn: Callable[..., Resultado]
    ayuda: str = ""
    circuito: bool = False           # recibe el diseño del editor como ``diseno``


_REP = tuple((k, enteros.NOMBRE[k]) for k in enteros.REPRESENTACIONES)
_FMT = tuple((k, k) for k in ieee754.FORMATOS) + (("e3m4", "e3m4"), ("e4m3", "e4m3"), ("e5m2", "e5m2"))
_FMT_AYUDA = "Formato: half, single, double, bfloat16, quad o cualquier eXmY (X bits de exponente, Y de fracción)."
_PEQ = (("antes", "antes de redondear"), ("despues", "después de redondear (x86)"))
_NAN = (("+", "+ (0x7FC00000 en single)"), ("-", "− (0xFFC00000, x86)"))
_PRIO = (("primero", "el primer NaN (x86)"), ("senalizador", "el señalizador primero (ARM)"),
         ("canonico", "sin carga: NaN por defecto (RISC-V)"))
_MOD = (("rne", "al más cercano, empates al par"), ("rna", _m("app.calc.c21.mas_cercano_empates_lejos")),
        ("rtz", "hacia cero"), ("rup", "hacia +∞"), ("rdn", "hacia −∞"))


def _lista(texto: str) -> list[str]:
    return [x for x in str(texto).replace(",", " ").replace(";", " ").split() if x]


def _tiempos(texto: str) -> dict:
    out = {}
    for par in _lista(texto):
        if "=" not in par:
            raise error(_m("app.calc.e.retardo", par=par))
        k, v = par.split("=", 1)
        out[k.strip().upper()] = v.strip()
    return out


def _filas(texto: str) -> list[str]:
    return [x.strip() for x in str(texto).replace(";", "\n").replace("/", "\n").splitlines() if x.strip()]


CALCULADORAS: tuple[Calc, ...] = (
    Calc("bases", "Conversor de bases", "Números",
         (("numero", "Número", "texto", "0.1"), ("origen", "Base de origen", "entero", 10),
          ("destino", "Base de destino", "entero", 2), ("cifras", "Máx. cifras fraccionarias", "entero", 32)),
         lambda numero, origen, destino, cifras: bases.convertir(numero, origen, destino, cifras),
         _m("app.calc.c21.partes_fraccionarias_periodo_exacto")),
    Calc("aritmetica", "Aritmética en cualquier base", "Números",
         (("a", "Primer número", "texto", "1011"), ("op", "Operación", "opcion", "+",
          (("+", "+"), ("-", "−"), ("*", "×"), ("/", "÷"))), ("b", "Segundo número", "texto", "0110"),
          ("base", "Base", "entero", 2)),
         lambda a, op, b, base: bases.aritmetica(a, b, op, base)),
    Calc("codificar", "Representar un entero", _m("app.calc.c21.enteros_signo"),
         (("valor", "Valor", "texto", "-21"), ("bits", "Bits", "entero", 6),
          ("rep", "Representación", "opcion", "c2", _REP), ("k", "Exceso K (vacío: 2^(n−1))", "texto", "")),
         lambda valor, bits, rep, k: enteros.codificar(valor, bits, rep, k or None)),
    Calc("decodificar", "Leer un patrón", _m("app.calc.c21.enteros_signo_2"),
         (("bits", "Patrón de bits", "texto", "11010110"), ("rep", "Representación", "opcion", "c2", _REP),
          ("k", "Exceso K (vacío: 2^(n−1))", "texto", "")),
         lambda bits, rep, k: enteros.decodificar(bits, rep, k or None)),
    Calc("tabla_rep", _m("app.calc.c21.todas_representaciones"), _m("app.calc.c21.enteros_signo_3"),
         (("valor", "Valor", "texto", "-5"), ("bits", "Bits", "entero", 4)),
         lambda valor, bits: enteros.tabla(valor, bits)),
    Calc("extension", "Extensión de signo", _m("app.calc.c21.enteros_signo_4"),
         (("bits", "Patrón", "texto", "1011"), ("m", "Bits nuevos", "entero", 8),
          ("rep", "Representación", "opcion", "c2", _REP[:4])),
         lambda bits, m, rep: enteros.extender(bits, m, rep)),
    Calc("suma_c2", "Suma/resta en C2 con banderas", _m("app.calc.c21.enteros_signo_5"),
         (("a", "a (decimal, 0x… o 0b…)", "texto", "0xB3"), ("op", "Operación", "opcion", "+",
          (("+", "+"), ("-", "−"))), ("b", "b", "texto", "0x47"), ("bits", "Bits", "entero", 8)),
         lambda a, op, b, bits: enteros.suma_c2(a, b, bits, op == "-")),
    Calc("bits_necesarios", "Bits necesarios", _m("app.calc.c21.enteros_signo_6"),
         (("valor", "Valor", "texto", "172"), ("signo", "Con signo (C2)", "si_no", True)),
         lambda valor, signo: enteros.bits_necesarios(valor, signo)),
    Calc("multiplicar", "Multiplicación (Booth / suma-desplazamiento)", "Multiplicación y división",
         (("a", "Multiplicando", "texto", "-3"), ("b", "Multiplicador", "texto", "5"),
          ("bits", "Bits", "entero", 4), ("metodo", "Método", "opcion", "booth2",
          (("booth2", "Booth radix-2"), ("booth4", "Booth radix-4"), ("suma", "suma-desplazamiento (sin signo)")))),
         lambda a, b, bits, metodo: (mult.suma_desplazamiento(a, b, bits) if metodo == "suma"
                                     else mult.booth(a, b, bits, 4 if metodo == "booth4" else 2))),
    Calc("dividir", "División (restauradora / no restauradora)", "Multiplicación y división",
         (("a", "Dividendo", "texto", "13"), ("b", "Divisor", "texto", "3"), ("bits", "Bits", "entero", 4),
          ("metodo", "Método", "opcion", "rest", (("rest", "restauradora"), ("norest", "no restauradora")))),
         lambda a, b, bits, metodo: mult.division(a, b, bits, metodo == "rest")),
    Calc("gray", "Código Gray", "Códigos",
         (("bits", "Bits (o n para la lista)", "texto", "1011"), ("dir", "Sentido", "opcion", "a_gray",
          (("a_gray", "binario → Gray"), ("a_bin", "Gray → binario"),
           ("lista", _m("app.calc.c21.lista_reflejada_n_bits"))))),
         lambda bits, dir: (codigos.bin_a_gray(bits) if dir == "a_gray" else
                            codigos.gray_a_bin(bits) if dir == "a_bin" else codigos.lista_gray(bits))),
    Calc("bcd", "BCD", "Códigos",
         (("numero", "Número decimal", "texto", "1995"), ("codigo", "Código", "opcion", "8421",
          (("8421", "8421 natural"), ("aiken", "Aiken (2421)"), ("exceso3", "exceso 3"),
           ("2de5", "2-de-5 (7-4-2-1-0)")))),
         lambda numero, codigo: codigos.bcd(numero, codigo)),
    Calc("suma_bcd", "Suma BCD (corrección +6)", "Códigos",
         (("a", "a", "texto", "58"), ("b", "b", "texto", "67")),
         lambda a, b: codigos.suma_bcd(a, b)),
    Calc("paridad", "Paridad", "Detección y corrección",
         (("bits", "Bits", "texto", "1011001"), ("tipo", "Paridad", "opcion", "par", (("par", "par"),
                                                                                      ("impar", "impar")))),
         lambda bits, tipo: codigos.paridad(bits, tipo == "impar")),
    Calc("paridad_2d", _m("app.calc.c21.paridad_filas_columnas"), "Detección y corrección",
         (("filas", "Filas (separadas por / o ;), la última es la de paridad", "texto", "1011 / 0110 / 0011 / 011"),
          ("tipo", "Paridad", "opcion", "par", (("par", "par"), ("impar", "impar")))),
         lambda filas, tipo: codigos.paridad_2d(_filas(filas), tipo == "impar")),
    Calc("hamming", "Hamming (codificar / decodificar)", "Detección y corrección",
         (("bits", "Bits", "texto", "1011"), ("accion", "Acción", "opcion", "codificar",
          (("codificar", "codificar datos"), ("decodificar", "decodificar palabra"))),
          ("secded", "Extendido (SECDED)", "si_no", False)),
         lambda bits, accion, secded: (codigos.hamming_codificar(bits, secded) if accion == "codificar"
                                       else codigos.hamming_decodificar(bits, secded))),
    Calc("distancia", "Distancia y capacidad de un código", "Detección y corrección",
         (("palabras", "Palabras (2 = distancia; más = código)", "texto", "010010 110101"),),
         lambda palabras: (codigos.distancia(*_lista(palabras)) if len(_lista(palabras)) == 2
                           else codigos.codigo(_lista(palabras)))),
    Calc("crc", "CRC", "Detección y corrección",
         (("mensaje", "Mensaje", "texto", "123456789"), ("formato", "Formato", "opcion", "texto",
          (("texto", "texto (UTF-8)"), ("hex", "bytes en hex"), ("bits", "bits"))),
          ("preset", "CRC", "opcion", "CRC-32", tuple((k, k) for k in codigos.CRC_PRESETS) + (("", "a medida"),)),
          ("ancho", "Anchura (a medida)", "entero", 8), ("poli", _m("app.calc.c21.polinomio_sin_bit_alto"), "texto",
                                                         "0x07")),
         lambda mensaje, formato, preset, ancho, poli: (codigos.crc(mensaje, formato, preset=preset) if preset
                                                         else codigos.crc(mensaje, formato, ancho, int(str(poli), 0)))),
    Calc("div_mod2", _m("app.calc.c21.division_polinomios_mod_2"), "Detección y corrección",
         (("dividendo", "Dividendo (bits; la trama recibida)", "texto", "10001100011"),
          ("divisor", "Divisor (bits; el generador)", "texto", "1001")),
         lambda dividendo, divisor: codigos.division_mod2(dividendo, divisor),
         _m("app.calc.c21.sin_anadir_ceros_resto")),
    Calc("checksum", "Checksum de Internet (16 bits)", "Detección y corrección",
         (("palabras", "Palabras en hex", "texto", "4500 0073 0000 4000 4011 0000 C0A8 0001 C0A8 00C7"),),
         lambda palabras: codigos.checksum(palabras)),
    Calc("coma_fija", "Coma fija Qm.n", "Coma fija y flotante",
         (("valor", "Valor", "texto", "0.1"), ("m", "m (bits enteros, sin el signo)", "entero", 0),
          ("n", "n (bits fraccionarios)", "entero", 7), ("signo", "Con signo", "si_no", True),
          ("redondeo", "Redondeo", "opcion", "par", tuple((k, k) for k in varias.REDONDEOS)),
          ("desb", "Desbordamiento", "opcion", "saturar", (("saturar", "saturar"), ("envolver", "envolver")))),
         lambda valor, m, n, signo, redondeo, desb: varias.coma_fija(valor, m, n, signo, redondeo, desb)),
    Calc("fx_op", "Coma fija: operar", "Coma fija y flotante",
         (("a", _m("app.calc.c21.binario_punto"), "texto", "101.0101"),
          ("op", "Operación", "opcion", "/", (("+", "+"), ("-", "−"), ("*", "×"), ("/", "÷"))),
          ("b", _m("app.calc.c21.b_binario_punto"), "texto", "1.101"), ("signo", "Con signo (C2)", "si_no", True),
          ("x", _m("app.calc.c21.bits_fraccionarios_cociente"), "entero", 4)),
         lambda a, op, b, signo, x: varias.fx_operacion(a, b, op, signo, x if op == "/" else None),
         _m("app.calc.c21.suma_resta_bits_fraccionarios")),
    Calc("formato_fx", "Coma fija: formato mínimo", "Coma fija y flotante",
         (("minimo", "Mínimo", "texto", "-128.87"), ("maximo", "Máximo", "texto", "127.12"),
          ("resolucion", "Resolución (LSB máximo)", "texto", "0.0015"), ("signo", "Con signo", "si_no", True)),
         lambda minimo, maximo, resolucion, signo: varias.formato_minimo(minimo, maximo, resolucion, signo)),
    Calc("ieee_cod", "IEEE 754: decimal → bits", "Coma fija y flotante",
         (("valor", "Valor (decimal exacto, binario con ₂, inf, nan, -0)", "texto", "0.1"),
          ("formato", "Formato", "opcion_libre", "single", _FMT), ("modo", "Redondeo", "opcion", "rne", _MOD),
          ("pequenez", "Pequeñez (underflow)", "opcion", "antes", _PEQ)),
         lambda valor, formato, modo, pequenez: ieee754.codificar(valor, formato, modo, pequenez),
         _FMT_AYUDA),
    Calc("ieee_dec", "IEEE 754: bits → decimal exacto", "Coma fija y flotante",
         (("bits", "Patrón (0x… o binario)", "texto", "0x3DCCCCCD"), ("formato", "Formato", "opcion_libre", "single",
                                                                      _FMT)),
         lambda bits, formato: ieee754.decodificar(bits, formato), _FMT_AYUDA),
    Calc("ieee_op", "IEEE 754: operación", "Coma fija y flotante",
         (("a", "a", "texto", "0.1"), ("op", "Operación", "opcion", "+", (("+", "+"), ("-", "−"), ("*", "×"),
                                                                          ("/", "÷"))),
          ("b", "b", "texto", "0.2"), ("formato", "Formato", "opcion_libre", "double", _FMT),
          ("modo", "Redondeo", "opcion", "rne", _MOD),
          ("pequenez", "Pequeñez (underflow)", "opcion", "antes", _PEQ),
          ("nan_defecto", "Signo del NaN por defecto", "opcion", "+", _NAN),
          ("nan_prioridad", "NaN que se propaga", "opcion", "primero", _PRIO)),
         lambda a, op, b, formato, modo, pequenez, nan_defecto, nan_prioridad: ieee754.operacion(
             a, b, op, formato, modo, pequenez, nan_defecto, nan_prioridad),
         _junto(_FMT_AYUDA, _m("app.calc.c21.nan_entrada_propaga_su"))),
    Calc("linea", "Códigos de línea", "Transmisión y texto",
         (("bits", "Bits", "texto", "1011001"), ("codigo", "Código", "opcion", "manchester",
          tuple((k, k) for k in lineas.CODIGOS_LINEA)), ("convenio", "Manchester", "opcion", "ieee",
          (("ieee", "IEEE 802.3 (0 = alto→bajo)"), ("thomas", "G. E. Thomas"))),
          ("relleno", "Relleno: un 1 tras k ceros (0 = sin relleno)", "entero", 0)),
         lambda bits, codigo, convenio, relleno: lineas.codificar_linea(bits, codigo, convenio,
                                                                        relleno or None)),
    Calc("utf8", "Texto ↔ UTF-8", "Transmisión y texto",
         (("texto", "Texto (o bytes en hex)", "texto", "Año €"), ("dir", "Sentido", "opcion", "a_bytes",
          (("a_bytes", "texto → bytes"), ("a_texto", "bytes (hex) → texto"),
           ("a_texto_saltar", _m("app.calc.c21.bytes_hex_texto_saltando"))))),
         lambda texto, dir: (lineas.texto_a_bytes(texto) if dir == "a_bytes" else
                             lineas.bytes_a_texto(texto, "saltar" if dir == "a_texto_saltar" else "parar"))),
    Calc("tamanos", "Tamaños y rangos", "Tamaños y tiempos",
         (("bits", "Bits", "entero", 8),), lambda bits: varias.tamanos(bits)),
    Calc("memoria", "Memoria: líneas de dirección y capacidad", "Tamaños y tiempos",
         (("palabras", "Palabras", "entero", 65536), ("ancho", _m("app.calc.c21.bits_palabra"), "entero", 8)),
         lambda palabras, ancho: varias.memoria(palabras, ancho)),
    Calc("dimensionado", "Biestables y contadores", "Tamaños y tiempos",
         (("estados", "Estados (o módulo)", "entero", 10),), lambda estados: varias.dimensionado(estados)),
    Calc("reloj", "Frecuencia ↔ periodo", "Tamaños y tiempos",
         (("valor", "Frecuencia (MHz…) o periodo (ns…)", "texto", "250MHz"),
          ("t_alto", "Tiempo en alto (opcional)", "texto", "")),
         lambda valor, t_alto: (varias.reloj(frecuencia=valor, t_alto=t_alto or None)
                                if str(valor).strip().endswith("Hz")
                                else varias.reloj(periodo=valor, t_alto=t_alto or None))),
    Calc("fmax", "Frecuencia máxima (setup y hold)", "Tamaños y tiempos",
         (("pd_reg", "t_pd del registro", "texto", "1ns"), ("logica", "t_pd de la lógica", "texto", "3ns"),
          ("setup", "t_setup", "texto", "1ns"), ("cd_reg", "t_cd del registro (opcional)", "texto", ""),
          ("cd_log", "t_cd de la lógica (opcional)", "texto", ""), ("hold", "t_hold (opcional)", "texto", "")),
         lambda pd_reg, logica, setup, cd_reg, cd_log, hold: varias.frecuencia_maxima(
             pd_reg, logica, setup, cd_reg or None, cd_log or None, hold or None)),
    Calc("bus", "Ancho de banda de un bus", "Tamaños y tiempos",
         (("ancho", "Bits", "entero", 64), ("f", "Frecuencia", "texto", "100MHz"),
          ("t", _m("app.calc.c21.transferencias_ciclo"), "entero", 1)),
         lambda ancho, f, t: varias.ancho_de_banda(ancho, f, t)),
    Calc("costes", _m("app.calc.c21.costes_circuito_editor"), _m("app.calc.c21.circuito_editor"), (),
         lambda diseno: varias.costes(*diseno.datos_planos()),
         "Puertas, entradas de puerta y transistores CMOS estimados", circuito=True),
    Calc("retardo", _m("app.calc.c21.camino_critico_circuito_editor"), _m("app.calc.c21.circuito_editor_2"),
         (("tiempos", _m("app.calc.c21.retardos_tipo_p_ej"), "texto", ""),
          ("cd", _m("app.calc.c21.t_cd_tipo_opcional"), "texto", ""),
          ("tr", _m("app.calc.c21.t_subida_tipo_opcional"), "texto", ""),
          ("estable", _m("app.calc.c21.salidas_estables_menos_opcional"), "texto", "")),
         lambda tiempos, cd, tr, estable, diseno: varias.retardo(
             *diseno.datos_planos(), _tiempos(tiempos), _tiempos(cd) if str(cd).strip() else None,
             _tiempos(tr) if str(tr).strip() else None, estable or None),
         circuito=True),
    Calc("logica", "Lógica proposicional", "Lógica y expresiones",
         (("formula", "Fórmula (→ ↔ ¬ ∧ ∨ o -> <-> ~ & |)", "texto", "(A -> B) <-> (~B -> ~A)"),),
         lambda formula: varias.logica(formula)),
    Calc("convertir", "Convertidor de expresión", "Lógica y expresiones",
         (("expr", "Expresión", "texto", "A·B + C'"), ("destino", "A", "opcion", "sop",
          (("sop", "SOP canónica"), ("pos", "POS canónica"), ("suma", "Σm"), ("producto", "ΠM"),
           ("nand", "solo NAND"), ("nor", "solo NOR")))),
         lambda expr, destino: varias.convertir_expresion(expr, destino)),
)

_POR_ID = {c.id: c for c in CALCULADORAS}
GRUPOS = tuple(dict.fromkeys(c.grupo for c in CALCULADORAS))


def calculadora(cid: str) -> Calc:
    if cid not in _POR_ID:
        raise error(_m("app.calc.e.desconocida", cid=_campo(cid)))
    return _POR_ID[cid]


def calcular(cid: str, valores: dict, diseno=None) -> Resultado:
    c = calculadora(cid)
    kw = {}
    if c.circuito:
        if diseno is None:
            raise error(_m("app.calc.e.circuito"))
        kw["diseno"] = diseno
    for campo in c.campos:
        clave, _et, tipo, defecto = campo[:4]
        v = valores.get(clave, defecto)
        if tipo == "entero" and not isinstance(v, int):
            from academic_core.domain.digital.calc.comun import entero
            v = entero(v, _et)
        kw[clave] = v
    return c.fn(**kw)


def bits_para_circuito(res: Resultado) -> str | None:
    """Bits de un resultado que se pueden usar como patrón de estímulo (o None)."""
    b = res.datos.get("bits") or res.datos.get("palabra")
    if isinstance(b, str) and b and set(b) <= {"0", "1"} and len(b) <= 64:
        return b
    return None


def expresion_para_algebra(cid: str, res: Resultado) -> str | None:
    if cid == "convertir" and res.verificado and not res.valor.startswith(("Σ", "Π")):
        return res.valor
    return None


@dataclass
class Historial:
    entradas: list[tuple[str, dict, Resultado]] = field(default_factory=list)
    limite: int = 200

    def anota(self, cid: str, valores: dict, res: Resultado) -> None:
        self.entradas.append((cid, dict(valores), res))
        if len(self.entradas) > self.limite:
            self.entradas.pop(0)

    def texto(self) -> str:
        return "\n\n".join(f"[{calculadora(c).titulo}]\n{r.texto()}" for c, _v, r in self.entradas)


__all__ = [
    "CALCULADORAS",
    "GRUPOS",
    "Calc",
    "Historial",
    "bits_para_circuito",
    "calculadora",
    "calcular",
    "expresion_para_algebra",
]


# -- DL-7: «Muéstrame por qué» (traza E0 ``digital.calc.<id>``) -------------------------------------
@dataclass(frozen=True)
class PorQueCalculo:
    traza: object            # ExecutionTrace
    texto: str
    reproduccion: str        # EQUIVALENT / RESULT_DIFFERS


def _digest_diseno(diseno) -> str:
    import hashlib
    return "" if diseno is None else hashlib.sha256(diseno.to_json().encode()).hexdigest()


def reproducir(traza, diseno=None):
    """Vuelve a calcular desde las entradas de la traza (los valores, como JSON); para las
    calculadoras del circuito exige el mismo diseño (mismo digest)."""
    import json

    from academic_core.domain.execution.digital_calc import reproducir_calculo

    def por_id(cid, vals, ctx):
        if dict(ctx).get("diseno_digest", "") != (_digest_diseno(diseno) if calculadora(cid).circuito
                                                  else ""):
            raise error(_m("app.calc.e.diseno"))
        return calcular(cid, {k: json.loads(v) for k, v in vals.items()}, diseno)

    return reproducir_calculo(traza, por_id)


def por_que(cid: str, valores: dict, diseno=None) -> PorQueCalculo:
    """Traza E0 del cálculo: pasos, avisos, valor y verificación por otro método, más la
    reproducción desde las entradas (los valores viajan como JSON, así no cambian de tipo;
    para las calculadoras del circuito, el diseño se identifica por el digest de su JSON)."""
    import json

    from academic_core.domain.execution import replay
    from academic_core.domain.execution.digital_calc import explicar_calculo
    c = calculadora(cid)
    texto = {k: json.dumps(v, ensure_ascii=False) for k, v in valores.items()}
    contexto = ()
    if c.circuito:
        if diseno is None:
            raise error(_m("app.calc.e.circuito"))
        contexto = (("diseno_digest", _digest_diseno(diseno)),)
    tr = explicar_calculo(cid, texto, lambda: calcular(cid, valores, diseno), contexto)
    rep = replay(tr, lambda t: reproducir(t, diseno)).status
    eventos = [e for e in tr.events if e.kind.value in ("STEP", "WARNING")]
    lineas = [_junto("⚠ " if e.kind.value == "WARNING" else "", e.title) for e in eventos]
    for e in tr.events:
        if e.kind.value == "RESULT":
            lineas.append(_m("app.calc.resultado_traza", r=e.title))
        elif e.kind.value == "ERROR":
            lineas.append(_junto("✘ ", e.error.message))
    for e in tr.checks():
        marca = {"PASS": "✔", "FAIL": "✘"}.get(e.check.status.value, "·")
        lineas.append(_junto(marca, " ", e.check.what))
    lineas.append(_m("app.calc.a.traza_e0_verificacion_reproduccion", operation=_vm(tr.operation),
                     v=_vm(tr.digest()[:16]), value=_vm(tr.verification.status.value), rep=_vm(rep)))
    return PorQueCalculo(tr, _lineas(lineas), rep)
