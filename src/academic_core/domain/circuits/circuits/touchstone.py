# SPDX-License-Identifier: MIT
"""CI-15 §18.2: Touchstone `.s1p`/`.s2p`/`.sNp` (leer y escribir), sin `eval` y con límites.

Qué hace
--------
* **Lee** Touchstone 1.0/1.1 (línea de opciones `# <unidad> <S|Y|Z|H|G> <RI|MA|DB> R <n>`;
  por defecto `GHZ S MA R 50`) y el subconjunto de 2.0 declarado abajo. Los números se
  leen en `Decimal` (texto exacto, sin pasar por `float`); `MA` y `DB` se pasan a
  parte real/imaginaria con las funciones decimales del paquete (50 cifras).
* **Escribe** v1 o v2 en `RI` (exacto: leer lo escrito devuelve los mismos `Decimal`),
  `MA` o `DB` (con 20 cifras: leer lo escrito devuelve el valor con error relativo
  < 1e-18, no idéntico).
* Orden de datos: 1 puerta `S11`; 2 puertas `S11 S21 S12 S22` (v1; en v2 lo manda
  `[Two-Port Data Order]`); ≥ 3 puertas por filas (`S11 S12 S13 …`), con a lo sumo cuatro
  pares por línea al escribir.

Subconjunto de 2.0
------------------
`[Version]`, `[Number of Ports]`, `[Two-Port Data Order]`, `[Number of Frequencies]`,
`[Number of Noise Frequencies]`, `[Reference]` (reales, una por puerta),
`[Matrix Format]` (`Full`, `Lower`, `Upper`: las dos últimas se reflejan a la matriz
completa suponiendo simetría), `[Network Data]`, `[Noise Data]`, `[End]`. `[Information]`
se salta; `[Mixed-Mode Order]` se **rechaza** con mensaje; cualquier otra palabra clave se
ignora con un aviso.

Fallar cerrado
--------------
Texto de más de `MAX_CIRCUIT_FILE_BYTES`, más de `MAX_PUERTOS` puertas o
`MAX_FRECUENCIAS` frecuencias, números no finitos (`nan`, `inf`), tokens que no son
números, filas incompletas, frecuencias que no crecen estrictamente, dB de una `S` nula
al escribir y puertas que no se pueden deducir (v1 sin extensión): `EntradaInvalida`
con un mensaje que no lleva rutas.

Límites (no verificados)
------------------------
* `Y`, `Z`, `H`, `G`: la especificación 2.0 (§«Option Line», «Differences») dice que en la
  v1.x están **normalizados** por `R` y en la v2 **no**. `RedTouchstone.normalizada` lo
  recuerda; al escribir en la otra versión los datos (y la `Rn` del ruido) se convierten
  (`cambia_normalizacion`), así que el significado no cambia. `a_parametros_s` los pasa a `S`
  (Z, Y de N puertas; H, G de 2) con `R` real por puerta. Oráculo: `scikit-rf`
  (`z2s`, `y2s`, `h2s`, `g2s`). No se ha contrastado con ficheros Y/Z/H/G reales de otras marcas.
* Los datos de ruido (2 puertas) se conservan **sin interpretar** (`f`, NFmin, Γopt, Rn/Z0
  como vienen) y se vuelven a escribir igual.
* Referencias complejas por puerta (v2 admite `[Reference]` real solamente) no existen.
* `MA`/`DB` ↔ `RI` se redondean a 50 (leer) y 20 (escribir) cifras significativas.
"""

from __future__ import annotations

from academic_core.errors import limite_superado

import dataclasses
import hashlib
import re
from dataclasses import dataclass
from decimal import Context, Decimal, ROUND_HALF_EVEN

from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from academic_core.domain.circuits.circuits.formato import MAX_CIRCUIT_FILE_BYTES
from academic_core.domain.circuits.math import DecimalComplex
from academic_core.domain.circuits.math.trig import (
    WORKING_PRECISION, decimal_atan2, decimal_cos, decimal_pi, decimal_sin,
)

