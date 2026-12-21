# SPDX-License-Identifier: MIT
"""Memorias (§8.2): ROM, RAM asíncrona y síncrona, y FIFO simple. Modelo de ciclo, sin
retardos (los tiempos de acceso son de la temporización, no de aquí).

Convenios (declarados; los libros no coinciden en todos):

- Direcciones y datos son enteros sin signo de ``bits_dir`` y ``ancho`` bits; fuera de
  rango es error (no se trunca en silencio).
- Contenido inicial de una RAM: **desconocido** (``None``); leer una palabra nunca escrita
  devuelve ``None`` y no 0.
- :class:`RAMAsincrona`: la lectura es combinacional (sale la palabra de ``dir`` ya);
  escribir con WE = 1 deja la palabra escrita y la lectura de esa misma dirección devuelve
  el dato nuevo (transparente).
- :class:`RAMSincrona`: todo ocurre en el flanco. Lectura registrada; si en el mismo flanco
  se escribe y se lee la misma dirección, ``modo`` decide: ``"lectura_primero"`` (sale el
  dato viejo) o ``"escritura_primero"`` (sale el nuevo).
- :class:`FIFO`: profundidad P; ``push`` con la FIFO llena y ``pop`` vacía son **errores**
  (no se pierde ni inventa un dato en silencio). Banderas ``llena``/``vacia`` y ``cuenta``.
  En un mismo flanco con push y pop a la vez, primero sale y después entra (así funciona
  también llena).

Dimensionado (sin simular, solo aritmética; admite hasta ``MAX_BITS_ORGANIZACION`` bits de
dirección, así que vale para una DRAM de 16M × 1):

- :func:`organizacion` lee «4k × 8» (k = 1024, M = 2²⁰, G = 2³⁰: el uso de las hojas de
  datos, no el SI) y da palabras, bits totales, líneas de dirección y de datos.
- :func:`organizacion_para` redondea un número de palabras a la potencia de dos siguiente
  (no hay memorias de 7500 palabras). Convenio: al menos una línea de dirección, así que
  una sola palabra da 2.
- :func:`ampliacion` dice cómo hacer una memoria con chips más pequeños: chips en paralelo
  para el **ancho** (las líneas de dirección y CS se comparten, los datos no) y bancos para
  las **palabras** (direcciones bajas comunes, las altas a un decodificador que da un CS por
  banco). Solo potencias de dos en las palabras (si no, el decodificador no reparte bien).
- :class:`MemoriaAmpliada` monta ese plan con chips :class:`RAMAsincrona` y un decodificador
  y se usa como una RAM: las pruebas la comparan con una sola RAM del tamaño final.
- :func:`organizacion_cuadrada`: un chip DRAM con la matriz de celdas **cuadrada** (el
  modelo de ECE 2020 de Georgia Tech): √(bits totales) columnas; la dirección es el número
  de columna (al decodificador de columnas) seguido del desplazamiento dentro de la columna
  (a ``ancho`` multiplexores de palabras_por_columna a 1). Solo si los bits totales son una
  potencia de cuatro y caben al menos ``ancho`` bits por columna.
- :func:`multiplexado_direcciones`: cuántas veces hay que usar ``lineas`` patillas para dar
  una dirección completa (fila y columna de una DRAM).
"""

from __future__ import annotations

import re
from collections import deque
from collections.abc import Iterable, Sequence
from dataclasses import dataclass

from academic_core.domain.digital.mensajes import campo as _campo
from academic_core.domain.digital.mensajes import con_detalle, registrar
from academic_core.domain.digital.mensajes import m as _m
from academic_core.domain.entities import DomainError
from academic_core.errors import ValidationError

MAX_BITS_DIR = 16
MAX_ANCHO = 64
MAX_BITS_ORGANIZACION = 40
MAX_ANCHO_ORGANIZACION = 4096
_SUFIJO = {"": 1, "K": 1 << 10, "M": 1 << 20, "G": 1 << 30}


#: textos de las memorias y la FIFO (DL-13 corte 20)
TEXTOS = {
    "mem.e.entero": "{que} tiene que ser un entero entre {lo} y {hi} (es {x})",
    "mem.que.bits_dir": "bits de dirección",
    "mem.que.ancho": "ancho",
    "mem.que.direccion": "dirección",
    "mem.que.dato": "dato",
    "mem.que.profundidad": "profundidad",
    "mem.que.palabras": "número de palabras",
    "mem.que.lineas": "líneas de dirección",
    "mem.e.rom": "la ROM de {n} palabras necesita {n} valores",
    "mem.e.bit": "{que}: 0 o 1",
    "mem.e.sin_dato": "escribir necesita un dato",
    "mem.e.modo": "modo: {lista}",
    "mem.e.vacia": "pop con la FIFO vacía",
    "mem.e.push_dato": "push necesita un dato",
    "mem.e.llena": "push con la FIFO llena",
    "mem.e.organizacion": "organización «{t}»: se espera palabras × ancho, p. ej. 4k × 8",
    "mem.e.potencias": "las palabras del chip y de la memoria tienen que ser potencias de dos",
    "mem.e.ampliacion": "no se puede hacer {ob} con chips {ch}: hacen falta más palabras y un "
                        "ancho múltiplo del del chip",
    "mem.e.simular": "para simular, el chip puede tener como mucho {n} bits de dirección",
    "mem.e.cuadrada": "palabras y ancho en potencias de dos para una matriz cuadrada",
    "mem.e.no_cuadrado": "{o}: 2^{e} bits no forman un cuadrado",
    "mem.e.columna": "{o}: una columna de {c} bits no guarda una palabra",
}
registrar(TEXTOS)


