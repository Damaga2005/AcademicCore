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
"""

from __future__ import annotations

from collections import deque
from collections.abc import Iterable, Sequence

from academic_core.domain.entities import DomainError
from academic_core.errors import ValidationError

MAX_BITS_DIR = 16
MAX_ANCHO = 64


def _bad(msg: str) -> ValidationError:
    return ValidationError(f"INVALID_MEMORY: {msg}")


def _entero(x, lo: int, hi: int, que: str) -> int:
    if isinstance(x, bool) or not isinstance(x, int) or not lo <= x <= hi:
        raise _bad(f"{que} tiene que ser un entero entre {lo} y {hi} (es {x!r})")
    return x


class _Base:
    def __init__(self, bits_dir: int, ancho: int):
        self.bits_dir = _entero(bits_dir, 1, MAX_BITS_DIR, "bits de dirección")
        self.ancho = _entero(ancho, 1, MAX_ANCHO, "ancho")

    @property
    def palabras(self) -> int:
        return 1 << self.bits_dir

    @property
    def bits_totales(self) -> int:
        return self.palabras * self.ancho

    def _dir(self, d) -> int:
        return _entero(d, 0, self.palabras - 1, "dirección")

    def _dato(self, x) -> int:
        return _entero(x, 0, (1 << self.ancho) - 1, "dato")


class ROM(_Base):
    def __init__(self, bits_dir: int, ancho: int, contenido: Sequence[int]):
        super().__init__(bits_dir, ancho)
        cont = list(contenido)
        if len(cont) != self.palabras:
            raise _bad(f"la ROM de {self.palabras} palabras necesita {self.palabras} valores")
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
            raise _bad("WE: 0 o 1")
        if we:
            if dato is None:
                raise _bad("escribir necesita un dato")
            self.mem[d] = self._dato(dato)
        return self.mem.get(d)


class RAMSincrona(_Base):
    MODOS = ("lectura_primero", "escritura_primero")

    def __init__(self, bits_dir: int, ancho: int, modo: str = "lectura_primero"):
        super().__init__(bits_dir, ancho)
        if modo not in self.MODOS:
            raise _bad(f"modo: {', '.join(self.MODOS)}")
        self.modo = modo
        self.mem: dict[int, int] = {}
        self.salida: int | None = None

    def flanco(self, d_lect: int, we: int = 0, d_esc: int | None = None,
               dato: int | None = None) -> int | None:
        """Un flanco: lee ``d_lect`` (a la salida registrada) y, con WE = 1, escribe ``dato``
        en ``d_esc`` (por defecto la misma dirección). Devuelve la salida tras el flanco."""
        d_lect = self._dir(d_lect)
        if we not in (0, 1) or isinstance(we, bool):
            raise _bad("WE: 0 o 1")
        viejo = self.mem.get(d_lect)
        if we:
            if dato is None:
                raise _bad("escribir necesita un dato")
            self.mem[self._dir(d_lect if d_esc is None else d_esc)] = self._dato(dato)
        self.salida = viejo if self.modo == "lectura_primero" else self.mem.get(d_lect)
        return self.salida


class FIFO:
    def __init__(self, profundidad: int, ancho: int):
        self.profundidad = _entero(profundidad, 1, 1 << 12, "profundidad")
        self.ancho = _entero(ancho, 1, MAX_ANCHO, "ancho")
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
                raise _bad(f"{nom}: 0 o 1")
        sale = None
        if pop:
            if self.vacia:
                raise DomainError("FIFO_UNDERFLOW: pop con la FIFO vacía", code="AC-DOM-001")
            sale = self._q.popleft()
        if push:
            if dato is None:
                raise _bad("push necesita un dato")
            if len(self._q) == self.profundidad:
                raise DomainError("FIFO_OVERFLOW: push con la FIFO llena", code="AC-DOM-001")
            self._q.append(_entero(dato, 0, (1 << self.ancho) - 1, "dato"))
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
