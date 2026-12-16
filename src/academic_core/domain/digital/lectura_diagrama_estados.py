# SPDX-License-Identifier: MIT
"""DL-11 §13.6: lectura de **diagramas de estados** (FSM Moore/Mealy) desde primitivas geométricas.

Dominio puro (sin OpenCV, sin Qt, sin ``float``): recibe los círculos de estado y los arcos
dirigidos con sus etiquetas OCR que extrae ``infrastructure/vision_diagrama_estados.py``,
infiere el tipo de máquina (Moore o Mealy), valida la buena forma con
:func:`academic_core.domain.digital.seq.fsm.diagnosticar` y construye la :class:`FSM` solo si
el diagrama es completo y determinista (falla cerrado si faltan transiciones o hay solapes).
"""
from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass

from academic_core.domain.digital.lectura import UMBRAL_CONFIANZA, Elemento
from academic_core.domain.digital.mensajes import m as _m
from academic_core.domain.digital.mensajes import registrar
from academic_core.domain.digital.seq import fsm as F
from academic_core.domain.digital.seq import texto as FT

TEXTOS = {
    "dd.fsm_img.sin_estados": "no se han encontrado estados (círculos) en la imagen",
    "dd.fsm_img.demasiados_estados": "demasiados estados detectados ({n}, máximo {max_e})",
    "dd.fsm_img.sin_arcos": "no se han encontrado transiciones entre estados",
    "dd.fsm_img.estado_sin_nombre": "un círculo en ({x}, {y}) no tiene nombre legible",
    "dd.fsm_img.estado_repetido": "el estado «{e}» aparece repetido",
    "dd.fsm_img.mezcla_moore_mealy": "hay salidas tanto dentro de los estados (Moore) como en los arcos (Mealy)",
    "dd.fsm_img.arco_fuera_rango": "un arco apunta a un estado inexistente ({o} → {d})",
    "dd.fsm_img.arco_sin_etiqueta": "el arco {o} → {d} no tiene etiqueta legible",
    "dd.fsm_img.etiqueta_no_valida": "etiqueta de arco no válida en {o} → {d}: «{t}»",
    "dd.fsm_img.ancho_entrada": "las condiciones de los arcos no tienen el mismo número de bits ({a} frente a {b})",
    "dd.fsm_img.ancho_salida": "las salidas no tienen el mismo número de bits ({a} frente a {b})",
    "dd.fsm_img.inicial_supuesto": "no se vio flecha de inicio: se supone «{e}» como estado inicial",
    "dd.fsm_img.estado_dudoso": "estado «{e}» con confianza baja ({p} %)",
    "dd.fsm_img.arco_dudoso": "arco {o} → {d} («{t}») con confianza baja ({p} %)",
    "dd.fsm_img.bits_corregidos": "en «{t}» se interpretaron letras ambiguas (O/I/l) como bits",
    "dd.fsm_img.diagrama_incompleto": "el diagrama leído no está completo o tiene solapes: {lista}",
    "dd.fsm_img.mealy_sin_salida_arco": "en una máquina de Mealy el arco {o} → {d} no trae salida",
    "dd.fsm_img.moore_sin_salida_estado": "en una máquina de Moore el estado «{e}» no trae salida",
}
registrar(TEXTOS)

MAX_ESTADOS_IMG = 32
_NOMBRE_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_.'+-]{0,31}$")
_MAPA_BITS = str.maketrans({"O": "0", "o": "0", "D": "0", "l": "1", "I": "1", "|": "1", "x": "-", "X": "-", "*": "-"})


@dataclass(frozen=True)
class EstadoImg:
    """Un círculo de estado detectado en la imagen."""
    cx: int
    cy: int
    r: int
    texto: str
    confianza: int = 100
    doble: bool = False


@dataclass(frozen=True)
class ArcoImg:
    """Una flecha dirigida entre los índices ``origen`` y ``destino`` de ``estados``."""
    origen: int
    destino: int
    texto: str
    confianza: int = 100
    caja: tuple[int, int, int, int] = (0, 0, 0, 0)