def _bad(msg: str) -> ValidationError:
    return con_detalle(ValidationError(f"INVALID_MEMORY: {msg}"), msg)


def _fifo(codigo: str, msg) -> DomainError:
    return con_detalle(DomainError(f"{codigo}: {msg}", code="AC-DOM-001"), msg)


def _entero(x, lo: int, hi: int, que: str) -> int:
    if isinstance(x, bool) or not isinstance(x, int) or not lo <= x <= hi:
        raise _bad(_m("mem.e.entero", que=que, lo=lo, hi=hi, x=_campo(x, repr)))
    return x


class _Base:
    def __init__(self, bits_dir: int, ancho: int):
        self.bits_dir = _entero(bits_dir, 1, MAX_BITS_DIR, _m("mem.que.bits_dir"))
        self.ancho = _entero(ancho, 1, MAX_ANCHO, _m("mem.que.ancho"))

    @property
    def palabras(self) -> int:
        return 1 << self.bits_dir

    @property
    def bits_totales(self) -> int:
        return self.palabras * self.ancho

    def _dir(self, d) -> int:
        return _entero(d, 0, self.palabras - 1, _m("mem.que.direccion"))

    def _dato(self, x) -> int:
        return _entero(x, 0, (1 << self.ancho) - 1, _m("mem.que.dato"))


class ROM(_Base):
    def __init__(self, bits_dir: int, ancho: int, contenido: Sequence[int]):
        super().__init__(bits_dir, ancho)
        cont = list(contenido)
        if len(cont) != self.palabras:
            raise _bad(_m("mem.e.rom", n=self.palabras))
        self.contenido = tuple(self._dato(x) for x in cont)

    def leer(self, d: int) -> int:
        return self.contenido[self._dir(d)]

    def tabla_verdad(self) -> list[tuple[str, str]]:
        """Filas (dirección, dato) en binario: una ROM es una tabla de verdad."""
        return [(format(a, f"0{self.bits_dir}b"), format(v, f"0{self.ancho}b"))
                for a, v in enumerate(self.contenido)]


class RAMAsincrona(_Base):
    def __init__(self, bits_dir: int, ancho: int):
        super().__init__(bits_dir, ancho)
        self.mem: dict[int, int] = {}

    def acceso(self, d: int, we: int = 0, dato: int | None = None) -> int | None:
        d = self._dir(d)
        if we not in (0, 1) or isinstance(we, bool):
            raise _bad(_m("mem.e.bit", que="WE"))
        if we:
            if dato is None:
                raise _bad(_m("mem.e.sin_dato"))
            self.mem[d] = self._dato(dato)
        return self.mem.get(d)


class RAMSincrona(_Base):
    MODOS = ("lectura_primero", "escritura_primero")

    def __init__(self, bits_dir: int, ancho: int, modo: str = "lectura_primero"):
        super().__init__(bits_dir, ancho)
        if modo not in self.MODOS:
            raise _bad(_m("mem.e.modo", lista=", ".join(self.MODOS)))
        self.modo = modo
        self.mem: dict[int, int] = {}
        self.salida: int | None = None

    def flanco(self, d_lect: int, we: int = 0, d_esc: int | None = None,
               dato: int | None = None) -> int | None:
        """Un flanco: lee ``d_lect`` (a la salida registrada) y, con WE = 1, escribe ``dato``
        en ``d_esc`` (por defecto la misma dirección). Devuelve la salida tras el flanco."""
        d_lect = self._dir(d_lect)
        if we not in (0, 1) or isinstance(we, bool):
            raise _bad(_m("mem.e.bit", que="WE"))
        viejo = self.mem.get(d_lect)
        if we:
            if dato is None:
                raise _bad(_m("mem.e.sin_dato"))
            self.mem[self._dir(d_lect if d_esc is None else d_esc)] = self._dato(dato)
        self.salida = viejo if self.modo == "lectura_primero" else self.mem.get(d_lect)
        return self.salida


