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
from academic_core.errors import AcademicCoreError

# -- Gray -------------------------------------------------------------------------------------

def bin_a_gray(bits: str) -> Resultado:
    b = "".join(map(str, bits_de(bits)))
    g = b[0] + "".join(str(int(b[i - 1]) ^ int(b[i])) for i in range(1, len(b)))
    res = Resultado(f"{b} en Gray", g, [f"g{len(b) - 1} = b{len(b) - 1} = {b[0]}"])
    for i in range(1, len(b)):
        k = len(b) - 1 - i
        res.pasos.append(f"g{k} = b{k + 1} ⊕ b{k} = {b[i - 1]} ⊕ {b[i]} = {g[i]}")
    u = int(b, 2)
    return verificar(res, int(g, 2) == u ^ (u >> 1), "fórmula g = b ⊕ (b >> 1)")


def gray_a_bin(bits: str) -> Resultado:
    g = "".join(map(str, bits_de(bits)))
    b = g[0]
    res = Resultado(f"{g} (Gray) en binario", "", [f"b{len(g) - 1} = g{len(g) - 1} = {g[0]}"])
    for i in range(1, len(g)):
        b += str(int(b[-1]) ^ int(g[i]))
        k = len(g) - 1 - i
        res.pasos.append(f"b{k} = b{k + 1} ⊕ g{k} = {b[-2]} ⊕ {g[i]} = {b[-1]}")
    res.valor = b
    return verificar(res, bin_a_gray(b).valor == g, "volver a Gray da el código de partida")


def lista_gray(n) -> Resultado:
    n = entero(n, "el número de bits", 1, 12)
    lista = ["0", "1"]
    res = Resultado(f"Gray reflejado de {n} bits", "", ["1 bit: 0, 1"])
    for k in range(2, n + 1):
        lista = ["0" + x for x in lista] + ["1" + x for x in reversed(lista)]
        res.pasos.append(f"{k} bits: se copia la lista con 0 delante y la lista al revés con 1 "
                         "delante")
    res.valor = ", ".join(lista)
    res.datos["lista"] = lista
    ok = (len(set(lista)) == 2 ** n and
          all(sum(a != b for a, b in zip(lista[i], lista[(i + 1) % len(lista)])) == 1
              for i in range(len(lista))) and
          all(int(x, 2) == i ^ (i >> 1) for i, x in enumerate(lista)))
    return verificar(res, ok, "todas distintas, vecinas (también la última con la primera) a "
                     "distancia 1 y g = i ⊕ (i >> 1)")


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
    raise error(f"código BCD desconocido «{codigo}» ({', '.join(CODIGOS_BCD)})")


def bcd(numero, codigo: str = "8421") -> Resultado:
    s = str(numero).strip()
    if not s.isdigit():
        raise error("escribe un número decimal sin signo")
    grupos = [_cifra_bcd(int(c), codigo) for c in s]
    res = Resultado(f"{s} en BCD {codigo}", " ".join(grupos),
                    [f"{c} → {g}" for c, g in zip(s, grupos)])
    pesos = {"8421": (8, 4, 2, 1), "aiken": (2, 4, 2, 1), "2de5": (7, 4, 2, 1, 0)}
    if codigo in pesos:
        def valor(g):
            v = sum(p for p, bit in zip(pesos[codigo], g) if bit == "1")
            return 0 if (codigo == "2de5" and v == 11) else v
        ok = all(valor(g) == int(c) for c, g in zip(s, grupos))
        if codigo == "2de5":
            ok = ok and all(g.count("1") == 2 for g in grupos)
        return verificar(res, ok, "suma de los pesos de cada grupo")
    return verificar(res, all(int(g, 2) - 3 == int(c) for c, g in zip(s, grupos)),
                     "cada grupo menos 3 es la cifra")


