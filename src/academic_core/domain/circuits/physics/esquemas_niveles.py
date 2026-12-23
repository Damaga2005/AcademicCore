# SPDX-License-Identifier: MIT
"""Diagramas de niveles de energía."""

from __future__ import annotations

import math

from academic_core.domain.circuits.physics.esquemas_lienzo import (
    AZUL, GRIS, MORADO, NARANJA, NEGRO, ROJO, VERDE, Esquema, Lienzo, numero)


def _niveles(titulo, descripcion, niveles, unidad="J", nota="", proporcional=True) -> Esquema | None:
    """``niveles``: (energía, rótulo, color). A escala de energía salvo que se diga lo contrario."""
    if not niveles:
        return None
    energias = [e for e, _, _ in niveles]
    bajo, alto = min(energias), max(energias)
    lienzo = Lienzo()
    for i, (e, rotulo, color) in enumerate(niveles):
        if proporcional and alto > bajo:
            y = 350 - 290 * (e - bajo) / (alto - bajo)
        else:
            y = 350 - 290 * i / max(len(niveles) - 1, 1)
        lienzo.linea(180, y, 440, y, color, 2.5, nombre=f"nivel {i}")
        lienzo.texto(172, y + 4, rotulo, color, 12, "end")
        lienzo.texto(448, y + 4, numero(e, unidad), color, 12)
    lienzo.flecha(40, 360, 40, 60, GRIS, nombre="eje E")
    lienzo.texto(48, 66, "E", GRIS)
    return lienzo.esquema(titulo, descripcion, nota or "Separaciones verticales proporcionales a la energía.")


def oscilador(entrada, v) -> Esquema | None:
    n, E0, dE = entrada["n"], v["energia_punto_cero_J"], v["separacion_entre_niveles_J"]
    niveles = [(E0 + k * dE, f"n = {k}", ROJO if k == n else AZUL) for k in range(max(int(n) + 3, 4))][:14]
    return _niveles("Oscilador armónico cuántico", f"Niveles separados {numero(dE, 'J')}; el pedido es n = {n}.",
                    niveles)


def rotor(entrada, v) -> Esquema | None:
    l, E = v["numero_cuantico_l"], v["energia_J"]
    l = int(l)
    base = E / (l * (l + 1) / 2) if l else v["espaciado_al_anterior_J"] or 1.0
    niveles = [(base * k * (k + 1) / 2, f"l = {k} (×{2 * k + 1})", ROJO if k == l else AZUL)
               for k in range(min(l + 3, 12))]
    return _niveles("Rotor rígido", f"El nivel l = {l} tiene energía {numero(E, 'J')} y degeneración "
                    f"{2 * l + 1}.", niveles)


def caja3d(entrada, v) -> Esquema:
    E = v["energia_J"]
    nx, ny, nz = int(v["nx"]), int(v["ny"]), int(v["nz"])
    lienzo = Lienzo()
    for i, (n, eje) in enumerate(((nx, "x"), (ny, "y"), (nz, "z"))):
        x0, y = 40 + 200 * i, 210.0
        lienzo.linea(x0, 90, x0, y + 80, NEGRO, 3)
        lienzo.linea(x0 + 160, 90, x0 + 160, y + 80, NEGRO, 3)
        lienzo.curva([(x0 + 160 * k / 80, y - 75 * math.sin(n * math.pi * k / 80)) for k in range(81)], AZUL,
                     nombre=f"onda {eje}")
        lienzo.linea(x0, y, x0 + 160, y, GRIS, 1, True)
        lienzo.texto(x0 + 80, y + 105, f"n{eje} = {n}", AZUL, ancla="middle")
    lienzo.texto(320, 50, f"E = {numero(E, 'J')}, degeneración {int(v['degeneracion_enumerada'])}", ROJO,
                 ancla="middle")
    return lienzo.esquema("Partícula en una caja 3D", f"Estado ({nx}, {ny}, {nz}) con energía {numero(E, 'J')}.",
                          "Función de onda en cada dirección: ψ es el producto de las tres.")


