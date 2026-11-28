# SPDX-License-Identifier: MIT
"""CI-15 §18.2: importar `.raw` de ngspice (ASCII y binario), como **lectura de datos**.

Formato (ngspice 42, contrastado con ficheros que escribe ngspice, ver la prueba): cabecera de
texto `Title/Date/Plotname/Flags/No. Variables/No. Points/Variables:` y, tras `Values:`
(ASCII) o `Binary:` (binario), los puntos. En binario cada valor es un `float64`
little-endian (dos si `Flags: complex`); en ASCII cada punto es `índice<TAB>valor` y las
siguientes variables, una por línea; un complejo es `re,im`. Un mismo fichero puede traer
**varios** gráficos seguidos (`write … allplots`).

Los valores de `float64` se pasan a `Decimal` con su representación más corta que vuelve al
mismo `float64` (`repr`); los de texto, tal cual.

**LTspice** (2026-11-28; antes se rechazaba): cabecera en UTF-16LE y, tras `Binary:`, en
`Flags: real` la primera variable (tiempo, frecuencia o el barrido) en `float64` y las demás en
`float32`; con `double`, todas en `float64`; en `complex`, todas en `complex128`. El tiempo lleva
el **signo como marca** de LTspice: se toma su valor absoluto. Un `float32` se pasa a `Decimal`
con su representación más corta que vuelve al mismo `float32`. Con `stepped` los pasos van
seguidos en un gráfico y se separan donde el barrido vuelve a empezar (en el punto de trabajo,
un punto por paso). Si tras los «No. Points» declarados sobran registros enteros (visto en un
barrido DC con `.step`: uno de más, todo ceros) se ignoran **con aviso**; si faltan datos o
sobra un trozo de registro, falla cerrado. Contrastado con nueve `.raw` binarios escritos por LTspice (transitorio,
AC, punto de trabajo, barrido DC y ruido, con y sin `.step`). Sin `fastaccess` (se rehúsa).
ASCII de LTspice: se lee como el de ngspice tras decodificar, **sin** contraste con un fichero
real.

Fallar cerrado: más de `MAX_VARIABLES` variables, más de `MAX_VALORES` números, cabecera
incoherente, datos que no llegan (fichero truncado), números no finitos, bytes de sobra
dentro de un gráfico y todo lo que supere `MAX_CIRCUIT_FILE_BYTES`.

Límites: solo `Flags: real|complex` (sin `padded` con significado especial); no se interpreta
la unidad más allá del tipo que da ngspice; los nombres de variable se conservan tal cual.
"""

from __future__ import annotations

import math
import struct
from dataclasses import dataclass
from decimal import Decimal

from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from academic_core.domain.circuits.circuits.formato import MAX_CIRCUIT_FILE_BYTES
from academic_core.domain.circuits.math import DecimalComplex
from academic_core.errors import limite_superado

MAX_VARIABLES = 2000
MAX_PUNTOS = 2_000_000
MAX_VALORES = 4_000_000
MAX_GRAFICOS = 64


@dataclass(frozen=True)
class GraficoRaw:
    """Un gráfico del `.raw`: sus variables y sus columnas (una tupla por variable)."""

    titulo: str
    nombre: str                    # «Plotname»: «Transient Analysis», «AC Analysis»…
    complejo: bool
    variables: tuple               # ((nombre, tipo), …)
    columnas: tuple                # una tupla de Decimal/DecimalComplex por variable
    origen: str = "ngspice"        # ngspice | ltspice
    avisos: tuple = ()

    @property
    def puntos(self) -> int:
        return len(self.columnas[0]) if self.columnas else 0

    def serie(self, nombre: str) -> tuple:
        for (n, _), col in zip(self.variables, self.columnas):
            if n.lower() == nombre.lower():
                return col
        raise EntradaInvalida(f"el gráfico no tiene la variable {nombre[:30]!r}")

    def curvas(self) -> dict:
        """`{variable: [(x, y)]}` con la primera variable como x (las complejas, por su módulo)."""
        x = self.columnas[0]
        xs = [c.re if isinstance(c, DecimalComplex) else c for c in x]
        out = {}
        for (n, _), col in list(zip(self.variables, self.columnas))[1:]:
            ys = [c.modulus() if isinstance(c, DecimalComplex) else c for c in col]
            out[n] = list(zip(xs, ys))
        return out


def _num(tok: str) -> Decimal:
    try:
        d = Decimal(tok.strip())
    except Exception:  # noqa: BLE001
        raise EntradaInvalida(f".raw: «{tok.strip()[:20]}» no es un número") from None
    if not d.is_finite():
        raise EntradaInvalida(".raw: valor no finito")
    if d != 0 and abs(d.adjusted()) > 400:          # más allá del rango de un float64
        raise EntradaInvalida(".raw: valor fuera de rango")
    return d


