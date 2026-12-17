# SPDX-License-Identifier: MIT
"""Códigos (§10): Gray, BCD, paridad, Hamming, distancia, CRC, checksum.

Reparto con ``MATH_LAB`` (§10 y §23.3): CRC, Hamming y paridad son álgebra sobre GF(2) de
``mathlab.codigos``; aquí se aporta la **vista de hardware** y se usa aquel módulo como
**segundo camino**: el CRC se calcula con un registro de desplazamiento (LFSR) bit a bit y se
contrasta con la división larga de ``mathlab.codigos.crc``; el síndrome de Hamming se calcula
por posiciones y se contrasta con ``mathlab.codigos.sindrome`` (H con las columnas en
binario); la paridad par se contrasta con ``mathlab.codigos.paridad``.

Convenios declarados: Gray reflejado binario; BCD 8421, Aiken (2421), exceso 3 y 2-de-5 con
pesos 7-4-2-1-0 (el 0 es 11000); Hamming con los bits de paridad en las posiciones potencia
de 2 (1, 2, 4, …) y la posición 0 para la paridad global del SECDED.
"""

from __future__ import annotations

from academic_core.domain.digital.calc.comun import (
    Resultado,
    a_bits,
    bits_de,
    entero,
    error,
    verificar,
)
from academic_core.domain.digital.mensajes import Compuesto as _Compuesto
from academic_core.domain.digital.mensajes import campo as _campo
from academic_core.domain.digital.mensajes import m as _m
from academic_core.domain.digital.mensajes import registrar
from academic_core.errors import AcademicCoreError

