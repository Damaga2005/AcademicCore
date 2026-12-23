# SPDX-License-Identifier: MIT
"""Esquemas de circuitos sencillos con sus valores y corrientes (la electrónica detallada es de CircuitsLab)."""

from __future__ import annotations

from academic_core.domain.circuits.physics.esquemas_lienzo import (
    AZUL, GRIS, NEGRO, ROJO, VERDE, Esquema, Lienzo, numero)

_NOTA = "Corriente convencional; valores del enunciado y del resultado."


def _resistencia(l: Lienzo, x, y, rotulo, vertical=True, lado=1, nombre="R") -> None:
    if vertical:
        l.rect(x - 9, y - 26, 18, 52, "#ffffff", nombre=nombre)
        l.texto(x + 16 * lado, y + 4, rotulo, NEGRO, 12, "start" if lado > 0 else "end")
    else:
        l.rect(x - 26, y - 9, 52, 18, "#ffffff", nombre=nombre)
        l.texto(x, y - 15, rotulo, NEGRO, 12, "middle")


def _pila(l: Lienzo, x, y, rotulo, lado=-1, arriba=True) -> None:
    """Pila vertical centrada en (x, y); ``arriba``: borne positivo arriba."""
    l.rect(x - 16, y - 7, 32, 14, "#ffffff", "#ffffff")
    largo, corto = (y - 6, y + 6) if arriba else (y + 6, y - 6)
    l.linea(x - 16, largo, x + 16, largo, NEGRO, 2, nombre="pila+")
    l.linea(x - 8, corto, x + 8, corto, NEGRO, 5, nombre="pila-")
    l.texto(x + 22 * lado, y + 4, rotulo, AZUL, 12, "start" if lado > 0 else "end")


def _condensador(l: Lienzo, x, y, rotulo, lado=1) -> None:
    l.rect(x - 16, y - 7, 32, 14, "#ffffff", "#ffffff")
    for dy in (-6, 6):
        l.linea(x - 16, y + dy, x + 16, y + dy, NEGRO, 2.4, nombre="C")
    l.texto(x + 22 * lado, y + 4, rotulo, NEGRO, 12, "start" if lado > 0 else "end")


def _malla(l: Lienzo) -> None:
    l.rect(140, 90, 360, 240)


def bateria(entrada, v) -> Esquema:
    e, r, R, I = entrada["fem"], entrada["r_int"], entrada["R_carrega"], v["corrent_A"]
    l = Lienzo()
    _malla(l)
    _pila(l, 140, 160, f"ε = {numero(e, 'V')}")
    _resistencia(l, 140, 260, f"r = {numero(r, 'Ω')}", lado=-1)
    _resistencia(l, 500, 210, f"R = {numero(R, 'Ω')}")
    l.flecha(270, 90, 350, 90, ROJO, nombre="corriente")
    l.texto(310, 78, f"I = {numero(I, 'A')}", ROJO, ancla="middle")
    l.texto(320, 360, f"V en bornes = {numero(v['voltatge_borns_V'], 'V')}; rendimiento "
            f"{numero(v['rendiment_percentatge'], '%')}", GRIS, ancla="middle")
    return l.esquema("Pila real con carga", f"Pila de {numero(e, 'V')} y resistencia interna {numero(r, 'Ω')} "
                     f"sobre {numero(R, 'Ω')}: corriente {numero(I, 'A')}.", _NOTA)