@dataclass(frozen=True)
class LecturaDiagramaEstados:
    tipo: str = "moore"
    estados: tuple[str, ...] = ()
    inicial: str = ""
    entradas: tuple[str, ...] = ()
    salidas: tuple[str, ...] = ()
    salidas_moore: tuple[tuple[str, str], ...] = ()
    arcos: tuple[tuple[str, str, str, str], ...] = ()
    fsm: F.FSM | None = None
    elementos: tuple[Elemento, ...] = ()
    error: str | None = None
    avisos: tuple[str, ...] = ()
    dudosas: tuple[str, ...] = ()

    @property
    def revisar(self) -> bool:
        return bool(self.error or self.avisos or self.dudosas)

    def texto(self) -> str:
        """Representación textual editable en el formato canónico de ``seq/texto.py``."""
        if self.fsm is not None:
            return FT.a_texto(self.fsm)
        if not self.estados:
            return ""
        n_comb = 1 << len(self.entradas)
        lin = [
            f"tipo: {self.tipo}",
            f"entradas: {' '.join(self.entradas) or '-'}",
            f"salidas: {' '.join(self.salidas) or '-'}",
            f"inicial: {self.inicial or self.estados[0]}",
        ]
        sal_m = dict(self.salidas_moore)
        por_o: dict[tuple[str, int], tuple[str, str]] = {}
        for o, cond, d, sal in self.arcos:
            if not self.entradas:
                por_o[(o, 0)] = (d, sal)
            else:
                for c in _expandir_patron(cond):
                    por_o[(o, c)] = (d, sal)
        for e in self.estados:
            sigs = [por_o.get((e, c), ("?", ""))[0] for c in range(n_comb)]
            if self.tipo == "moore":
                sal_txt = sal_m.get(e, "?" if self.salidas else "-")
            else:
                sal_txt = " ".join(
                    por_o.get((e, c), ("?", "?"))[1] or ("?" if self.salidas else "-")
                    for c in range(n_comb)
                )
            lin.append(f"{e} | {' '.join(sigs)} | {sal_txt}")
        return "\n".join(lin) + "\n"


def _expandir_patron(patron: str) -> list[int]:
    if not patron or patron == "-":
        return [0]
    res = [0]
    for ch in patron:
        if ch == "0":
            res = [v * 2 for v in res]
        elif ch == "1":
            res = [v * 2 + 1 for v in res]
        elif ch == "-":
            res = [v * 2 for v in res] + [v * 2 + 1 for v in res]
    return res


def _limpiar_bits(bruto: str, *, permitir_guion: bool) -> tuple[str | None, bool]:
    s = bruto.strip().replace(" ", "")
    if not s:
        return None, False
    permitidos = set("01-") if permitir_guion else set("01")
    if all(ch in permitidos for ch in s):
        return s, False
    corr = s.translate(_MAPA_BITS)
    if all(ch in permitidos for ch in corr):
        return corr, True
    return None, False


def _parsear_estado(texto: str) -> tuple[str | None, str | None, bool]:
    """Devuelve ``(nombre, salida_moore_o_None, bits_corregidos)``."""
    t = texto.strip()
    if not t:
        return None, None, False
    for sep in ("/", "|", "\n"):
        if sep in t:
            izq, der = t.split(sep, 1)
            nom = izq.strip().replace(" ", "")
            bits, corr = _limpiar_bits(der, permitir_guion=False)
            if not nom or not _NOMBRE_RE.match(nom) or bits is None:
                return None, None, False
            return nom, bits, corr
    partes = t.split()
    if len(partes) == 2:
        nom = partes[0].strip()
        bits, corr = _limpiar_bits(partes[1], permitir_guion=False)
        if _NOMBRE_RE.match(nom) and bits is not None:
            return nom, bits, corr
    nom = t.replace(" ", "")
    if not _NOMBRE_RE.match(nom):
        return None, None, False
    return nom, None, False