def suma_bcd(a, b) -> Resultado:
    sa, sb = str(a).strip(), str(b).strip()
    if not (sa.isdigit() and sb.isdigit()):
        raise error("escribe dos números decimales sin signo")
    n = max(len(sa), len(sb))
    sa, sb = sa.zfill(n), sb.zfill(n)
    res = Resultado(f"{sa} + {sb} en BCD 8421", "")
    c, cifras = 0, []
    for i in range(n - 1, -1, -1):
        x, y = int(sa[i]), int(sb[i])
        s = x + y + c
        txt = f"{a_bits(x, 4)} + {a_bits(y, 4)} + {c} = {a_bits(s, 5)}"
        if s > 9:
            corr = s + 6
            txt += f" > 1001 → +0110 (corrección +6) = {a_bits(corr, 5)}"
            d, c = corr & 0xF, 1
        else:
            d, c = s, 0
        res.pasos.append(f"cifra {n - 1 - i}: {txt} → {a_bits(d, 4)}, acarreo {c}")
        cifras.append(d)
    if c:
        cifras.append(1)
    cifras.reverse()
    res.valor = " ".join(a_bits(d, 4) for d in cifras) + f" = {''.join(map(str, cifras))}"
    res.datos["valor"] = int("".join(map(str, cifras)))
    return verificar(res, res.datos["valor"] == int(sa) + int(sb), "suma entera")


# -- paridad ----------------------------------------------------------------------------------

def paridad(bits: str, impar: bool = False) -> Resultado:
    """Bit de paridad (par o impar) y comprobación de una palabra que ya lo lleva."""
    from academic_core.domain.circuits.mathlab.codigos import paridad as par_mathlab
    b = bits_de(bits)
    unos = sum(b)
    p = (unos + (1 if impar else 0)) % 2
    tipo = "impar" if impar else "par"
    res = Resultado(f"paridad {tipo} de {''.join(map(str, b))}", str(p),
                    [f"{unos} unos; para que el total sea {tipo}, p = {p}"])
    res.datos.update(paridad=p, palabra="".join(map(str, b)) + str(p),
                     comprueba=(unos % 2 == (1 if impar else 0)))
    res.pasos.append("como palabra ya protegida: "
                     + ("correcta" if res.datos["comprueba"] else "error detectable (número "
                        "impar de bits cambiados)"))
    ref = par_mathlab(b)["paridad"]
    return verificar(res, p == (ref ^ 1 if impar else ref), "mathlab.codigos.paridad (par)")


def paridad_2d(filas: list[str], impar: bool = False) -> Resultado:
    """Bloque con paridad por filas y columnas (la última columna y la última fila son de
    paridad). Si la fila de paridad es tan larga como las demás, lleva además la esquina
    (paridad global). Localiza y corrige un error simple; con más, lo dice."""
    filas = ["".join(map(str, bits_de(f, "cada fila"))) for f in filas]
    if len(filas) < 2:
        raise error("hace falta al menos una fila de datos y la fila de paridad")
    datos = filas[:-1]
    m = len(datos[0])
    if m < 2 or any(len(f) != m for f in datos):
        raise error("todas las filas de datos tienen la misma longitud (datos + paridad)")
    ult = filas[-1]
    if len(ult) not in (m - 1, m):
        raise error(f"la fila de paridad tiene {m - 1} bits (o {m} con la esquina)")
    esquina = len(ult) == m
    obj = 1 if impar else 0
    malas_f = [i for i, f in enumerate(datos) if f.count("1") % 2 != obj]
    malas_c = [j for j in range(m - 1)
               if (sum(int(f[j]) for f in datos) + int(ult[j])) % 2 != obj]
    total_ok = True
    if esquina:
        total_ok = (sum(f.count("1") for f in filas)) % 2 == obj
    res = Resultado("paridad por filas y columnas", "")
    res.pasos.append(f"filas con paridad incorrecta: {malas_f or 'ninguna'}")
    res.pasos.append(f"columnas con paridad incorrecta: {malas_c or 'ninguna'}")
    if esquina:
        res.pasos.append(f"paridad global: {'correcta' if total_ok else 'incorrecta'}")
    corr = [list(f) for f in filas]
    estado, pos = "", None
    if not malas_f and not malas_c and total_ok:
        estado = "sin errores"
    elif len(malas_f) == 1 and len(malas_c) == 1 and (not esquina or not total_ok):
        i, j = malas_f[0], malas_c[0]
        corr[i][j] = "1" if corr[i][j] == "0" else "0"
        estado, pos = f"error en el dato ({i}, {j}): corregido", ("dato", i, j)
    elif len(malas_f) == 1 and not malas_c and (not esquina or not total_ok):
        i = malas_f[0]
        corr[i][m - 1] = "1" if corr[i][m - 1] == "0" else "0"
        estado, pos = f"error en el bit de paridad de la fila {i}", ("fila", i)
    elif not malas_f and len(malas_c) == 1 and (not esquina or not total_ok):
        j = malas_c[0]
        corr[-1][j] = "1" if corr[-1][j] == "0" else "0"
        estado, pos = f"error en el bit de paridad de la columna {j}", ("columna", j)
    elif esquina and not malas_f and not malas_c and not total_ok:
        corr[-1][m - 1] = "1" if corr[-1][m - 1] == "0" else "0"
        estado, pos = "error en la esquina (paridad global)", ("esquina",)
    else:
        estado = "más de un error: se detecta pero no se puede corregir"
    corregido = ["".join(f) for f in corr]
    res.valor = estado
    res.datos.update(estado=estado, posicion=pos, corregido=corregido, esquina=esquina)
    res.pasos.append("bloque corregido: " + " / ".join(corregido))
    if pos is None and estado != "sin errores":
        return verificar(res, True, "no se corrige: comprobación de paridades")
    ok = not _malas(corregido, impar)
    return verificar(res, ok, "el bloque corregido cumple todas las paridades")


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
        raise error("las dos palabras tienen que tener la misma longitud")
    d = sum(p != q for p, q in zip(x, y))
    res = Resultado(f"distancia de Hamming entre {x} y {y}", str(d),
                    [f"difieren en las posiciones {[i for i in range(len(x)) if x[i] != y[i]]}"])
    res.datos["distancia"] = d
    return verificar(res, d == (int(x, 2) ^ int(y, 2)).bit_count(), "unos de a ⊕ b")