MAX_PUERTOS = 16
MAX_FRECUENCIAS = 50_000
#: Tope de números de datos (N² · F · 2): acota la memoria de un fichero hostil.
MAX_VALORES = 4_000_000
MAX_TOKEN = 64

UNIDADES_F = {"HZ": Decimal(1), "KHZ": Decimal(1000), "MHZ": Decimal(10) ** 6,
              "GHZ": Decimal(10) ** 9}
FORMATOS = ("RI", "MA", "DB")
PARAMETROS = ("S", "Y", "Z", "H", "G")
_NUM = re.compile(r"^[+-]?(\d+\.?\d*|\.\d+)([eE][+-]?\d+)?$")
_EXT = re.compile(r"\.s(\d{1,2})p$", re.IGNORECASE)
_PRECISION_ESCRITURA = 20


def _ctx(extra: int = 0) -> Context:
    return Context(prec=WORKING_PRECISION + extra, rounding=ROUND_HALF_EVEN)


@dataclass(frozen=True)
class RedTouchstone:
    """Una red de N puertas con su parámetro a cada frecuencia."""

    puertos: int
    frecuencias: tuple                 # Hz, estrictamente crecientes
    matrices: tuple                    # [f][fila][columna] -> DecimalComplex
    z0: tuple                          # una R por puerta (Ω)
    parametro: str = "S"
    ruido: tuple = ()                  # filas de 5 Decimal, sin interpretar (solo 2 puertas)
    comentarios: tuple = ()
    avisos: tuple = ()
    #: ¿los datos Y/Z/H/G (y la Rn del ruido) vienen normalizados por R? v1.x: sí; v2: no.
    normalizada: bool = True

    def __post_init__(self) -> None:
        n = self.puertos
        if not 1 <= n <= MAX_PUERTOS:
            raise EntradaInvalida(f"Touchstone: de 1 a {MAX_PUERTOS} puertas, y son {n}")
        if self.parametro not in PARAMETROS:
            raise EntradaInvalida(f"Touchstone: parámetro {self.parametro!r}")
        if len(self.z0) != n:
            raise EntradaInvalida("Touchstone: hace falta una referencia por puerta")
        if not self.frecuencias or len(self.frecuencias) > MAX_FRECUENCIAS:
            raise EntradaInvalida(f"Touchstone: de 1 a {MAX_FRECUENCIAS} frecuencias")
        if len(self.matrices) != len(self.frecuencias):
            raise EntradaInvalida("Touchstone: una matriz por frecuencia")
        for a, b in zip(self.frecuencias, self.frecuencias[1:]):
            if not a < b:
                raise EntradaInvalida("Touchstone: las frecuencias tienen que crecer "
                                      "estrictamente")
        for m in self.matrices:
            if len(m) != n or any(len(fila) != n for fila in m):
                raise EntradaInvalida("Touchstone: matriz que no es N×N")
        if self.parametro in ("H", "G") and n != 2:
            raise EntradaInvalida("Touchstone: H y G solo existen con 2 puertas")

    def elemento(self, i: int, j: int) -> tuple:
        """La serie de `S_ij` (1-based): ``((f, valor), …)``."""
        return tuple((f, m[i - 1][j - 1]) for f, m in zip(self.frecuencias, self.matrices))

    def canonico(self) -> str:
        """Texto canónico (RI en Hz, v1 si todas las referencias son iguales)."""
        return escribe_touchstone(self, unidad="Hz", formato="RI",
                                  version=1 if len(set(self.z0)) == 1 else 2)

    def digest(self) -> str:
        return "sha256:" + hashlib.sha256(self.canonico().encode()).hexdigest()


# -- números ------------------------------------------------------------------------------
#: Un valor con más de 400 cifras de exponente no es un dato de ingeniería: se rechaza (con
#: exponentes de 17 cifras `Decimal` se desborda dentro de la trigonometría).
MAX_EXPONENTE = 400


def _numero(tok: str, donde: str) -> Decimal:
    if len(tok) > MAX_TOKEN or not _NUM.match(tok):
        raise EntradaInvalida(f"Touchstone: {donde}: «{tok[:20]}» no es un número")
    d = Decimal(tok)
    if d != 0 and abs(d.adjusted()) > MAX_EXPONENTE:
        raise EntradaInvalida(f"Touchstone: {donde}: «{tok[:20]}» fuera de rango")
    return d