def pozo_finito(entrada, v) -> Esquema | None:
    V0, a = entrada["profundidad_v0_J"], entrada["semi_ancho_a_m"]
    E = v["energia_desde_fondo_J"]
    k, q = v["xi"], v["eta"]
    lienzo, y0, alto = Lienzo(), 340.0, 250.0
    lienzo.curva([(30, y0 - alto), (220, y0 - alto), (220, y0), (420, y0), (420, y0 - alto), (610, y0 - alto)],
                 NEGRO, 3, nombre="potencial")
    yE = y0 - alto * E / V0
    lienzo.linea(220, yE, 420, yE, ROJO, 1.5, True, nombre="nivel")
    par = bool(v["es_par"])

    def psi(s):  # s en semianchos
        f = math.cos if par else math.sin
        return f(k * s) if abs(s) <= 1 else math.copysign(1, 1 if par or s > 0 else -1) * f(k) * math.exp(
            -q * (abs(s) - 1))

    lienzo.curva([(320 + 100 * s / 100, yE - 45 * psi(s / 100)) for s in range(-280, 281, 4)], AZUL,
                 nombre="psi")
    lienzo.texto(430, yE - 8, f"E = {numero(E, 'J')}", ROJO)
    lienzo.texto(620, y0 - alto - 8, f"V0 = {numero(V0, 'J')}", NEGRO, ancla="end")
    lienzo.texto(320, y0 + 22, f"ancho 2a = {numero(2 * a, 'm')}", GRIS, ancla="middle")
    return lienzo.esquema("Pozo finito", f"Estado ligado a {numero(E, 'J')} del fondo de un pozo de "
                          f"{numero(V0, 'J')}; la función de onda penetra en las paredes.",
                          "Energía a escala respecto a V0; ψ sin normalizar.")


def dos_estados(entrada, v) -> Esquema:
    energias = sorted((v[k], k) for k in v if k.startswith("energia_nivel") and k.endswith("_J"))
    probs = [v[k] for k in sorted(v) if k.startswith("probabilidad") and k.endswith("_tiempo")]
    lienzo = Lienzo()
    bajo, alto = energias[0][0], energias[-1][0]
    for i, (e, _) in enumerate(energias):
        y = 200 - 150 * (e - bajo) / (alto - bajo) if alto > bajo else 200 - 60 * i
        y += 30
        lienzo.linea(120, y, 330, y, AZUL, 2.5, nombre=f"nivel {i + 1}")
        lienzo.texto(338, y + 4, numero(e, "J"), AZUL, 12)
        lienzo.texto(112, y + 4, f"E{i + 1}", AZUL, 12, "end")
    for i, p in enumerate(probs[:6]):
        x = 80 + 85 * i
        lienzo.rect(x, 370 - 90 * p, 50, 90 * p, NARANJA, "none", nombre=f"probabilidad {i + 1}")
        lienzo.texto(x + 25, 362 - 90 * p, numero(p), NARANJA, 12, "middle")
        lienzo.texto(x + 25, 386, f"estado {i + 1}", GRIS, 11, "middle")
    lienzo.linea(60, 370, 600, 370, GRIS)
    return lienzo.esquema("Niveles y probabilidades", f"{len(energias)} niveles propios y probabilidad de cada "
                          "estado de la base en el instante pedido.", "Energías y barras a escala.")