def _dec_f64(x: float) -> Decimal:
    if not math.isfinite(x):
        raise EntradaInvalida(".raw: valor no finito")
    return Decimal(repr(x))


def _cabecera(bloque: bytes, pos: int) -> tuple:
    """Lee líneas de cabecera desde ``pos``; devuelve (campos, vars, modo, pos_datos)."""
    campos: dict = {}
    variables: list = []
    en_vars = False
    while True:
        fin = bloque.find(b"\n", pos)
        if fin < 0:
            raise EntradaInvalida(".raw: cabecera sin terminar")
        linea = bloque[pos:fin].decode("utf-8", "replace").rstrip("\r")
        pos = fin + 1
        if not linea.strip():
            if en_vars:
                continue
            continue
        if linea.startswith(("Values:", "Binary:")):
            return campos, variables, linea.split(":")[0], pos
        if en_vars:
            partes = linea.split()
            if len(partes) < 3 or not partes[0].isdigit():
                raise EntradaInvalida(".raw: línea de variable mal formada")
            if int(partes[0]) != len(variables):
                raise EntradaInvalida(".raw: las variables no van numeradas en orden")
            variables.append((partes[1], partes[2]))
            if len(variables) > MAX_VARIABLES:
                raise EntradaInvalida(f".raw: más de {MAX_VARIABLES} variables")
            continue
        clave, _, valor = linea.partition(":")
        if linea.startswith("Variables:"):
            en_vars = True
            continue
        campos[clave.strip()] = valor.strip()
        if len(campos) > 32:
            raise limite_superado(EntradaInvalida(".raw: cabecera demasiado larga (más de 32 campos)"))


def lee_raw(contenido) -> tuple:
    """Los gráficos de un `.raw` de ngspice o de LTspice (bytes o texto): una tupla de `GraficoRaw`."""
    if isinstance(contenido, str):
        contenido = contenido.encode("utf-8")
    if not isinstance(contenido, (bytes, bytearray)):
        raise EntradaInvalida(".raw: el contenido tiene que ser bytes o texto")
    datos = bytes(contenido)
    if len(datos) > MAX_CIRCUIT_FILE_BYTES:
        raise limite_superado(EntradaInvalida(f".raw: el fichero supera {MAX_CIRCUIT_FILE_BYTES} bytes"))
    if datos[:2] in (b"\xff\xfe", b"\xfe\xff") or datos[:1] == b"T" and datos[1:2] == b"\x00":
        return lee_raw_ltspice(datos)
    if not datos.lstrip().startswith(b"Title:"):
        raise EntradaInvalida(".raw: no empieza por «Title:»; no es un .raw de ngspice")
    graficos, pos = [], 0
    while pos < len(datos) and datos[pos:].strip():
        if len(graficos) >= MAX_GRAFICOS:
            raise EntradaInvalida(f".raw: más de {MAX_GRAFICOS} gráficos")
        campos, variables, modo, pos = _cabecera(datos, pos)
        try:
            nvars, npuntos = int(campos["No. Variables"]), int(campos["No. Points"])
        except (KeyError, ValueError):
            raise EntradaInvalida(".raw: faltan «No. Variables» o «No. Points»") from None
        if nvars != len(variables) or nvars < 1:
            raise EntradaInvalida(".raw: «No. Variables» no casa con las variables listadas")
        if not 0 <= npuntos <= MAX_PUNTOS or nvars * npuntos > MAX_VALORES:
            raise EntradaInvalida(".raw: demasiados valores")
        flags = campos.get("Flags", "real").lower().split()
        if "complex" in flags and "real" in flags:
            raise EntradaInvalida(".raw: «Flags» incoherentes")
        if not ({"real", "complex"} & set(flags)):
            raise EntradaInvalida(".raw: «Flags» no dice real ni complex")
        complejo = "complex" in flags
        cols = [[] for _ in range(nvars)]
        if modo == "Binary":
            ancho = 16 if complejo else 8
            total = nvars * npuntos * ancho
            if pos + total > len(datos):
                raise EntradaInvalida(".raw: fichero truncado (faltan datos binarios)")
            bloque = memoryview(datos)[pos:pos + total]
            n_f = nvars * npuntos * (2 if complejo else 1)
            valores = struct.unpack(f"<{n_f}d", bloque)
            k = 0
            for _p in range(npuntos):
                for v in range(nvars):
                    if complejo:
                        cols[v].append(DecimalComplex(_dec_f64(valores[k]), _dec_f64(valores[k + 1])))
                        k += 2
                    else:
                        cols[v].append(_dec_f64(valores[k]))
                        k += 1
            pos += total
        else:
            fin = _fin_de_valores(datos, pos, npuntos, nvars)
            lineas = datos[pos:fin].decode("utf-8", "replace").splitlines()
            lineas = [l for l in lineas if l.strip()]
            if len(lineas) != nvars * npuntos:
                raise EntradaInvalida(".raw: el número de valores no casa con la cabecera")
            for i, linea in enumerate(lineas):
                p, v = divmod(i, nvars)
                partes = linea.split()
                if v == 0:
                    if len(partes) != 2 or partes[0] != str(p):
                        raise EntradaInvalida(".raw: índice de punto incorrecto")
                    texto = partes[1]
                else:
                    if len(partes) != 1:
                        raise EntradaInvalida(".raw: línea de valor mal formada")
                    texto = partes[0]
                if complejo:
                    re_, _, im = texto.partition(",")
                    if not im:
                        raise EntradaInvalida(".raw: falta la parte imaginaria")
                    cols[v].append(DecimalComplex(_num(re_), _num(im)))
                else:
                    cols[v].append(_num(texto))
            pos = fin
        graficos.append(GraficoRaw(campos.get("Title", ""), campos.get("Plotname", ""), complejo,
                                   tuple(variables), tuple(tuple(c) for c in cols)))
    if not graficos:
        raise EntradaInvalida(".raw: no hay ningún gráfico")
    return tuple(graficos)