def _a_complejo(a: Decimal, b: Decimal, formato: str) -> DecimalComplex:
    if formato == "RI":
        return DecimalComplex(a, b)
    ctx = _ctx()
    if formato == "DB":
        mag = ctx.power(Decimal(10), ctx.divide(a, Decimal(20)))
    else:
        mag = a
        if mag < 0:
            raise EntradaInvalida("Touchstone: módulo negativo en un par MA")
    if b == 0:
        return DecimalComplex(ctx.plus(mag), Decimal(0))
    rad = ctx.divide(ctx.multiply(b, decimal_pi(ctx)), Decimal(180))
    return DecimalComplex(ctx.multiply(mag, decimal_cos(rad, ctx)),
                          ctx.multiply(mag, decimal_sin(rad, ctx)))


def _cifras(x: Decimal, n: int = _PRECISION_ESCRITURA) -> Decimal:
    return Context(prec=n, rounding=ROUND_HALF_EVEN).plus(x)


def _fmt(x: Decimal) -> str:
    if x == 0:
        return "0"
    # `normalize()` redondea al contexto activo (28 cifras): sin este contexto un valor de
    # más cifras (p. ej. el resultado de leer un fichero MA) no se escribiría exacto.
    n = x.normalize(Context(prec=max(28, len(x.as_tuple().digits) + 1)))
    if -5 <= n.adjusted() <= 12:          # lectura cómoda («50», «0.25»); exacto igualmente
        return format(n, "f")
    return format(n, "E")


def _par(z: DecimalComplex, formato: str) -> tuple:
    if formato == "RI":
        return _fmt(z.re), _fmt(z.im)
    ctx = _ctx()
    mod = z.modulus()
    ang = ctx.divide(ctx.multiply(decimal_atan2(z.im, z.re, ctx), Decimal(180)),
                     decimal_pi(ctx)) if mod != 0 else Decimal(0)
    if formato == "MA":
        return _fmt(_cifras(mod)), _fmt(_cifras(ang))
    if mod == 0:
        raise EntradaInvalida("Touchstone: un valor nulo no tiene dB; escribe en RI o MA")
    from academic_core.domain.circuits.math.logarithm import decimal_log10
    return _fmt(_cifras(ctx.multiply(Decimal(20), decimal_log10(mod, ctx)))), _fmt(_cifras(ang))


# -- lectura ------------------------------------------------------------------------------
def puertos_de_extension(nombre: str) -> int | None:
    """`.s2p` → 2; `.s12p` → 12; otra cosa → None."""
    m = _EXT.search(str(nombre))
    return int(m.group(1)) if m else None


def _lineas(texto: str) -> tuple:
    if not isinstance(texto, str):
        raise EntradaInvalida("Touchstone: el contenido tiene que ser texto")
    if len(texto.encode("utf-8", "replace")) > MAX_CIRCUIT_FILE_BYTES:
        raise limite_superado(EntradaInvalida(
            f"Touchstone: el fichero supera {MAX_CIRCUIT_FILE_BYTES} bytes"))
    texto = texto.lstrip("\ufeff").replace("\r\n", "\n").replace("\r", "\n")
    if "\x00" in texto:
        raise EntradaInvalida("Touchstone: el texto tiene bytes nulos")
    out, comentarios = [], []
    for crudo in texto.split("\n"):
        linea, _, coment = crudo.partition("!")
        if coment.strip() and not out:
            comentarios.append(coment.strip())
        linea = linea.strip()
        if linea:
            out.append(linea)
    return out, comentarios