#: textos de los códigos (DL-13 corte 19): números como campos; bits y patrones, como texto
TEXTOS = {
    "cod.titulo.gray": "{b} en Gray",
    "cod.metodo.gray": "fórmula g = b ⊕ (b >> 1)",
    "cod.titulo.gray_bin": "{g} (Gray) en binario",
    "cod.metodo.gray_bin": "volver a Gray da el código de partida",
    "cod.que.bits": "el número de bits",
    "cod.titulo.lista_gray": "Gray reflejado de {n} bits",
    "cod.gray.un_bit": "1 bit: 0, 1",
    "cod.gray.paso": "{k} bits: se copia la lista con 0 delante y la lista al revés con 1 delante",
    "cod.metodo.lista_gray": ("todas distintas, vecinas (también la última con la primera) a "
                              "distancia 1 y g = i ⊕ (i >> 1)"),
    "cod.e.bcd": "código BCD desconocido «{codigo}» ({lista})",
    "cod.e.decimal": "escribe un número decimal sin signo",
    "cod.titulo.bcd": "{s} en BCD {codigo}",
    "cod.metodo.pesos": "suma de los pesos de cada grupo",
    "cod.metodo.exceso3": "cada grupo menos 3 es la cifra",
    "cod.e.dos_decimales": "escribe dos números decimales sin signo",
    "cod.titulo.suma_bcd": "{a} + {b} en BCD 8421",
    "cod.bcd.corrige": "{suma} > 1001 → +0110 (corrección +6) = {corr}",
    "cod.bcd.cifra": "cifra {i}: {txt} → {d}, acarreo {c}",
    "cod.metodo.suma_entera": "suma entera",
    "cod.par": "par",
    "cod.impar": "impar",
    "cod.titulo.paridad": "paridad {tipo} de {b}",
    "cod.paridad.unos": "{unos} unos; para que el total sea {tipo}, p = {p}",
    "cod.paridad.protegida": "como palabra ya protegida: {estado}",
    "cod.correcta": "correcta",
    "cod.incorrecta": "incorrecta",
    "cod.paridad.detectable": "error detectable (número impar de bits cambiados)",
    "cod.metodo.paridad": "mathlab.codigos.paridad (par)",
    "cod.que.fila": "cada fila",
    "cod.e.una_fila": "hace falta al menos una fila de datos y la fila de paridad",
    "cod.e.misma_longitud": "todas las filas de datos tienen la misma longitud (datos + paridad)",
    "cod.e.fila_paridad": "la fila de paridad tiene {a} bits (o {b} con la esquina)",
    "cod.titulo.paridad_2d": "paridad por filas y columnas",
    "cod.ninguna": "ninguna",
    "cod.p2d.filas": "filas con paridad incorrecta: {lista}",
    "cod.p2d.columnas": "columnas con paridad incorrecta: {lista}",
    "cod.paridad_global": "paridad global: {estado}",
    "cod.sin_errores": "sin errores",
    "cod.p2d.dato": "error en el dato ({i}, {j}): corregido",
    "cod.p2d.bit_fila": "error en el bit de paridad de la fila {i}",
    "cod.p2d.bit_columna": "error en el bit de paridad de la columna {j}",
    "cod.p2d.esquina": "error en la esquina (paridad global)",
    "cod.p2d.varios": "más de un error: se detecta pero no se puede corregir",
    "cod.p2d.corregido": "bloque corregido: {bloque}",
    "cod.metodo.p2d_no": "no se corrige: comprobación de paridades",
    "cod.metodo.p2d": "el bloque corregido cumple todas las paridades",
    "cod.e.misma_long": "las dos palabras tienen que tener la misma longitud",
    "cod.titulo.distancia": "distancia de Hamming entre {x} y {y}",
    "cod.distancia.posiciones": "difieren en las posiciones {lista}",
    "cod.metodo.distancia": "unos de a ⊕ b",
    "cod.que.palabra": "cada palabra",
    "cod.e.dos_palabras": "hacen falta al menos dos palabras de la misma longitud",
    "cod.e.repetidas": "hay palabras repetidas",
    "cod.titulo.codigo": "código de {np} palabras de {n} bits",
    "cod.valor.codigo": "distancia mínima {dmin}: detecta {detecta}, corrige {corrige}",
    "cod.codigo.capacidad": "detecta d − 1 = {detecta}; corrige ⌊(d − 1)/2⌋ = {corrige}",
    "cod.codigo.lineal": "lineal: la suma ⊕ de dos palabras cualesquiera es otra palabra",
    "cod.codigo.no_lineal": "no lineal: {a} ⊕ {b} = {c} no es una palabra del código",
    "cod.codigo.ambiguas": "recibidas con un error que no se pueden corregir: {lista}",
    "cod.metodo.codigo": ("unos de a ⊕ b por pares; corrige 1 ⇔ ninguna palabra ambigua; "
                          "linealidad por enteros"),
    "cod.titulo.hamming": "Hamming de {k} datos ({n},{k})",
    "cod.titulo.hamming_secded": "Hamming de {k} datos ({n},{k}) SECDED",
    "cod.hamming.posiciones": "r = {r} bits de paridad en las posiciones {par}; datos en {datos}",
    "cod.hamming.p": "p{p} = paridad par de las posiciones {cubre} = {v}",
    "cod.hamming.p0": "p0 (global) = paridad par de todo = {v}",
    "cod.metodo.hamming_cod": "la palabra tiene síndrome 0 y devuelve los datos",
    "cod.titulo.hamming_dec": "decodificar {w} (Hamming)",
    "cod.titulo.hamming_dec_secded": "decodificar {w} (Hamming SECDED)",
    "cod.falla": "falla",
    "cod.bien": "bien",
    "cod.hamming.comprobacion": "comprobación de p{p}: {estado}",
    "cod.hamming.sindrome": "síndrome = {bits} = {s}",
    "cod.hamming.global_corregido": "error en el bit de paridad global: corregido",
    "cod.hamming.fuera": "síndrome fuera de la palabra: más de un error",
    "cod.hamming.simple": "error simple en la posición {s}: corregido",
    "cod.hamming.doble": "error doble detectado: no se puede corregir",
    "cod.hamming.posicion": "error en la posición {s}: corregido (si fue un solo error)",
    "cod.metodo.hamming_dec": "síndrome H·r de mathlab.codigos.sindrome",
    "cod.que.r": "el número de bits de paridad",
    "cod.que.pi": "cada pᵢ",
    "cod.titulo.fallos": "fallan {lista}",
    "cod.fallos.indice": "eᵢ = 1 si falla pᵢ: e{r}…e0 = {bits} = {e}",
    "cod.metodo.fallos": "el único índice que está en esas comprobaciones y en ninguna otra",
    "cod.e.reflexion": "la reflexión de entrada se aplica por bytes: usa hex o texto",
    "cod.que.mensaje": "el mensaje",
    "cod.e.hex": "el mensaje en hex tiene un número par de cifras 0-9A-F",
    "cod.e.formato": "formato del mensaje: bits, hex o texto",
    "cod.e.crc": "CRC desconocido «{preset}» ({lista})",
    "cod.que.anchura": "la anchura",
    "cod.que.polinomio": "el polinomio",
    "cod.que.inicial": "el valor inicial",
    "cod.que.xor": "el XOR final",
    "cod.titulo.crc": "CRC-{w} (polinomio 0x{poly})",
    "cod.titulo.crc_preset": "CRC-{w} (polinomio 0x{poly}) [{preset}]",
    "cod.crc.generador": "generador: x^{w} + … = 1{g}; registro inicial {init}",
    "cod.crc.ciclo": "ciclo {i}: entra {b}, realimentación {r} → {reg}",
    "cod.crc.omitidos": "{n} ciclos (se omiten los intermedios)",
    "cod.crc.reflejado": " reflejado",
    "cod.crc.final": "registro final {reg}{refl}{xor} → 0x{out}",
    "cod.crc.trama": "trama transmitida (mensaje y CRC): {t}",
    "cod.metodo.crc": "división larga mod 2 (y mathlab.codigos.crc sin valor inicial)",
    "cod.que.dividendo": "el dividendo",
    "cod.que.divisor": "el divisor",
    "cod.e.divisor_cero": "el divisor no puede ser 0",
    "cod.e.dividendo_corto": "el dividendo debe tener al menos tantos bits como el divisor",
    "cod.titulo.mod2": "{a} ÷ {g} (mod 2)",
    "cod.mod2.uno": "bit {i}: 1 → XOR con el divisor → {r}",
    "cod.mod2.cero": "bit {i}: 0 → se baja el siguiente bit",
    "cod.valor.mod2": "cociente {q}, resto {r}",
    "cod.metodo.mod2": "cociente · divisor ⊕ resto = dividendo (producto sin acarreo)",
    "cod.e.hex16": "escribe palabras de 16 bits en hex separadas por espacios",
    "cod.e.rango16": "palabras de 16 bits (0000 a FFFF)",
    "cod.titulo.checksum": "checksum de 16 bits",
    "cod.checksum.suma": "+ {p} → {s} → con acarreo envolvente {s2}",
    "cod.checksum.c1": "complemento a 1: {c}",
    "cod.metodo.checksum": "mathlab.codigos.checksum16",
}
registrar(TEXTOS)

