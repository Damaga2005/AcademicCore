# SPDX-License-Identifier: MIT
"""Cargas o masas puestas en puntos del plano, y lo que le pasa a otra que se pone o se lleva cerca de ellas.

Los dos campos se tratan igual, porque sus leyes tienen la misma forma: fuerza = lo que se pone × campo, y el trabajo que hace el campo al ir
de un punto a otro es la energía potencial que se pierde. También se busca dónde se compensan dos cuerpos, qué carga deja el campo con una
sola componente y hasta dónde llega algo que se aleja de una masa.
"""

from __future__ import annotations

import math
from typing import Any

from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.domain.circuits.physics.constantes import valor as _cte
from academic_core.domain.circuits.physics.contraste import contraste, integral, menos_gradiente
from academic_core.domain.circuits.physics.contrato import error, num, req, vector

K = 1.0 / (4.0 * math.pi * _cte("eps0"))
G = _cte("G")
MODOS = ("cargas", "cargas_camino", "masas", "masas_camino", "equilibrio_cargas", "equilibrio_masas", "componente_nula", "alejarse")
_CERCA = 1e-12
Cuerpos = list[tuple[float, list[float]]]


def _sitio(entrada: dict[str, Any], clave: str) -> list[float]:
    """Un punto con sus tres coordenadas: las que no se dan valen cero, que es el plano xy."""
    return [*vector(entrada, clave), 0.0, 0.0][:3]


def _cuerpos(entrada: dict[str, Any], electrico: bool) -> Cuerpos:
    lista, clave = ("cargas", "q") if electrico else ("masas", "m_kg")
    hay = req(entrada, lista)
    if not isinstance(hay, (list, tuple)) or not hay or not all(isinstance(c, dict) for c in hay):
        raise error("BAD_INPUT", f"«{lista}» tiene que ser una lista con el valor y la posición de cada una")
    cuerpos = [(num(c, clave), _sitio(c, "pos")) for c in hay]
    if not electrico and any(m <= 0 for m, _p in cuerpos):
        raise error("BAD_INPUT", "las masas tienen que ser mayores que cero")
    for i, (_q, p) in enumerate(cuerpos):
        if any(math.dist(p, r) < _CERCA for _s, r in cuerpos[:i]):
            raise error("BAD_INPUT", "hay dos cuerpos en el mismo punto")
    return cuerpos


def _claves(electrico: bool) -> tuple[str, str, str, str]:
    """Cómo se llaman el campo, su módulo y el potencial, y la unidad del campo: V/m y V, o m/s² y J/kg."""
    return ("campo_electrico_vector_N_C", "campo_electrico_modulo_N_C", "potencial_V", "N/C") if electrico else ("gravedad_vector_m_s2", "gravedad_modulo_m_s2", "potencial_gravitatorio_J_kg", "m/s²")


def _campo(k: float, cuerpos: Cuerpos, punto: list[float], nombre: str = "el punto") -> tuple[list[float], float]:
    campo, potencial = [0.0, 0.0, 0.0], 0.0
    for q, p in cuerpos:
        d = math.dist(punto, p)
        if d < _CERCA:
            raise error("SINGULARITY", f"{nombre} coincide con uno de los cuerpos, y ahí el campo no tiene valor")
        potencial += k * q / d
        campo = [c + k * q * (x - y) / d**3 for c, x, y in zip(campo, punto, p, strict=True)]
    return campo, potencial