class FIFO:
    def __init__(self, profundidad: int, ancho: int):
        self.profundidad = _entero(profundidad, 1, 1 << 12, _m("mem.que.profundidad"))
        self.ancho = _entero(ancho, 1, MAX_ANCHO, _m("mem.que.ancho"))
        self._q: deque = deque()

    @property
    def cuenta(self) -> int:
        return len(self._q)

    @property
    def llena(self) -> bool:
        return len(self._q) == self.profundidad

    @property
    def vacia(self) -> bool:
        return not self._q

    def flanco(self, push: int = 0, pop: int = 0, dato: int | None = None) -> int | None:
        """Un flanco; devuelve el dato que sale (``pop``) o ``None``."""
        for nom, v in (("push", push), ("pop", pop)):
            if v not in (0, 1) or isinstance(v, bool):
                raise _bad(_m("mem.e.bit", que=nom))
        sale = None
        if pop:
            if self.vacia:
                raise _fifo("FIFO_UNDERFLOW", _m("mem.e.vacia"))
            sale = self._q.popleft()
        if push:
            if dato is None:
                raise _bad(_m("mem.e.push_dato"))
            if len(self._q) == self.profundidad:
                raise _fifo("FIFO_OVERFLOW", _m("mem.e.llena"))
            self._q.append(_entero(dato, 0, (1 << self.ancho) - 1, _m("mem.que.dato")))
        return sale

    def contenido(self) -> tuple:
        return tuple(self._q)


def ejecutar_fifo(profundidad: int, ancho: int, operaciones: Iterable[tuple]) -> list[dict]:
    """Traza de una FIFO: ``operaciones`` son (push, pop, dato). Devuelve por flanco el dato
    que sale, la cuenta y las banderas tras él."""
    f = FIFO(profundidad, ancho)
    out = []
    for push, pop, dato in operaciones:
        s = f.flanco(push, pop, dato)
        out.append({"sale": s, "cuenta": f.cuenta, "llena": f.llena, "vacia": f.vacia,
                    "contenido": f.contenido()})
    return out


# --- dimensionado y ampliación (sin simulación salvo MemoriaAmpliada) -------------------

@dataclass(frozen=True)
class Organizacion:
    palabras: int
    ancho: int

    @property
    def bits_dir(self) -> int:
        """Líneas de dirección: las justas para ``palabras`` direcciones distintas."""
        return max(1, (self.palabras - 1).bit_length())

    @property
    def bits_totales(self) -> int:
        return self.palabras * self.ancho

    def texto(self) -> str:
        for suf in ("G", "M", "K"):
            m = _SUFIJO[suf]
            if self.palabras >= m and self.palabras % m == 0:
                return f"{self.palabras // m}{suf.lower() if suf == 'K' else suf} × {self.ancho}"
        return f"{self.palabras} × {self.ancho}"


def _org(palabras, ancho) -> Organizacion:
    palabras = _entero(palabras, 1, 1 << MAX_BITS_ORGANIZACION, _m("mem.que.palabras"))
    return Organizacion(palabras, _entero(ancho, 1, MAX_ANCHO_ORGANIZACION, _m("mem.que.ancho")))


def organizacion(texto) -> Organizacion:
    """«4k × 8», «16M x 1», «1024×4» → :class:`Organizacion`."""
    if isinstance(texto, Organizacion):
        return texto
    m = re.fullmatch(r"\s*(\d+)\s*([kKmMgG]?)\s*[x×X*]\s*(\d+)\s*", str(texto))
    if not m:
        raise _bad(_m("mem.e.organizacion", t=_campo(texto)))
    return _org(int(m.group(1)) * _SUFIJO[m.group(2).upper()], int(m.group(3)))


def organizacion_para(palabras: int, ancho: int) -> Organizacion:
    """La organización mínima (palabras en potencia de dos) que guarda ``palabras`` datos de
    ``ancho`` bits."""
    o = _org(palabras, ancho)
    return Organizacion(1 << o.bits_dir, o.ancho)


def _potencia_de_dos(x: int) -> bool:
    return x & (x - 1) == 0


@dataclass(frozen=True)
class Ampliacion:
    chip: Organizacion
    objetivo: Organizacion
    en_paralelo: int                 # chips por banco (ancho)
    bancos: int                      # bancos (palabras)
    lineas_comunes: tuple            # A0 … A(k−1), a todos los chips
    lineas_decodificador: tuple      # direcciones altas, a la entrada del decodificador
    datos_por_chip: tuple            # chip de cada banco → (bit menor, bit mayor) del dato

    @property
    def chips(self) -> int:
        return self.en_paralelo * self.bancos

    @property
    def decodificador(self) -> str | None:
        n = len(self.lineas_decodificador)
        return f"{n} a {1 << n}" if n else None

    @property
    def decodificador_nm(self) -> tuple[int, int] | None:
        n = len(self.lineas_decodificador)
        return (n, 1 << n) if n else None


