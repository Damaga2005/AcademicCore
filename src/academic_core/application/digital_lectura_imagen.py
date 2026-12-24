# SPDX-License-Identifier: MIT
"""DL-11 §13.6 (opción D): una **expresión** o una **tabla de verdad** desde una imagen.

Une la visión local (``infrastructure/vision.py``: OpenCV + Tesseract, sin red) con la
lectura del dominio (``domain/digital/lectura.py``). El resultado es siempre un
**borrador** con el rótulo «Reconocido automáticamente — revisa» (§13.5): la persona lo
corrige y lo confirma antes de usarlo; nada se simula ni se guarda desde aquí.

- ``leer_expresion``: una línea de texto (``F = A̅·B + …``, también cadenas
  ``F = X = Y``). Las barras de negación se buscan en la imagen, porque el OCR no las ve.
- ``leer_tabla``: una tabla con cabecera (nombres) y filas de 0/1/X, con o sin rejilla.
- ``leer_esquema``: un esquema de puertas IEC (rectángulos con «&», «≥1», «=1», «1»),
  como el que exporta esta app (DL-11 corte 5): da la lista de puertas como texto
  editable; ``confirmar_esquema`` la vuelve expresiones y ``esquema_a_diseno``, circuito.
- ``comparar``: si se da la expresión o la tabla del enunciado, dice si lo leído es la
  misma función (§13.4, paso 7) y, si no, en qué combinación difiere.

Las dependencias son opcionales: si faltan, ``VisionNoDisponible`` dice qué instalar.
El reconocimiento puede tardar: se llama desde un hilo aparte con una ``Cancelacion``.
"""
from __future__ import annotations

import hashlib
import math
import re
import string
from dataclasses import dataclass, replace

from academic_core.domain.digital import lectura as L
from academic_core.domain.digital import lectura_cronograma as LC
from academic_core.domain.digital import lectura_diagrama_estados as LDE
from academic_core.domain.digital import lectura_esquema as LE
from academic_core.domain.digital.boolean import (
    BoolExpr,
    parse_expr,
    sigma_texto,
    sop_canonica,
    to_text,
    variables,
)
from academic_core.domain.digital.boolean.equiv import Equivalencia, equivalencia
from academic_core.domain.digital.boolean.truth import TruthTable
from academic_core.domain.digital.mensajes import campo as _campo
from academic_core.domain.digital.mensajes import m as _m
from academic_core.domain.digital.mensajes import registrar
from academic_core.domain.digital.mensajes import valor as _v
from academic_core.errors import InfrastructureError
from academic_core.infrastructure import vision as V

#: plantillas de los textos de este módulo (DL-13, `mensajes`)
TEXTOS = {
    "app.lectura_imagen.no_ve_rejilla_mapa": "no se ve la rejilla del mapa (las celdas tienen que estar recuadradas)",
    "app.lectura_imagen.tabla_tiene_varias_salidas": "la tabla tiene varias salidas: di cuál se compara",
    "app.lectura_imagen.dos_tablas_tienen_variables": "las dos tablas tienen variables distintas",
    "app.lectura_imagen.expresion_usa_no_estan": "la expresión usa {v}, que no están en la tabla",
    "app.lectura_imagen.no_hay_imagen": "no hay imagen",
    "app.lectura_imagen.hacen_falta_cuatro_esquinas": "hacen falta cuatro esquinas",
    "app.lectura_imagen.no_hay_imagen_2": "no hay imagen",
    "app.lectura_imagen.imagen_pasa_50_mib": "la imagen pasa de 50 MiB",
    "app.lectura_imagen.tipo_desconocido": "tipo desconocido: {tipo}",
    "app.lectura_imagen.escribe_expresion": "escribe una expresión",
    "app.lectura_imagen.hay_sin_nada_lado": "hay un «=» sin nada a un lado",
    "app.lectura_imagen.tramo_no_misma_funcion": "el tramo {k} no es la misma función que el 1: corrige la lectura",
    "app.lectura_imagen.mapa_no_ha_leido": "el mapa no se ha leído",
    "app.lectura_imagen.mapa_esta_vacio": "el mapa está vacío",
    "app.lectura_imagen.tabla_no_tiene_salida": "la tabla no tiene la salida {s}",
    # añadidas con el convertidor (DL-13 corte 21)
    "app.lectura_imagen.a.reconocido_automaticamente_revisa": "Reconocido automáticamente — revisa",
    "app.lectura_imagen.a.tabla_no_puede_leer": "la tabla no se puede leer",
    "app.lectura_imagen.a.mapa_no_puede_leer": "el mapa no se puede leer",
    # esquemas de puertas (DL-11 corte 5)
    "app.lectura_imagen.esquema_no_leido": "el esquema no se ha leído",
    "app.lectura_imagen.salida_no_esta": "el esquema no tiene la salida {s}",
    "app.lectura_imagen.esquema_secuencial": "el esquema tiene memoria ({e}): sus salidas dependen del estado y no son una función de las entradas; ábrelo en el editor",
    # diagramas de estados y cronogramas (DL-11 §13.6)
    "app.lectura_imagen.fsm_no_leida": "el diagrama de estados no se ha leído",
    "app.lectura_imagen.crono_no_leido": "el cronograma no se ha leído",
}
registrar(TEXTOS)

ESTADO = _m("app.lectura_imagen.a.reconocido_automaticamente_revisa")
_CUERPO = "01Xx-|"
# una línea; si no se puede interpretar, «línea en bruto» como respaldo (lo que lea
# el respaldo sale siempre con aviso: con él solo hubo lecturas basura sin marcar)
_PSM = (7, 13)       # lo que puede haber en el cuerpo de una tabla de verdad
# lo que puede ser un símbolo leído uno a uno (lectura de último recurso de una expresión)
_LETRAS = string.ascii_letters
#: cómo pasa a la notación del lector un signo leído por su forma
_GLIFO_LOGICO = {"∨": "|", "∧": "&"}
_SIMBOLOS = string.ascii_letters + string.digits + "+()='"


@dataclass(frozen=True)
class BorradorExpresion:
    lectura: L.LecturaExpresion
    imagen_sha256: str
    estado: str = ESTADO
    #: glifos y barras en coordenadas de la imagen leída, para superponerlos (§13.4 paso 3)
    elementos: tuple[L.Elemento, ...] = ()


@dataclass(frozen=True)
class BorradorTabla:
    lectura: L.LecturaTabla
    celdas: tuple[tuple[str, ...], ...]       # lo que el OCR leyó en cada celda
    imagen_sha256: str
    estado: str = ESTADO
    #: celdas (rejilla) o fichas (tabla de texto) en coordenadas de la imagen leída
    elementos: tuple[L.Elemento, ...] = ()


def _pct(confianza: float) -> int:
    """Confianza del OCR → % entero para el dominio (sin coma flotante). Se trunca hacia
    abajo: el redondeo solo puede volver un glifo más dudoso, nunca menos."""
    return max(0, min(100, math.floor(confianza)))


def _sha(datos: bytes) -> str:
    return hashlib.sha256(bytes(datos)).hexdigest()


def _tramo(cancelacion: V.Cancelacion | None, desde: int, hasta: int) -> None:
    if cancelacion is not None:
        cancelacion.tramo(desde, hasta)


