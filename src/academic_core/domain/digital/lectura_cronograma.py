# SPDX-License-Identifier: MIT
"""DL-11 §13.6: lectura de **cronogramas / formas de onda** desde primitivas de visión.

Dominio puro (sin OpenCV, sin Qt, sin ``float``): recibe las pistas detectadas (nombre de señal
y secuencia de niveles ``0``/``1``/``X``/``Z`` por paso de tiempo), valida nombres y longitudes,
marca señales dudosas o niveles indeterminados y exporta el resultado como CSV editable o como
vectores de banco de pruebas (:class:`academic_core.domain.digital.testbench.Vector`).
"""
from __future__ import annotations

import csv
import io
import re
from collections.abc import Sequence
from dataclasses import dataclass

from academic_core.domain.digital.lectura import UMBRAL_CONFIANZA, Elemento
from academic_core.domain.digital.mensajes import con_detalle, registrar
from academic_core.domain.digital.mensajes import m as _m
from academic_core.domain.digital.testbench import Vector
from academic_core.errors import ValidationError

TEXTOS = {
    "dd.crono_img.sin_pistas": "no se han encontrado señales en el cronograma",
    "dd.crono_img.demasiadas_pistas": "demasiadas señales en el cronograma ({n}, máximo {max_p})",
    "dd.crono_img.sin_pasos": "el cronograma no tiene pasos de tiempo legibles",
    "dd.crono_img.demasiados_pasos": "demasiados pasos de tiempo ({n}, máximo {max_t})",
    "dd.crono_img.nombre_invalido": "nombre de señal no válido en la pista {k}: «{t}»",
    "dd.crono_img.nombre_repetido": "la señal «{s}» aparece repetida en el cronograma",
    "dd.crono_img.longitudes_distintas": "las señales no tienen el mismo número de pasos ({a} frente a {b})",
    "dd.crono_img.valor_invalido": "valor no válido «{v}» en la señal «{s}», paso {k} (solo 0, 1, X, Z)",
    "dd.crono_img.nombre_dudoso": "nombre de señal «{s}» con confianza baja ({p} %)",
    "dd.crono_img.niveles_dudosos": "la señal «{s}» tiene {n} paso(s) indeterminados (X/Z)",
    "dd.crono_img.csv_vacio": "el cronograma necesita cabecera con nombres de señales y al menos un paso",
    "dd.crono_img.csv_columnas": "la fila {k} tiene {a} columnas y la cabecera tiene {b}",
    "dd.crono_img.entrada_no_binaria": "la entrada «{s}» vale «{v}» en el paso {k}; las entradas del banco de pruebas deben ser 0 o 1",
    "dd.crono_img.senal_ausente": "la señal «{s}» no está en el cronograma",
}
registrar(TEXTOS)

MAX_PISTAS = 64
MAX_PASOS = 1024
_NOMBRE_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_.'-]{0,31}$")
_VALORES_VALIDOS = frozenset({"0", "1", "X", "Z"})


@dataclass(frozen=True)
class PistaImg:
    """Una señal (pista horizontal) extraída de la imagen del cronograma."""
    nombre: str
    niveles: tuple[str, ...]
    confianza: int = 100
    caja_nombre: tuple[int, int, int, int] = (0, 0, 0, 0)
    caja_traza: tuple[int, int, int, int] = (0, 0, 0, 0)


@dataclass(frozen=True)
class LecturaCronograma:
    senales: tuple[str, ...] = ()
    valores: tuple[tuple[str, ...], ...] = ()
    n_pasos: int = 0
    elementos: tuple[Elemento, ...] = ()
    error: str | None = None
    avisos: tuple[str, ...] = ()
    dudosas: tuple[str, ...] = ()

    @property
    def revisar(self) -> bool:
        return bool(self.error or self.avisos or self.dudosas)

    def a_csv(self) -> str:
        """Exporta el cronograma como CSV (una columna por señal, una fila por paso)."""
        if not self.senales or self.n_pasos <= 0:
            return ""
        buf = io.StringIO()
        w = csv.writer(buf, lineterminator="\n")
        w.writerow(self.senales)
        for t in range(self.n_pasos):
            w.writerow([col[t] for col in self.valores])
        return buf.getvalue()

    def texto(self) -> str:
        return self.a_csv()

    def a_vectores(self, entradas: Sequence[str], salidas: Sequence[str] = ()) -> tuple[Vector, ...]:
        """Convierte el cronograma en vectores de banco de pruebas (:class:`Vector`).

        Las entradas deben tomar valores binarios ``0``/``1``; en las salidas esperadas, ``X`` y
        ``Z`` se traducen a ``None`` (indiferente).
        """
        idx = {s: i for i, s in enumerate(self.senales)}
        for s in (*entradas, *salidas):
            if s not in idx:
                msg = _m("dd.crono_img.senal_ausente", s=s)
                raise con_detalle(ValidationError(f"INVALID_WAVEFORM: {msg}"), msg)
        out: list[Vector] = []
        for t in range(self.n_pasos):
            ent: list[tuple[str, int]] = []
            for s in entradas:
                v = self.valores[idx[s]][t]
                if v not in ("0", "1"):
                    msg = _m("dd.crono_img.entrada_no_binaria", s=s, v=v, k=t + 1)
                    raise con_detalle(ValidationError(f"INVALID_WAVEFORM: {msg}"), msg)
                ent.append((s, int(v)))
            esp: list[tuple[str, int | None]] = []
            for s in salidas:
                v = self.valores[idx[s]][t]
                esp.append((s, int(v) if v in ("0", "1") else None))
            out.append(Vector(entradas=tuple(ent), esperadas=tuple(esp)))
        return tuple(out)