def transicion(entrada, v) -> Esquema:
    dE, J = v["delta_E_J"], int(v["J_final"])
    J0 = int(entrada["J_inicial"]) if "J_inicial" in entrada else max(J - 1, 0)
    v0 = int(entrada["v_inicial"]) if "v_inicial" in entrada else 0
    lienzo = Lienzo()
    for base, vib in ((330.0, v0), (150.0, v0 + 1)):
        for k in range(4):
            y = base - 24 * k
            lienzo.linea(220, y, 420, y, AZUL, 1.8, nombre=f"v{vib} J{k}")
            lienzo.texto(428, y + 4, f"J = {k}", GRIS, 11)
        lienzo.texto(212, base - 30, f"v = {vib}", NEGRO, ancla="end")
    ya, yb = 330 - 24 * min(J0, 3), 150 - 24 * min(J, 3)
    lienzo.flecha(310, ya, 310, yb, ROJO, nombre="transición")
    lienzo.texto(320, (ya + yb) / 2, f"ΔE = {numero(dE, 'J')}", ROJO)
    lienzo.texto(320, (ya + yb) / 2 + 18, f"λ = {numero(v['lambda_m'], 'm')}", ROJO)
    return lienzo.esquema("Transición rotovibracional", f"Rama {v['rama']}: de J = {J0} a J = {J} al subir un "
                          f"nivel de vibración; ΔE = {numero(dE, 'J')}.",
                          "Niveles esquemáticos: la separación vibracional es mucho mayor que la rotacional.")


def hidrogenoide(entrada, v) -> Esquema:
    n, Z = int(entrada["n"]), int(entrada["Z"])
    E = v["energia_nivel_eV"]
    E1 = E * n * n
    niveles = [(E1 / (k * k), f"n = {k}", ROJO if k == n else AZUL) for k in range(1, max(n + 2, 5))]
    return _niveles("Átomo hidrogenoide", f"Z = {Z}: el nivel n = {n} está a {numero(E, 'eV')}; radio medio "
                    f"{numero(v['r_medio_m'], 'm')}.", niveles, "eV")


def momento_angular(entrada, v) -> Esquema:
    l, m = int(entrada["l"]), int(entrada["m"])
    L = math.sqrt(l * (l + 1))
    lienzo, cx, cy = Lienzo(), 220.0, 215.0
    k = 150.0 / (L or 1.0)
    lienzo.flecha(cx, 385, cx, 45, GRIS, nombre="eje z")
    lienzo.texto(cx + 8, 52, "z", GRIS)
    lienzo.arco(cx, cy, L * k, -90, 90, GRIS)
    for mm in range(-l, l + 1):
        x, y = cx + k * math.sqrt(max(L * L - mm * mm, 0)), cy - k * mm
        lienzo.linea(cx, y, x, y, GRIS, 0.8, True)
        lienzo.flecha(cx, cy, x, y, ROJO if mm == m else "#b9cdea", nombre=f"m {mm}")
        lienzo.texto(cx - 8, y + 4, f"m = {mm}", ROJO if mm == m else GRIS, 12, "end")
    lienzo.texto(460, 150, f"|L|² = {numero(v['L2_valor_propio'])}", NEGRO)
    lienzo.texto(460, 175, f"Lz = {numero(v['Lz_valor_propio'])}", ROJO)
    return lienzo.esquema("Cuantización del momento angular", f"l = {l}: {2 * l + 1} orientaciones; la pedida es "
                          f"m = {m}.", "|L| = √(l(l+1))·ħ: nunca queda alineado del todo con z.")


def escalones(entrada, v) -> Esquema:
    n = int(entrada["n"])
    lienzo = Lienzo()
    for i, k in enumerate((n - 1, n, n + 1)):
        if k < 0:
            continue
        y = 300 - 90 * i
        lienzo.linea(160, y, 480, y, ROJO if k == n else AZUL, 2.5, nombre=f"nivel {k}")
        lienzo.texto(150, y + 4, f"n = {k}", NEGRO, ancla="end")
    lienzo.flecha(260, 210, 260, 130, VERDE, nombre="subir")
    lienzo.texto(250, 170, f"a†: {numero(v['coeficiente_subir'])}", VERDE, ancla="end")
    if n > 0:
        lienzo.flecha(380, 210, 380, 290, MORADO, nombre="bajar")
        lienzo.texto(390, 250, f"a: {numero(v['coeficiente_bajar'])}", MORADO)
    return lienzo.esquema("Operadores escalera", f"Desde n = {n}: subir multiplica por "
                          f"{numero(v['coeficiente_subir'])} y bajar por {numero(v['coeficiente_bajar'])}.")


