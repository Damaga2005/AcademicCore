# SPDX-License-Identifier: MIT
"""Pestaña «Contadores» del laboratorio secuencial (DL-14 parte D): servicio puro, sin Qt.

Traduce lo que escribe el usuario a las llamadas del dominio y devuelve el informe (texto
con plantillas, que la interfaz traduce) y los datos para dibujar:

- :func:`contador`: diseño de un contador síncrono con secuencia arbitraria
  (``seq.contadores``): ecuaciones, códigos no usados, autoarranque, alternativas mínimas,
  diagrama de estados (con los códigos no usados y los ciclos ilegales marcados) y
  cronograma (``seq.division``).
- :func:`divisor` y :func:`cadena`: división de frecuencia (``seq.division``).
- :func:`modulo_decodificado`: módulo por decodificación con borrado asíncrono o síncrono.
- :func:`rizado`: contador asíncrono de rizado (``seq.rizado``) con su cronograma en el
  tiempo.
- :func:`registro`: registro diseñado con biestables y su simulación
  (``seq.registros_diseno``).
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass, field

from academic_core.domain.digital.mensajes import (
    Compuesto,
    campo,
    con_detalle,
    lineas,
    lista,
    registrar,
)
from academic_core.domain.digital.mensajes import m as _m
from academic_core.domain.digital.seq import contadores as K
from academic_core.domain.digital.seq import division as DV
from academic_core.domain.digital.seq import registros_diseno as RD
from academic_core.domain.digital.seq import rizado as RZ
from academic_core.domain.digital.seq import sintesis as S
from academic_core.errors import ValidationError

TEXTOS = {
    "app.cnt.e.secuencia": "escribe la secuencia: códigos binarios del mismo ancho o enteros ≥ 0",
    "app.cnt.e.salidas": "salidas: «Y=000,011; Z=101» (nombre = códigos en que vale 1)",
    "app.cnt.e.lista": "«{x}» no es una lista de enteros",
    "app.cnt.e.operaciones": "operaciones: «00=conservar 01=derecha 10=izquierda 11=cargar»",
    "app.cnt.e.paso": "paso «{x}»: nombre=valor separados por espacios",
    "app.cnt.titulo": "Contador de {k} bits con {b}: secuencia {s}",
    "app.cnt.modo": "Códigos no usados: {m}",
    "app.cnt.ecuacion": "  {f} = {e}",
    "app.cnt.salida": "  {f} = {e}  (salida de Moore)",
    "app.cnt.coste": "Coste: {l} literales, {t} términos",
    "app.cnt.no_usados": "Códigos no usados (siguiente · camino · entra en):",
    "app.cnt.no_usado": "  {c} → {n} · {camino} · {e}",
    "app.cnt.no_usado_ent": "  {c} con {x} → {n} · {camino} · {e}",
    "app.cnt.nunca": "no entra",
    "app.cnt.prohibida": "combinación prohibida",
    "app.cnt.arranca": "Arranca solo: sí",
    "app.cnt.no_arranca": "Arranca solo: NO",
    "app.cnt.ciclos": "Ciclos ilegales: {l}",
    "app.cnt.no_cumple": "✘ El circuito no recorre la secuencia pedida",
    "app.cnt.alternativas": "Cubiertas mínimas: {n} combinaciones; con ellas arranca solo: {v}",
    "app.cnt.siempre": "siempre",
    "app.cnt.a_veces": "a veces",
    "app.cnt.nunca_arranca": "nunca",
    "app.cnt.sin_decidir": "sin decidir (recorrido incompleto)",
    "app.cnt.alt_no": "Alternativas mínimas: {msg}",
    "app.cnt.cronograma": "Cronograma ({n} flancos): {l}",
    "app.cnt.division_bit": "  {b}: divide por {p}, ciclo de trabajo {d}",
    "app.cnt.divisiones": "División de frecuencia de cada señal en la secuencia:",
    "app.cnt.divisor": "Divisor por {n} ({c}, {b}): salida {y} a 1 en {h} de cada {n} ciclos",
    "app.cnt.medida": "Medido simulando el circuito: divide por {p}, ciclo de trabajo {d}",
    "app.cnt.cumple": "✔ cumple",
    "app.cnt.no_cumple_div": "✘ no cumple",
    "app.cnt.cadena": "Cadena con f = {f} Hz: {l}",
    "app.cnt.cadena_salida": "f{k} = {f} Hz (÷{n})",
    "app.cnt.decod": "Etapas {e}, decodifica {d} (bits a 1 de {c}), carga {g}, borrado {b}",
    "app.cnt.decod_mod": "Módulo {m}; secuencia {l}",
    "app.cnt.decod_trans": "Transitorios (solo un instante): {l}",
    "app.cnt.decod_sin_trans": "Sin transitorios: el código decodificado dura un ciclo entero",
    "app.cnt.decod_antes": "⚠ el decodificador de los unos se activa ya en {v}, no en {d}",
    "app.cnt.riz": "Contador de rizado de {n} bits ({b}, flanco {f}, reloj de cada etapa: {q} de la anterior)",
    "app.cnt.riz_sentido": "Cuenta {s}; módulo {m}; ciclo {l}",
    "app.cnt.riz_retardo": "  {b}: retardo peor tras el flanco de CLK = {t}; divide por {p}",
    "app.cnt.riz_asent": "Asentamiento {t} → periodo mínimo (leyendo entre flancos) {t}, f máx = {f}",
    "app.cnt.riz_trans": "Estados que se ven un instante (rizado): {l}",
    "app.cnt.riz_falsos": "De ellos fuera de la cuenta: {l}",
    "app.cnt.riz_decod": "Activan la asíncrona: {l}",
    "app.cnt.riz_sin": "⚠ con periodo {p}: {n} muestras tomadas en mitad del rizado",
    "app.cnt.riz_ok": "Con periodo {p}: todas las muestras asentadas",
    "app.cnt.riz_no_cumple": "✘ no cuenta lo pedido (p. ej. la carga se activa en un estado intermedio)",
    "app.cnt.reg": "Registro de {n} bits con {b}; controles {c}",
    "app.cnt.reg_op": "  {c} → {o}",
    "app.cnt.reg_sim": "Simulación (tras cada flanco): {l}",
    "app.cnt.reg_paso": "{k}: {c}",
    "app.cnt.reg_paso_borrado": "{k}: {c} (borrado)",
    "app.cnt.reg_paso_x": "{k}: {c} (combinación no especificada)",
    "app.cnt.v.indiferente": "indiferentes",
    "app.cnt.v.inicial": "al primer código",
    "app.cnt.v.autoarranque": "autoarranque (voraz)",
    "app.cnt.v.autoarranque_exacto": "autoarranque con menos literales",
    "app.cnt.v.codigo": "a un código",
    "app.cnt.v.binario": "binario",
    "app.cnt.v.johnson": "Johnson",
    "app.cnt.v.anillo": "anillo",
    "app.cnt.v.asincrono": "asíncrono",
    "app.cnt.v.sincrono": "síncrono",
    "app.cnt.v.flanco_asc": "de subida",
    "app.cnt.v.flanco_desc": "de bajada",
    "app.cnt.v.conservar": "conservar",
    "app.cnt.v.derecha": "desplazar a la derecha",
    "app.cnt.v.izquierda": "desplazar a la izquierda",
    "app.cnt.v.cargar": "cargar",
    "app.cnt.v.borrar": "borrar",
    "app.cnt.v.poner": "poner a 1",
    "app.cnt.v.rotar_derecha": "rotar a la derecha",
    "app.cnt.v.rotar_izquierda": "rotar a la izquierda",
    "app.cnt.v.complementar": "complementar",
    "app.cnt.s.asc": "hacia arriba",
    "app.cnt.s.desc": "hacia abajo",
    "app.cnt.s.otra": "otra secuencia",
}
registrar(TEXTOS)


def _bad(msg) -> ValidationError:
    return con_detalle(ValidationError(f"INVALID_INPUT: {msg}"), msg)


def _fr(x) -> str:
    return f"{x.numerator}/{x.denominator}" if x.denominator != 1 else str(x.numerator)


#: valores internos (modo, codificación, operación…) → su nombre en el catálogo
_VALORES = {
    "indiferente": "app.cnt.v.indiferente", "inicial": "app.cnt.v.inicial",
    "autoarranque": "app.cnt.v.autoarranque", "autoarranque_exacto": "app.cnt.v.autoarranque_exacto",
    "codigo": "app.cnt.v.codigo", "binario": "app.cnt.v.binario", "johnson": "app.cnt.v.johnson",
    "anillo": "app.cnt.v.anillo", "asincrono": "app.cnt.v.asincrono", "sincrono": "app.cnt.v.sincrono",
    "flanco_asc": "app.cnt.v.flanco_asc", "flanco_desc": "app.cnt.v.flanco_desc",
    "conservar": "app.cnt.v.conservar", "derecha": "app.cnt.v.derecha", "izquierda": "app.cnt.v.izquierda",
    "cargar": "app.cnt.v.cargar", "borrar": "app.cnt.v.borrar", "poner": "app.cnt.v.poner",
    "rotar_derecha": "app.cnt.v.rotar_derecha", "rotar_izquierda": "app.cnt.v.rotar_izquierda",
    "complementar": "app.cnt.v.complementar",
}
#: los nombres de las operaciones también en inglés (los ejemplos de la interfaz en inglés)
OPERACION_EN = {"hold": "conservar", "shift_right": "derecha", "shift_left": "izquierda", "load": "cargar",
                "clear": "borrar", "set": "poner", "rotate_right": "rotar_derecha",
                "rotate_left": "rotar_izquierda", "complement": "complementar"}
#: índices de las listas desplegables de la interfaz
MODOS = K.MODOS
CODIFICACIONES = DV.CODIFICACIONES
BORRADOS = ("asincrono", "sincrono")


def _v(x: str):
    return _m(_VALORES[x]) if x in _VALORES else x


def _sentido(s: str | None):
    return _m({"asc": "app.cnt.s.asc", "desc": "app.cnt.s.desc"}.get(s or "", "app.cnt.s.otra"))


def secuencia_de_texto(texto: str) -> list[str]:
    """«000 001 011» (códigos del mismo ancho) o «0 1 3 7» (enteros: el ancho del mayor)."""
    toks = [t for t in re.split(r"[\s,;]+", texto.strip()) if t]
    if len(toks) < 2:
        raise _bad(_m("app.cnt.e.secuencia"))
    if all(set(t) <= {"0", "1"} for t in toks) and len({len(t) for t in toks}) == 1 and len(toks[0]) > 1:
        return toks
    try:
        vals = [int(t) for t in toks]
    except ValueError:
        raise _bad(_m("app.cnt.e.secuencia")) from None
    if min(vals) < 0:
        raise _bad(_m("app.cnt.e.secuencia"))
    k = max(1, max(vals).bit_length())
    return [format(v, f"0{k}b") for v in vals]


def salidas_de_texto(texto: str) -> dict:
    out = {}
    for parte in [p for p in re.split(r"[;\n]+", texto) if p.strip()]:
        if "=" not in parte:
            raise _bad(_m("app.cnt.e.salidas"))
        nombre, cods = parte.split("=", 1)
        out[nombre.strip()] = [c for c in re.split(r"[\s,]+", cods.strip()) if c]
    return out


def enteros_de_texto(texto: str) -> list[int]:
    try:
        return [int(t) for t in re.split(r"[\s,;]+", texto.strip()) if t]
    except ValueError:
        raise _bad(_m("app.cnt.e.lista", x=campo(texto))) from None


# -- contador síncrono -------------------------------------------------------------------------

@dataclass
class VistaContador:
    texto: object
    estados: list                     # códigos en el orden del dibujo
    usados: set
    ilegales: set                     # códigos en ciclos ilegales o que no entran
    arcos: list                       # (origen, destino, etiqueta)
    cronograma: list = field(default_factory=list)   # (nombre, [valores])
    posiciones: dict = field(default_factory=dict)   # código → (x, y)


def _posiciones(estados: list, radio: float = 150.0) -> dict:
    n = len(estados)
    cx = cy = radio + 40
    return {e: (cx + radio * math.cos(2 * math.pi * i / n - math.pi / 2),
                cy + radio * math.sin(2 * math.pi * i / n - math.pi / 2))
            for i, e in enumerate(estados)}


def contador(secuencia: str, biestable: str = "D", no_usados: str = "indiferente",
             salidas: str = "", sentido: str = "", habilitacion: str = "",
             nombres_bits: str = "", ciclos: int = 0) -> VistaContador:
    sec = secuencia_de_texto(secuencia)
    tipos = [t for t in re.split(r"[\s,;]+", biestable.strip().upper()) if t] or ["D"]
    tipo = tipos[0] if len(tipos) == 1 else tipos
    kw = {}
    if sentido.strip():
        kw["sentido"] = sentido.strip()
    if habilitacion.strip():
        kw["habilitacion"] = habilitacion.strip()
    nb = [t for t in re.split(r"[\s,;]+", nombres_bits.strip()) if t] or None
    d = K.disenar_contador(sec, tipo, nombres_bits=nb, no_usados=no_usados.strip() or "indiferente",
                           salidas=salidas_de_texto(salidas) or None, **kw)
    k = d.especificacion.bits
    lin = [_m("app.cnt.titulo", k=k, b="/".join(d.sintesis.biestable)
              if len(set(d.sintesis.biestable)) > 1 else d.sintesis.biestable[0],
              s=lista(sec, " ")),
           _m("app.cnt.modo", m=_v(d.modo))]
    lin += [_m("app.cnt.ecuacion", f=f, e=S.ecuacion_texto(e)) for f, e in d.ecuaciones.items()]
    lin += [_m("app.cnt.salida", f=f, e=S.ecuacion_texto(e)) for f, e in d.sintesis.salidas.items()]
    lit, ter = d.coste
    lin.append(_m("app.cnt.coste", l=lit, t=ter))
    if not d.cumple:
        lin.append(_m("app.cnt.no_cumple"))
    ilegales = set()
    if d.no_usados:
        lin.append(_m("app.cnt.no_usados"))
        for u in d.no_usados:
            sig = u.siguiente if u.siguiente is not None else _m("app.cnt.prohibida")
            entra = u.entra_en if u.entra_en is not None else _m("app.cnt.nunca")
            if u.entra_en is None:
                ilegales.add(u.codigo)
            camino = Compuesto(list(u.camino), " → ")
            if u.entrada is None:
                lin.append(_m("app.cnt.no_usado", c=u.codigo, n=sig, camino=camino, e=entra))
            else:
                comb = format(u.entrada, f"0{len(d.especificacion.entradas)}b")
                lin.append(_m("app.cnt.no_usado_ent", c=u.codigo, x=comb, n=sig, camino=camino, e=entra))
    lin.append(_m("app.cnt.arranca" if d.autoarranque else "app.cnt.no_arranca"))
    if d.ciclos_ilegales:
        partes = []
        for c in d.ciclos_ilegales:
            cic = c[1] if (c and isinstance(c[0], int)) else c
            ilegales |= set(cic)
            partes.append(Compuesto(list(cic), " → "))
        lin.append(_m("app.cnt.ciclos", l=Compuesto(partes, "; ")))
    if d.no_usados and not d.especificacion.entradas:
        try:
            alt = K.alternativas_minimas(d)
            v = {"siempre": "app.cnt.siempre", "a_veces": "app.cnt.a_veces",
                 "nunca": "app.cnt.nunca_arranca"}.get(alt.autoarranque, "app.cnt.sin_decidir")
            lin.append(_m("app.cnt.alternativas", n=alt.combinaciones, v=_m(v)))
        except ValidationError as exc:
            lin.append(_m("app.cnt.alt_no", msg=str(exc)))
    crono = []
    if not d.especificacion.entradas:
        n_ciclos = ciclos or 2 * len(sec)
        cr = DV.cronograma(d, n_ciclos)
        crono = [("Q", list(cr.estados))] + [(nm, list(v)) for nm, v in cr.senales]
        lin.append(_m("app.cnt.cronograma", n=n_ciclos, l=lista(cr.estados, " ")))
        lin.append(_m("app.cnt.divisiones"))
        for nm, vals in cr.senales:
            dv = DV.division([vals[i] for i in range(len(sec))]) if len(vals) >= len(sec) else None
            if dv is not None:
                lin.append(_m("app.cnt.division_bit", b=nm, p=dv.periodo, d=_fr(dv.ciclo_trabajo)))
    # dibujo: secuencia y luego no usados (como mucho 32 códigos)
    usados = list(sec)
    otros = [format(x, f"0{k}b") for x in range(1 << k) if format(x, f"0{k}b") not in set(usados)]
    estados = usados + otros[: max(0, 32 - len(usados))]
    arcos = []
    vistos: dict = {}
    for (c, comb), n in d.analisis.transiciones.items():
        if c not in estados or n is None or n not in estados:
            continue
        et = format(comb, f"0{len(d.especificacion.entradas)}b") if d.especificacion.entradas else ""
        vistos.setdefault((c, n), []).append(et)
    for (c, n), ets in vistos.items():
        arcos.append((c, n, ",".join(e for e in ets if e)))
    return VistaContador(lineas(lin), estados, set(usados), ilegales, arcos, crono, _posiciones(estados))


# -- división -----------------------------------------------------------------------------------

def divisor(n: int, altos: int = 0, codificacion: str = "binario", biestable: str = "D",
            no_usados: str = "indiferente") -> tuple[object, list]:
    dv = DV.disenar_divisor(n, altos or None, biestable=biestable, codificacion=codificacion,
                            no_usados=no_usados)
    d = dv.diseno
    lin = [_m("app.cnt.divisor", n=n, c=_v(codificacion), b=biestable, y=dv.salida, h=altos or n // 2)]
    lin += [_m("app.cnt.ecuacion", f=f, e=S.ecuacion_texto(e)) for f, e in d.ecuaciones.items()]
    lin += [_m("app.cnt.salida", f=f, e=S.ecuacion_texto(e)) for f, e in d.sintesis.salidas.items()]
    lin.append(_m("app.cnt.medida", p=dv.medida.periodo, d=_fr(dv.medida.ciclo_trabajo)))
    lin.append(_m("app.cnt.cumple" if dv.cumple else "app.cnt.no_cumple_div"))
    cr = DV.cronograma(d, 2 * n)
    crono = [("Q", list(cr.estados))] + [(nm, list(v)) for nm, v in cr.senales]
    return lineas(lin), crono


def cadena(f_entrada: str, divisores: str) -> object:
    ns = enteros_de_texto(divisores)
    fs = DV.frecuencias(f_entrada, ns)
    partes = [_m("app.cnt.cadena_salida", k=i + 1, f=campo(f), n=n) for i, (f, n) in enumerate(zip(fs, ns))]
    return _m("app.cnt.cadena", f=campo(DV.frecuencia(f_entrada)), l=Compuesto(partes, "; "))


def modulo_decodificado(decodifica: int, etapas: str = "16", carga: int = 0,
                        borrado: str = "asincrono") -> object:
    et = enteros_de_texto(etapas)
    r = DV.modulo_por_decodificacion(decodifica, et, carga, borrado)
    cod = DV._codigo(decodifica, et, DV._bits_etapas(et))
    lin = [_m("app.cnt.decod", e=lista(et, " "), d=decodifica, c=cod, g=carga, b=_v(borrado)),
           _m("app.cnt.decod_mod", m=r.modulo, l=lista(list(r.secuencia), " "))]
    if r.transitorios:
        lin.append(_m("app.cnt.decod_trans", l=lista(list(r.transitorios), " ")))
    else:
        lin.append(_m("app.cnt.decod_sin_trans"))
    if r.activa_en not in (decodifica, -1):
        lin.append(_m("app.cnt.decod_antes", v=r.activa_en, d=decodifica))
    return lineas(lin)


# -- rizado -------------------------------------------------------------------------------------

def rizado(n: int, biestable: str = "T", flanco: str = "desc", sentido: str = "asc",
           modulo: int = 0, tpd: str = "1", tpd_clr: str = "", periodo: str = "",
           pulsos: int = 0) -> tuple[object, list, object]:
    """(texto, señales en el tiempo para el cronograma, instante final)."""
    d = RZ.disenar_rizado(n, sentido, biestable, flanco, modulo or None, tpd, tpd_clr or None)
    a = RZ.analizar_rizado(d.biestables, periodo or None)
    lin = [_m("app.cnt.riz", n=n, b=biestable, f=_v("flanco_" + flanco), q=d.fuente),
           _m("app.cnt.riz_sentido", s=_sentido(a.sentido), m=a.modulo, l=lista(list(a.ciclo), " "))]
    for nm in reversed(a.nombres):
        lin.append(_m("app.cnt.riz_retardo", b=nm, t=campo(a.retardos[nm]), p=a.divisiones[nm].periodo))
    f = a.frecuencia_maxima()
    lin.append(_m("app.cnt.riz_asent", t=campo(a.asentamiento), f=_fr(f)))
    if a.transitorios:
        lin.append(_m("app.cnt.riz_trans", l=lista(list(a.transitorios), " ")))
    if a.falsos:
        lin.append(_m("app.cnt.riz_falsos", l=lista(list(a.falsos), " ")))
    if a.decodificados:
        lin.append(_m("app.cnt.riz_decod", l=lista(list(a.decodificados), " ")))
    if periodo:
        lin.append(_m("app.cnt.riz_sin", p=campo(periodo), n=len(a.muestras_sin_asentar))
                   if a.muestras_sin_asentar else _m("app.cnt.riz_ok", p=campo(periodo)))
    if not RZ.cumple(d):
        lin.append(_m("app.cnt.riz_no_cumple"))
    from academic_core.domain.digital.seq import asincrono as A
    per = periodo or str(RZ._holgado(list(d.biestables)))
    np_ = pulsos or min(2 * (a.modulo + 1), 64)
    sim = A.simular(list(d.biestables), per, np_)
    senales = [("CLK", [(e.t, e.valor) for e in sim.eventos if e.nombre == "CLK"])]
    for nm in reversed(sim.nombres):
        senales.append((nm, [(e.t, e.valor) for e in sim.eventos if e.nombre == nm]))
    fin = A._t(per, "periodo") * np_ + A._t(per, "periodo") / 2
    return lineas(lin), senales, fin


# -- registros ----------------------------------------------------------------------------------

def operaciones_de_texto(texto: str) -> dict:
    out = {}
    for t in [t for t in re.split(r"[\s,;]+", texto.strip()) if t]:
        if "=" not in t:
            raise _bad(_m("app.cnt.e.operaciones"))
        k, v = t.split("=", 1)
        v = v.strip()
        out[k.strip()] = OPERACION_EN.get(v, v)
    if not out:
        raise _bad(_m("app.cnt.e.operaciones"))
    return out


def pasos_de_texto(texto: str) -> list[dict]:
    pasos = []
    for linea in [x for x in re.split(r"[;\n]+", texto) if x.strip()]:
        p: dict = {}
        for t in linea.split():
            if "=" not in t:
                raise _bad(_m("app.cnt.e.paso", x=campo(linea.strip())))
            k, v = t.split("=", 1)
            k = k.strip()
            v = v.strip()
            if k == "clear":
                k = "borrado"
            if k == "I":
                p["I"] = v
            elif v in ("0", "1"):
                p[k] = int(v)
            else:
                raise _bad(_m("app.cnt.e.paso", x=campo(linea.strip())))
        pasos.append(p)
    return pasos


def registro(n: int, operaciones: str, controles: str = "S1 S0", biestable: str = "D",
             pasos: str = "", inicial: str = "") -> tuple[object, list]:
    ctr = [t for t in re.split(r"[\s,;]+", controles.strip()) if t]
    d = RD.disenar_registro(n, operaciones_de_texto(operaciones), ctr, biestable)
    lin = [_m("app.cnt.reg", n=n, b=d.biestable, c=lista(list(d.controles), " "))]
    lin += [_m("app.cnt.reg_op", c=c, o=_v(o)) for c, o in d.operaciones.items()]
    lin += [_m("app.cnt.ecuacion", f=f, e=S.ecuacion_texto(e)) for f, e in d.ecuaciones.items()]
    lit, ter = d.coste
    lin.append(_m("app.cnt.coste", l=lit, t=ter))
    crono = []
    if pasos.strip():
        ps = pasos_de_texto(pasos)
        res = RD.simular_registro(d, ps, inicial or None)
        partes = []
        for k, r in enumerate(res, start=1):
            clave = ("app.cnt.reg_paso_borrado" if r.borrado else
                     "app.cnt.reg_paso_x" if r.operacion is None else "app.cnt.reg_paso")
            partes.append(_m(clave, k=k, c=r.codigo))
        lin.append(_m("app.cnt.reg_sim", l=Compuesto(partes, "; ")))
        ini = inicial or "0" * n
        cods = [ini] + [r.codigo for r in res]
        crono = [("Q", cods)] + [(b, [int(c[i]) for c in cods]) for i, b in enumerate(d.bits)]
    return lineas(lin), crono


__all__ = [
    "VistaContador",
    "cadena",
    "contador",
    "divisor",
    "modulo_decodificado",
    "registro",
    "rizado",
    "secuencia_de_texto",
]