def _parsear_etiqueta_arco(texto: str) -> tuple[list[tuple[str, str | None]] | None, bool]:
    """Interpreta etiquetas de arco como ``'0'``, ``'0, 1'``, ``'1/0'``, ``'00/10, 01/00'``."""
    t = texto.strip()
    if not t:
        return None, False
    trozos = [p.strip() for p in re.split(r"[,;]+", t) if p.strip()]
    if not trozos:
        return None, False
    salida_global: str | None = None
    corr_alguna = False
    # caso «0, 1 / 0»: una sola barra al final compartida por todas las condiciones
    if "/" in t and t.count("/") == 1 and "," in t.split("/", 1)[0]:
        izq, der = t.split("/", 1)
        sal, c_sal = _limpiar_bits(der, permitir_guion=False)
        if sal is None:
            return None, False
        corr_alguna = corr_alguna or c_sal
        salida_global = sal
        trozos = [p.strip() for p in re.split(r"[,;]+", izq) if p.strip()]
    out: list[tuple[str, str | None]] = []
    for tr in trozos:
        if "/" in tr:
            izq, der = tr.split("/", 1)
            cond, c_c = _limpiar_bits(izq, permitir_guion=True)
            sal, c_s = _limpiar_bits(der, permitir_guion=False)
            if cond is None or sal is None:
                return None, False
            corr_alguna = corr_alguna or c_c or c_s
            out.append((cond, sal))
        else:
            cond, c_c = _limpiar_bits(tr, permitir_guion=True)
            if cond is None:
                return None, False
            corr_alguna = corr_alguna or c_c
            out.append((cond, salida_global))
    return out, corr_alguna


def _nombres_senales(prefijo: str, n: int) -> tuple[str, ...]:
    if n <= 0:
        return ()
    if n == 1:
        return (prefijo,)
    return tuple(f"{prefijo}{n - 1 - i}" for i in range(n))