def codigo(palabras: list[str]) -> Resultado:
    """Distancia mínima, errores que detecta (d − 1) y que corrige ⌊(d − 1)/2⌋, y las palabras
    recibidas con un error simple que no se pueden corregir (equidistantes de dos)."""
    ps = ["".join(map(str, bits_de(p, "cada palabra"))) for p in palabras]
    if len(ps) < 2 or len({len(p) for p in ps}) != 1:
        raise error("hacen falta al menos dos palabras de la misma longitud")
    if len(set(ps)) != len(ps):
        raise error("hay palabras repetidas")
    n = len(ps[0])
    pares = [(a, b, sum(x != y for x, y in zip(a, b))) for i, a in enumerate(ps) for b in ps[i + 1:]]
    dmin = min(d for _, _, d in pares)
    detecta, corrige = dmin - 1, (dmin - 1) // 2
    res = Resultado(f"código de {len(ps)} palabras de {n} bits", f"distancia mínima {dmin}: detecta "
                    f"{detecta}, corrige {corrige}")
    res.pasos += [f"d({a}, {b}) = {d}" for a, b, d in pares]
    res.pasos.append(f"detecta d − 1 = {detecta}; corrige ⌊(d − 1)/2⌋ = {corrige}")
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
        res.pasos.append("lineal: la suma ⊕ de dos palabras cualesquiera es otra palabra")
    else:
        a, b = testigo
        res.pasos.append(f"no lineal: {a} ⊕ {b} = {format(int(a, 2) ^ int(b, 2), f'0{n}b')} "
                         "no es una palabra del código")
    res.datos.update(dmin=dmin, detecta=detecta, corrige=corrige, ambiguas=sorted(ambiguas),
                     lineal=lineal, testigo_no_lineal=testigo)
    if ambiguas:
        res.pasos.append("recibidas con un error que no se pueden corregir: " + ", ".join(sorted(ambiguas)))
    alt = min((int(a, 2) ^ int(b, 2)).bit_count() for i, a in enumerate(ps) for b in ps[i + 1:])
    ok_lineal = (all((int(a, 2) ^ int(b, 2)) in {int(p, 2) for p in ps} for a in ps for b in ps)
                 == lineal)
    return verificar(res, alt == dmin and (corrige >= 1) == (not ambiguas or n > 16) and ok_lineal,
                     "unos de a ⊕ b por pares; corrige 1 ⇔ ninguna palabra ambigua; "
                     "linealidad por enteros")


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
    res = Resultado(f"Hamming de {k} datos ({n},{k}){' SECDED' if extendido else ''}", "")
    res.pasos.append(f"r = {r} bits de paridad en las posiciones {[1 << j for j in range(r)]}; "
                     f"datos en {posiciones_datos}")
    for j in range(r):
        p = 1 << j
        cubre = [i for i in range(1, n + 1) if i & p and i != p]
        palabra[p] = sum(palabra[i] for i in cubre) % 2
        res.pasos.append(f"p{p} = paridad par de las posiciones {cubre} = {palabra[p]}")
    if extendido:
        palabra[0] = sum(palabra[1:]) % 2
        res.pasos.append(f"p0 (global) = paridad par de todo = {palabra[0]}")
    cuerpo = palabra if extendido else palabra[1:]
    res.valor = "".join(map(str, cuerpo))
    res.datos.update(palabra=res.valor, n=n, k=k, r=r, extendido=extendido)
    sin = hamming_decodificar(res.valor, extendido)
    return verificar(res, sin.datos["sindrome"] == 0 and sin.datos["datos"] == "".join(map(str, d)),
                     "la palabra tiene síndrome 0 y devuelve los datos")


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
    res = Resultado(f"decodificar {''.join(map(str, w))} (Hamming{' SECDED' if extendido else ''})", "")
    for j in range(r):
        p = 1 << j
        par = sum(w1[i] for i in range(1, n + 1) if i & p) % 2
        s |= par << j
        res.pasos.append(f"comprobación de p{p}: {'falla' if par else 'bien'}")
    res.pasos.append(f"síndrome = {a_bits(s, r)} = {s}")
    corregida = list(w1)
    estado = ""
    if extendido:
        global_mal = (sum(w1[1:]) + g) % 2 == 1
        res.pasos.append(f"paridad global: {'falla' if global_mal else 'bien'}")
        if s == 0 and not global_mal:
            estado = "sin errores"
        elif global_mal and s == 0:
            estado = "error en el bit de paridad global: corregido"
            g ^= 1
        elif global_mal:
            if s > n:
                estado = "síndrome fuera de la palabra: más de un error"
            else:
                corregida[s] ^= 1
                estado = f"error simple en la posición {s}: corregido"
        else:
            estado = "error doble detectado: no se puede corregir"
    else:
        if s == 0:
            estado = "sin errores"
        elif s <= n:
            corregida[s] ^= 1
            estado = f"error en la posición {s}: corregido (si fue un solo error)"
        else:
            estado = "síndrome fuera de la palabra: más de un error"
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
    return verificar(res, s_ref == s, "síndrome H·r de mathlab.codigos.sindrome")