def _opciones(linea: str) -> tuple:
    f, par, fmt, r = Decimal(10) ** 9, "S", "MA", Decimal(50)
    toks = linea[1:].split()
    i = 0
    while i < len(toks):
        t = toks[i].upper()
        if t in UNIDADES_F:
            f = UNIDADES_F[t]
        elif t in PARAMETROS:
            par = t
        elif t in FORMATOS:
            fmt = t
        elif t == "R":
            if i + 1 >= len(toks):
                raise EntradaInvalida("Touchstone: «R» sin valor en la línea de opciones")
            r = _numero(toks[i + 1], "referencia R")
            if r <= 0:
                raise EntradaInvalida("Touchstone: la referencia R tiene que ser positiva")
            i += 1
        else:
            raise EntradaInvalida(f"Touchstone: opción «{toks[i][:12]}» desconocida")
        i += 1
    return f, par, fmt, r


_CLAVES_V2 = {"VERSION", "NUMBER OF PORTS", "TWO-PORT DATA ORDER", "NUMBER OF FREQUENCIES",
              "NUMBER OF NOISE FREQUENCIES", "REFERENCE", "MATRIX FORMAT", "NETWORK DATA",
              "NOISE DATA", "END", "INFORMATION", "MIXED-MODE ORDER"}


