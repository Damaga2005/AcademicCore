# SPDX-License-Identifier: MIT
"""Códigos de línea y texto ↔ bytes (§10).

Códigos de línea: cada bit ocupa dos medios periodos; el resultado es la lista de niveles
por medio bit (``+1``, ``0``, ``−1``) que la interfaz dibuja como forma de onda. Convenios
(declarados, porque la literatura no es unánime):

- NRZ unipolar: 1 → alto, 0 → bajo. NRZ-L polar: 1 → +, 0 → −. NRZ-I: un 1 cambia el
  nivel al empezar el bit; un 0 lo mantiene (nivel inicial bajo).
- RZ unipolar: 1 → alto la primera mitad y 0 la segunda; 0 → 0.
- Manchester (IEEE 802.3): 0 = alto→bajo, 1 = bajo→alto a mitad de bit. Con
  ``convenio="thomas"`` (G. E. Thomas), al revés.
- Manchester diferencial: siempre hay transición a mitad de bit; un 0 añade otra al principio
  del bit, un 1 no (nivel inicial bajo).
- AMI: 0 → 0; los 1 alternan + y −.

Relleno de bits (``relleno=k``): tras k ceros seguidos se inserta un 1 (que vuelve a contar
desde cero), para que NRZ-I no pase más de k bits sin transición (USB usa el relleno tras 6
unos con NRZI invertido; aquí se cuentan ceros porque NRZ-I cambia con los 1).

Cada código se **decodifica** de vuelta como verificación.

Texto: UTF-8 con la plantilla de bits de cada carácter (0xxxxxxx, 110xxxxx 10xxxxxx, …); la
decodificación rechaza secuencias mal formadas (continuaciones sueltas, formas largas,
sustitutos U+D800–DFFF, fuera de U+10FFFF). Verificación: el códec UTF-8 de Python.
"""

from __future__ import annotations

from academic_core.domain.digital.calc.comun import Resultado, bits_de, error, verificar
from academic_core.domain.digital.mensajes import campo as _campo
from academic_core.domain.digital.mensajes import m as _m
from academic_core.domain.digital.mensajes import registrar

#: textos de los códigos de línea y de UTF-8 (DL-13 corte 19); niveles, bits y bytes, como texto
TEXTOS = {
    "lin.e.codigo": "código de línea desconocido «{codigo}» ({lista})",
    "lin.e.codigo_corto": "código de línea desconocido «{codigo}»",
    "lin.e.relleno": "relleno: un entero de 1 a 64 (ceros seguidos antes del 1 insertado)",
    "lin.titulo": "{bits} en {codigo}",
    "lin.ninguna": "ninguna",
    "lin.relleno": "relleno tras {k} ceros: se insertan 1 en las posiciones {pos} → {bits}",
    "lin.niveles": "niveles por medio bit (+, 0, −): {niveles}",
    "lin.metodo": "decodificar los niveles (y quitar el relleno) devuelve los bits",
    "lin.e.dos_niveles": "hacen falta dos niveles por bit",
    "lin.e.manchester": "Manchester sin transición a mitad de bit",
    "lin.e.manchester_dif": "Manchester diferencial sin transición a mitad de bit",
    "utf8.e.texto": "escribe un texto",
    "utf8.e.largo": "como mucho {n} caracteres",
    "utf8.titulo": "«{texto}» en UTF-8",
    "utf8.e.sustituto": "U+{cp} es un sustituto: no es un carácter",
    "utf8.ascii": " (ASCII)",
    "utf8.caracter": "«{ch}» U+{hex} = {cp}{ascii}: plantilla {plantilla} → {bits} = {bytes}",
    "utf8.metodo": "códec UTF-8 de Python",
    "utf8.e.errores": "errores: «parar» o «saltar»",
    "utf8.e.hex": "escribe bytes en hexadecimal (pares de cifras 0-9A-F)",
    "utf8.titulo.texto": "UTF-8 a texto",
    "utf8.salta": "byte {i}: {b} no empieza un carácter válido: se salta",
    "utf8.e.inicio": ("byte {i}: {b} no puede empezar un carácter (continuación suelta o byte "
                      "inválido)"),
    "utf8.e.incompleto": "byte {i}: el carácter está incompleto",
    "utf8.e.continuacion": "byte {i}: {b} debería ser 10xxxxxx",
    "utf8.e.larga": "byte {i}: forma larga (overlong) de U+{cp}",
    "utf8.e.invalido": "byte {i}: U+{cp} no es un carácter válido",
    "utf8.metodo.saltados": "códec UTF-8 de Python sobre los bytes no saltados",
}
registrar(TEXTOS)

CODIGOS_LINEA = ("nrz", "nrz_l", "nrz_i", "rz", "manchester", "manchester_dif", "ami")