# -- Gray -------------------------------------------------------------------------------------

def bin_a_gray(bits: str) -> Resultado:
    b = "".join(map(str, bits_de(bits)))
    g = b[0] + "".join(str(int(b[i - 1]) ^ int(b[i])) for i in range(1, len(b)))
    res = Resultado(_m("cod.titulo.gray", b=b), g, [f"g{len(b) - 1} = b{len(b) - 1} = {b[0]}"])
    for i in range(1, len(b)):
        k = len(b) - 1 - i
        res.pasos.append(f"g{k} = b{k + 1} ⊕ b{k} = {b[i - 1]} ⊕ {b[i]} = {g[i]}")
    u = int(b, 2)
    return verificar(res, int(g, 2) == u ^ (u >> 1), _m("cod.metodo.gray"))


def gray_a_bin(bits: str) -> Resultado:
    g = "".join(map(str, bits_de(bits)))
    b = g[0]
    res = Resultado(_m("cod.titulo.gray_bin", g=g), "", [f"b{len(g) - 1} = g{len(g) - 1} = {g[0]}"])
    for i in range(1, len(g)):
        b += str(int(b[-1]) ^ int(g[i]))
        k = len(g) - 1 - i
        res.pasos.append(f"b{k} = b{k + 1} ⊕ g{k} = {b[-2]} ⊕ {g[i]} = {b[-1]}")
    res.valor = b
    return verificar(res, bin_a_gray(b).valor == g, _m("cod.metodo.gray_bin"))


def lista_gray(n) -> Resultado:
    n = entero(n, _m("cod.que.bits"), 1, 12)
    lista = ["0", "1"]
    res = Resultado(_m("cod.titulo.lista_gray", n=n), "", [_m("cod.gray.un_bit")])
    for k in range(2, n + 1):
        lista = ["0" + x for x in lista] + ["1" + x for x in reversed(lista)]
        res.pasos.append(_m("cod.gray.paso", k=k))
    res.valor = ", ".join(lista)
    res.datos["lista"] = lista
    ok = (len(set(lista)) == 2 ** n and
          all(sum(a != b for a, b in zip(lista[i], lista[(i + 1) % len(lista)])) == 1
              for i in range(len(lista))) and
          all(int(x, 2) == i ^ (i >> 1) for i, x in enumerate(lista)))
    return verificar(res, ok, _m("cod.metodo.lista_gray"))


# -- BCD --------------------------------------------------------------------------------------

AIKEN = ("0000", "0001", "0010", "0011", "0100", "1011", "1100", "1101", "1110", "1111")
DOS_DE_CINCO = ("11000", "00011", "00101", "00110", "01001", "01010", "01100", "10001",
                "10010", "10100")          # pesos 7-4-2-1-0; el 0 es la excepción 11000
CODIGOS_BCD = ("8421", "aiken", "exceso3", "2de5")


def _cifra_bcd(d: int, codigo: str) -> str:
    if codigo == "8421":
        return a_bits(d, 4)
    if codigo == "aiken":
        return AIKEN[d]
    if codigo == "exceso3":
        return a_bits(d + 3, 4)
    if codigo == "2de5":
        return DOS_DE_CINCO[d]
    raise error(_m("cod.e.bcd", codigo=_campo(codigo), lista=", ".join(CODIGOS_BCD)))


def bcd(numero, codigo: str = "8421") -> Resultado:
    s = str(numero).strip()
    if not s.isdigit():
        raise error(_m("cod.e.decimal"))
    grupos = [_cifra_bcd(int(c), codigo) for c in s]
    res = Resultado(_m("cod.titulo.bcd", s=s, codigo=codigo), " ".join(grupos),
                    [f"{c} → {g}" for c, g in zip(s, grupos)])
    pesos = {"8421": (8, 4, 2, 1), "aiken": (2, 4, 2, 1), "2de5": (7, 4, 2, 1, 0)}
    if codigo in pesos:
        def valor(g):
            v = sum(p for p, bit in zip(pesos[codigo], g) if bit == "1")
            return 0 if (codigo == "2de5" and v == 11) else v
        ok = all(valor(g) == int(c) for c, g in zip(s, grupos))
        if codigo == "2de5":
            ok = ok and all(g.count("1") == 2 for g in grupos)
        return verificar(res, ok, _m("cod.metodo.pesos"))
    return verificar(res, all(int(g, 2) - 3 == int(c) for c, g in zip(s, grupos)),
                     _m("cod.metodo.exceso3"))