def _camino(k: float, cuerpos: Cuerpos, desde: list[float] | None, hasta: list[float]) -> float:
    """∫ campo·dl por la recta que une los dos puntos, o desde muy lejos apartándose del centro de todos."""
    centro = [sum(p[i] for _q, p in cuerpos) / len(cuerpos) for i in range(3)]
    salida = [h - c for h, c in zip(hasta, centro, strict=True)]
    salida = [x / math.hypot(*salida) for x in salida] if any(salida) else [0.0, 0.0, 1.0]

    def paso(s: float, cuerpo: tuple[float, list[float]]) -> float:
        q, p = cuerpo
        escala = math.dist(p, hasta)                         # cada uno con su tamaño: uno lejano no deja ver a uno cercano
        if desde is None:                                    # del punto (s = 0) a muy lejos (s = 1), recorrido al revés
            punto = [h + d * escala * s / (1 - s) for h, d in zip(hasta, salida, strict=True)]
            dl = [-d * escala / (1 - s) ** 2 for d in salida]
        else:
            punto = [a + (b - a) * s for a, b in zip(desde, hasta, strict=True)]
            dl = [b - a for a, b in zip(desde, hasta, strict=True)]
        return k * q * sum((x - y) * d for x, y, d in zip(punto, p, dl, strict=True)) / math.dist(punto, p) ** 3

    return math.fsum(integral(lambda s, c=c: paso(s, c), 0.0, 1.0, 400) for c in cuerpos)


def _despejado(cuerpos: Cuerpos, desde: list[float] | None, hasta: list[float]) -> bool:
    """¿Pasa la recta lejos de todos los cuerpos, para poder sumar por ella?"""
    cerca = 0.0 if desde is None else 0.02 * math.dist(desde, hasta)       # y no demasiado cerca para lo larga que es la recta
    if desde is None:
        centro = [sum(p[i] for _q, p in cuerpos) / len(cuerpos) for i in range(3)]
        salida = [h - c for h, c in zip(hasta, centro, strict=True)]
        salida = salida if any(salida) else [0.0, 0.0, 1.0]
        lejos = 1e3 * max(math.dist(p, hasta) for _q, p in cuerpos) / math.hypot(*salida)
        desde = [h + lejos * d for h, d in zip(hasta, salida, strict=True)]
    va = [b - a for a, b in zip(hasta, desde, strict=True)]
    largo2 = sum(x * x for x in va) or 1.0
    for _q, p in cuerpos:
        s = min(1.0, max(0.0, sum((x - a) * d for x, a, d in zip(p, hasta, va, strict=True)) / largo2))
        if math.dist(p, [a + s * d for a, d in zip(hasta, va, strict=True)]) < max(cerca, 0.05 * math.dist(p, hasta)):
            return False
    return True


def _punto(p: list[float]) -> str:
    return "(" + "; ".join(f"{x:.4g}" for x in (p if p[2] else p[:2])).replace(".", ",").replace("-", "−") + ") m"