def ampliacion(chip, objetivo) -> Ampliacion:
    ch, ob = organizacion(chip), organizacion(objetivo)
    if not _potencia_de_dos(ch.palabras) or not _potencia_de_dos(ob.palabras):
        raise _bad(_m("mem.e.potencias"))
    if ob.palabras < ch.palabras or ob.ancho < ch.ancho or ob.ancho % ch.ancho:
        raise _bad(_m("mem.e.ampliacion", ob=ob.texto(), ch=ch.texto()))
    k, K = ch.bits_dir, ob.bits_dir if ob.palabras > 1 else 0
    par = ob.ancho // ch.ancho
    return Ampliacion(ch, ob, par, ob.palabras // ch.palabras,
                      tuple(f"A{i}" for i in range(k)), tuple(f"A{i}" for i in range(k, K)),
                      tuple((j * ch.ancho, (j + 1) * ch.ancho - 1) for j in range(par)))


class MemoriaAmpliada:
    """El plan de :func:`ampliacion` montado con chips :class:`RAMAsincrona`. Cada acceso pasa
    por el decodificador (un solo banco con CS activo) y reparte el dato entre los chips del
    banco. ``ultimo_cs`` dice qué banco se seleccionó en el último acceso."""

    def __init__(self, chip, objetivo):
        self.plan = ampliacion(chip, objetivo)
        ch = self.plan.chip
        if ch.bits_dir > MAX_BITS_DIR:
            raise _bad(_m("mem.e.simular", n=MAX_BITS_DIR))
        self.chips = [[RAMAsincrona(ch.bits_dir, ch.ancho) for _ in range(self.plan.en_paralelo)]
                      for _ in range(self.plan.bancos)]
        self.ultimo_cs: int | None = None

    def acceso(self, d: int, we: int = 0, dato: int | None = None) -> int | None:
        ob, ch = self.plan.objetivo, self.plan.chip
        d = _entero(d, 0, ob.palabras - 1, _m("mem.que.direccion"))
        if dato is not None:
            dato = _entero(dato, 0, (1 << ob.ancho) - 1, _m("mem.que.dato"))
        bajas = d & (ch.palabras - 1)
        cs = d >> ch.bits_dir                     # salida activa del decodificador
        self.ultimo_cs = cs
        mascara = (1 << ch.ancho) - 1
        trozos = []
        for j, chip in enumerate(self.chips[cs]):
            parte = None if dato is None else (dato >> (j * ch.ancho)) & mascara
            trozos.append(chip.acceso(bajas, we, parte))
        if any(t is None for t in trozos):
            return None
        return sum(t << (j * ch.ancho) for j, t in enumerate(trozos))


def multiplexado_direcciones(palabras: int, lineas: int) -> dict:
    """Una dirección de ``palabras`` posiciones dada por ``lineas`` patillas: bits de
    dirección, veces que se usan las patillas y bits en cada vez (de mayor a menor peso)."""
    o = _org(palabras, 1)
    lineas = _entero(lineas, 1, MAX_BITS_ORGANIZACION, _m("mem.que.lineas"))
    n = o.bits_dir
    veces = -(-n // lineas)
    reparto = [lineas] * (n // lineas) + ([n % lineas] if n % lineas else [])
    return {"bits_direccion": n, "veces": veces, "bits_por_vez": tuple(reparto)}


@dataclass(frozen=True)
class ChipCuadrado:
    org: Organizacion
    columnas: int
    palabras_por_columna: int

    @property
    def bits_direccion(self) -> int:
        return self.org.bits_dir

    @property
    def lineas_columna(self) -> int:
        return self.columnas.bit_length() - 1

    @property
    def lineas_desplazamiento(self) -> int:
        return self.palabras_por_columna.bit_length() - 1

    @property
    def decodificador_columnas(self) -> tuple[int, int]:
        return self.lineas_columna, self.columnas

    @property
    def mux(self) -> tuple[int, int]:
        """(entradas, salidas) de cada multiplexor: palabras_por_columna a 1."""
        return self.palabras_por_columna, 1

    @property
    def muxes(self) -> int:
        return self.org.ancho


def organizacion_cuadrada(org) -> ChipCuadrado:
    o = organizacion(org)
    bits = o.bits_totales
    if not _potencia_de_dos(o.palabras) or not _potencia_de_dos(o.ancho):
        raise _bad(_m("mem.e.cuadrada"))
    e = bits.bit_length() - 1
    if e % 2:
        raise _bad(_m("mem.e.no_cuadrado", o=o.texto(), e=e))
    columnas = 1 << (e // 2)
    if columnas < o.ancho:
        raise _bad(_m("mem.e.columna", o=o.texto(), c=columnas))
    return ChipCuadrado(o, columnas, columnas // o.ancho)