def suma_bcd(a, b) -> Resultado:
    sa, sb = str(a).strip(), str(b).strip()
    if not (sa.isdigit() and sb.isdigit()):
        raise error(_m("cod.e.dos_decimales"))
    n = max(len(sa), len(sb))
    sa, sb = sa.zfill(n), sb.zfill(n)
    res = Resultado(_m("cod.titulo.suma_bcd", a=sa, b=sb), "")
    c, cifras = 0, []
    for i in range(n - 1, -1, -1):
        x, y = int(sa[i]), int(sb[i])
        s = x + y + c
        txt = f"{a_bits(x, 4)} + {a_bits(y, 4)} + {c} = {a_bits(s, 5)}"
        if s > 9:
            corr = s + 6
            txt = _m("cod.bcd.corrige", suma=txt, corr=a_bits(corr, 5))
            d, c = corr & 0xF, 1
        else:
            d, c = s, 0
        res.pasos.append(_m("cod.bcd.cifra", i=n - 1 - i, txt=txt, d=a_bits(d, 4), c=c))
        cifras.append(d)
    if c:
        cifras.append(1)
    cifras.reverse()
    res.valor = " ".join(a_bits(d, 4) for d in cifras) + f" = {''.join(map(str, cifras))}"
    res.datos["valor"] = int("".join(map(str, cifras)))
    return verificar(res, res.datos["valor"] == int(sa) + int(sb), _m("cod.metodo.suma_entera"))


# -- paridad ----------------------------------------------------------------------------------

def paridad(bits: str, impar: bool = False) -> Resultado:
    """Bit de paridad (par o impar) y comprobación de una palabra que ya lo lleva."""
    from academic_core.domain.circuits.mathlab.codigos import paridad as par_mathlab
    b = bits_de(bits)
    unos = sum(b)
    p = (unos + (1 if impar else 0)) % 2
    tipo = _m("cod.impar" if impar else "cod.par")
    res = Resultado(_m("cod.titulo.paridad", tipo=tipo, b="".join(map(str, b))), str(p),
                    [_m("cod.paridad.unos", unos=unos, tipo=tipo, p=p)])
    res.datos.update(paridad=p, palabra="".join(map(str, b)) + str(p),
                     comprueba=(unos % 2 == (1 if impar else 0)))
    res.pasos.append(_m("cod.paridad.protegida", estado=_m(
        "cod.correcta" if res.datos["comprueba"] else "cod.paridad.detectable")))
    ref = par_mathlab(b)["paridad"]
    return verificar(res, p == (ref ^ 1 if impar else ref), _m("cod.metodo.paridad"))


def paridad_2d(filas: list[str], impar: bool = False) -> Resultado:
    """Bloque con paridad por filas y columnas (la última columna y la última fila son de
    paridad). Si la fila de paridad es tan larga como las demás, lleva además la esquina
    (paridad global). Localiza y corrige un error simple; con más, lo dice."""
    filas = [_Compuesto(map(str, bits_de(f, _m("cod.que.fila"))), "") for f in filas]
    if len(filas) < 2:
        raise error(_m("cod.e.una_fila"))
    datos = filas[:-1]
    m = len(datos[0])
    if m < 2 or any(len(f) != m for f in datos):
        raise error(_m("cod.e.misma_longitud"))
    ult = filas[-1]
    if len(ult) not in (m - 1, m):
        raise error(_m("cod.e.fila_paridad", a=m - 1, b=m))
    esquina = len(ult) == m
    obj = 1 if impar else 0
    malas_f = [i for i, f in enumerate(datos) if f.count("1") % 2 != obj]
    malas_c = [j for j in range(m - 1)
               if (sum(int(f[j]) for f in datos) + int(ult[j])) % 2 != obj]
    total_ok = True
    if esquina:
        total_ok = (sum(f.count("1") for f in filas)) % 2 == obj
    res = Resultado(_m("cod.titulo.paridad_2d"), "")
    res.pasos.append(_m("cod.p2d.filas", lista=_campo(malas_f) if malas_f else _m("cod.ninguna")))
    res.pasos.append(_m("cod.p2d.columnas", lista=_campo(malas_c) if malas_c else _m("cod.ninguna")))
    if esquina:
        res.pasos.append(_m("cod.paridad_global",
                            estado=_m("cod.correcta" if total_ok else "cod.incorrecta")))
    corr = [list(f) for f in filas]
    estado, pos = "", None
    if not malas_f and not malas_c and total_ok:
        estado = _m("cod.sin_errores")
    elif len(malas_f) == 1 and len(malas_c) == 1 and (not esquina or not total_ok):
        i, j = malas_f[0], malas_c[0]
        corr[i][j] = "1" if corr[i][j] == "0" else "0"
        estado, pos = _m("cod.p2d.dato", i=i, j=j), ("dato", i, j)
    elif len(malas_f) == 1 and not malas_c and (not esquina or not total_ok):
        i = malas_f[0]
        corr[i][m - 1] = "1" if corr[i][m - 1] == "0" else "0"
        estado, pos = _m("cod.p2d.bit_fila", i=i), ("fila", i)
    elif not malas_f and len(malas_c) == 1 and (not esquina or not total_ok):
        j = malas_c[0]
        corr[-1][j] = "1" if corr[-1][j] == "0" else "0"
        estado, pos = _m("cod.p2d.bit_columna", j=j), ("columna", j)
    elif esquina and not malas_f and not malas_c and not total_ok:
        corr[-1][m - 1] = "1" if corr[-1][m - 1] == "0" else "0"
        estado, pos = _m("cod.p2d.esquina"), ("esquina",)
    else:
        estado = _m("cod.p2d.varios")
    corregido = ["".join(f) for f in corr]
    res.valor = estado
    res.datos.update(estado=estado, posicion=pos, corregido=corregido, esquina=esquina)
    res.pasos.append(_m("cod.p2d.corregido", bloque=" / ".join(corregido)))
    if pos is None and estado != "sin errores":
        return verificar(res, True, _m("cod.metodo.p2d_no"))
    ok = not _malas(corregido, impar)
    return verificar(res, ok, _m("cod.metodo.p2d"))