def maxima_potencia(entrada, v) -> Esquema:
    e, r = entrada["fem"], entrada["r_int"]
    R, I, P = v["R_optima_Ohm"], v["corrent_a_Pmax_A"], v["potencia_maxima_W"]
    l = Lienzo()
    _malla(l)
    _pila(l, 140, 160, f"ε = {numero(e, 'V')}")
    _resistencia(l, 140, 260, f"r = {numero(r, 'Ω')}", lado=-1)
    _resistencia(l, 500, 210, f"R óptima = {numero(R, 'Ω')}")
    l.flecha(270, 90, 350, 90, ROJO, nombre="corriente")
    l.texto(310, 78, f"I = {numero(I, 'A')}", ROJO, ancla="middle")
    l.texto(320, 360, f"potencia máxima en la carga {numero(P, 'W')}", GRIS, ancla="middle")
    return l.esquema("Máxima transferencia de potencia", f"Carga óptima {numero(R, 'Ω')}, corriente "
                     f"{numero(I, 'A')}, potencia {numero(P, 'W')}.", _NOTA)


def _ramas(valores, rotulos, serie: bool, titulo, descripcion, tension, condensador=False) -> Esquema | None:
    n = len(valores)
    if not 1 <= n <= 6:
        return None
    l = Lienzo()
    dibuja = _condensador if condensador else (lambda lz, x, y, t: _resistencia(lz, x, y, t))
    if serie:
        _malla(l)
        _pila(l, 140, 210, numero(tension, "V"))
        paso = 360.0 / n
        for i, t in enumerate(rotulos):
            x = 140 + paso * (i + 0.5)
            if condensador:
                l.rect(x - 7, 80, 14, 20, "#ffffff", "#ffffff")
                for dx in (-6, 6):
                    l.linea(x + dx, 74, x + dx, 106, NEGRO, 2.4, nombre="C")
                l.texto(x, 62 if i % 2 == 0 else 126, t, NEGRO, 12, "middle")
            else:
                _resistencia(l, x, 90, t, vertical=False)
    else:
        x_fin = 170 + min(130.0, 420.0 / n) * n
        paso = (x_fin - 170) / n
        ultimo = 170 + paso * (n - 0.5)
        l.linea(100, 90, ultimo, 90)
        l.linea(100, 330, ultimo, 330)
        l.linea(100, 90, 100, 330)
        _pila(l, 100, 210, numero(tension, "V"))
        for i, t in enumerate(rotulos):
            x = 170 + paso * (i + 0.5)
            l.linea(x, 90, x, 330)
            y = 180 if i % 2 == 0 else 250
            dibuja(l, x, y, t)
    return l.esquema(titulo, descripcion, _NOTA)


def resistencias(entrada, v) -> Esquema | None:
    R = entrada["resistencies"]
    serie = "serie" in str(entrada["mode"]) and "paral" not in str(entrada["mode"])
    if "mixt" in str(entrada["mode"]):
        return None
    return _ramas(R, [f"{numero(x, 'Ω')}" for x in R], serie,
                  "Resistencias en " + ("serie" if serie else "paralelo"),
                  f"{len(R)} resistencias: equivalente {numero(v['Req_Ohm'], 'Ω')}, corriente total "
                  f"{numero(v['corrent_total_A'], 'A')}.", entrada["V"])


def condensadores(entrada, v) -> Esquema | None:
    C = entrada["capacidades_uF"]
    serie = "serie" in str(entrada["conexion"])
    return _ramas(C, [f"{numero(x, 'µF')}" for x in C], serie,
                  "Condensadores en " + ("serie" if serie else "paralelo"),
                  f"{len(C)} condensadores: equivalente {numero(v['capacidad_equivalente_uF'], 'µF')}, carga total "
                  f"{numero(v['carga_total_uC'], 'µC')}.", entrada["V_total"], condensador=True)