def _fuerza_y_trabajo(entrada: dict[str, Any], traza: Trace, electrico: bool, camino: bool) -> dict[str, Any]:
    k = K if electrico else -G
    cuerpos, punto = _cuerpos(entrada, electrico), _sitio(entrada, "punto")
    campo, potencial = _campo(k, cuerpos, punto)
    e, de, u_campo, u_pot = (r"\vec E", "eléctrico", "N/C", "V") if electrico else (r"\vec g", "gravitatorio", "m/s²", "J/kg")
    traza.add(kind="metodo", rule="campo.superposicion", label=f"Campo {de} y potencial en el punto", before=f"{len(cuerpos)} cuerpos, punto {_punto(punto)}", after=f"campo = {math.hypot(*campo):.4g} {u_campo}, V = {potencial:.4g} {u_pot}",
              why="Cada uno pone su parte como si los demás no estuvieran: los campos se suman con su dirección y los potenciales, como números", latex=(r"\vec E=\sum k\frac{q_i}{r_i^2}\hat r_i,\quad V=\sum k\frac{q_i}{r_i}" if electrico else r"\vec g=-\sum G\frac{m_i}{r_i^2}\hat r_i,\quad V=-\sum G\frac{m_i}{r_i}"))
    c, m, v, _u = _claves(electrico)
    valores: dict[str, Any] = {c: campo, m: math.hypot(*campo), v: potencial}
    unidades = {c: u_campo, m: u_campo, v: u_pot}
    pendiente, tope = menos_gradiente(k, cuerpos, punto)
    pares: list[tuple[float, ...]] = [(a, b, tope * 10) for a, b in zip(campo, pendiente, strict=True)]
    masa = num(entrada, "masa_prueba_kg") if entrada.get("masa_prueba_kg") is not None else None
    if masa is not None and masa <= 0:
        raise error("BAD_INPUT", "la masa de lo que se mueve tiene que ser mayor que cero")
    prueba = (num(entrada, "carga_prueba_C") if entrada.get("carga_prueba_C") is not None else None) if electrico else masa
    if prueba is None:
        if camino or any(entrada.get(c) is not None for c in ("velocidad_inicial_m_s", "masa_prueba_kg")):
            raise error("MISSING_INPUT", "falta la carga de lo que se mueve")
        return _fin(valores, unidades, pares, "la pendiente del potencial da el mismo campo")
    if prueba == 0:
        raise error("BAD_INPUT", "la carga que se pone en el punto no puede ser cero")
    desde = _sitio(entrada, "punto_inicial") if camino else None
    antes = _campo(k, cuerpos, desde, "el punto de partida")[1] if desde is not None else 0.0
    fuerza, trabajo = [prueba * c for c in campo], prueba * (antes - potencial)
    valores |= {"fuerza_vector_N": fuerza, "fuerza_modulo_N": math.hypot(*fuerza), "energia_potencial_J": prueba * potencial, "trabajo_del_campo_J": trabajo}
    unidades |= {"fuerza_vector_N": "N", "fuerza_modulo_N": "N", "energia_potencial_J": "J", "trabajo_del_campo_J": "J"}
    letra, cosa = ("q", "carga") if electrico else ("m", "masa")
    traza.add(kind="metodo", rule="campo.fuerza", label=f"Fuerza sobre la {cosa} puesta en el punto", before=f"{letra} = {prueba:.4g}", after=f"F = {math.hypot(*fuerza):.4g} N",
              why=f"La fuerza es la {cosa} por el campo" + ("; como la carga es negativa, va al revés que él" if prueba < 0 else ""), latex=rf"\vec F={letra}\,{e}")
    traza.add(kind="metodo", rule="campo.trabajo", label=f"Trabajo del campo al llevarla {'desde muy lejos' if desde is None else 'desde ' + _punto(desde)}", before=f"V al salir = {antes:.4g} {u_pot}, V al llegar = {potencial:.4g} {u_pot}", after=f"W = {trabajo:.4g} J",
              why="Es la energía potencial que pierde. Si sale negativo, el campo se opone y la tiene que llevar algo de fuera", latex=rf"W={letra}\,(V_{{salida}}-V_{{llegada}})")
    if _despejado(cuerpos, desde, punto):
        pares.append((trabajo, prueba * _camino(k, cuerpos, desde, punto), max(abs(prueba * k * q) / math.dist(p, punto) for q, p in cuerpos)))
    if entrada.get("velocidad_inicial_m_s") is not None:
        if masa is None:
            raise error("MISSING_INPUT", "falta la masa de lo que se mueve para saber a qué velocidad llega")
        v0 = num(entrada, "velocidad_inicial_m_s")
        if v0 < 0:
            raise error("BAD_INPUT", "la rapidez al salir no puede ser negativa")
        cuadrado = v0**2 + 2 * trabajo / masa
        if cuadrado < 0:
            raise error("PHYSICAL_LIMIT", "no llega a ese punto: el campo la frena del todo antes")
        valores["velocidad_al_llegar_m_s"], unidades["velocidad_al_llegar_m_s"] = math.sqrt(cuadrado), "m/s"
        traza.add(kind="metodo", rule="campo.energia", label="Velocidad al llegar", before=f"v al salir = {v0:.4g} m/s, m = {masa:.4g} kg", after=f"v = {math.sqrt(cuadrado):.4g} m/s",
                  why="El trabajo del campo se queda en energía cinética, si no actúa nada más", latex=r"\tfrac12 m v^2=\tfrac12 m v_0^2+W")
        pares.append((masa * cuadrado / 2 + prueba * potencial, masa * v0**2 / 2 + prueba * antes, abs(prueba * potencial) + abs(prueba * antes)))
    return _fin(valores, unidades, pares, "la pendiente del potencial da el mismo campo, y sumar la fuerza paso a paso da el mismo trabajo")