def _malas(filas, impar):
    obj = 1 if impar else 0
    datos, ult = filas[:-1], filas[-1]
    m = len(datos[0])
    mal = [f for f in datos if f.count("1") % 2 != obj]
    mal += [j for j in range(m - 1) if (sum(int(f[j]) for f in datos) + int(ult[j])) % 2 != obj]
    if len(ult) == m and sum(f.count("1") for f in filas) % 2 != obj:
        mal.append("global")
    return mal


# -- distancia de Hamming y capacidad de un código ---------------------------------------------

def distancia(a: str, b: str) -> Resultado:
    x, y = "".join(map(str, bits_de(a))), "".join(map(str, bits_de(b)))
    if len(x) != len(y):
        raise error(_m("cod.e.misma_long"))
    d = sum(p != q for p, q in zip(x, y))
    res = Resultado(_m("cod.titulo.distancia", x=x, y=y), str(d),
                    [_m("cod.distancia.posiciones",
                        lista=str([i for i in range(len(x)) if x[i] != y[i]]))])
    res.datos["distancia"] = d
    return verificar(res, d == (int(x, 2) ^ int(y, 2)).bit_count(), _m("cod.metodo.distancia"))


def codigo(palabras: list[str]) -> Resultado:
    """Distancia mínima, errores que detecta (d − 1) y que corrige ⌊(d − 1)/2⌋, y las palabras
    recibidas con un error simple que no se pueden corregir (equidistantes de dos)."""
    ps = [_Compuesto(map(str, bits_de(p, _m("cod.que.palabra"))), "") for p in palabras]
    if len(ps) < 2 or len({len(p) for p in ps}) != 1:
        raise error(_m("cod.e.dos_palabras"))
    if len(set(ps)) != len(ps):
        raise error(_m("cod.e.repetidas"))
    n = len(ps[0])
    pares = [(a, b, sum(x != y for x, y in zip(a, b))) for i, a in enumerate(ps) for b in ps[i + 1:]]
    dmin = min(d for _, _, d in pares)
    detecta, corrige = dmin - 1, (dmin - 1) // 2
    res = Resultado(_m("cod.titulo.codigo", np=len(ps), n=n),
                    _m("cod.valor.codigo", dmin=dmin, detecta=detecta, corrige=corrige))
    res.pasos += [f"d({a}, {b}) = {d}" for a, b, d in pares]
    res.pasos.append(_m("cod.codigo.capacidad", detecta=detecta, corrige=corrige))
    ambiguas = []
    if n <= 16:
        for c in ps:
            for k in range(n):
                w = c[:k] + ("1" if c[k] == "0" else "0") + c[k + 1:]
                cerca = [p for p in ps if sum(x != y for x, y in zip(w, p)) <= 1]
                if len(cerca) > 1 and w not in ambiguas:
                    ambiguas.append(w)
    # Lineal (binario) ⇔ cerrado para ⊕: con a ⊕ a = 0 incluye la palabra nula.
    conjunto = set(ps)
    testigo = next(((a, b) for i, a in enumerate(ps) for b in ps[i:]
                    if format(int(a, 2) ^ int(b, 2), f"0{n}b") not in conjunto), None)
    lineal = testigo is None
    if lineal:
        res.pasos.append(_m("cod.codigo.lineal"))
    else:
        a, b = testigo
        res.pasos.append(_m("cod.codigo.no_lineal", a=a, b=b,
                            c=format(int(a, 2) ^ int(b, 2), f"0{n}b")))
    res.datos.update(dmin=dmin, detecta=detecta, corrige=corrige, ambiguas=sorted(ambiguas),
                     lineal=lineal, testigo_no_lineal=testigo)
    if ambiguas:
        res.pasos.append(_m("cod.codigo.ambiguas", lista=", ".join(sorted(ambiguas))))
    alt = min((int(a, 2) ^ int(b, 2)).bit_count() for i, a in enumerate(ps) for b in ps[i + 1:])
    ok_lineal = (all((int(a, 2) ^ int(b, 2)) in {int(p, 2) for p in ps} for a in ps for b in ps)
                 == lineal)
    return verificar(res, alt == dmin and (corrige >= 1) == (not ambiguas or n > 16) and ok_lineal,
                     _m("cod.metodo.codigo"))