def kirchhoff(entrada, v) -> Esquema:
    l = Lienzo()
    l.linea(130, 80, 510, 80)
    l.linea(130, 340, 510, 340)
    for i, x in enumerate((130, 320, 510), 1):
        e, r, I = entrada[f"E{i}"], entrada[f"R{i}"], v[f"I{i}_A"]
        l.linea(x, 80, x, 340)
        _resistencia(l, x, 160, f"R{i} = {numero(r, 'Ω')}")
        if e:
            _pila(l, x, 260, f"E{i} = {numero(e, 'V')}", lado=1, arriba=e > 0)
        if I:  # la flecha indica el sentido real; positivo es hacia el nudo superior
            y0, y1 = (130, 95) if I > 0 else (95, 130)
            l.flecha(x - 20, y0, x - 20, y1, ROJO, nombre=f"I{i}")
        l.texto(x - 26, 118, f"{numero(abs(I), 'A')}", ROJO, 12, "end")
    l.circulo(320, 80, 4, NEGRO)
    l.circulo(320, 340, 4, NEGRO)
    l.texto(320, 62, f"V = {numero(v['V_nudo_superior_V'], 'V')}", AZUL, ancla="middle")
    l.texto(320, 362, "0 V", GRIS, ancla="middle")
    return l.esquema("Tres ramas entre dos nudos", "Nudo superior a " + numero(v["V_nudo_superior_V"], "V")
                     + "; corrientes " + ", ".join(numero(v[f"I{i}_A"], "A") for i in (1, 2, 3))
                     + " (positiva hacia el nudo superior).", _NOTA)


def rc(entrada, v) -> Esquema:
    R, C, e, t = entrada["R"], entrada["C"], entrada["fem"], entrada["t"]
    carga = str(entrada["mode"]).startswith("carr")
    l = Lienzo()
    _malla(l)
    if carga:
        _pila(l, 140, 210, f"ε = {numero(e, 'V')}")
    _resistencia(l, 320, 90, f"R = {numero(R, 'Ω')}", vertical=False)
    _condensador(l, 500, 210, f"C = {numero(1e6 * C, 'µF')}", lado=-1)
    l.texto(478, 232, f"Vc = {numero(v['V_C_V'], 'V')}", AZUL, 12, "end")
    l.flecha(190, 90, 250, 90, ROJO, nombre="corriente") if carga else l.flecha(250, 90, 190, 90, ROJO,
                                                                               nombre="corriente")
    l.texto(220, 78, f"I = {numero(v['I_t_A'], 'A')}", ROJO, ancla="middle")
    l.texto(320, 362, f"t = {numero(t, 's')},  τ = {numero(v['tau_s'], 's')}", GRIS, ancla="middle")
    return l.esquema(("Carga" if carga else "Descarga") + " de un condensador (RC)",
                     f"R={numero(R, 'Ω')}, C={numero(C, 'F')}: en t={numero(t, 's')}, V del condensador "
                     f"{numero(v['V_C_V'], 'V')} y corriente {numero(v['I_t_A'], 'A')}.", _NOTA)


def rl(entrada, v) -> Esquema | None:
    if "I_t_A" not in v or "R" not in entrada:
        return None
    R, L, e, t = entrada["R"], entrada["L"], entrada["fem"], entrada["t"]
    l = Lienzo()
    _malla(l)
    if "estab" in str(entrada["tipus"]):
        _pila(l, 140, 210, f"ε = {numero(e, 'V')}")
    _resistencia(l, 320, 90, f"R = {numero(R, 'Ω')}", vertical=False)
    l.rect(488, 180, 24, 60, "#ffffff", "#ffffff")
    for i in range(4):
        l.arco(500, 187.5 + 15 * i, 7.5, -90, 90, NEGRO)
    l.texto(478, 214, f"L = {numero(L, 'H')}", NEGRO, 12, "end")
    l.flecha(190, 90, 250, 90, ROJO, nombre="corriente")
    l.texto(220, 78, f"I = {numero(v['I_t_A'], 'A')}", ROJO, ancla="middle")
    l.texto(320, 362, f"t = {numero(t, 's')},  τ = {numero(v['tau_s'], 's')}", GRIS, ancla="middle")
    return l.esquema("Transitorio RL", f"R={numero(R, 'Ω')}, L={numero(L, 'H')}: en t={numero(t, 's')} la "
                     f"corriente es {numero(v['I_t_A'], 'A')}.", _NOTA)
