# SPDX-License-Identifier: MIT
"""Las piezas del logigrama con su nombre en claro: grupos de la paleta, bloques del motor y sus datos."""

from __future__ import annotations

from academic_core.domain.digital import msi as M

#: (grupo, ((tipo, nombre), …)); un tipo que empieza por «=» es un bloque del catálogo del motor.
GROUPS: tuple[tuple[str, tuple[tuple[str, str], ...]], ...] = (
    ("Entradas y salidas", (("INPUT", "Entrada"), ("OUTPUT", "Salida"), ("CONST0", "Constante 0"), ("CONST1", "Constante 1"), ("LED", "LED"), ("SEG7D", "7 segmentos"), ("HEXD", "Cifra hexadecimal"), ("BARRA", "Barra de LED"), ("MATRIZ", "Matriz de LED"))),
    ("Puertas", (("NOT", "NOT"), ("AND", "AND"), ("OR", "OR"), ("XOR", "XOR"), ("NAND", "NAND"), ("NOR", "NOR"), ("XNOR", "XNOR"))),
    ("Memoria", (("DFF", "Biestable D"), ("TFF", "Biestable T"), ("JKFF", "Biestable JK"), ("SRFF", "Biestable SR"), ("DLATCH", "Latch D"), ("=COUNT", "Contador"), ("=COUNTLD", "Contador con carga"), ("=SCAN", "Registro de exploración"), ("=RAM", "Memoria RAM"), ("=REGFILE", "Banco de registros"))),
    ("Selección y códigos", (("=MUX", "Multiplexor"), ("=DEMUX", "Demultiplexor"), ("=DEC", "Decodificador"), ("=ENC", "Codificador"), ("=PRIO", "Codificador con prioridad"), ("=SEG7", "Decodificador de 7 segmentos"), ("=BIN2GRAY", "Binario a Gray"), ("=GRAY2BIN", "Gray a binario"), ("=BCD2XS3", "BCD a exceso 3"), ("=BIN2BCD", "Binario a BCD"), ("=BCD2BIN", "BCD a binario"), ("=PARGEN", "Generador de paridad"), ("=PARCHK", "Detector de paridad"))),
    ("Aritmética", (("=HA", "Semisumador"), ("=FA", "Sumador completo"), ("=RCA", "Sumador de rizado"), ("=CLA", "Sumador con acarreo anticipado"), ("=CSEL", "Sumador con selección de acarreo"), ("=PREFIX", "Sumador de prefijos"), ("=ADDSUB", "Sumador y restador"), ("=CMP", "Comparador"), ("=MUL", "Multiplicador"), ("=BOOTH", "Multiplicador de Booth"), ("=DIV", "Divisor"), ("=ALU", "ALU"), ("=SHIFT", "Desplazador"), ("=SEXT", "Extensión de signo"))),
    ("Lógica programable", (("=ROM", "Memoria ROM"), ("=PLA", "PLA"), ("=PAL", "PAL"), ("=LUT", "LUT"), ("=CELL", "Celda de FPGA"))),
    ("Cables y buses", (("SPLIT", "Separar un bus"), ("JOIN", "Unir en un bus"), ("LABEL", "Etiqueta de red"), ("BUFIF1", "Buffer de tres estados"), ("BUFIF0", "Tres estados, activo a 0"), ("NAND_OD", "NAND de drenador abierto"), ("NOT_OD", "NOT de drenador abierto"), ("PULLUP", "Resistencia de pull-up"), ("NOTE", "Nota"))),
)
NAMES = {k: name for _g, parts in GROUPS for k, name in parts}
#: Los que se ponen con un toque, sin abrir la lista.
QUICK = ("INPUT", "OUTPUT", "NOT", "AND", "OR", "XOR", "NAND", "NOR", "XNOR", "DFF")

_FIELDS = {"n": "Bits", "k": "Bits de selección", "a": "Bits de dirección", "w": "Bits de cada palabra", "m": "Bits de salida", "cifras": "Cifras", "bloque": "Bits por bloque", "niveles": "Niveles", "paso": "Paso", "terminos": "Productos por salida",
           "habilitacion": "Con habilitación", "signo": "Con signo", "registrada": "Con biestable a la salida", "cero": "El registro 0 vale siempre 0", "tipo": "Paridad", "modo": "Modo", "sentido": "Sentido", "activo": "Segmentos activos a", "estilo": "Estructura", "slt": "Comparación",
           "contenido": "Contenido", "tabla": "Tabla", "funciones": "Funciones"}
_CHOICES = {("PARGEN", "tipo"): ("par", "impar"), ("PARCHK", "tipo"): ("par", "impar"), ("SHIFT", "sentido"): ("izquierda", "derecha"), ("SEG7", "activo"): ("alto", "bajo")}


def block_fields(kind: str, params: dict) -> list[dict]:
    """Los datos de un bloque para un formulario: ``kind`` es int, bool, choice o json (listas, como texto)."""
    import json
    out = []
    for key, usual in {**M.PLANTILLAS.get(kind, {}), **params}.items():
        choices = _CHOICES.get((kind, key))
        what = "bool" if isinstance(usual, bool) else "int" if isinstance(usual, int) else "choice" if choices else "text" if isinstance(usual, str) else "json"
        out.append({"id": key, "label": _FIELDS.get(key, key), "kind": what, "value": usual if what == "bool" else json.dumps(usual, ensure_ascii=False).replace('"', "") if what == "json" and key != "funciones" else json.dumps(usual, ensure_ascii=False) if what == "json" else str(usual), "options": list(choices or ())})
    return out


def block_value(old: object, text: str) -> object:
    """Lo escrito, con el tipo de lo que había."""
    import json

    from academic_core.errors import ValidationError
    try:
        if isinstance(old, bool):
            return text == "1"
        if isinstance(old, int):
            return int(text)
        if isinstance(old, str):
            return text.strip()
        got = json.loads(text)
    except ValueError:
        raise ValidationError("Escribe un número entero." if isinstance(old, int) else "Escribe la lista entre corchetes, con comas, como [1, 2, 4, 8].") from None
    if not isinstance(got, list):
        raise ValidationError("Escribe la lista entre corchetes, con comas, como [1, 2, 4, 8].")
    return got


__all__ = ["GROUPS", "NAMES", "QUICK", "block_fields", "block_value"]