# -- Hamming ----------------------------------------------------------------------------------

def _es_pot2(i: int) -> bool:
    return i & (i - 1) == 0


def hamming_codificar(datos: str, extendido: bool = False) -> Resultado:
    d = bits_de(datos)
    k = len(d)
    r = 0
    while (1 << r) < k + r + 1:
        r += 1
    n = k + r
    palabra = [0] * (n + 1)                     # índice 0: global (SECDED)
    it = iter(d)
    posiciones_datos = [i for i in range(1, n + 1) if not _es_pot2(i)]
    for i in posiciones_datos:
        palabra[i] = next(it)
    res = Resultado(_m("cod.titulo.hamming_secded" if extendido else "cod.titulo.hamming",
                       k=k, n=n), "")
    res.pasos.append(_m("cod.hamming.posiciones", r=r, par=_campo([1 << j for j in range(r)]),
                        datos=_campo(posiciones_datos)))
    for j in range(r):
        p = 1 << j
        cubre = [i for i in range(1, n + 1) if i & p and i != p]
        palabra[p] = sum(palabra[i] for i in cubre) % 2
        res.pasos.append(_m("cod.hamming.p", p=p, cubre=_campo(cubre), v=palabra[p]))
    if extendido:
        palabra[0] = sum(palabra[1:]) % 2
        res.pasos.append(_m("cod.hamming.p0", v=palabra[0]))
    cuerpo = palabra if extendido else palabra[1:]
    res.valor = "".join(map(str, cuerpo))
    res.datos.update(palabra=res.valor, n=n, k=k, r=r, extendido=extendido)
    sin = hamming_decodificar(res.valor, extendido)
    return verificar(res, sin.datos["sindrome"] == 0 and sin.datos["datos"] == "".join(map(str, d)),
                     _m("cod.metodo.hamming_cod"))


def hamming_decodificar(palabra: str, extendido: bool = False) -> Resultado:
    from academic_core.domain.circuits.mathlab.codigos import sindrome as sind_mathlab
    w = bits_de(palabra)
    if extendido:
        g, w1 = w[0], [0] + w[1:]
    else:
        g, w1 = None, [0] + w
    n = len(w1) - 1
    r = 0
    while (1 << r) <= n:
        r += 1
    s = 0
    res = Resultado(_m("cod.titulo.hamming_dec_secded" if extendido else "cod.titulo.hamming_dec",
                       w="".join(map(str, w))), "")
    for j in range(r):
        p = 1 << j
        par = sum(w1[i] for i in range(1, n + 1) if i & p) % 2
        s |= par << j
        res.pasos.append(_m("cod.hamming.comprobacion", p=p, estado=_m("cod.falla" if par else "cod.bien")))
    res.pasos.append(_m("cod.hamming.sindrome", bits=a_bits(s, r), s=s))
    corregida = list(w1)
    estado = ""
    if extendido:
        global_mal = (sum(w1[1:]) + g) % 2 == 1
        res.pasos.append(_m("cod.paridad_global", estado=_m("cod.falla" if global_mal else "cod.bien")))
        if s == 0 and not global_mal:
            estado = _m("cod.sin_errores")
        elif global_mal and s == 0:
            estado = _m("cod.hamming.global_corregido")
            g ^= 1
        elif global_mal:
            if s > n:
                estado = _m("cod.hamming.fuera")
            else:
                corregida[s] ^= 1
                estado = _m("cod.hamming.simple", s=s)
        else:
            estado = _m("cod.hamming.doble")
    else:
        if s == 0:
            estado = _m("cod.sin_errores")
        elif s <= n:
            corregida[s] ^= 1
            estado = _m("cod.hamming.posicion", s=s)
        else:
            estado = _m("cod.hamming.fuera")
    datos = "".join(str(corregida[i]) for i in range(1, n + 1) if not _es_pot2(i))
    res.valor = estado
    res.datos.update(sindrome=s, estado=estado, datos=datos,
                     corregida=("" if g is None else str(g)) + "".join(map(str, corregida[1:])))
    # segundo camino: síndrome con la matriz H (columnas = posición en binario) de mathlab
    H = [[(i >> j) & 1 for i in range(1, n + 1)] for j in range(r)]
    try:
        ref = sind_mathlab(H, w1[1:])
        s_ref = sum(b << j for j, b in enumerate(ref["sindrome"]))
    except AcademicCoreError:                       # mathlab avisa de «más errores»
        s_ref = s if s > n else -1
    return verificar(res, s_ref == s, _m("cod.metodo.hamming_dec"))