def _fin(valores: dict[str, Any], unidades: dict[str, str], pares: list[tuple[float, ...]], detalle: str) -> dict[str, Any]:
    return {"valores": valores, "unidades": unidades, "sello": contraste("plano.segunda_cuenta", detalle, *pares, rel=1e-6), "hipotesis": (("cuerpos_puntuales", "asumida"), ("solo_actuan_estos_cuerpos", "asumida"))}


def _equilibrio(entrada: dict[str, Any], traza: Trace, electrico: bool) -> dict[str, Any]:
    cuerpos = _cuerpos(entrada, electrico)
    if len(cuerpos) != 2:
        raise error("BAD_INPUT", "para buscar dónde se compensan hacen falta justo dos cuerpos")
    (q1, p1), (q2, p2) = cuerpos
    if q1 == 0 or q2 == 0:
        raise error("BAD_INPUT", "las dos cargas tienen que ser distintas de cero")
    if q1 == -q2:
        raise error("PHYSICAL_LIMIT", "dos cargas iguales y de signo contrario no se compensan en ningún punto a una distancia finita")
    largo, raiz = math.dist(p1, p2), math.sqrt(abs(q2 / q1))
    d1 = largo / (1 + raiz) if q1 * q2 > 0 else largo / (1 - raiz)      # medida desde el primero hacia el segundo; negativa si queda por detrás
    punto = [a + (b - a) * d1 / largo for a, b in zip(p1, p2, strict=True)]
    letra = "q" if electrico else "m"
    if q1 * q2 > 0:
        why, latex = "Entre los dos los campos van en sentidos contrarios, y se anulan donde tienen el mismo módulo", rf"\frac{{{letra}_1}}{{d_1^2}}=\frac{{{letra}_2}}{{(d-d_1)^2}}"
    else:
        why, latex = "Con signos contrarios solo se anulan fuera del segmento que las une, más cerca de la carga menor", r"\frac{|q_1|}{d_1^2}=\frac{|q_2|}{d_2^2},\quad |d_1-d_2|=d"
    traza.add(kind="metodo", rule="campo.nulo", label="Donde se compensan los dos campos", before=f"separados {largo:.4g} m", after=f"punto {_punto(punto)}", why=why, latex=latex)
    campo, potencial = _campo(K if electrico else -G, cuerpos, punto)
    uno = abs((K if electrico else G) * q1) / d1**2
    valores = {"punto_de_equilibrio_m": punto, "distancia_al_primero_m": abs(d1), "distancia_al_segundo_m": math.dist(punto, p2), _claves(electrico)[2]: potencial}
    return _fin(valores, {"punto_de_equilibrio_m": "m", "distancia_al_primero_m": "m", "distancia_al_segundo_m": "m", _claves(electrico)[2]: "V" if electrico else "J/kg"}, [(c, 0.0, uno) for c in campo], "el campo de los dos, sumado en ese punto, da cero")