def leer_diagrama_estados(
    estados: Sequence[EstadoImg],
    arcos: Sequence[ArcoImg],
    *,
    inicial: int | None = None,
    umbral: int = UMBRAL_CONFIANZA,
) -> LecturaDiagramaEstados:
    """Construye y valida un diagrama de estados a partir de sus círculos y arcos."""
    if not estados:
        return LecturaDiagramaEstados(error=_m("dd.fsm_img.sin_estados"))
    if len(estados) > MAX_ESTADOS_IMG:
        return LecturaDiagramaEstados(
            error=_m("dd.fsm_img.demasiados_estados", n=len(estados), max_e=MAX_ESTADOS_IMG)
        )
    if not arcos:
        return LecturaDiagramaEstados(error=_m("dd.fsm_img.sin_arcos"))

    nombres: list[str] = []
    salidas_moore: dict[str, str] = {}
    elementos: list[Elemento] = []
    avisos: list[str] = []
    dudosas: list[str] = []

    for est in estados:
        nom, sal, corr = _parsear_estado(est.texto)
        if nom is None:
            return LecturaDiagramaEstados(
                error=_m("dd.fsm_img.estado_sin_nombre", x=est.cx, y=est.cy)
            )
        if nom in nombres:
            return LecturaDiagramaEstados(error=_m("dd.fsm_img.estado_repetido", e=nom))
        nombres.append(nom)
        if sal is not None:
            salidas_moore[nom] = sal
        dudoso = est.confianza < umbral or corr
        if est.confianza < umbral:
            dudosas.append(_m("dd.fsm_img.estado_dudoso", e=nom, p=est.confianza))
        if corr:
            avisos.append(_m("dd.fsm_img.bits_corregidos", t=est.texto))
        elementos.append(Elemento(
            est.texto.strip(), est.cx - est.r, est.cy - est.r, est.cx + est.r, est.cy + est.r,
            est.confianza, dudoso,
        ))

    arcos_parsed: list[tuple[str, str, str, str | None]] = []
    hay_sal_mealy = False
    for arc in arcos:
        if not (0 <= arc.origen < len(nombres) and 0 <= arc.destino < len(nombres)):
            return LecturaDiagramaEstados(
                error=_m("dd.fsm_img.arco_fuera_rango", o=arc.origen, d=arc.destino)
            )
        o_nom, d_nom = nombres[arc.origen], nombres[arc.destino]
        if not arc.texto.strip():
            return LecturaDiagramaEstados(
                error=_m("dd.fsm_img.arco_sin_etiqueta", o=o_nom, d=d_nom)
            )
        pares, corr = _parsear_etiqueta_arco(arc.texto)
        if pares is None:
            return LecturaDiagramaEstados(
                error=_m("dd.fsm_img.etiqueta_no_valida", o=o_nom, d=d_nom, t=arc.texto)
            )
        dudoso = arc.confianza < umbral or corr
        if arc.confianza < umbral:
            dudosas.append(_m("dd.fsm_img.arco_dudoso", o=o_nom, d=d_nom, t=arc.texto, p=arc.confianza))
        if corr:
            avisos.append(_m("dd.fsm_img.bits_corregidos", t=arc.texto))
        x0, y0, x1, y1 = arc.caja
        if x1 > x0 and y1 > y0:
            elementos.append(Elemento(arc.texto.strip(), x0, y0, x1, y1, arc.confianza, dudoso))
        for cond, sal in pares:
            if sal is not None:
                hay_sal_mealy = True
            arcos_parsed.append((o_nom, cond, d_nom, sal))

    if salidas_moore and hay_sal_mealy:
        return LecturaDiagramaEstados(error=_m("dd.fsm_img.mezcla_moore_mealy"))

    tipo = "mealy" if hay_sal_mealy else "moore"

    # Validar anchura de condiciones de entrada
    anchos_ent = {len(cond) for _o, cond, _d, _s in arcos_parsed}
    if len(anchos_ent) > 1:
        a, b = sorted(anchos_ent)[:2]
        return LecturaDiagramaEstados(error=_m("dd.fsm_img.ancho_entrada", a=a, b=b))
    n_ent = next(iter(anchos_ent)) if anchos_ent else 0
    entradas = _nombres_senales("X", n_ent)

    # Validar anchura y presencia de salidas
    if tipo == "mealy":
        for o_nom, _cond, d_nom, sal in arcos_parsed:
            if sal is None:
                return LecturaDiagramaEstados(
                    error=_m("dd.fsm_img.mealy_sin_salida_arco", o=o_nom, d=d_nom)
                )
        anchos_sal = {len(sal) for _o, _c, _d, sal in arcos_parsed if sal is not None}
    else:
        if salidas_moore and len(salidas_moore) < len(nombres):
            falt = next(n for n in nombres if n not in salidas_moore)
            return LecturaDiagramaEstados(error=_m("dd.fsm_img.moore_sin_salida_estado", e=falt))
        anchos_sal = {len(sal) for sal in salidas_moore.values()}
    if len(anchos_sal) > 1:
        a, b = sorted(anchos_sal)[:2]
        return LecturaDiagramaEstados(error=_m("dd.fsm_img.ancho_salida", a=a, b=b))
    n_sal = next(iter(anchos_sal)) if anchos_sal else 0
    salidas = _nombres_senales("Z", n_sal)

    # Estado inicial
    if inicial is not None and 0 <= inicial < len(nombres):
        estado_ini = nombres[inicial]
    else:
        dobles = [i for i, e in enumerate(estados) if e.doble]
        if len(dobles) == 1:
            estado_ini = nombres[dobles[0]]
        else:
            estado_ini = nombres[0]
            avisos.append(_m("dd.fsm_img.inicial_supuesto", e=estado_ini))

    arcos_fsm = [F.Arco(o, cond, d, sal or "") for o, cond, d, sal in arcos_parsed]
    sal_moore_dict = {n: salidas_moore.get(n, "") for n in nombres}
    diag = F.diagnosticar(
        tipo, entradas, salidas, nombres, estado_ini, arcos_fsm,
        salidas_moore=sal_moore_dict if tipo == "moore" else None,
    )
    fsm_obj: F.FSM | None = None
    if diag.bien_formada:
        fsm_obj = F.desde_arcos(
            tipo, entradas, salidas, nombres, estado_ini, arcos_fsm,
            salidas_moore=sal_moore_dict if tipo == "moore" else None,
        )
        for av in diag.mensajes:
            avisos.append(av)
    else:
        avisos.append(_m("dd.fsm_img.diagrama_incompleto", lista="; ".join(str(x) for x in diag.mensajes)))

    return LecturaDiagramaEstados(
        tipo=tipo,
        estados=tuple(nombres),
        inicial=estado_ini,
        entradas=entradas,
        salidas=salidas,
        salidas_moore=tuple((n, sal_moore_dict[n]) for n in nombres) if tipo == "moore" else (),
        arcos=tuple((o, cond, d, sal or "") for o, cond, d, sal in arcos_parsed),
        fsm=fsm_obj,
        elementos=tuple(elementos),
        avisos=tuple(avisos),
        dudosas=tuple(dudosas),
    )


__all__ = [
    "ArcoImg",
    "EstadoImg",
    "LecturaDiagramaEstados",
    "MAX_ESTADOS_IMG",
    "TEXTOS",
    "leer_diagrama_estados",
]