def lee_touchstone(texto: str, puertos: int | None = None) -> RedTouchstone:
    """Lee un fichero Touchstone; ``puertos`` sale de la extensión `.sNp` en la v1."""
    lineas, comentarios = _lineas(texto)
    avisos: list = []
    # 2026-11-28 (contraste con ficheros de HFSS/Ansys): HFSS escribe en comentarios una impedancia
    # de puerto **por frecuencia** («! Port Impedance …») y, con «Data is not renormalized», los S
    # están referidos a ella y no a la R de la línea de opciones. Este lector no lee esos
    # comentarios (no son de la especificación): se avisa en vez de callarlo.
    import re as _re
    if _re.search(r"^\s*!\s*Port Impedance", texto[:MAX_CIRCUIT_FILE_BYTES], _re.M | _re.I):
        renorm = ("no están renormalizados" if _re.search(r"not renormalized", texto, _re.I)
                  else "puede que no estén renormalizados")
        avisos.append("el fichero trae impedancias de puerto por frecuencia en comentarios (HFSS): los datos "
                      f"{renorm} y van referidos a ellas, no a la R de la línea de opciones, que es la que "
                      "usa este lector")
    opciones = None
    v2: dict = {}
    clave = None
    cuerpo: list = []          # (numero_de_linea, [tokens]) de datos de red
    ruido_l: list = []
    dentro = "red"
    for k, linea in enumerate(lineas, start=1):
        if linea.startswith("["):
            fin = linea.find("]")
            if fin < 0:
                raise EntradaInvalida(f"Touchstone: línea {k}: «[» sin «]»")
            clave = linea[1:fin].strip().upper()
            resto = linea[fin + 1:].strip()
            if clave not in _CLAVES_V2:
                avisos.append(f"palabra clave «[{clave[:30]}]» ignorada")
                continue
            if clave == "MIXED-MODE ORDER":
                raise EntradaInvalida("Touchstone: [Mixed-Mode Order] no está soportado")
            if clave == "NETWORK DATA":
                dentro = "red"
            elif clave == "NOISE DATA":
                dentro = "ruido"
            elif clave == "END":
                break
            elif clave == "INFORMATION":
                dentro = "info"
            else:
                v2[clave] = resto
                dentro = "cabecera"
            continue
        if linea.startswith("#"):
            if opciones is None:
                opciones = _opciones(linea)
            else:
                avisos.append(f"línea {k}: segunda línea de opciones ignorada")
            continue
        if dentro == "info":
            continue
        if dentro == "cabecera" and clave in ("REFERENCE", "TWO-PORT DATA ORDER", "MATRIX FORMAT"):
            v2[clave] = (v2.get(clave, "") + " " + linea).strip()
            continue
        toks = linea.split()
        (ruido_l if dentro == "ruido" else cuerpo).append((k, toks))
    if opciones is None:
        raise EntradaInvalida("Touchstone: falta la línea de opciones «#»")
    mult, parametro, formato, r = opciones

    version = v2.get("VERSION", "1.0").split()[0] if v2.get("VERSION", "1.0").split() else "1.0"
    es_v2 = version.startswith("2")
    if es_v2:
        try:
            n = int(v2.get("NUMBER OF PORTS", ""))
        except ValueError:
            raise EntradaInvalida("Touchstone 2.0: falta [Number of Ports]") from None
        if puertos is not None and puertos != n:
            raise EntradaInvalida(f"Touchstone: la extensión dice {puertos} puertas y el "
                                  f"fichero {n}")
    else:
        if puertos is None:
            raise EntradaInvalida("Touchstone 1.x: las puertas salen de la extensión "
                                  "(.s1p, .s2p, .sNp) y no se han dado")
        n = puertos
    if not 1 <= n <= MAX_PUERTOS:
        raise EntradaInvalida(f"Touchstone: de 1 a {MAX_PUERTOS} puertas, y son {n}")

    if es_v2 and "REFERENCE" in v2:
        refs = tuple(_numero(t, "[Reference]") for t in v2["REFERENCE"].split())
        if len(refs) != n or any(x <= 0 for x in refs):
            raise EntradaInvalida("Touchstone 2.0: [Reference] tiene que dar una R "
                                  "positiva por puerta")
        z0 = refs
    else:
        z0 = (r,) * n
    orden = v2.get("TWO-PORT DATA ORDER", "21_12" if not es_v2 else "").strip().upper()
    if n == 2 and es_v2 and orden not in ("12_21", "21_12"):
        raise EntradaInvalida("Touchstone 2.0: con 2 puertas hace falta "
                              "[Two-Port Data Order] 12_21 o 21_12")
    if not es_v2:
        orden = "21_12"
    matriz_fmt = v2.get("MATRIX FORMAT", "Full").strip().upper() or "FULL"
    if matriz_fmt not in ("FULL", "LOWER", "UPPER"):
        raise EntradaInvalida(f"Touchstone 2.0: [Matrix Format] {matriz_fmt[:10]!r}")
    if n == 2 and matriz_fmt != "FULL":
        raise EntradaInvalida("Touchstone 2.0: con 2 puertas la matriz es completa")

    # ruido de v1 (2 puertas): líneas de 5 números tras los datos, con la frecuencia que baja
    if not es_v2 and n == 2 and not ruido_l:
        corte = None
        for idx, (_, toks) in enumerate(cuerpo):
            if len(toks) == 5 and idx > 0 and len(cuerpo[idx - 1][1]) == 9:
                corte = idx          # tras una línea de red completa, una de ruido
                break
        if corte is not None:
            ruido_l = cuerpo[corte:]
            cuerpo = cuerpo[:corte]

    valores_por_registro = {"FULL": 2 * n * n,
                            "LOWER": n * (n + 1), "UPPER": n * (n + 1)}[matriz_fmt]
    plano: list = []
    for k, toks in cuerpo:
        for t in toks:
            plano.append((k, t))
            if len(plano) > MAX_VALORES + MAX_FRECUENCIAS:
                raise EntradaInvalida("Touchstone: demasiados valores")
    tam = 1 + valores_por_registro
    if not plano or len(plano) % tam:
        raise EntradaInvalida(
            f"Touchstone: {len(plano)} números no son registros de {tam} "
            f"(1 frecuencia + {valores_por_registro} valores para {n} puertas)")
    nf = len(plano) // tam
    if nf > MAX_FRECUENCIAS:
        raise EntradaInvalida(f"Touchstone: más de {MAX_FRECUENCIAS} frecuencias")
    if es_v2 and "NUMBER OF FREQUENCIES" in v2:
        try:
            declaradas = int(v2["NUMBER OF FREQUENCIES"])
        except ValueError:
            raise EntradaInvalida("Touchstone 2.0: [Number of Frequencies] no es un entero") \
                from None
        if declaradas != nf:
            raise EntradaInvalida(f"Touchstone 2.0: declara {declaradas} frecuencias y trae {nf}")

    frecuencias, matrices = [], []
    for r_ in range(nf):
        reg = plano[r_ * tam:(r_ + 1) * tam]
        f = _numero(reg[0][1], f"línea {reg[0][0]}") * mult
        if f < 0:
            raise EntradaInvalida("Touchstone: frecuencia negativa")
        nums = [_numero(t, f"línea {k}") for k, t in reg[1:]]
        pares = [_a_complejo(nums[2 * q], nums[2 * q + 1], formato)
                 for q in range(len(nums) // 2)]
        m = [[None] * n for _ in range(n)]
        if matriz_fmt == "FULL":
            if n == 2:
                if orden == "21_12":
                    m[0][0], m[1][0], m[0][1], m[1][1] = pares
                else:
                    m[0][0], m[0][1], m[1][0], m[1][1] = pares
            else:
                it = iter(pares)
                for i in range(n):
                    for j in range(n):
                        m[i][j] = next(it)
        else:
            it = iter(pares)
            for i in range(n):
                rango = range(0, i + 1) if matriz_fmt == "LOWER" else range(i, n)
                for j in rango:
                    m[i][j] = m[j][i] = next(it)
        frecuencias.append(f)
        matrices.append(tuple(tuple(fila) for fila in m))

    ruido = ()
    if ruido_l:
        if n != 2:
            raise EntradaInvalida("Touchstone: los datos de ruido son de 2 puertas")
        filas = []
        for k, toks in ruido_l:
            if len(toks) != 5:
                raise EntradaInvalida(f"Touchstone: línea {k}: el ruido trae 5 números")
            nums = [_numero(t, f"línea {k}") for t in toks]
            filas.append((nums[0] * mult,) + tuple(nums[1:]))
        ruido = tuple(filas)
    return RedTouchstone(n, tuple(frecuencias), tuple(matrices), z0, parametro, ruido,
                         tuple(comentarios), tuple(avisos), normalizada=not es_v2)


# -- escritura ----------------------------------------------------------------------------
def _limpia(c: str) -> str:
    return "".join(ch for ch in str(c) if ch.isprintable()).strip()


def escribe_touchstone(red: RedTouchstone, *, unidad: str = "GHz", formato: str = "RI",
                       version: int = 1, comentarios=()) -> str:
    """El fichero Touchstone de ``red``; `\\n` como fin de línea, sin rutas ni usuario."""
    unidad_u, formato_u = str(unidad).upper(), str(formato).upper()
    if unidad_u not in UNIDADES_F:
        raise EntradaInvalida(f"Touchstone: unidad {unidad!r}")
    if formato_u not in FORMATOS:
        raise EntradaInvalida(f"Touchstone: formato {formato!r}")
    if version not in (1, 2):
        raise EntradaInvalida("Touchstone: versión 1 o 2")
    red = cambia_normalizacion(red, version == 1)     # el significado no cambia con la versión
    n = red.puertos
    uniforme = len(set(red.z0)) == 1
    if version == 1 and not uniforme:
        raise EntradaInvalida("Touchstone 1.x: una sola R para todas las puertas; usa la "
                              "versión 2")
    exp = int(UNIDADES_F[unidad_u].adjusted())
    nombre_u = {"HZ": "Hz", "KHZ": "kHz", "MHZ": "MHz", "GHZ": "GHz"}[unidad_u]
    cab = ["! Touchstone — AcademicCore, laboratorio de Circuitos"]
    cab += [f"! {_limpia(c)}" for c in comentarios if _limpia(c)]
    out = []
    if version == 2:
        out.append("[Version] 2.0")
    out.append(f"# {nombre_u} {red.parametro} {formato_u} R {_fmt(red.z0[0])}")
    if version == 2:
        out.append(f"[Number of Ports] {n}")
        if n == 2:
            out.append("[Two-Port Data Order] 21_12")
        out.append(f"[Number of Frequencies] {len(red.frecuencias)}")
        if red.ruido:
            out.append(f"[Number of Noise Frequencies] {len(red.ruido)}")
        out.append("[Reference] " + " ".join(_fmt(x) for x in red.z0))
        out.append("[Matrix Format] Full")
        out.append("[Network Data]")
    for f, m in zip(red.frecuencias, red.matrices):
        f_txt = _fmt(f.scaleb(-exp))
        if n == 1:
            a, b = _par(m[0][0], formato_u)
            out.append(f"{f_txt} {a} {b}")
        elif n == 2:
            partes = [f_txt]
            for z in (m[0][0], m[1][0], m[0][1], m[1][1]):
                partes.extend(_par(z, formato_u))
            out.append(" ".join(partes))
        else:
            for i in range(n):
                pares = [x for z in m[i] for x in _par(z, formato_u)]
                trozos = [pares[k:k + 8] for k in range(0, len(pares), 8)]
                for q, tr in enumerate(trozos):
                    pre = [f_txt] if (i == 0 and q == 0) else []
                    out.append(" ".join(pre + tr))
    if red.ruido:
        if version == 2:
            out.append("[Noise Data]")
        for fila in red.ruido:
            out.append(" ".join([_fmt(fila[0].scaleb(-exp))] + [_fmt(x) for x in fila[1:]]))
    if version == 2:
        out.append("[End]")
    return "\n".join(cab + out) + "\n"


# -- normalización (v1.x) y conversión a S ------------------------------------------------------
def _factores(parametro: str, n: int, r: Decimal) -> tuple:
    """Multiplicadores «normalizado → real» de cada elemento (Z: ×R; Y: ÷R; H y G por bloque)."""
    uno = Decimal(1)
    if parametro == "Z":
        return tuple(tuple(r for _ in range(n)) for _ in range(n))
    if parametro == "Y":
        return tuple(tuple(uno / r for _ in range(n)) for _ in range(n))
    if parametro == "H":
        return ((r, uno), (uno, uno / r))
    if parametro == "G":
        return ((uno / r, uno), (uno, r))
    return tuple(tuple(uno for _ in range(n)) for _ in range(n))


def cambia_normalizacion(red: RedTouchstone, normalizada: bool) -> RedTouchstone:
    """La misma red con los datos Y/Z/H/G y la `Rn` del ruido en la otra convención.

    ``normalizada=True`` ⇒ convención v1.x (divididos por `R`); ``False`` ⇒ v2 (valores
    reales). Hace falta una `R` única (las v1.x solo tienen una); con `R` distintas por puerta
    no hay normalización posible y se rechaza. `S` sin ruido no cambia más que la marca.
    """
    if bool(normalizada) == red.normalizada:
        return red
    if red.parametro == "S" and not red.ruido:
        return dataclasses.replace(red, normalizada=bool(normalizada))
    if len(set(red.z0)) != 1:
        raise EntradaInvalida("Touchstone: con una R por puerta distinta no hay normalización "
                              "que aplicar; usa datos reales (versión 2)")
    ctx, r = _ctx(10), red.z0[0]
    n = red.puertos
    f = _factores(red.parametro, n, r)
    # normalizado→real multiplica por f; real→normalizado, divide
    op = ctx.multiply if not normalizada else ctx.divide
    matrices = tuple(tuple(tuple(
        DecimalComplex(op(z.re, f[i][j]), op(z.im, f[i][j])) for j, z in enumerate(fila))
        for i, fila in enumerate(m)) for m in red.matrices)
    ruido = tuple(fila[:4] + (op(fila[4], r),) for fila in red.ruido)
    return dataclasses.replace(red, matrices=matrices, ruido=ruido, normalizada=bool(normalizada))


def _mat_mul(a, b):
    n = len(a)
    cero = DecimalComplex.zero()
    return [[sum((a[i][k] * b[k][j] for k in range(n)), cero) for j in range(n)]
            for i in range(n)]


def _mat_inv(m):
    """Gauss–Jordan con pivote parcial en `DecimalComplex`; singular ⇒ `EntradaInvalida`."""
    n = len(m)
    uno, cero = DecimalComplex.one(), DecimalComplex.zero()
    a = [list(fila) + [uno if i == j else cero for j in range(n)] for i, fila in enumerate(m)]
    escala = max((z.squared_modulus() for fila in m for z in fila), default=Decimal(0))
    for c in range(n):
        p = max(range(c, n), key=lambda r_: a[r_][c].squared_modulus())
        if a[p][c].squared_modulus() <= escala * Decimal(10) ** -60:
            raise EntradaInvalida("Touchstone: matriz singular al convertir a S")
        a[c], a[p] = a[p], a[c]
        piv = a[c][c]
        a[c] = [x / piv for x in a[c]]
        for r_ in range(n):
            if r_ != c and not a[r_][c].is_zero_exact():
                fac = a[r_][c]
                a[r_] = [x - fac * y for x, y in zip(a[r_], a[c])]
    return [fila[n:] for fila in a]


def _h_a_z(h):
    """2 puertas: Z desde H (Z11 = det H/H22, Z12 = H12/H22, Z21 = −H21/H22, Z22 = 1/H22)."""
    h22 = h[1][1]
    if h22.is_zero_exact():
        raise EntradaInvalida("Touchstone: H22 = 0, no se puede pasar a Z")
    det = h[0][0] * h22 - h[0][1] * h[1][0]
    return [[det / h22, h[0][1] / h22], [-h[1][0] / h22, DecimalComplex.one() / h22]]


def a_parametros_s(red: RedTouchstone) -> RedTouchstone:
    """La red como parámetros `S` respecto a las `R` por puerta de ``red.z0`` (reales).

    Y y Z (N puertas), H y G (2 puertas) pasan por la matriz Z real: ``z̃ = Z₀^-½ Z Z₀^-½`` y
    ``S = (z̃ − I)(z̃ + I)⁻¹`` (con Y: ``ỹ = Z₀^½ Y Z₀^½``, ``S = (I − ỹ)(I + ỹ)⁻¹``). Una `S` se
    devuelve igual. Si los datos eran v1.x (normalizados) se pasan antes a reales.
    """
    if red.parametro == "S":
        return red
    real = cambia_normalizacion(red, False)
    ctx, n = _ctx(10), red.puertos
    raiz = [ctx.sqrt(z) for z in real.z0]
    uno, cero = DecimalComplex.one(), DecimalComplex.zero()
    ident = [[uno if i == j else cero for j in range(n)] for i in range(n)]
    nuevas = []
    for m in real.matrices:
        m = [list(f) for f in m]
        if real.parametro == "G":
            m = _mat_inv(m)
        if real.parametro in ("H", "G"):
            m = _h_a_z(m)
        if real.parametro == "Y":
            t = [[m[i][j] * (raiz[i] * raiz[j]) for j in range(n)] for i in range(n)]
            num = [[ident[i][j] - t[i][j] for j in range(n)] for i in range(n)]
            den = [[ident[i][j] + t[i][j] for j in range(n)] for i in range(n)]
        else:
            t = [[m[i][j] / (raiz[i] * raiz[j]) for j in range(n)] for i in range(n)]
            num = [[t[i][j] - ident[i][j] for j in range(n)] for i in range(n)]
            den = [[t[i][j] + ident[i][j] for j in range(n)] for i in range(n)]
        sm = _mat_mul(num, _mat_inv(den))
        nuevas.append(tuple(tuple(f) for f in sm))
    return dataclasses.replace(real, matrices=tuple(nuevas), parametro="S")


# -- puente con los parámetros S del laboratorio --------------------------------------------
def desde_parametros_s(ps, comentarios=()) -> RedTouchstone:
    """Una `ParametrosS` (2 puertas, `Z0` real) como red Touchstone `S`."""
    puntos = [p for p in ps.puntos]
    if not puntos:
        raise EntradaInvalida("Touchstone: no hay puntos de S que escribir")
    return RedTouchstone(
        2, tuple(Decimal(p.frecuencia) for p in puntos),
        tuple(((p.s11, p.s12), (p.s21, p.s22)) for p in puntos),
        (Decimal(ps.z0),) * 2, "S", (), tuple(comentarios))


__all__ = ["MAX_CIRCUIT_FILE_BYTES", "MAX_PUERTOS", "MAX_FRECUENCIAS", "RedTouchstone",
           "lee_touchstone", "escribe_touchstone", "puertos_de_extension",
           "cambia_normalizacion", "a_parametros_s",
           "desde_parametros_s"]