# -- LTspice -----------------------------------------------------------------------------------

def _dec_f32(b: bytes) -> Decimal:
    """El `float32` de 4 bytes como el `Decimal` más corto que vuelve a esos mismos bytes."""
    (x,) = struct.unpack("<f", b)
    if not math.isfinite(x):
        raise EntradaInvalida(".raw: valor no finito")
    for p in range(1, 10):
        t = f"{x:.{p}g}"
        if struct.pack("<f", float(t)) == b:
            return Decimal(t)
    return Decimal(repr(x))       # inalcanzable: 9 cifras bastan para un float32


def _cabecera_ltspice(texto: str) -> tuple:
    campos, variables, en_vars = {}, [], False
    for linea in texto.splitlines():
        if not linea.strip():
            continue
        if en_vars:
            partes = linea.split()
            if len(partes) < 3 or not partes[0].isdigit() or int(partes[0]) != len(variables):
                raise EntradaInvalida(".raw (LTspice): línea de variable mal formada")
            variables.append((partes[1], partes[2]))
            if len(variables) > MAX_VARIABLES:
                raise EntradaInvalida(f".raw: más de {MAX_VARIABLES} variables")
            continue
        if linea.startswith("Variables:"):
            en_vars = True
            continue
        clave, _, valor = linea.partition(":")
        campos[clave.strip()] = valor.strip()
        if len(campos) > 32:
            raise limite_superado(EntradaInvalida(".raw: cabecera demasiado larga (más de 32 campos)"))
    return campos, variables


def _pasos(columnas: list, flags: set, nombre_plot: str) -> list:
    """Índices de inicio de cada paso de un gráfico ``stepped``."""
    n = len(columnas[0]) if columnas else 0
    if n == 0:
        return [0]
    if "forward" not in flags or nombre_plot.lower().startswith("operating point"):
        return list(range(n))          # punto de trabajo: un punto por paso
    eje = [c.re if isinstance(c, DecimalComplex) else c for c in columnas[0]]
    inicios = [0]
    for k in range(1, n):
        if eje[k] < eje[k - 1] or (eje[k] == eje[0] and eje[k] == eje[k - 1]):
            inicios.append(k)
    return inicios