def _componente_nula(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    cuerpos, punto, sitio = _cuerpos(entrada, True), _sitio(entrada, "punto"), _sitio(entrada, "posicion_desconocida")
    eje = str(req(entrada, "componente_nula")).lower()
    if eje not in ("x", "y"):
        raise error("BAD_INPUT", "la componente que vale cero tiene que ser «x» o «y»")
    if any(math.dist(sitio, p) < _CERCA for _q, p in cuerpos):
        raise error("BAD_INPUT", "hay dos cargas en el mismo punto")
    i = "xy".index(eje)
    ya = _campo(K, cuerpos, punto)[0][i]
    por_culombio = _campo(K, [(1.0, sitio)], punto)[0][i]
    if abs(por_culombio) < 1e-12 * K / math.dist(punto, sitio) ** 2:
        raise error("PHYSICAL_LIMIT", f"desde ese sitio la carga no crea campo según {eje} en el punto: no hay forma de compensar esa componente")
    q = -ya / por_culombio
    total, potencial = _campo(K, [*cuerpos, (q, sitio)], punto)
    total[i] = 0.0
    traza.add(kind="metodo", rule="campo.incognita", label=f"La componente {eje} tiene que dar cero", before=f"las conocidas ponen {ya:.4g} N/C según {eje}", after=f"q = {q:.4g} C",
              why="Lo que pone cada carga es proporcional a ella: se despeja la que compensa a las demás", latex=rf"\sum E_{{i,{eje}}}+k\frac{{q}}{{r^3}}({eje}_P-{eje}_q)=0")
    pendiente, tope = menos_gradiente(K, [*cuerpos, (q, sitio)], punto)
    return _fin({"carga_desconocida_C": q, "campo_electrico_vector_N_C": total, "campo_electrico_modulo_N_C": math.hypot(*total), "potencial_V": potencial}, {"carga_desconocida_C": "C", "campo_electrico_vector_N_C": "N/C", "campo_electrico_modulo_N_C": "N/C", "potencial_V": "V"},
                [(a, b, 10 * tope) for a, b in zip(total, pendiente, strict=True)], "con esa carga puesta, la pendiente del potencial da el mismo campo")


def _alejarse(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    cuerpos, punto, v0 = _cuerpos(entrada, False), _sitio(entrada, "punto"), num(entrada, "velocidad_inicial_m_s")
    if len(cuerpos) != 1:
        raise error("BAD_INPUT", "para saber hasta dónde se aleja hace falta una sola masa fija")
    if v0 < 0:
        raise error("BAD_INPUT", "la rapidez al salir no puede ser negativa")
    masa, sitio = cuerpos[0]
    d0 = math.dist(punto, sitio)
    if d0 < _CERCA:
        raise error("SINGULARITY", "sale del mismo punto en el que está la masa")
    escape = math.sqrt(2 * G * masa / d0)
    valores: dict[str, Any] = {"distancia_al_salir_m": d0, "velocidad_para_no_volver_m_s": escape}
    unidades = {"distancia_al_salir_m": "m", "velocidad_para_no_volver_m_s": "m/s"}
    if v0 >= escape:
        raise error("PHYSICAL_LIMIT", f"no se para nunca: para volver tendría que salir a menos de {escape:.4g} m/s".replace(".", ","))
    lejos = 1 / (1 / d0 - v0**2 / (2 * G * masa))
    traza.add(kind="metodo", rule="gravitacion.alejarse", label="Se para cuando toda la energía cinética es potencial", before=f"sale a {d0:.4g} m con {v0:.4g} m/s", after=f"llega a {lejos:.4g} m",
              why="La masa de lo que se lanza se va de la cuenta: todas llegan igual de lejos", latex=r"\tfrac12 v_0^2-\frac{GM}{d_0}=-\frac{GM}{d_{max}}")
    pares = [(v0**2 / 2, integral(lambda r: G * masa / r**2, d0, lejos), G * masa / d0)]
    return _fin({"distancia_maxima_m": lejos, **valores}, {"distancia_maxima_m": "m", **unidades}, pares, "sumar la atracción a lo largo del camino gasta justo la energía cinética")


def cuerpos_en_el_plano(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    modo = str(req(entrada, "modo"))
    if modo not in MODOS:
        raise error("BAD_INPUT", f"modo no soportado: {modo} ({', '.join(MODOS)})")
    if modo in ("cargas", "cargas_camino", "masas", "masas_camino"):
        return _fuerza_y_trabajo(entrada, traza, modo.startswith("cargas"), modo.endswith("camino"))
    if modo.startswith("equilibrio"):
        return _equilibrio(entrada, traza, modo == "equilibrio_cargas")
    return _componente_nula(entrada, traza) if modo == "componente_nula" else _alejarse(entrada, traza)


__all__ = ["MODOS", "cuerpos_en_el_plano"]