def posicion_por_fallos(fallan: list[int], r) -> Resultado:
    """Con un error simple, qué índice delatan los bits de paridad que fallan
    (p0, p1, … numerados como en 6.004: pᵢ cubre los índices con el bit i a 1)."""
    r = entero(r, _m("cod.que.r"), 1, 16)
    e = 0
    for i in fallan:
        i = entero(i, _m("cod.que.pi"), 0, r - 1)
        e |= 1 << i
    res = Resultado(_m("cod.titulo.fallos", lista=_campo([f"p{i}" for i in sorted(fallan)])), str(e),
                    [_m("cod.fallos.indice", r=r - 1, bits=a_bits(e, r), e=e)])
    cubre = {i for i in range(1, 1 << r) if all(((i >> j) & 1) == (j in fallan) for j in range(r))}
    return verificar(res, cubre == {e} if e else not fallan,
                     _m("cod.metodo.fallos"))


# -- CRC --------------------------------------------------------------------------------------

#: parámetros del catálogo de CRC (Williams/Rocksoft): width, poly, init, refin, refout, xorout
CRC_PRESETS = {
    "CRC-8": (8, 0x07, 0x00, False, False, 0x00),
    "CRC-16/ARC": (16, 0x8005, 0x0000, True, True, 0x0000),
    "CRC-16/CCITT-FALSE": (16, 0x1021, 0xFFFF, False, False, 0x0000),
    "CRC-32": (32, 0x04C11DB7, 0xFFFFFFFF, True, True, 0xFFFFFFFF),
}


def _refleja(v: int, n: int) -> int:
    return int(format(v, f"0{n}b")[::-1], 2)


def _bits_mensaje(mensaje: str, formato: str, refin: bool) -> list[int]:
    if formato == "bits":
        if refin:
            raise error(_m("cod.e.reflexion"))
        return bits_de(mensaje, _m("cod.que.mensaje"))
    if formato == "hex":
        s = str(mensaje).replace(" ", "")
        try:
            data = bytes.fromhex(s)
        except ValueError:
            raise error(_m("cod.e.hex")) from None
    elif formato == "texto":
        data = str(mensaje).encode("utf-8")
    else:
        raise error(_m("cod.e.formato"))
    out = []
    for byte in data:
        bs = format(byte, "08b")
        out += [int(c) for c in (bs[::-1] if refin else bs)]
    return out


def crc(mensaje: str, formato: str = "bits", width=8, poly=0x07, init=0, refin=False,
        refout=False, xorout=0, preset: str | None = None) -> Resultado:
    if preset:
        if preset not in CRC_PRESETS:
            raise error(_m("cod.e.crc", preset=_campo(preset), lista=", ".join(CRC_PRESETS)))
        width, poly, init, refin, refout, xorout = CRC_PRESETS[preset]
    w = entero(width, _m("cod.que.anchura"), 1, 64)
    poly, init, xorout = (entero(x, _m(que), 0, (1 << w) - 1) for x, que in
                          ((poly, "cod.que.polinomio"), (init, "cod.que.inicial"),
                           (xorout, "cod.que.xor")))
    bits = _bits_mensaje(mensaje, formato, refin)
    mask = (1 << w) - 1
    res = Resultado(_m("cod.titulo.crc_preset", w=w, poly=f"{poly:X}", preset=preset) if preset
                    else _m("cod.titulo.crc", w=w, poly=f"{poly:X}"), "")
    res.pasos.append(_m("cod.crc.generador", w=w, g=a_bits(poly, w), init=a_bits(init, w)))
    reg = init
    for i, b in enumerate(bits):                    # LFSR: entra un bit por ciclo
        realim = ((reg >> (w - 1)) & 1) ^ b
        reg = ((reg << 1) & mask) ^ (poly if realim else 0)
        if len(bits) <= 64:
            res.pasos.append(_m("cod.crc.ciclo", i=i + 1, b=b, r=realim, reg=a_bits(reg, w)))
    if len(bits) > 64:
        res.pasos.append(_m("cod.crc.omitidos", n=len(bits)))
    out = _refleja(reg, w) if refout else reg
    out ^= xorout
    res.pasos.append(_m("cod.crc.final", reg=a_bits(reg, w),
                        refl=_m("cod.crc.reflejado") if refout else "",
                        xor=f", XOR 0x{xorout:X}" if xorout else "",
                        out=f"{out:0{(w + 3) // 4}X}"))
    res.valor = f"0x{out:0{(w + 3) // 4}X} ({a_bits(out, w)})"
    res.datos.update(crc=out, bits=a_bits(out, w))
    if formato == "bits" and not refout and not xorout:
        res.datos["trama"] = "".join(map(str, bits)) + a_bits(out, w)
        res.pasos.append(_m("cod.crc.trama", t=res.datos["trama"]))
    # segundo camino: división larga mod 2 del mensaje aumentado con el inicial aplicado
    aum = bits + [0] * w
    for j in range(w):
        aum[j] ^= (init >> (w - 1 - j)) & 1
    gen = [1] + [(poly >> (w - 1 - j)) & 1 for j in range(w)]
    for i in range(len(bits)):
        if aum[i]:
            for j in range(w + 1):
                aum[i + j] ^= gen[j]
    resto = int("".join(map(str, aum[len(bits):])), 2)
    alt = (_refleja(resto, w) if refout else resto) ^ xorout
    ok = alt == out
    if init == 0 and poly & 1 and formato == "bits" and len(bits) >= 1:
        from academic_core.domain.circuits.mathlab.codigos import crc as crc_mathlab
        ref = crc_mathlab(bits, gen)["crc"]
        ok = ok and int("".join(map(str, ref)), 2) ^ xorout == out
    return verificar(res, ok, _m("cod.metodo.crc"))