def posicion_por_fallos(fallan: list[int], r) -> Resultado:
    """Con un error simple, qué índice delatan los bits de paridad que fallan
    (p0, p1, … numerados como en 6.004: pᵢ cubre los índices con el bit i a 1)."""
    r = entero(r, "el número de bits de paridad", 1, 16)
    e = 0
    for i in fallan:
        i = entero(i, "cada pᵢ", 0, r - 1)
        e |= 1 << i
    res = Resultado(f"fallan {[f'p{i}' for i in sorted(fallan)]}", str(e),
                    [f"eᵢ = 1 si falla pᵢ: e{r - 1}…e0 = {a_bits(e, r)} = {e}"])
    cubre = {i for i in range(1, 1 << r) if all(((i >> j) & 1) == (j in fallan) for j in range(r))}
    return verificar(res, cubre == {e} if e else not fallan,
                     "el único índice que está en esas comprobaciones y en ninguna otra")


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
            raise error("la reflexión de entrada se aplica por bytes: usa hex o texto")
        return bits_de(mensaje, "el mensaje")
    if formato == "hex":
        s = str(mensaje).replace(" ", "")
        try:
            data = bytes.fromhex(s)
        except ValueError:
            raise error("el mensaje en hex tiene un número par de cifras 0-9A-F") from None
    elif formato == "texto":
        data = str(mensaje).encode("utf-8")
    else:
        raise error("formato del mensaje: bits, hex o texto")
    out = []
    for byte in data:
        bs = format(byte, "08b")
        out += [int(c) for c in (bs[::-1] if refin else bs)]
    return out