def codificar_linea(bits: str, codigo: str = "manchester", convenio: str = "ieee",
                    relleno: int | None = None) -> Resultado:
    datos = bits_de(bits)
    if codigo not in CODIGOS_LINEA:
        raise error(_m("lin.e.codigo", codigo=_campo(codigo), lista=", ".join(CODIGOS_LINEA)))
    rellenos: list[int] = []
    if relleno is None:
        b = list(datos)
    else:
        if not isinstance(relleno, int) or isinstance(relleno, bool) or not 1 <= relleno <= 64:
            raise error(_m("lin.e.relleno"))
        b, ceros = [], 0
        for x in datos:
            b.append(x)
            ceros = ceros + 1 if x == 0 else 0
            if ceros == relleno:
                rellenos.append(len(b))
                b.append(1)
                ceros = 0
    niveles: list[int] = []
    nivel = -1 if codigo in ("nrz_i", "manchester_dif") else 0
    signo_ami = 1
    for x in b:
        if codigo == "nrz":
            niveles += [x, x]
        elif codigo == "nrz_l":
            v = 1 if x else -1
            niveles += [v, v]
        elif codigo == "nrz_i":
            if x:
                nivel = -nivel
            niveles += [nivel, nivel]
        elif codigo == "rz":
            niveles += [x, 0]
        elif codigo == "manchester":
            alto_primero = (x == 0) if convenio == "ieee" else (x == 1)
            niveles += [1, -1] if alto_primero else [-1, 1]
        elif codigo == "manchester_dif":
            if x == 0:
                nivel = -nivel                      # transición al principio del bit
            niveles += [nivel, -nivel]
            nivel = -nivel                          # transición a mitad de bit
        else:  # ami
            if x:
                niveles += [signo_ami, signo_ami]
                signo_ami = -signo_ami
            else:
                niveles += [0, 0]
    res = Resultado(_m("lin.titulo", bits="".join(map(str, datos)), codigo=codigo),
                    " ".join(_s(v) for v in niveles))
    res.datos.update(niveles=niveles, codigo=codigo, bits_linea=b, rellenos=rellenos)
    if relleno is not None:
        res.pasos.append(_m("lin.relleno", k=relleno,
                            pos=_campo(rellenos) if rellenos else _m("lin.ninguna"),
                            bits="".join(map(str, b))))
    res.pasos.append(_m("lin.niveles", niveles=res.valor))
    vuelta = decodificar_linea(niveles, codigo, convenio)
    sin_relleno = [x for i, x in enumerate(vuelta) if i not in set(rellenos)]
    return verificar(res, vuelta == b and sin_relleno == datos,
                     _m("lin.metodo"))


def _s(v: int) -> str:
    return "+" if v > 0 else "−" if v < 0 else "0"


def decodificar_linea(niveles: list[int], codigo: str, convenio: str = "ieee") -> list[int]:
    if len(niveles) % 2:
        raise error(_m("lin.e.dos_niveles"))
    pares = [(niveles[i], niveles[i + 1]) for i in range(0, len(niveles), 2)]
    out: list[int] = []
    if codigo == "nrz":
        out = [a for a, _ in pares]
    elif codigo == "nrz_l":
        out = [1 if a > 0 else 0 for a, _ in pares]
    elif codigo == "nrz_i":
        prev = -1
        for a, _ in pares:
            out.append(int(a != prev))
            prev = a
    elif codigo == "rz":
        out = [int(a > 0) for a, _ in pares]
    elif codigo == "manchester":
        for a, b in pares:
            if a == b:
                raise error(_m("lin.e.manchester"))
            bajo_alto = a < b
            out.append(int(bajo_alto) if convenio == "ieee" else int(not bajo_alto))
    elif codigo == "manchester_dif":
        prev = -1
        for a, b in pares:
            if a == b:
                raise error(_m("lin.e.manchester_dif"))
            out.append(0 if a != prev else 1)
            prev = b
    elif codigo == "ami":
        out = [int(a != 0) for a, _ in pares]
    else:
        raise error(_m("lin.e.codigo_corto", codigo=_campo(codigo)))
    return out


def _plantilla(cp: int) -> tuple[str, list[int]]:
    if cp < 0x80:
        return "0xxxxxxx", [cp]
    if cp < 0x800:
        return "110xxxxx 10xxxxxx", [0xC0 | cp >> 6, 0x80 | cp & 0x3F]
    if cp < 0x10000:
        return "1110xxxx 10xxxxxx 10xxxxxx", [0xE0 | cp >> 12, 0x80 | (cp >> 6) & 0x3F,
                                              0x80 | cp & 0x3F]
    return "11110xxx 10xxxxxx 10xxxxxx 10xxxxxx", [0xF0 | cp >> 18, 0x80 | (cp >> 12) & 0x3F,
                                                   0x80 | (cp >> 6) & 0x3F, 0x80 | cp & 0x3F]