def leer_expresion(datos: bytes, *, cancelacion: V.Cancelacion | None = None,
                   umbral: int = L.UMBRAL_CONFIANZA) -> BorradorExpresion:
    """Imagen de **una línea** con una expresión (o una cadena de igualdades)."""
    V.exigir()
    gris = V.cargar(datos)
    img, f = V.escalar_para_ocr(gris)
    comps = [L.Componente(c.x0, c.y0, c.x1, c.y1)
             for c in V.componentes_con_barras_pegadas(V.tinta(img))]
    # el OCR va sobre la imagen sin barras (con ellas, sus cajas por carácter no sirven)
    limpia = V.borrar(img, [V.Caja(b.x0, b.y0, b.x1, b.y1) for b in L.barras(comps)])
    # «⊕» por su forma (el OCR lo lee «O», «@», «e»…): se borra antes del OCR y se pone
    # luego en su sitio, con su caja
    xors = [V.Caja(c.x0, c.y0, c.x1, c.y1) for c in comps if V.es_xor(img, V.Caja(c.x0, c.y0, c.x1, c.y1))]
    if xors:
        limpia = V.borrar(limpia, xors)
    # «∨ ∧ ¬» por su forma (el OCR los lee «V», «A», «→»…: medido en Bristol COMSM1302): se
    # borran antes del OCR y se ponen luego como «| & ¬»; la lectura queda marcada
    logicos = []
    for c in comps:
        caja = V.Caja(c.x0, c.y0, c.x1, c.y1)
        if caja not in xors:
            sg = V.signo_logico(img, caja)
            if sg is not None:
                logicos.append((caja, sg))
    if logicos:
        limpia = V.borrar(limpia, [c for c, _sg in logicos])
    xors_y_logicos = [(c, "⊕") for c in xors] + logicos
    lecturas = []
    terminos_leidos: list[L.LecturaExpresion] = []
    modos = (*_PSM, 6)   # psm 6 rescata tipografías donde 7/13 no leen nada (medido: Toronto ECE241)
    for i, psm in enumerate(modos):
        _tramo(cancelacion, 10 + 80 * i // len(modos), 10 + 80 * (i + 1) // len(modos))
        try:
            gl = V.glifos(limpia, psm=psm, cancelacion=cancelacion)
        except (V.VisionNoDisponible, V.Cancelado):
            raise
        except InfrastructureError:
            continue          # este modo se agotó: se prueba el siguiente o el respaldo
        glifos = [L.Glifo(g.texto, g.caja.x0, g.caja.y0, g.caja.x1, g.caja.y1, _pct(g.confianza),
                          g.palabra) for g in gl]
        if xors_y_logicos:
            glifos = sorted(glifos + [L.Glifo(_GLIFO_LOGICO.get(sg, sg), c.x0, c.y0, c.x1, c.y1, 100, 0)
                                      for c, sg in xors_y_logicos], key=lambda g: g.x0)
        # «f(a,b,c) = Σm(…) + Σd(…)»: la forma de lista de términos va antes (los números de
        # la lista no son notación booleana y la lectura normal fallaría)
        terminos = L.leer_terminos(glifos, umbral=umbral)
        if terminos is not None:
            terminos_leidos.append(terminos)
            if terminos.expr is not None:
                break
            continue
        lecturas.append(L.leer_expresion(glifos, comps, umbral=umbral))
        if lecturas[-1].expr is not None:
            break               # este modo se pudo interpretar: no hace falta respaldo
    if not any(t.expr is not None for t in terminos_leidos):
        # la lista de términos a tamaño natural: al ampliar para el OCR, algunas
        # cifras se parten («8» en dos glifos) y la lista no cuadra (medido: Σ de
        # Toronto ECE241, psm 6 sin escalar lee la línea entera)
        try:
            gl6 = V.glifos(gris, psm=6, cancelacion=cancelacion)
        except (V.VisionNoDisponible, V.Cancelado):
            raise
        except InfrastructureError:
            gl6 = []
        if gl6:
            t6 = L.leer_terminos(
                [L.Glifo(g.texto, g.caja.x0, g.caja.y0, g.caja.x1, g.caja.y1, _pct(g.confianza), g.palabra)
                 for g in gl6], umbral=umbral)
            if t6 is not None:
                terminos_leidos.append(t6)
    if terminos_leidos:
        _tramo(cancelacion, 90, 100)
        lec = L.elegir_lectura(terminos_leidos)
        elems = tuple(replace(e, x0=math.floor(e.x0 / f), y0=math.floor(e.y0 / f),
                              x1=math.ceil(e.x1 / f), y1=math.ceil(e.y1 / f))
                      for e in lec.elementos)
        return BorradorExpresion(lec, _sha(datos), elementos=elems)
    if all(lec.expr is None for lec in lecturas) and comps:
        # segundo intento de línea entera aislando los «+» por su forma (medido: IIT Bombay
        # EE206 Q3a, donde Tesseract parte «+» en «4+»): se borran antes del OCR y se reinsertan
        ya_geom = set(xors) | {c for c, _sg in logicos}
        mas = [V.Caja(c.x0, c.y0, c.x1, c.y1) for c in comps
               if V.Caja(c.x0, c.y0, c.x1, c.y1) not in ya_geom
               and V.es_mas(limpia, V.Caja(c.x0, c.y0, c.x1, c.y1))]
        if mas:
            limpia_mas = V.borrar(limpia, mas)
            geom_mas = xors_y_logicos + [(c, "+") for c in mas]
            for psm in (7, 6):
                try:
                    gl_m = V.glifos(limpia_mas, psm=psm, cancelacion=cancelacion)
                except (V.VisionNoDisponible, V.Cancelado):
                    raise
                except InfrastructureError:
                    continue
                glifos_m = sorted(
                    [L.Glifo(g.texto, g.caja.x0, g.caja.y0, g.caja.x1, g.caja.y1, _pct(g.confianza),
                             g.palabra) for g in gl_m]
                    + [L.Glifo(_GLIFO_LOGICO.get(sg, sg), c.x0, c.y0, c.x1, c.y1, 100, 0)
                       for c, sg in geom_mas],
                    key=lambda g: g.x0,
                )
                lec_m = L.leer_expresion(glifos_m, comps, umbral=umbral)
                lecturas.append(lec_m)
                if lec_m.expr is not None:
                    break
    if all(lec.expr is None for lec in lecturas) and comps:
        # último recurso: cada símbolo por separado (el OCR de la línea entera falla con
        # algunas tipografías cursivas: «+» leído «4», cajas corridas, «·» comidos)
        gl = []
        comps2 = list(comps)
        simbolos = L.simbolos_de_linea(comps)
        iguales = [k for k, (_c, forma) in enumerate(simbolos) if forma == "="]
        nombre_hasta = iguales[0] if len(iguales) == 1 else 0
        # la línea base de las letras: una letra o cifra que no se apoya en ella no lo es
        # (medido: el «•» de 6.004 leído «x», en lo alto de la línea)
        altos = [y1 - y0 for (_x0, y0, _x1, y1), forma in simbolos if forma is None]
        grandes = sorted(b for (_a, _y0, _c, b), forma in simbolos
                         if forma is None and 2 * (b - _y0) >= max(altos, default=0))
        base = grandes[len(grandes) // 2] if grandes else None
        alto = max(altos, default=0)
        for k, ((x0, y0, x1, y1), forma) in enumerate(simbolos):
            caja = V.Caja(x0, y0, x1, y1)
            dentro = [sg for x, sg in xors_y_logicos
                      if x.x0 <= (x0 + x1) // 2 <= x.x1 and x.y0 <= (y0 + y1) // 2 <= x.y1]
            if forma is None and dentro:
                t, conf = _GLIFO_LOGICO.get(dentro[0], dentro[0]), 100.0
            elif forma is None and k >= nombre_hasta and V.es_mas(limpia, caja):
                t, conf = "+", 100.0
            elif forma is None:
                # el nombre, antes del único «=»: letras (y cifras tras la primera)
                lista = (_LETRAS if k == 0 else _LETRAS + "0123456789") if k < nombre_hasta \
                    else _SIMBOLOS
                try:
                    t, conf = V.simbolo(limpia, caja, lista, cancelacion=cancelacion)
                except V.VisionNoDisponible:
                    raise
                except InfrastructureError:
                    t, conf = "?", 0.0      # sin leer: la lectura falla cerrado
                if len(t) > 1 and len(set(t.upper())) == 1:
                    t = t[0].upper()        # «Cc», «XxX»: la misma letra repetida
                if t.isalnum() and base is not None and 4 * (base - y1) > alto:
                    t = "?"                 # sin leer: la lectura falla cerrado
            else:
                t, conf = forma, 100.0
            if 1 < len(t) <= 3 and k >= nombre_hasta:
                # dos o tres signos que se tocan («(A»): se reparte la caja a partes iguales
                # (también en los componentes, para que cada parte sea un símbolo)
                paso = (x1 - x0) / len(t)
                barras_ = set(L.barras(comps2))
                comps2 = [c for c in comps2 if c in barras_
                          or not (x0 <= c.x0 and c.x1 <= x1 and y0 <= c.y0 and c.y1 <= y1)]
                for j, ch in enumerate(t):
                    a, b = x0 + round(j * paso), x0 + round((j + 1) * paso)
                    gl.append(L.Glifo(ch, a, y0, b, y1, _pct(conf), 0))
                    comps2.append(L.Componente(a, y0, b - 1, y1))
                continue
            gl.append(L.Glifo(t or "?", x0, y0, x1, y1, _pct(conf), 0))
        lecturas.append(L.leer_expresion(gl, comps2, umbral=umbral))
    if not lecturas:
        lecturas.append(L.leer_expresion([], comps, umbral=umbral))
    _tramo(cancelacion, 90, 100)
    lec = L.elegir_lectura(lecturas)
    if logicos:
        signos = "".join(sorted({sg for _c, sg in logicos}))
        lec = replace(lec, avisos=lec.avisos + (L.aviso_signos_por_forma(signos),))
    # las cajas se midieron en la imagen ampliada para el OCR: se devuelven a la original
    elems = tuple(replace(e, x0=math.floor(e.x0 / f), y0=math.floor(e.y0 / f),
                          x1=math.ceil(e.x1 / f), y1=math.ceil(e.y1 / f))
                  for e in lec.elementos)
    return BorradorExpresion(lec, _sha(datos), elementos=elems)


def leer_tabla(datos: bytes, *, cancelacion: V.Cancelacion | None = None,
               umbral: int = L.UMBRAL_CONFIANZA) -> BorradorTabla:
    """Imagen de una tabla de verdad (cabecera + filas)."""
    V.exigir()
    gris = V.cargar(datos)
    rejilla = _sin_columnas_vacias(_sin_fila_de_grupo(V.celdas(gris)))
    rejilla = _huecos_de_tabla(rejilla)
    if cancelacion is not None:
        cancelacion.comprobar()
    if len(rejilla) < 3 or len(rejilla[0]) < 2:
        # sin celdas (o tan pocas que no son una tabla): una tabla escrita como texto (``A B | F`` y filas de cifras)
        _tramo(cancelacion, 15, 95)
        filas = V.filas_de_texto(gris, lista_blanca_cuerpo=_CUERPO, cancelacion=cancelacion)
        lec = L.leer_tabla_texto(
            [[L.Ficha(f.texto, f.caja.x0, f.caja.x1, _pct(f.confianza), f.agujeros) for f in fila]
             for fila in filas], umbral=umbral)
        marcadas = set(lec.marcadas)
        elems = tuple(L.Elemento(f.texto, f.caja.x0, f.caja.y0, f.caja.x1, f.caja.y1,
                                 _pct(f.confianza), (i, j) in marcadas)
                      for i, fila in enumerate(filas) for j, f in enumerate(fila))
        return BorradorTabla(lec, tuple(tuple(f.texto for f in fila) for fila in filas),
                             _sha(datos), elementos=elems)
    _tramo(cancelacion, 15, 95)

    def leer(rejilla):
        textos = V.texto_de_celdas(gris, rejilla, cancelacion=cancelacion)
        # cabecera con subíndices (``In₁``, ``PS₀``): el OCR de la celda entera lee la cifra
        # pequeña como «i», «j», «o», «;» o «,»; se lee aparte, solo con cifras
        for k, caja in enumerate(rejilla[0]):
            if caja is not None:
                sub = V.subindice(gris, caja, cancelacion=cancelacion)
                if sub is not None:
                    textos[0][k] = sub
        return textos, L.leer_tabla([[L.Celda(t, _pct(c)) for t, c in fila] for fila in textos],
                                    umbral=umbral)
    textos, lec = leer(rejilla)
    if lec.tabla is None:
        # ¿una tabla sin marco de fuera? (cabecera, última fila o columnas de los lados abiertas)
        otra = _extender_tabla(gris, rejilla)
        if otra is not rejilla:
            textos2, lec2 = leer(otra)
            if lec2.tabla is not None:
                rejilla, textos, lec = otra, textos2, lec2
    if lec.tabla is None:
        # respaldo por filas de texto si la rejilla hallada era espuria (p. ej. huecos de ceros
        # o separadores de una tabla sin líneas horizontales entre filas)
        filas_txt = V.filas_de_texto(gris, lista_blanca_cuerpo=_CUERPO, cancelacion=cancelacion)
        lec_txt = L.leer_tabla_texto(
            [[L.Ficha(f.texto, f.caja.x0, f.caja.x1, _pct(f.confianza), f.agujeros) for f in fila]
             for fila in filas_txt], umbral=umbral)
        if lec_txt.tabla is not None:
            _tramo(cancelacion, 95, 100)
            marcadas_t = set(lec_txt.marcadas)
            elems_t = tuple(L.Elemento(f.texto, f.caja.x0, f.caja.y0, f.caja.x1, f.caja.y1,
                                       _pct(f.confianza), (i, j) in marcadas_t)
                            for i, fila in enumerate(filas_txt) for j, f in enumerate(fila))
            return BorradorTabla(lec_txt, tuple(tuple(f.texto for f in fila) for fila in filas_txt),
                                 _sha(datos), elementos=elems_t)
    _tramo(cancelacion, 95, 100)
    marcadas = set(lec.marcadas)
    elems = tuple(L.Elemento(t, caja.x0, caja.y0, caja.x1, caja.y1, _pct(c),
                             (r, k) in marcadas or (bool(t.strip()) and _pct(c) < umbral))
                  for r, (fila_c, fila_t) in enumerate(zip(rejilla, textos))
                  for k, (caja, (t, c)) in enumerate(zip(fila_c, fila_t)) if caja is not None)
    return BorradorTabla(lec, tuple(tuple(t for t, _c in fila) for fila in textos),
                         _sha(datos), elementos=elems)


@dataclass(frozen=True)
class BorradorKarnaugh:
    lectura: L.LecturaKarnaugh
    celdas: tuple[tuple[str, ...], ...]       # lo que el OCR leyó en cada celda
    rotulos: tuple[str, ...]                  # lo leído alrededor (nombres, códigos, letras)
    imagen_sha256: str
    estado: str = ESTADO
    elementos: tuple[L.Elemento, ...] = ()


_VALOR_MAPA = re.compile(r"[01Xx-]|[01]{2}")


def _con_esquina(rejilla):
    """La esquina de un mapa (la celda «AB\\C») a menudo no está cerrada por arriba ni por la
    izquierda: si es la **única** que falta, se toma la caja que le dejan su fila y su columna
    (ahí se lee después la esquina con ``V.esquina``)."""
    if (len(rejilla) >= 2 and rejilla[0] and rejilla[0][0] is None
            and all(c is not None for r, f in enumerate(rejilla) for k, c in enumerate(f)
                    if (r, k) != (0, 0))
            and len({len(f) for f in rejilla}) == 1):
        col = [f[0] for f in rejilla[1:]]
        fila = rejilla[0][1:]
        caja = V.Caja(min(c.x0 for c in col), min(c.y0 for c in fila),
                      max(c.x1 for c in col), max(c.y1 for c in fila))
        rejilla = [[caja] + list(rejilla[0][1:])] + [list(f) for f in rejilla[1:]]
    return rejilla


def _sin_columnas_vacias(rejilla):
    """Columnas sin ninguna celda en la rejilla cruda: el hueco entre las dos
    reglas de un separador doble (medido: ETH 2017, «Inputs | Outputs» con doble
    raya vertical crea una columna fantasma). Se descartan antes de rellenar
    huecos, para que el relleno no invente cajas sobre el separador."""
    if not rejilla:
        return rejilla
    ncol = len(rejilla[0])
    keep = [k for k in range(ncol) if any(k < len(f) and f[k] is not None for f in rejilla)]
    if not keep or len(keep) == ncol:
        return rejilla
    return [[f[k] if k < len(f) else None for k in keep] for f in rejilla]


def _sin_fila_de_grupo(rejilla):
    """Banda superior de grupo («Inputs»/«Outputs» fusionadas sobre varias
    columnas, medido: ETH 2017): si la primera fila trae menos cajas que la
    segunda, es esa banda y se descarta para leer la tabla; la fila de nombres
    pasa a ser la primera y recibe el tratamiento de subíndices."""
    if len(rejilla) < 4:
        return rejilla
    n0 = sum(c is not None for c in rejilla[0])
    n1 = sum(c is not None for c in rejilla[1])
    return rejilla[1:] if 0 < n0 < n1 else rejilla


def _huecos_de_tabla(rejilla):
    """Una celda de una tabla sin cerrar (un borde que no se dibuja; medido: la cabecera
    «Out» de UW CSE 369 Wi22 no tiene raya a la derecha) se toma de la caja que le dejan su
    fila y su columna, si las dos tienen otras celdas; lo que haya dentro se lee como en las
    demás (vacía, sigue fallando cerrado en el dominio)."""
    if len({len(f) for f in rejilla}) != 1:
        return rejilla
    out = [list(f) for f in rejilla]
    for r, f in enumerate(rejilla):
        for k, c in enumerate(f):
            if c is not None:
                continue
            col = [g[k] for g in rejilla if g[k] is not None]
            fila = [x for x in f if x is not None]
            if len(col) >= 2 and len(fila) >= 2:
                out[r][k] = V.Caja(min(x.x0 for x in col), min(x.y0 for x in fila),
                                   max(x.x1 for x in col), max(x.y1 for x in fila))
    return out


def _extender_tabla(gris, rejilla):
    """Una tabla dibujada sin el marco de fuera (medido: ECE 2020 de Georgia Tech, rayas
    solo entre filas y entre columnas): la cabecera, la última fila y las columnas de los
    lados no quedan cerradas y ``celdas`` no las ve. Se añade una fila arriba y abajo y una
    columna a cada lado, del tamaño típico, donde en esa franja hay tinta en al menos la
    mitad de las celdas. Solo para rejillas completas; si no hay nada que añadir, la misma."""
    if not rejilla or len({len(f) for f in rejilla}) != 1 or any(c is None for f in rejilla for c in f):
        return rejilla
    _cv2, _np = V._cv()
    tin = V.tinta(gris)
    alto_img, ancho_img = tin.shape[:2]
    xs = [(min(f[k].x0 for f in rejilla), max(f[k].x1 for f in rejilla)) for k in range(len(rejilla[0]))]
    ys = [(min(c.y0 for c in f), max(c.y1 for c in f)) for f in rejilla]
    anchos = sorted(b - a for a, b in xs)
    altos = sorted(b - a for a, b in ys)
    cw, rh = anchos[len(anchos) // 2], altos[len(altos) // 2]
    hueco_x = max(1, min(xs[k + 1][0] - xs[k][1] for k in range(len(xs) - 1))) if len(xs) > 1 else 4
    hueco_y = max(1, min(ys[k + 1][0] - ys[k][1] for k in range(len(ys) - 1))) if len(ys) > 1 else 4

    def tinta_en(x0, y0, x1, y1) -> bool:
        x0, y0, x1, y1 = max(0, x0), max(0, y0), min(ancho_img, x1), min(alto_img, y1)
        if x1 - x0 < 3 or y1 - y0 < 3:
            return False
        m = 2      # sin los bordes: allí puede pasar una raya de la rejilla
        return int(tin[y0 + m:y1 - m, x0 + m:x1 - m].sum()) >= 6

    def con_tinta(cajas) -> bool:
        return 2 * sum(tinta_en(*c) for c in cajas) >= len(cajas) and any(tinta_en(*c) for c in cajas)

    arriba = (ys[0][0] - hueco_y - rh, ys[0][0] - hueco_y)
    abajo = (ys[-1][1] + hueco_y, ys[-1][1] + hueco_y + rh)
    if con_tinta([(a, arriba[0], b, arriba[1]) for a, b in xs]):
        ys.insert(0, arriba)
    if con_tinta([(a, abajo[0], b, abajo[1]) for a, b in xs]):
        ys.append(abajo)
    izq = (xs[0][0] - hueco_x - cw, xs[0][0] - hueco_x)
    der = (xs[-1][1] + hueco_x, xs[-1][1] + hueco_x + cw)
    if con_tinta([(izq[0], a, izq[1], b) for a, b in ys]):
        xs.insert(0, izq)
    if con_tinta([(der[0], a, der[1], b) for a, b in ys]):
        xs.append(der)
    if len(xs) == len(rejilla[0]) and len(ys) == len(rejilla):
        return rejilla
    return [[V.Caja(max(0, a), max(0, c), min(ancho_img, b), min(alto_img, d)) for a, b in xs]
            for c, d in ys]


def _sin_tiras(rejilla):
    """Fuera las filas y columnas de la rejilla hechas solo de «celdas» que no tienen el
    tamaño típico (menos del 60 % o más del 160 % de su ancho o alto) o vacías: las llaves que rotulan un mapa
    (medido: ECE 2020 de Georgia Tech, «B̄» y «B» con una llave encima de cada mitad)
    cierran contra el borde de la rejilla unas tiras que ``celdas`` toma por celdas."""
    cajas = [c for f in rejilla for c in f if c is not None]
    if len(cajas) < 4:
        return rejilla
    anchos = sorted(c.ancho for c in cajas)
    altos = sorted(c.alto for c in cajas)
    w, h = anchos[len(anchos) // 2], altos[len(altos) // 2]

    def tira(c) -> bool:
        # estrecha, baja, o del ancho/alto de dos celdas (la llave de una mitad entera)
        return (c is None or 5 * c.ancho < 3 * w or 5 * c.alto < 3 * h
                or 5 * c.ancho > 8 * w or 5 * c.alto > 8 * h)
    filas = [f for f in rejilla if not all(tira(c) for c in f)]
    if not filas:
        return rejilla
    cols = [k for k in range(len(filas[0])) if not all(tira(f[k]) for f in filas)]
    out = [[f[k] for k in cols] for f in filas]
    return out if out and out[0] else rejilla


_LETRAS = string.ascii_letters


def _cabecera_con_nombres(gris, rejilla, cancelacion=None):
    """``{(fila, columna): (texto, confianza)}`` de una cabecera que repite los nombres en cada
    celda (dos líneas: nombres y código), con los nombres en la esquina («CD AB»: columnas y
    después filas), o None si la cabecera no tiene esa forma (falla cerrado: no cambia nada)."""
    if len(rejilla) < 3 or len(rejilla[0]) < 3:
        return None
    celdas = [(0, k) for k in range(1, len(rejilla[0]))] + [(r, 0) for r in range(1, len(rejilla))]
    if any(rejilla[r][k] is None for r, k in celdas):
        return None
    nombres: dict[bool, list[str]] = {True: [], False: []}
    nuevos = {}
    for r, k in celdas:
        lineas = V.lineas_de_celda(gris, rejilla[r][k])
        if len(lineas) != 2:
            return None
        leidos = []
        for linea, lista in zip(lineas, (_LETRAS, "01")):
            caja = V.Caja(linea.x0 - 3, linea.y0 - 3, linea.x1 + 3, linea.y1 + 3)
            leidos.append(V.releer_celda(gris, caja, lista, cancelacion=cancelacion))
        (nom, cn), (cod, cc) = leidos
        if not re.fullmatch(r"[A-Za-z]{1,3}", nom) or not re.fullmatch(r"[01]{1,3}", cod):
            return None
        nombres[r == 0].append(nom.upper())
        nuevos[(r, k)] = (cod, min(cn, cc))
    col, fil = set(nombres[True]), set(nombres[False])
    if len(col) != 1 or len(fil) != 1:
        return None
    nuevos[(0, 0)] = (f"{col.pop()} {fil.pop()}", min(c for _t, c in nuevos.values()))
    return nuevos


def _rejilla_completa(rejilla) -> bool:
    return len(rejilla) >= 2 and len(rejilla[0]) >= 2 and not any(c is None for f in rejilla for c in f)


def leer_karnaugh(datos: bytes, *, cancelacion: V.Cancelacion | None = None,
                  umbral: int = L.UMBRAL_CONFIANZA) -> BorradorKarnaugh:
    """Imagen de un mapa de Karnaugh **con sus celdas recuadradas** (rejilla) y rotulado con
    códigos Gray, con la cabecera dentro o con corchetes (``lectura.leer_karnaugh``)."""
    V.exigir()
    gris = V.cargar(datos)
    rejilla = V.celdas(gris)
    if cancelacion is not None:
        cancelacion.comprobar()
    # lazos (o flechas) de colores dibujados encima: la rejilla y los valores (0, 1, X, en
    # negro) se leen sin lo coloreado; los códigos y rótulos, que pueden ir en color, en la
    # imagen original
    negro = V.solo_negro(datos)
    if negro is not None:
        sin_color = _con_esquina(V.celdas(negro))
        if _rejilla_completa(sin_color) or not _rejilla_completa(rejilla):
            rejilla = sin_color
    if not _rejilla_completa(rejilla):
        rejilla = _sin_tiras(rejilla)
    if not _rejilla_completa(rejilla):
        # sin las tiras de los rótulos combinados («cd» encima de los códigos, «ab» a su
        # izquierda: medido en KFUPM COE 202) puede quedar abierta solo la esquina
        rejilla = _con_esquina(rejilla)
    if not _rejilla_completa(rejilla):
        lec = L.LecturaKarnaugh(None, (), (), (), (), _m("app.lectura_imagen.no_ve_rejilla_mapa"), (), (), 0)
        return BorradorKarnaugh(lec, (), (), _sha(datos))
    if negro is not None:
        # los códigos y rótulos de color, oscuros (en gris normal un naranja sale claro)
        gris = V.oscuro(datos)
    _tramo(cancelacion, 10, 35)
    textos = V.texto_de_celdas(gris, rejilla, cancelacion=cancelacion)
    con_esquina = len(rejilla) % 2 == 1 or len(rejilla[0]) % 2 == 1
    if negro is not None:
        # de cada celda, la lectura que es un valor o un código: primero sin lo coloreado
        # (valores en negro con un lazo encima), si no, en la oscurecida (códigos de color)
        valores = V.texto_de_celdas(negro, rejilla, cancelacion=cancelacion)
        for r, fila in enumerate(rejilla):
            for k in range(len(fila)):
                if (r, k) == (0, 0) and con_esquina:
                    continue
                sn, so = valores[r][k][0].strip(), textos[r][k][0].strip()
                if _VALOR_MAPA.fullmatch(sn) or not (_VALOR_MAPA.fullmatch(so) or not sn):
                    textos[r][k] = valores[r][k]
    # cabecera con el nombre en cada celda («AB» encima de «01» junto a cada fila, «CD» encima
    # de «00» sobre cada columna; medido: KTH IE1204): cada línea se lee aparte, y los nombres
    # pasan a la esquina solo si todas las celdas de la fila (o de la columna) dicen lo mismo
    for (r, k), leido in (_cabecera_con_nombres(gris, rejilla, cancelacion) or {}).items():
        textos[r][k] = leido
    _tramo(cancelacion, 35, 70)
    ps = V.rotulos(gris, rejilla, cancelacion=cancelacion)
    _tramo(cancelacion, 70, 75)
    cols, fils = V.tramos(rejilla)
    # esquina partida por una diagonal («AB» arriba, «CD» abajo): se lee aparte, en la
    # celda entera (el trozo que vio la rejilla puede ser solo uno de los dos triángulos)
    if con_esquina:
        esq = V.esquina(gris, V.Caja(cols[0][0], fils[0][0], cols[0][1], fils[0][1]),
                        cancelacion=cancelacion)
        if esq is not None:
            textos[0][0] = esq
    _tramo(cancelacion, 75, 95)
    # en un mapa, fuera de la esquina, solo hay 0, 1, X y códigos: lo que no lo es se relee
    # con esa lista (medido: «1» leído «4» en letra con remates); lo releído, **con
    # confianza 0**: queda marcado para que lo mire la persona
    # la celda (0,0) es la esquina de los rótulos solo si la rejilla tiene la cabecera dentro
    # (filas o columnas en número impar: 2ⁿ celdas más la de los códigos); en una rejilla
    # solo de valores, con los códigos por fuera, es un valor más (medido: ECE 2020 de
    # Georgia Tech, Fa12, el «1» de arriba a la izquierda leído «4» y sin releer)
    for r, fila in enumerate(rejilla):
        if cancelacion is not None:
            cancelacion.parte(r, len(rejilla))
        for k, caja in enumerate(fila):
            t = textos[r][k][0].strip()
            valor = negro is not None and (not con_esquina or (r > 0 and k > 0))
            # vacía: solo se relee una celda de valores con lazos quitados (el lazo pudo
            # borrar casi todo el valor; en un mapa limpio, vacía es vacía)
            if ((r, k) == (0, 0) and con_esquina) or caja is None or (not t and not valor) or _VALOR_MAPA.fullmatch(t):
                continue
            # con lazos de color: primero sin ellos y después en la imagen oscurecida
            intentos = [(img, sg) for img in ((negro, gris) if valor else (gris, negro)
                                              if negro is not None else (gris,))
                        for sg in ((False, True) if negro is not None else (False,))]
            if negro is not None:
                intentos.append((negro, "cerrar"))
            for img, sg in intentos:
                nuevo, _c = V.releer_celda(img, caja, "01X", cancelacion=cancelacion,
                                           solo_grandes=bool(sg), cerrar=5 if sg == "cerrar" else 0)
                if _VALOR_MAPA.fullmatch(nuevo):
                    textos[r][k] = (nuevo, 0.0)
                    break
    # cabecera dentro: si casi todos los códigos de la primera fila (o columna) tienen dos
    # cifras, el que tiene una se relee con «01» (medido: «11» leído «1»), con confianza 0
    for linea in ([(0, k) for k in range(1, len(rejilla[0]))],
                  [(r, 0) for r in range(1, len(rejilla))]):
        largos = [len(textos[r][k][0].strip()) for r, k in linea]
        if len(linea) >= 4 and largos.count(2) >= len(linea) - 1:
            for (r, k), n in zip(linea, largos):
                if n == 1:
                    nuevo, _c = V.releer_celda(gris, rejilla[r][k], "01",
                                               cancelacion=cancelacion)
                    if len(nuevo) == 2:
                        textos[r][k] = (nuevo, 0.0)
    # (después de las relecturas: un código mal leído ya se ha corregido)
    cabecera = (all(re.fullmatch(r"[01]{1,3}", textos[0][k][0].strip()) for k in range(1, len(textos[0])))
                and all(re.fullmatch(r"[01]{1,3}", f[0][0].strip()) for f in textos[1:]))
    # y que sean de verdad códigos Gray (medido: un mapa con valores «0 1 1 0» en la primera
    # fila y «0 1 1 1» en la primera columna, final de Fa18 de ECE 2020, se tomaba por
    # cabecera y la esquina se llenaba con los rótulos de fuera)
    cabecera = cabecera and L._es_gray([textos[0][k][0].strip() for k in range(1, len(textos[0]))]) \
        and L._es_gray([f[0][0].strip() for f in textos[1:]])
    if cabecera and not re.fullmatch(r"\s*[A-Za-z]+\s+[A-Za-z]+\s*", textos[0][0][0]):
        # la diagonal suelta, con los nombres por fuera de la rejilla
        libre = V.esquina_libre(negro if negro is not None else gris, cols[1][0], fils[1][0],
                                fils[1][1] - fils[1][0], cancelacion=cancelacion)
        if libre is None or not libre[0]:
            libre = V.esquina_libre(gris, cols[1][0], fils[1][0], fils[1][1] - fils[1][0],
                                    cancelacion=cancelacion)
        if libre is not None and libre[0]:
            textos[0][0] = libre
    _tramo(cancelacion, 95, 100)
    def interpretar(ps):
        return L.leer_karnaugh([[L.Celda(t, _pct(c)) for t, c in fila] for fila in textos],
                               cols, fils, [L.Etiqueta(p.texto, p.caja.x0, p.caja.y0, p.caja.x1,
                                                       p.caja.y1, _pct(p.confianza)) for p in ps],
                               umbral=umbral)
    lec = interpretar(ps)
    if lec.tabla is None and negro is not None:
        # rótulos de fuera leídos sin lo coloreado (un lazo que se sale de la rejilla, en la
        # imagen oscurecida, parece tinta); si así se entiende el mapa, se queda esa lectura
        ps2 = V.rotulos(negro, rejilla, cancelacion=cancelacion)
        lec2 = interpretar(ps2)
        if lec2.tabla is not None:
            lec, ps = lec2, ps2
    marcadas = set(lec.marcadas)
    elems = tuple(L.Elemento(t, caja.x0, caja.y0, caja.x1, caja.y1, _pct(c),
                             (r, k) in marcadas or (bool(t.strip()) and _pct(c) < umbral))
                  for r, (fila_c, fila_t) in enumerate(zip(rejilla, textos))
                  for k, (caja, (t, c)) in enumerate(zip(fila_c, fila_t)) if caja is not None)
    elems += tuple(L.Elemento(p.texto, p.caja.x0, p.caja.y0, p.caja.x1, p.caja.y1,
                              _pct(p.confianza), _pct(p.confianza) < umbral) for p in ps)
    return BorradorKarnaugh(lec, tuple(tuple(t for t, _c in fila) for fila in textos),
                            tuple(p.texto for p in ps), _sha(datos), elementos=elems)


def comparar(leido: BoolExpr | TruthTable, enunciado: str | BoolExpr | TruthTable,
             salida: str | None = None) -> Equivalencia:
    """¿Lo leído es la misma función que la del enunciado (§13.4, paso 7)?

    Una tabla pasa a su suma canónica; sus filas indiferentes no cuentan. Una tabla de
    varias salidas se compara por ``salida`` (o por la única que tenga)."""
    nombres: tuple[str, ...] | None = None
    indif: set[int] = set()

    def funcion(x) -> BoolExpr:
        nonlocal nombres
        if isinstance(x, str):
            return parse_expr(x)
        if not isinstance(x, TruthTable):
            return x
        s = salida or (x.outputs[0] if len(x.outputs) == 1 else None)
        if s is None or s not in x.outputs:
            raise ValueError(_m("app.lectura_imagen.tabla_tiene_varias_salidas"))
        if nombres is not None and nombres != x.variables:
            raise ValueError(_m("app.lectura_imagen.dos_tablas_tienen_variables"))
        nombres = x.variables
        indif.update(x.dont_cares(s))
        return sop_canonica(x, s)

    a, b = funcion(leido), funcion(enunciado)
    if nombres is not None:
        faltan = (set(variables(a)) | set(variables(b))) - set(nombres)
        if faltan:
            raise ValueError(_m("app.lectura_imagen.expresion_usa_no_estan", v=_v(', '.join(sorted(faltan)))))
    return equivalencia(a, b, nombres=nombres, indiferentes=sorted(indif))


# -- lo que usa la pestaña «Desde imagen» (§13.4) -----------------------------------------------

Cancelacion = V.Cancelacion
Cancelado = V.Cancelado
VisionNoDisponible = V.VisionNoDisponible
LecturaEsquema = LE.LecturaEsquema


@dataclass(frozen=True)
class BorradorEsquema:
    lectura: LE.LecturaEsquema
    texto: str                                # la lista de puertas, editable
    imagen_sha256: str
    estado: str = ESTADO
    #: puertas y terminales en coordenadas de la imagen leída (dudosos en ámbar)
    elementos: tuple[L.Elemento, ...] = ()


def leer_esquema(datos: bytes, *, cancelacion: V.Cancelacion | None = None,
                 umbral: int = L.UMBRAL_CONFIANZA) -> BorradorEsquema:
    """Imagen de un **esquema de puertas**: símbolos IEC en rectángulos o de forma
    distintiva ANSI, y terminales con su nombre recuadrado o suelto junto al cable
    (``lectura_esquema.leer_esquema``). Solo combinacional."""
    V.exigir()
    gris = V.cargar(datos)
    _tramo(cancelacion, 10, 95)
    borrador, _n = _leer_gris(gris, _sha(datos), umbral, cancelacion)
    _tramo(cancelacion, 95, 100)
    return borrador


def _leer_gris(gris, sha: str, umbral: int, cancelacion=None, desplaza: tuple[int, int] = (0, 0)):
    """(borrador, puertas que ve la visión) de un esquema en gris; ``desplaza`` pasa las
    cajas de los elementos a coordenadas de la página."""
    from academic_core.infrastructure import vision_esquema as VE
    d = VE.dibujo(gris, cancelacion=cancelacion, es_cuerpo=lambda f: LE.simbolo_por_perfil(_forma(f)))
    marcos = [LE.MarcoE(m.caja.x0, m.caja.y0, m.caja.x1, m.caja.y1, m.texto, _pct(m.confianza),
                        tuple(LE.SimboloE(s.caja.x0, s.caja.ancho, s.caja.alto, s.agujeros)
                              for s in m.simbolos)) for m in d.marcos]
    cuerpos = [LE.CuerpoE(c.caja.x0, c.caja.y0, c.caja.x1, c.caja.y1, _forma(c.forma), c.arco, c.salida_alta, c.giro)
               for c in d.cuerpos]
    rotulos = [LE.RotuloE(r.caja.x0, r.caja.y0, r.caja.x1, r.caja.y1, r.texto, _pct(r.confianza), r.raya)
               for r in d.rotulos]
    lec = LE.leer_esquema(marcos, [LE.SegmentoE(s.x0, s.y0, s.x1, s.y1) for s in d.segmentos],
                          d.puntos, d.anillos, d.grosor, umbral=umbral, cuerpos=cuerpos, rotulos=rotulos,
                          constantes=d.constantes, foto=d.foto)
    cajas = {p.caja: p for p in lec.puertas if p.caja is not None}
    elems = []
    for mc in marcos:
        p = cajas.get((mc.x0, mc.y0, mc.x1, mc.y1))
        if p is not None:
            elems.append(L.Elemento(f"{p.nombre} {p.tipo}", mc.x0, mc.y0, mc.x1, mc.y1,
                                    mc.confianza, p.dudosa))
        else:
            elems.append(L.Elemento(mc.texto, mc.x0, mc.y0, mc.x1, mc.y1, mc.confianza,
                                    mc.confianza < umbral or lec.error is not None))
    for cu in cuerpos:
        p = cajas.get((cu.x0, cu.y0, cu.x1, cu.y1))
        texto = f"{p.nombre} {p.tipo}" if p is not None else "?"
        elems.append(L.Elemento(texto, cu.x0, cu.y0, cu.x1, cu.y1, 100,
                                p is None or p.dudosa or lec.error is not None))
    for ro in rotulos:
        elems.append(L.Elemento(("¬" if ro.raya else "") + ro.texto, ro.x0, ro.y0, ro.x1, ro.y1,
                                ro.confianza, ro.confianza < umbral or ro.raya or lec.error is not None))
    dx, dy = desplaza
    elems = [L.Elemento(e.texto, e.x0 + dx, e.y0 + dy, e.x1 + dx, e.y1 + dy, e.confianza, e.dudoso)
             for e in elems] if desplaza != (0, 0) else elems
    # un marco pegado a otro es una celda de una rejilla (un mapa de Karnaugh: la celda «1»
    # parece una puerta IEC; medido en la misma página de UW CSE 369), no una puerta
    pegado = 2 * d.grosor + 2

    def celda(m) -> bool:
        return any(n is not m and n.x0 - pegado <= m.x1 and m.x0 <= n.x1 + pegado
                   and n.y0 - pegado <= m.y1 and m.y0 <= n.y1 + pegado for n in marcos)
    def con_salida(c) -> bool:
        # la letra «D» del rótulo de un mapa tiene la forma de una AND, pero no le sale cable
        alcance = 3 * d.grosor + max((r for _x, _y, r in d.anillos), default=0) * 2
        return any(sg.y0 == sg.y1 and c.y0 <= sg.y0 <= c.y1 and c.x1 - d.grosor <= sg.x0 <= c.x1 + alcance
                   for sg in d.segmentos)
    vistas = sum(1 for c in cuerpos if con_salida(c)) + sum(1 for mc in marcos
                                if LE.simbolo_por_forma(mc.simbolos) is not None and not celda(mc))
    return BorradorEsquema(lec, lec.texto(), sha, elementos=tuple(elems)), vistas


def leer_esquema_en_pagina(datos: bytes, *, cancelacion: V.Cancelacion | None = None,
                           umbral: int = L.UMBRAL_CONFIANZA) -> tuple[BorradorEsquema, tuple[int, int, int, int] | None]:
    """Una página entera (un enunciado con texto alrededor): busca las zonas con dibujo
    (``vision_esquema.regiones``) y lee la única que tenga puertas. Devuelve el borrador y
    la zona (x0, y0, x1, y1). Sin ninguna zona con puertas, o con más de una, falla cerrado:
    no adivina cuál es la pregunta (recorta la imagen y léela con ``leer_esquema``)."""
    from academic_core.infrastructure import vision_esquema as VE
    V.exigir()
    gris = V.cargar(datos)
    sha = _sha(datos)
    zonas = VE.regiones(gris)
    con_puertas = []
    for k, z in enumerate(zonas):
        _tramo(cancelacion, 5 + 90 * k // max(1, len(zonas)), 5 + 90 * (k + 1) // max(1, len(zonas)))
        borrador, vistas = _leer_gris(gris[z.y0:z.y1, z.x0:z.x1], sha, umbral, cancelacion, (z.x0, z.y0))
        if vistas:
            con_puertas.append((borrador, (z.x0, z.y0, z.x1, z.y1)))
    if len(con_puertas) == 1:
        return con_puertas[0]
    error = (LE._m("dd.esquema.sin_esquema_en_pagina") if not con_puertas else
             LE._m("dd.esquema.varios_esquemas", n=len(con_puertas)))
    return BorradorEsquema(LE.LecturaEsquema(error=error), "", sha), None


def _forma(f) -> LE.FormaE:
    return LE.FormaE(f.ancho, f.alto, f.perfil, f.centros, f.tramos, f.fondo)


def confirmar_esquema(texto: str) -> LE.LecturaEsquema:
    """La lista revisada → puertas, salidas y la expresión de cada salida."""
    lec = LE.leer_lista(texto)
    if lec.error is not None:
        raise ValueError(lec.error)
    return lec


def estados_esquema(lec: LE.LecturaEsquema) -> str:
    """Las ecuaciones de estado siguiente de un esquema con memoria (``Q⁺ = …``, con el
    reloj de cada biestable por flanco), separadas por «; »."""
    partes = []
    for e in lec.estados:
        t = f"{e.nombre}⁺ = {to_text(e.siguiente)}"
        if e.reloj is not None:
            t += f" (↑ {to_text(e.reloj)})"
        partes.append(t)
    return "; ".join(partes)


def exigir_combinacional(lec: LE.LecturaEsquema) -> None:
    """Un esquema con biestables o latches no es una función de sus entradas: tomar ``Q``
    como una entrada más daría una comparación o un mapa falsos. Falla con las ecuaciones."""
    if lec.secuencial:
        raise ValueError(_m("app.lectura_imagen.esquema_secuencial", e=estados_esquema(lec)))


def expresion_esquema(lec: LE.LecturaEsquema, salida: str | None = None) -> str:
    """``Y = …`` de una salida del esquema confirmado (la primera si no se dice)."""
    if not lec.expresiones:
        raise ValueError(_m("app.lectura_imagen.esquema_no_leido"))
    exigir_combinacional(lec)
    if salida is None:
        t, e = lec.expresiones[0]
    else:
        hay = dict(lec.expresiones)
        if salida not in hay:
            raise ValueError(_m("app.lectura_imagen.salida_no_esta", s=_v(salida)))
        t, e = salida, hay[salida]
    return f"{t} = {to_text(e)}"


def esquema_a_diseno(lec: LE.LecturaEsquema, nombre: str = "desde_esquema"):
    """Esquema confirmado → diseño del editor, **con las mismas puertas** (no una forma
    mínima). Un ``BUF`` no existe en el editor: su salida es su entrada, con un cable."""
    from academic_core.application.digital_design import DigitalDesign
    from academic_core.application.digital_intercambio import _colocar
    if not lec.expresiones:
        raise ValueError(_m("app.lectura_imagen.esquema_no_leido"))
    d = DigitalDesign(nombre)
    ref: dict[str, str] = {}
    for e in lec.entradas:
        eid = d.add_input()
        d.rename(eid, e)
        ref[e] = e
    por_nombre = {p.nombre: p for p in lec.puertas}
    for p in lec.puertas:
        if p.tipo == "DLATCH":
            raise ValueError(_m("dd.esquema.latch_d_sin_editor", g=p.nombre))

    def origen(n: str, vistos: tuple[str, ...] = ()) -> str:
        p = por_nombre.get(n)
        if p is None or p.tipo != "BUF":
            return n
        if n in vistos:                     # un lazo solo de BUF: no tiene sentido
            raise ValueError(_m("dd.esquema.realimentacion"))
        return origen(p.entradas[0], (*vistos, n))
    # primero todos los elementos y después los cables: con biestables o un latch de
    # puertas hay lazos, y no hay un orden de dependencias
    for p in lec.puertas:
        if p.tipo == "BUF":
            continue
        gid = d.add_gate(p.tipo)
        d.rename(gid, p.nombre)
        if p.tipo != "NOT" and p.tipo not in LE.BIESTABLES:
            d.set_arity(p.nombre, len(p.entradas))
        elif p.tipo in LE.BIESTABLES and len(p.entradas) == len(LE.BIESTABLES[p.tipo]) + 3:
            d.set_flipflop(p.nombre, asincronas=True)       # PRE' y CLR' detrás del reloj
        ref[p.nombre] = p.nombre
    # una constante 0/1 en una entrada: un elemento constante por valor
    for k in sorted({f for p in lec.puertas for f in p.entradas if f in LE.CONSTANTES}
                    | {o for _t, o in lec.salidas if o in LE.CONSTANTES}):
        ref[k] = d.add_const(int(k))
    for p in lec.puertas:
        if p.tipo == "BUF":
            continue
        for k, f in enumerate(p.entradas):
            d.connect(ref[origen(f)], p.nombre, k)
    for t, o in lec.salidas:
        oid = d.add_output()
        d.rename(oid, t)
        d.connect(ref[origen(o)], t, 0)
    _colocar(d)
    return d


@dataclass(frozen=True)
class BorradorDiagramaEstados:
    lectura: LDE.LecturaDiagramaEstados
    texto: str                                # tabla FSM editable (formato seq/texto.py)
    imagen_sha256: str
    estado: str = ESTADO
    elementos: tuple[L.Elemento, ...] = ()


@dataclass(frozen=True)
class BorradorCronograma:
    lectura: LC.LecturaCronograma
    texto: str                                # CSV editable de señales por paso de tiempo
    imagen_sha256: str
    estado: str = ESTADO
    elementos: tuple[L.Elemento, ...] = ()


def leer_diagrama_estados(datos: bytes, *, cancelacion: V.Cancelacion | None = None,
                          umbral: int = L.UMBRAL_CONFIANZA) -> BorradorDiagramaEstados:
    """Imagen de un **diagrama de estados** (FSM Moore o Mealy, §13.6)."""
    from academic_core.infrastructure import vision_diagrama_estados as VDE
    V.exigir()
    gris = V.cargar(datos)
    _tramo(cancelacion, 10, 95)
    dib = VDE.diagrama_estados(gris, cancelacion=cancelacion)
    lec = LDE.leer_diagrama_estados(dib.estados, dib.arcos, inicial=dib.inicial, umbral=umbral)
    _tramo(cancelacion, 95, 100)
    return BorradorDiagramaEstados(lec, lec.texto(), _sha(datos), elementos=lec.elementos)


def confirmar_diagrama_estados(texto: str):
    """Valida el texto de FSM editado por el usuario y devuelve la :class:`FSM`."""
    from academic_core.domain.digital.seq import texto as FT
    if not (texto or "").strip():
        raise ValueError(_m("app.lectura_imagen.fsm_no_leida"))
    return FT.desde_texto(texto)


def leer_cronograma(datos: bytes, *, cancelacion: V.Cancelacion | None = None,
                    umbral: int = L.UMBRAL_CONFIANZA) -> BorradorCronograma:
    """Imagen de un **cronograma / forma de onda** (§13.6)."""
    from academic_core.infrastructure import vision_cronograma as VC
    V.exigir()
    gris = V.cargar(datos)
    _tramo(cancelacion, 10, 95)
    dib = VC.cronograma(gris, cancelacion=cancelacion)
    lec = LC.leer_cronograma(dib.pistas, umbral=umbral)
    _tramo(cancelacion, 95, 100)
    return BorradorCronograma(lec, lec.texto(), _sha(datos), elementos=lec.elementos)


def confirmar_cronograma(texto: str) -> LC.LecturaCronograma:
    """Valida el CSV de cronograma editado por el usuario."""
    if not (texto or "").strip():
        raise ValueError(_m("app.lectura_imagen.crono_no_leido"))
    return LC.confirmar_cronograma_csv(texto)


TIPOS = (("expresion", "Expresión"), ("tabla", "Tabla de verdad"),
         ("karnaugh", "Mapa de Karnaugh"), ("esquema", "Esquema de puertas"),
         ("diagrama_estados", "Diagrama de estados"), ("cronograma", "Cronograma"))
MAX_IMAGEN = V.MAX_BYTES


def falta() -> list[str]:
    """Lo que hay que instalar para leer imágenes (vacío si está todo)."""
    return list(V.disponibilidad()["falta"])


# -- preparar la imagen (§13.4 paso 2): recorte, perspectiva y enderezado -----------------------
#
# Cada operación toma una imagen y devuelve **otra** (PNG, en gris): la pestaña guarda las
# anteriores para deshacer. La imagen preparada ya no lleva el diseño incrustado (opción E):
# eso se busca en la imagen tal como se cargó.


def _gris(datos: bytes):
    V.exigir()
    if not isinstance(datos, (bytes, bytearray)) or not datos:
        raise ValueError(_m("app.lectura_imagen.no_hay_imagen"))
    return V.cargar(bytes(datos))


def _infra(op, *args):
    try:
        return op(*args)
    except InfrastructureError as ex:
        raise ValueError(str(ex).removeprefix("IMAGEN: ")) from ex


def recortar(datos: bytes, caja: tuple[int, int, int, int]) -> bytes:
    """La zona ``(x0, y0, x1, y1)`` (en píxeles de la imagen) como PNG."""
    x0, y0, x1, y1 = (int(v) for v in caja)
    return V.a_png(_infra(V.recortar, _gris(datos), V.Caja(x0, y0, x1, y1)))


def corregir_perspectiva(datos: bytes, esquinas) -> bytes:
    """El cuadrilátero de las cuatro ``esquinas`` ``(x, y)`` pasa a ser un rectángulo."""
    pts = [(int(x), int(y)) for x, y in esquinas]
    if len(pts) != 4:
        raise ValueError(_m("app.lectura_imagen.hacen_falta_cuatro_esquinas"))
    return V.a_png(_infra(V.enderezar, _gris(datos), pts))


def proponer_esquinas(datos: bytes) -> list[tuple[int, int]] | None:
    """Esquinas de la hoja de una foto (papel claro sobre fondo oscuro), o ``None``. Es una
    propuesta: la persona la ve sobre la imagen y la acepta o marca las suyas."""
    return V.esquinas_papel(_gris(datos))


def enderezar(datos: bytes) -> tuple[bytes, float]:
    """(PNG con las líneas de texto horizontales, grados girados). Si no hay que girar,
    devuelve la misma imagen en PNG y 0."""
    img, grados = V.sin_inclinacion(_gris(datos))
    return V.a_png(img), grados


def leer_imagen(datos: bytes, tipo: str, *, cancelacion: V.Cancelacion | None = None,
                umbral: int = L.UMBRAL_CONFIANZA):
    """Lo que hay en la imagen, para revisarlo.

    Primero se busca el diseño incrustado por la app (opción E: exacto, sin OCR ni
    dependencias); si no lo lleva, se lee como ``tipo`` (``"expresion"`` o ``"tabla"``).
    Devuelve un ``DisenoIncrustado``, un ``BorradorExpresion`` o un ``BorradorTabla``."""
    from academic_core.application import digital_marca_imagen as M
    if not isinstance(datos, (bytes, bytearray)) or not datos:
        raise ValueError(_m("app.lectura_imagen.no_hay_imagen_2"))
    if len(datos) > MAX_IMAGEN:
        raise ValueError(_m("app.lectura_imagen.imagen_pasa_50_mib"))
    lectores = {"expresion": leer_expresion, "tabla": leer_tabla, "karnaugh": leer_karnaugh,
                "esquema": leer_esquema, "diagrama_estados": leer_diagrama_estados,
                "cronograma": leer_cronograma}
    if tipo not in lectores:
        raise ValueError(_m("app.lectura_imagen.tipo_desconocido", tipo=_campo(tipo, repr)))
    _tramo(cancelacion, 0, 10)
    r = M.leer(bytes(datos))
    if r is None:
        r = lectores[tipo](bytes(datos), cancelacion=cancelacion, umbral=umbral)
    if cancelacion is not None:
        cancelacion.terminar()
    return r


@dataclass(frozen=True)
class ExpresionConfirmada:
    nombre: str | None
    expr: BoolExpr
    texto: str                     # en la notación del lector, para el Álgebra


def confirmar_expresion(texto: str) -> ExpresionConfirmada:
    """La expresión **tal como la deja la persona** tras revisarla. Una cadena
    ``F = X = Y`` se confirma si todos sus tramos son la misma función (si no, error)."""
    import re
    partes = [t.strip() for t in re.split(r"(?<![<>=])=(?![>=])", texto or "")]
    if not partes or not partes[-1]:
        raise ValueError(_m("app.lectura_imagen.escribe_expresion"))
    nombre = None
    if len(partes) >= 2 and L._NOMBRE.fullmatch(partes[0]):
        nombre, partes = partes[0], partes[1:]
    if any(not t for t in partes):
        raise ValueError(_m("app.lectura_imagen.hay_sin_nada_lado"))
    if len(partes) == 1 and re.match(r"\s*(?:Σ|∑|Π|∏)", partes[0]):
        # lista de términos «F(A,B) = Σm(…) + d(…)»: el texto va tal cual (con sus
        # indiferentes) y la expresión es su SOP canónica
        from academic_core.domain.digital.boolean.canonical import minterm
        from academic_core.domain.digital.boolean.expr import Const, Or
        from academic_core.domain.digital.boolean.parse import parse_function
        spec = parse_function(texto)
        unos = [minterm(i, spec.variables) for i in spec.unos]
        expr = Const(0) if not unos else unos[0] if len(unos) == 1 else Or(tuple(unos))
        return ExpresionConfirmada(nombre, expr, texto.strip())
    exprs = [parse_expr(t) for t in partes]
    for k, e in enumerate(exprs[1:], start=2):
        r = equivalencia(exprs[0], e)
        if r.equivalentes is not True:
            raise ValueError(_m("app.lectura_imagen.tramo_no_misma_funcion", k=_v(k)))
    return ExpresionConfirmada(nombre, exprs[0], to_text(exprs[0]))


def confirmar_tabla(celdas) -> TruthTable:
    """La tabla **tal como la deja la persona** (cabecera y filas de texto): se lee con
    las mismas reglas, ya sin confianzas (la persona la ha revisado)."""
    lec = L.leer_tabla([[L.Celda(str(t)) for t in fila] for fila in celdas])
    if lec.tabla is None:
        raise ValueError(lec.error or _m("app.lectura_imagen.a.tabla_no_puede_leer"))
    return lec.tabla


def rejilla_karnaugh(lec: L.LecturaKarnaugh) -> list[list[str]]:
    """El mapa leído como rejilla editable: esquina con los nombres (columnas y filas),
    primera fila y primera columna con los códigos, y las celdas."""
    t = lec.tabla
    if t is None:
        raise ValueError(_m("app.lectura_imagen.mapa_no_ha_leido"))
    orden = t.variables
    s = t.outputs[0]
    filas = [[f"{''.join(lec.columnas)} {''.join(lec.filas)}", *lec.codigos_columnas]]
    for cf in lec.codigos_filas:
        fila = [cf]
        for cc in lec.codigos_columnas:
            bits = dict(zip(lec.columnas, cc)) | dict(zip(lec.filas, cf))
            i = int("".join(bits[x] for x in orden), 2)
            fila.append("X" if i in t.dont_cares(s) else str(t.value(i, s)))
        filas.append(fila)
    return filas


def confirmar_karnaugh(celdas) -> TruthTable:
    """El mapa **tal como lo deja la persona**: rejilla con la esquina «AB CD», la fila de
    códigos de las columnas y la columna de códigos de las filas."""
    filas = [[str(t) for t in f] for f in celdas]
    if not filas or not filas[0]:
        raise ValueError(_m("app.lectura_imagen.mapa_esta_vacio"))
    lec = L.leer_karnaugh([[L.Celda(t) for t in f] for f in filas],
                          [(2 * k, 2 * k + 1) for k in range(len(filas[0]))],
                          [(2 * r, 2 * r + 1) for r in range(len(filas))])
    if lec.tabla is None:
        raise ValueError(lec.error or _m("app.lectura_imagen.a.mapa_no_puede_leer"))
    return lec.tabla


def texto_karnaugh(t: TruthTable, salida: str | None = None) -> str:
    """``F(A,B,C) = Σm(…) + d(…)``: lo que entiende la pestaña «Karnaugh y síntesis»."""
    s = salida or t.outputs[0]
    if s not in t.outputs:
        raise ValueError(_m("app.lectura_imagen.tabla_no_tiene_salida", s=_campo(s, repr)))
    return f"{s}({','.join(t.variables)}) = {sigma_texto(t.minterms(s), t.dont_cares(s))}"


__all__ = ["ESTADO", "TIPOS", "BorradorCronograma", "BorradorDiagramaEstados", "BorradorExpresion",
           "BorradorKarnaugh", "BorradorTabla", "Cancelacion", "Cancelado",
           "ExpresionConfirmada", "VisionNoDisponible", "comparar", "confirmar_cronograma",
           "confirmar_diagrama_estados", "confirmar_expresion",
           "confirmar_karnaugh", "confirmar_tabla", "corregir_perspectiva", "enderezar", "falta",
           "leer_cronograma", "leer_diagrama_estados", "leer_expresion",
           "leer_imagen", "leer_karnaugh", "leer_tabla", "proponer_esquinas", "recortar", "rejilla_karnaugh",
           "texto_karnaugh"]