def crc(mensaje: str, formato: str = "bits", width=8, poly=0x07, init=0, refin=False,
        refout=False, xorout=0, preset: str | None = None) -> Resultado:
    if preset:
        if preset not in CRC_PRESETS:
            raise error(f"CRC desconocido «{preset}» ({', '.join(CRC_PRESETS)})")
        width, poly, init, refin, refout, xorout = CRC_PRESETS[preset]
    w = entero(width, "la anchura", 1, 64)
    poly, init, xorout = (entero(x, que, 0, (1 << w) - 1) for x, que in
                          ((poly, "el polinomio"), (init, "el valor inicial"), (xorout, "el XOR final")))
    bits = _bits_mensaje(mensaje, formato, refin)
    mask = (1 << w) - 1
    res = Resultado(f"CRC-{w} (polinomio 0x{poly:X})" + (f" [{preset}]" if preset else ""), "")
    res.pasos.append(f"generador: x^{w} + … = 1{a_bits(poly, w)}; registro inicial {a_bits(init, w)}")
    reg = init
    for i, b in enumerate(bits):                    # LFSR: entra un bit por ciclo
        realim = ((reg >> (w - 1)) & 1) ^ b
        reg = ((reg << 1) & mask) ^ (poly if realim else 0)
        if len(bits) <= 64:
            res.pasos.append(f"ciclo {i + 1}: entra {b}, realimentación {realim} → {a_bits(reg, w)}")
    if len(bits) > 64:
        res.pasos.append(f"{len(bits)} ciclos (se omiten los intermedios)")
    out = _refleja(reg, w) if refout else reg
    out ^= xorout
    res.pasos.append(f"registro final {a_bits(reg, w)}" + (" reflejado" if refout else "")
                     + (f", XOR 0x{xorout:X}" if xorout else "") + f" → 0x{out:0{(w + 3) // 4}X}")
    res.valor = f"0x{out:0{(w + 3) // 4}X} ({a_bits(out, w)})"
    res.datos.update(crc=out, bits=a_bits(out, w))
    if formato == "bits" and not refout and not xorout:
        res.datos["trama"] = "".join(map(str, bits)) + a_bits(out, w)
        res.pasos.append(f"trama transmitida (mensaje y CRC): {res.datos['trama']}")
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
    return verificar(res, ok, "división larga mod 2 (y mathlab.codigos.crc sin valor inicial)")


def division_mod2(dividendo: str, divisor: str) -> Resultado:
    """División larga de polinomios sobre GF(2) (bits, de mayor a menor grado), sin añadir
    ceros: es la comprobación de una trama recibida (resto 0 ⇔ múltiplo del generador) y,
    con los ceros añadidos a mano, el cálculo del CRC tal como se hace en papel."""
    a = bits_de(dividendo, "el dividendo")
    g = bits_de(divisor, "el divisor")
    while g and g[0] == 0:
        g = g[1:]
    if not g:
        raise error("el divisor no puede ser 0")
    gr = len(g) - 1
    if len(a) < len(g):
        raise error("el dividendo debe tener al menos tantos bits como el divisor")
    res = Resultado(f"{''.join(map(str, a))} ÷ {''.join(map(str, g))} (mod 2)", "")
    r = list(a)
    cociente = []
    for i in range(len(a) - gr):
        q = r[i]
        cociente.append(q)
        if q:
            for j in range(gr + 1):
                r[i + j] ^= g[j]
            res.pasos.append(f"bit {i}: 1 → XOR con el divisor → {''.join(map(str, r[i:i + gr + 1]))}")
        else:
            res.pasos.append(f"bit {i}: 0 → se baja el siguiente bit")
    resto = "".join(map(str, r[len(a) - gr:])) if gr else ""
    coc = "".join(map(str, cociente))
    res.valor = f"cociente {coc}, resto {resto or '0'}"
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
                     "cociente · divisor ⊕ resto = dividendo (producto sin acarreo)")


def checksum(palabras_hex: str) -> Resultado:
    """Checksum de Internet de 16 bits (suma en complemento a 1), de ``mathlab.codigos``."""
    from academic_core.domain.circuits.mathlab.codigos import checksum16
    try:
        ps = [int(x, 16) for x in str(palabras_hex).replace(",", " ").split()]
    except ValueError:
        raise error("escribe palabras de 16 bits en hex separadas por espacios") from None
    if not ps or any(not 0 <= p <= 0xFFFF for p in ps):
        raise error("palabras de 16 bits (0000 a FFFF)")
    s = 0
    res = Resultado("checksum de 16 bits", "")
    for p in ps:
        s += p
        s2 = (s & 0xFFFF) + (s >> 16)
        res.pasos.append(f"+ {p:04X} → {s:05X} → con acarreo envolvente {s2:04X}")
        s = s2
    chk = (~s) & 0xFFFF
    res.pasos.append(f"complemento a 1: {chk:04X}")
    res.valor = f"0x{chk:04X}"
    res.datos["checksum"] = chk
    return verificar(res, checksum16(ps)["checksum"] == chk, "mathlab.codigos.checksum16")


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