def texto_a_bytes(texto: str) -> Resultado:
    if not isinstance(texto, str) or not texto:
        raise error(_m("utf8.e.texto"))
    if len(texto) > 4096:
        raise error(_m("utf8.e.largo", n=4096))
    res = Resultado(_m("utf8.titulo", texto=texto), "")
    todos: list[int] = []
    for ch in texto:
        cp = ord(ch)
        if 0xD800 <= cp <= 0xDFFF:
            raise error(_m("utf8.e.sustituto", cp=f"{cp:04X}"))
        plant, bs = _plantilla(cp)
        todos += bs
        res.pasos.append(_m("utf8.caracter", ch=ch, hex=f"{cp:04X}", cp=cp,
                            ascii=_m("utf8.ascii") if cp < 0x80 else "", plantilla=plant,
                            bits=" ".join(f"{b:08b}" for b in bs),
                            bytes=" ".join(f"{b:02X}" for b in bs)))
    res.valor = " ".join(f"{b:02X}" for b in todos)
    res.datos.update(bytes=todos, binario=" ".join(f"{b:08b}" for b in todos),
                     decimal=" ".join(str(b) for b in todos))
    return verificar(res, bytes(todos) == texto.encode("utf-8"), _m("utf8.metodo"))


def bytes_a_texto(hexa: str, errores: str = "parar") -> Resultado:
    """Bytes UTF-8 (hex) → texto. ``errores="parar"`` rechaza la secuencia al primer byte
    mal formado; ``"saltar"`` descarta cada byte que no puede empezar un carácter o cuyo
    carácter está mal formado y sigue con el siguiente (la resincronización de UTF-8: un byte
    10xxxxxx nunca empieza un carácter), y anota qué bytes se saltaron."""
    if errores not in ("parar", "saltar"):
        raise error(_m("utf8.e.errores"))
    s = str(hexa).replace(" ", "")
    try:
        data = list(bytes.fromhex(s))
    except ValueError:
        raise error(_m("utf8.e.hex")) from None
    res = Resultado(_m("utf8.titulo.texto"), "")
    i, chars = 0, []
    saltados: list[int] = []
    puntos: list[int] = []
    while i < len(data):
        if errores == "saltar":
            n = _utf8_valido(data, i)
            if n == 0:
                saltados.append(i)
                res.pasos.append(_m("utf8.salta", i=i, b=f"{data[i]:02X}"))
                i += 1
                continue
        b0 = data[i]
        if b0 < 0x80:
            n, cp = 1, b0
        elif 0xC0 <= b0 < 0xE0:
            n, cp = 2, b0 & 0x1F
        elif 0xE0 <= b0 < 0xF0:
            n, cp = 3, b0 & 0x0F
        elif 0xF0 <= b0 < 0xF8:
            n, cp = 4, b0 & 0x07
        else:
            raise error(_m("utf8.e.inicio", i=i, b=f"{b0:02X}"))
        if i + n > len(data):
            raise error(_m("utf8.e.incompleto", i=i))
        for k in range(1, n):
            c = data[i + k]
            if c & 0xC0 != 0x80:
                raise error(_m("utf8.e.continuacion", i=i + k, b=f"{c:02X}"))
            cp = (cp << 6) | (c & 0x3F)
        minimo = (0, 0, 0x80, 0x800, 0x10000)[n]
        if cp < minimo:
            raise error(_m("utf8.e.larga", i=i, cp=f"{cp:04X}"))
        if 0xD800 <= cp <= 0xDFFF or cp > 0x10FFFF:
            raise error(_m("utf8.e.invalido", i=i, cp=f"{cp:04X}"))
        chars.append(chr(cp))
        puntos.append(cp)
        res.pasos.append(" ".join(f"{b:02X}" for b in data[i:i + n]) + f" → U+{cp:04X} «{chr(cp)}»")
        i += n
    res.valor = "".join(chars)
    res.datos.update(puntos=puntos, saltados=saltados)
    if saltados:
        validos = bytes(b for k, b in enumerate(data) if k not in set(saltados))
        try:
            ok = validos.decode("utf-8") == res.valor
        except UnicodeDecodeError:
            ok = False
        return verificar(res, ok, _m("utf8.metodo.saltados"))
    try:
        ok = bytes(data).decode("utf-8") == res.valor
    except UnicodeDecodeError:
        ok = False
    return verificar(res, ok, _m("utf8.metodo"))


def _utf8_valido(data: list[int], i: int) -> int:
    """Longitud del carácter UTF-8 bien formado que empieza en i, o 0 si no lo hay."""
    b0 = data[i]
    if b0 < 0x80:
        return 1
    n = 2 if 0xC0 <= b0 < 0xE0 else 3 if 0xE0 <= b0 < 0xF0 else 4 if 0xF0 <= b0 < 0xF8 else 0
    if not n or i + n > len(data) or any(data[i + k] & 0xC0 != 0x80 for k in range(1, n)):
        return 0
    cp = b0 & (0x7F >> n)
    for k in range(1, n):
        cp = (cp << 6) | (data[i + k] & 0x3F)
    if cp < (0, 0, 0x80, 0x800, 0x10000)[n] or 0xD800 <= cp <= 0xDFFF or cp > 0x10FFFF:
        return 0
    return n


__all__ = ["CODIGOS_LINEA", "bytes_a_texto", "codificar_linea", "decodificar_linea", "texto_a_bytes"]