def lee_raw_ltspice(datos: bytes) -> tuple:
    """Los gráficos de un `.raw` de LTspice (binario o ASCII, cabecera UTF-16LE)."""
    if datos[:2] == b"\xff\xfe":
        datos = datos[2:]
    if datos[:2] == b"\xfe\xff":
        raise EntradaInvalida(".raw (LTspice): UTF-16 big-endian no soportado")
    marcas = {"Binary": "Binary:\n".encode("utf-16-le"), "Values": "Values:\n".encode("utf-16-le")}
    cortes = {k: datos.find(m) for k, m in marcas.items() if datos.find(m) >= 0}
    if not cortes:
        raise EntradaInvalida(".raw (LTspice): no hay «Binary:» ni «Values:»")
    modo = min(cortes, key=cortes.get)
    i = cortes[modo]
    if i % 2:
        raise EntradaInvalida(".raw (LTspice): cabecera UTF-16 desalineada")
    cab = datos[:i].decode("utf-16-le", "strict") if i else ""
    if not cab.lstrip().startswith("Title:"):
        raise EntradaInvalida(".raw (LTspice): no empieza por «Title:»")
    campos, variables = _cabecera_ltspice(cab)
    try:
        nvars, npuntos = int(campos["No. Variables"]), int(campos["No. Points"])
    except (KeyError, ValueError):
        raise EntradaInvalida(".raw: faltan «No. Variables» o «No. Points»") from None
    if nvars != len(variables) or nvars < 1:
        raise EntradaInvalida(".raw: «No. Variables» no casa con las variables listadas")
    if not 0 <= npuntos <= MAX_PUNTOS or nvars * npuntos > MAX_VALORES:
        raise EntradaInvalida(".raw: demasiados valores")
    flags = set(campos.get("Flags", "").lower().split())
    if "fastaccess" in flags:
        raise EntradaInvalida(".raw (LTspice): formato «fastaccess» (por columnas) no soportado")
    if ("complex" in flags) == ("real" in flags):
        raise EntradaInvalida(".raw: «Flags» no dice real ni complex (o dice los dos)")
    complejo = "complex" in flags
    es_tiempo = variables[0][1].lower() == "time"
    avisos = []
    cols: list = [[] for _ in range(nvars)]
    cuerpo = datos[i + len(marcas[modo]):]
    if modo == "Binary":
        if complejo:
            anchos = [16] * nvars
        elif "double" in flags:
            anchos = [8] * nvars
        else:
            anchos = [8] + [4] * (nvars - 1)
        ancho = sum(anchos)
        if len(cuerpo) < npuntos * ancho:
            raise EntradaInvalida(".raw: fichero truncado (faltan datos binarios)")
        if len(cuerpo) > npuntos * ancho:
            sobra = len(cuerpo) - npuntos * ancho
            if sobra % ancho:
                raise EntradaInvalida(".raw: bytes de sobra que no son un número entero de puntos")
            # visto en un barrido DC con .step de LTspice: un registro de más, todo ceros
            avisos.append(f"el fichero trae {sobra // ancho} punto(s) más de los {npuntos} declarados: "
                          "se ignoran")
        pos = 0
        for _p in range(npuntos):
            for v, w in enumerate(anchos):
                trozo = cuerpo[pos:pos + w]
                pos += w
                if w == 16:
                    re_, im = struct.unpack("<dd", trozo)
                    cols[v].append(DecimalComplex(_dec_f64(re_), _dec_f64(im)))
                elif w == 8:
                    x = struct.unpack("<d", trozo)[0]
                    cols[v].append(_dec_f64(abs(x) if v == 0 and es_tiempo else x))
                else:
                    cols[v].append(_dec_f32(trozo))
    else:
        texto = cuerpo.decode("utf-16-le", "replace") if b"\x00" in cuerpo[:64] else cuerpo.decode("utf-8", "replace")
        lineas = [l for l in texto.splitlines() if l.strip()]
        if len(lineas) != nvars * npuntos:
            raise EntradaInvalida(".raw: el número de valores no casa con la cabecera")
        for k, linea in enumerate(lineas):
            p, v = divmod(k, nvars)
            partes = linea.split()
            if v == 0:
                if len(partes) != 2 or partes[0] != str(p):
                    raise EntradaInvalida(".raw: índice de punto incorrecto")
                t = partes[1]
            else:
                if len(partes) != 1:
                    raise EntradaInvalida(".raw: línea de valor mal formada")
                t = partes[0]
            if complejo:
                re_, _, im = t.partition(",")
                if not im:
                    raise EntradaInvalida(".raw: falta la parte imaginaria")
                cols[v].append(DecimalComplex(_num(re_), _num(im)))
            else:
                x = _num(t)
                cols[v].append(abs(x) if v == 0 and es_tiempo else x)
    titulo, nombre = campos.get("Title", ""), campos.get("Plotname", "")
    if "stepped" not in flags:
        return (GraficoRaw(titulo, nombre, complejo, tuple(variables), tuple(tuple(c) for c in cols),
                           "ltspice", tuple(avisos)),)
    inicios = _pasos(cols, flags, nombre) + [npuntos]
    if len(inicios) - 1 > MAX_GRAFICOS:
        raise EntradaInvalida(f".raw: más de {MAX_GRAFICOS} pasos de .step")
    return tuple(GraficoRaw(titulo, f"{nombre} (paso {k + 1})", complejo, tuple(variables),
                            tuple(tuple(c[a:b]) for c in cols), "ltspice", tuple(avisos))
                 for k, (a, b) in enumerate(zip(inicios, inicios[1:])))


def _fin_de_valores(datos: bytes, pos: int, npuntos: int, nvars: int) -> int:
    """Donde acaban los valores ASCII del gráfico: el siguiente «Title:» o el final."""
    sig = datos.find(b"\nTitle:", pos)
    return len(datos) if sig < 0 else sig + 1


__all__ = ["GraficoRaw", "lee_raw", "lee_raw_ltspice", "MAX_VARIABLES", "MAX_VALORES"]