def _normalizar_valor(v: str) -> str | None:
    s = v.strip().upper()
    if s in ("-", "?"):
        return "X"
    return s if s in _VALORES_VALIDOS else None


def leer_cronograma(
    pistas: Sequence[PistaImg],
    *,
    umbral: int = UMBRAL_CONFIANZA,
) -> LecturaCronograma:
    """Valida y estructura las pistas extraídas de una imagen de cronograma."""
    if not pistas:
        return LecturaCronograma(error=_m("dd.crono_img.sin_pistas"))
    if len(pistas) > MAX_PISTAS:
        return LecturaCronograma(
            error=_m("dd.crono_img.demasiadas_pistas", n=len(pistas), max_p=MAX_PISTAS)
        )

    senales: list[str] = []
    valores: list[tuple[str, ...]] = []
    elementos: list[Elemento] = []
    avisos: list[str] = []
    dudosas: list[str] = []
    n_pasos: int | None = None

    for k, p in enumerate(pistas, 1):
        nom = p.nombre.strip().replace(" ", "")
        if not nom or not _NOMBRE_RE.match(nom):
            return LecturaCronograma(error=_m("dd.crono_img.nombre_invalido", k=k, t=p.nombre))
        if nom in senales:
            return LecturaCronograma(error=_m("dd.crono_img.nombre_repetido", s=nom))
        if not p.niveles:
            return LecturaCronograma(error=_m("dd.crono_img.sin_pasos"))
        if len(p.niveles) > MAX_PASOS:
            return LecturaCronograma(
                error=_m("dd.crono_img.demasiados_pasos", n=len(p.niveles), max_t=MAX_PASOS)
            )
        if n_pasos is None:
            n_pasos = len(p.niveles)
        elif len(p.niveles) != n_pasos:
            return LecturaCronograma(
                error=_m("dd.crono_img.longitudes_distintas", a=n_pasos, b=len(p.niveles))
            )

        norm: list[str] = []
        n_ind = 0
        for t_idx, raw in enumerate(p.niveles, 1):
            val = _normalizar_valor(raw)
            if val is None:
                return LecturaCronograma(
                    error=_m("dd.crono_img.valor_invalido", v=raw, s=nom, k=t_idx)
                )
            if val in ("X", "Z"):
                n_ind += 1
            norm.append(val)

        senales.append(nom)
        valores.append(tuple(norm))
        dudoso = p.confianza < umbral
        if dudoso:
            dudosas.append(_m("dd.crono_img.nombre_dudoso", s=nom, p=p.confianza))
        if n_ind:
            avisos.append(_m("dd.crono_img.niveles_dudosos", s=nom, n=n_ind))
        x0, y0, x1, y1 = p.caja_nombre
        if x1 > x0 and y1 > y0:
            elementos.append(Elemento(nom, x0, y0, x1, y1, p.confianza, dudoso))
        tx0, ty0, tx1, ty1 = p.caja_traza
        if tx1 > tx0 and ty1 > ty0:
            elementos.append(Elemento("".join(norm), tx0, ty0, tx1, ty1,
                                      p.confianza if not n_ind else min(p.confianza, 50),
                                      n_ind > 0))

    return LecturaCronograma(
        senales=tuple(senales),
        valores=tuple(valores),
        n_pasos=n_pasos or 0,
        elementos=tuple(elementos),
        avisos=tuple(avisos),
        dudosas=tuple(dudosas),
    )


def confirmar_cronograma_csv(texto: str) -> LecturaCronograma:
    """Interpreta y valida el CSV editado por el usuario tras revisar un cronograma."""
    filas = [f for f in csv.reader(io.StringIO(texto.strip())) if any(c.strip() for c in f)]
    if len(filas) < 2:
        msg = _m("dd.crono_img.csv_vacio")
        raise con_detalle(ValidationError(f"INVALID_WAVEFORM: {msg}"), msg)
    cab = [c.strip() for c in filas[0]]
    datos = filas[1:]
    for k, fila in enumerate(datos, 2):
        if len(fila) != len(cab):
            msg = _m("dd.crono_img.csv_columnas", k=k, a=len(fila), b=len(cab))
            raise con_detalle(ValidationError(f"INVALID_WAVEFORM: {msg}"), msg)
    pistas = [
        PistaImg(nombre=cab[j], niveles=tuple(fila[j].strip() for fila in datos), confianza=100)
        for j in range(len(cab))
    ]
    lec = leer_cronograma(pistas)
    if lec.error is not None:
        raise con_detalle(ValidationError(f"INVALID_WAVEFORM: {lec.error}"), lec.error)
    return lec


__all__ = [
    "LecturaCronograma",
    "MAX_PASOS",
    "MAX_PISTAS",
    "PistaImg",
    "TEXTOS",
    "confirmar_cronograma_csv",
    "leer_cronograma",
]