def division_mod2(dividendo: str, divisor: str) -> Resultado:
    """División larga de polinomios sobre GF(2) (bits, de mayor a menor grado), sin añadir
    ceros: es la comprobación de una trama recibida (resto 0 ⇔ múltiplo del generador) y,
    con los ceros añadidos a mano, el cálculo del CRC tal como se hace en papel."""
    a = bits_de(dividendo, _m("cod.que.dividendo"))
    g = bits_de(divisor, _m("cod.que.divisor"))
    while g and g[0] == 0:
        g = g[1:]
    if not g:
        raise error(_m("cod.e.divisor_cero"))
    gr = len(g) - 1
    if len(a) < len(g):
        raise error(_m("cod.e.dividendo_corto"))
    res = Resultado(_m("cod.titulo.mod2", a="".join(map(str, a)), g="".join(map(str, g))), "")
    r = list(a)
    cociente = []
    for i in range(len(a) - gr):
        q = r[i]
        cociente.append(q)
        if q:
            for j in range(gr + 1):
                r[i + j] ^= g[j]
            res.pasos.append(_m("cod.mod2.uno", i=i, r="".join(map(str, r[i:i + gr + 1]))))
        else:
            res.pasos.append(_m("cod.mod2.cero", i=i))
    resto = "".join(map(str, r[len(a) - gr:])) if gr else ""
    coc = "".join(map(str, cociente))
    res.valor = _m("cod.valor.mod2", q=coc, r=resto or "0")
    res.datos.update(cociente=coc, resto=resto, multiplo=not any(r))
    # segundo camino: cociente · divisor ⊕ resto = dividendo (producto sin acarreo)
    def num(bs):
        return int(bs, 2) if bs else 0
    prod = 0
    q, gv = num(coc), num("".join(map(str, g)))
    k = 0
    while q >> k:
        if (q >> k) & 1:
            prod ^= gv << k
        k += 1
    return verificar(res, prod ^ num(resto) == num("".join(map(str, a))) and len(resto) == gr,
                     _m("cod.metodo.mod2"))


def checksum(palabras_hex: str) -> Resultado:
    """Checksum de Internet de 16 bits (suma en complemento a 1), de ``mathlab.codigos``."""
    from academic_core.domain.circuits.mathlab.codigos import checksum16
    try:
        ps = [int(x, 16) for x in str(palabras_hex).replace(",", " ").split()]
    except ValueError:
        raise error(_m("cod.e.hex16")) from None
    if not ps or any(not 0 <= p <= 0xFFFF for p in ps):
        raise error(_m("cod.e.rango16"))
    s = 0
    res = Resultado(_m("cod.titulo.checksum"), "")
    for p in ps:
        s += p
        s2 = (s & 0xFFFF) + (s >> 16)
        res.pasos.append(_m("cod.checksum.suma", p=f"{p:04X}", s=f"{s:05X}", s2=f"{s2:04X}"))
        s = s2
    chk = (~s) & 0xFFFF
    res.pasos.append(_m("cod.checksum.c1", c=f"{chk:04X}"))
    res.valor = f"0x{chk:04X}"
    res.datos["checksum"] = chk
    return verificar(res, checksum16(ps)["checksum"] == chk, _m("cod.metodo.checksum"))


__all__ = [
    "CODIGOS_BCD",
    "CRC_PRESETS",
    "bcd",
    "bin_a_gray",
    "checksum",
    "codigo",
    "crc",
    "distancia",
    "division_mod2",
    "gray_a_bin",
    "hamming_codificar",
    "hamming_decodificar",
    "lista_gray",
    "paridad",
    "paridad_2d",
    "posicion_por_fallos",
    "suma_bcd",
]