def boltzmann(entrada, v) -> Esquema | None:
    if "poblacion_inferior_N1" not in v:
        return None
    N1, N2 = v["poblacion_inferior_N1"], v["poblacion_superior_N2"]
    tope = max(N1, N2) or 1.0
    lienzo = Lienzo()
    for y, N, rotulo, color in ((320.0, N1, "inferior", AZUL), (120.0, N2, "superior", ROJO)):
        lienzo.linea(140, y, 250, y, color, 3, nombre=rotulo)
        lienzo.rect(270, y - 24, 260 * N / tope, 24, color, "none", nombre=f"población {rotulo}")
        lienzo.texto(132, y + 4, rotulo, color, ancla="end")
        lienzo.texto(270, y + 18, f"N = {numero(N)}", color)
    lienzo.flecha(190, 320, 190, 122, GRIS, nombre="ΔE")
    lienzo.texto(200, 225, f"ΔE = {numero(v['delta_E_eV'], 'eV')}", GRIS)
    lienzo.texto(620, 40, f"T = {numero(v['temperatura_K'], 'K')}, N2/N1 = "
                          f"{numero(v['razon_poblaciones_N2_N1'])}", NEGRO, ancla="end")
    return lienzo.esquema("Poblaciones de Boltzmann", f"A {numero(v['temperatura_K'], 'K')} hay {numero(N2)} "
                          f"arriba por {numero(N1)} abajo.", "Barras a escala entre sí.")


def fotoelectrico(entrada, v) -> Esquema:
    hay = bool(v["hay_emision"])
    lienzo = Lienzo()
    lienzo.rect(60, 230, 520, 150, "#dddddd", NEGRO, nombre="metal")
    lienzo.curva([(60 + 3 * i, 60 + 1.9 * i + 7 * math.sin(i / 3)) for i in range(0, 89)], MORADO, 2,
                 nombre="fotón")
    lienzo.circulo(330, 230, 7, AZUL, AZUL, nombre="electrón")
    if hay:
        lienzo.flecha(330, 222, 460, 90, AZUL, nombre="emitido")
        lienzo.texto(468, 86, f"Ec máx = {numero(v['k_max_ev'], 'eV')}", AZUL)
        lienzo.texto(468, 106, f"frenado {numero(v['potencial_frenado_v'], 'V')}", AZUL)
    else:
        lienzo.texto(360, 200, "no sale ningún electrón", ROJO)
    lienzo.texto(60, 50, f"fotón de {numero(v['e_fot_ev'], 'eV')}", MORADO)
    lienzo.texto(320, 300, f"trabajo de extracción {numero(v['trabajo_extraccion_ev'], 'eV')}", NEGRO,
                 ancla="middle")
    return lienzo.esquema("Efecto fotoeléctrico", f"Fotón de {numero(v['e_fot_ev'], 'eV')} sobre un metal de "
                          f"{numero(v['trabajo_extraccion_ev'], 'eV')}: "
                          + ("hay emisión." if hay else "no hay emisión."))


def oscilador_3d(entrada, v) -> Esquema | None:
    N, E = int(v["numero_total_N"]), v["energia_eV"]
    hw = E / (N + 1.5)
    niveles = [(hw * (k + 1.5), f"N = {k} (×{(k + 1) * (k + 2) // 2})", ROJO if k == N else AZUL)
               for k in range(min(N + 3, 10))]
    return _niveles("Oscilador armónico 3D", f"El estado pedido tiene N = {N}, energía {numero(E, 'eV')} y "
                    f"degeneración {int(v['degeneracion_total_enumerada'])}.", niveles, "eV")
