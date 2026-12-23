# SPDX-License-Identifier: MIT
"""Cuantica: osciladores, momento angular, niveles y sistemas de pocos estados (PHYSICS_LAB). Origen: funciones separadas por dominio desde huecos_fisica.py el 2026-12-13."""

from __future__ import annotations

import math
from typing import Any

try:
    import numpy as np
except ImportError:  # pragma: no cover - entorno sin dependencias científicas (CI-16)
    np = None  # type: ignore[assignment]

from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.domain.circuits.mathlab.verify import DISCREPANT, NUMERIC_ONLY, VERIFIED, Seal
from academic_core.domain.circuits.physics import modos_inversos
from academic_core.domain.circuits.physics.constantes import valor as _cte
from academic_core.domain.circuits.physics.contrato import error, num, req, veredicto_con_redondeo


def oscilador_cuantico_armonico(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Oscilador cuántico armónico: niveles e incertidumbres (PHY-QNT-001).

    E_n = ħω(n+1/2) con ω = 2πν suministrada; Δx = sqrt(ħ(n+1/2)/(mω)) y
    Δp = sqrt(ħ·m·ω·(n+1/2)). Segundo camino (identidades independientes
    de la fórmula de E_n): Δx·Δp = ħ(n+1/2) y ⟨E⟩ reconstruida desde
    ⟨p²⟩/2m + ½mω²⟨x²⟩ con ⟨x²⟩=Δx², ⟨p²⟩=Δp².
    """
    masa = num(entrada, "masa_kg")
    frecu = num(entrada, "frecuencia_Hz")
    n_crudo = req(entrada, "n")
    if isinstance(n_crudo, bool) or not isinstance(n_crudo, (int, float)) \
            or int(n_crudo) != n_crudo or int(n_crudo) < 0:
        raise error("BAD_INPUT", f"«n» debe ser un entero ≥ 0, llegó {n_crudo!r}")
    n_nivel = int(n_crudo)
    if masa <= 0 or frecu <= 0:
        raise error("BAD_INPUT", "masa_kg y frecuencia_Hz deben ser > 0")
    hbar = _cte("hbar")
    omega = 2.0 * math.pi * frecu
    mitad = n_nivel + 0.5
    energia = hbar * omega * mitad
    dx = math.sqrt(hbar * mitad / (masa * omega))
    dp = math.sqrt(hbar * masa * omega * mitad)
    producto = dx * dp
    energia_rec = dp * dp / (2.0 * masa) + 0.5 * masa * omega * omega * dx * dx
    verificado = (math.isclose(producto, hbar * mitad, rel_tol=1e-12)
                  and math.isclose(energia_rec, energia, rel_tol=1e-12))
    traza.add(
        kind="metodo", rule="cuantica.oscilador_armonico_niveles",
        label="Oscilador cuántico armónico (niveles e incertidumbres)",
        before=f"m={masa:g} kg, ν={frecu:g} Hz, n={n_nivel}",
        after=f"E_n={energia:.6g} J, Δx={dx:.6g} m, Δp={dp:.6g} kg·m/s",
        why="Autoestados del potencial armónico; segundo camino: identidades Δx·Δp y energía desde <p²>/<x²>.",
    )
    return {
        "valores": {
            "energia_nivel_J": energia,
            "energia_nivel_eV": energia / _cte("e"),
            "separacion_entre_niveles_J": hbar * omega,
            "energia_punto_cero_J": 0.5 * hbar * omega,
            "incertidumbre_posicion_m": dx,
            "incertidumbre_momento_kg_m_s": dp,
            "producto_incertidumbre_J_s": producto,
            "numero_cuantico_n": float(n_nivel),
        },
        "unidades": {
            "energia_nivel_J": "J",
            "energia_nivel_eV": "eV",
            "separacion_entre_niveles_J": "J",
            "energia_punto_cero_J": "J",
            "incertidumbre_posicion_m": "m",
            "incertidumbre_momento_kg_m_s": "kg m/s",
            "producto_incertidumbre_J_s": "J s",
            "numero_cuantico_n": "1",
        },
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "identidades_oscilador_cuantico", f"ΔxΔp={producto:.6g}, E_rec={energia_rec:.6g} J"),
        "hipotesis": (
            ("potencial_armonico_ideal", "cumplida"),
            ("autoestado_estacionario", "asumida"),
        ),
    }


def operadores_escalera_armonico(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Álgebra de operadores escalera del oscilador armónico (PHY-QNT-001).

    Desde masa, frecuencia y n suministrados: coeficientes de
    a|n⟩=√n|n−1⟩ y a†|n⟩=√(n+1)|n+1⟩, ⟨x²⟩ y ⟨p²⟩ en el autoestado |n⟩, y
    el conmutador [a,a†]=1 evaluado por su acción sobre |n⟩.
    Segundo camino: ⟨x²⟩/⟨p²⟩ recomputados sumando las rutas de escalera
    que vuelven a |n⟩ (a·a† y a†·a por separado), sin las fórmulas cerradas.
    """
    masa = num(entrada, "masa_kg")
    frecu = num(entrada, "frecuencia_Hz")
    n_crudo = req(entrada, "n")
    if isinstance(n_crudo, bool) or not isinstance(n_crudo, (int, float)) \
            or int(n_crudo) != n_crudo or int(n_crudo) < 0:
        raise error("BAD_INPUT", f"«n» debe ser un entero ≥ 0, llegó {n_crudo!r}")
    n_nivel = int(n_crudo)
    if masa <= 0 or frecu <= 0:
        raise error("BAD_INPUT", "masa_kg y frecuencia_Hz deben ser > 0")
    hbar = _cte("hbar")
    omega = 2.0 * math.pi * frecu
    coef_bajar = math.sqrt(n_nivel)
    coef_subir = math.sqrt(n_nivel + 1)
    factor_x = math.sqrt(hbar / (2.0 * masa * omega))
    factor_p = math.sqrt(masa * hbar * omega / 2.0)
    x2 = factor_x ** 2 * (2.0 * n_nivel + 1.0)
    p2 = factor_p ** 2 * (2.0 * n_nivel + 1.0)
    # Segundo camino: rutas de escalera que regresan a |n> (a*a† y a†*a)
    ruta_aa_daga = coef_subir * math.sqrt(n_nivel + 1)  # a(a†|n>) = √(n+1)·√(n+1)|n>
    ruta_ada = coef_bajar * math.sqrt(n_nivel) if n_nivel > 0 else 0.0
    conmutador = ruta_aa_daga - ruta_ada
    x2_alt = factor_x ** 2 * (ruta_aa_daga + ruta_ada)
    p2_alt = factor_p ** 2 * (ruta_aa_daga + ruta_ada)
    verificado = (math.isclose(conmutador, 1.0, rel_tol=1e-12)
                  and math.isclose(x2, x2_alt, rel_tol=1e-12)
                  and math.isclose(p2, p2_alt, rel_tol=1e-12))
    traza.add(
        kind="metodo", rule="cuantica.operadores_escalera",
        label="Álgebra de operadores escalera (oscilador armónico)",
        before=f"n={n_nivel}, m={masa:g} kg, ν={frecu:g} Hz",
        after=f"a|n>={coef_bajar:.6g}|n-1>, a†|n>={coef_subir:.6g}|n+1>, [a,a†]={conmutador:.6g}",
        why="Accion de escalera sobre |n>; segundo camino: rutas que regresan a |n> y conmutador desde coeficientes.",
    )
    return {
        "valores": {
            "coeficiente_bajar": coef_bajar,
            "coeficiente_subir": coef_subir,
            "x2_esperado_m2": x2,
            "p2_esperado_kg2_m2_s2": p2,
            "conmutador_a_ada": conmutador,
            "numero_cuantico_n": float(n_nivel),
        },
        "unidades": {
            "coeficiente_bajar": "1",
            "coeficiente_subir": "1",
            "x2_esperado_m2": "m^2",
            "p2_esperado_kg2_m2_s2": "kg^2 m^2/s^2",
            "conmutador_a_ada": "1",
            "numero_cuantico_n": "1",
        },
        "sello": Seal(VERIFIED if verificado else veredicto_con_redondeo(conmutador, 1.0, n_nivel + 1.0), "rutas_escalera_y_conmutador", f"[a,a†]={conmutador:.6g}, x2_alt={x2_alt:.6g}"),
        "hipotesis": (
            ("oscilador_armonico_1d", "cumplida"),
            ("autoestado_de_energia_n", "asumida"),
        ),
    }


def operadores_momento_angular(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Momento angular orbital: L², Lz y escalera L± (PHY-QNT-001).

    Entradas: l, m enteros suministrados con |m| ≤ l. Valores propios
    L² = ħ²l(l+1) y Lz = ħm; coeficientes de escalera
    L±|l,m⟩ = ħ·√(l(l+1)−m(m±1))·|l,m±1⟩.
    Segundo camino (identidades algebraicas de escalera, sin la fórmula
    cerrada de L²): L² reconstruido desde Lz² + ½(L+L− + L−L+) con los
    productos de coeficientes de subida/bajada, y
    coef_bajar² − coef_subir² = 2m·ħ².
    """
    l_crudo = req(entrada, "l")
    m_crudo = req(entrada, "m")
    for nombre, valor in (("l", l_crudo), ("m", m_crudo)):
        if isinstance(valor, bool) or not isinstance(valor, (int, float)) or int(valor) != valor:
            raise error("BAD_INPUT", f"«{nombre}» debe ser un entero, llegó {valor!r}")
    l_cu = int(l_crudo)
    m_cu = int(m_crudo)
    if l_cu < 0 or abs(m_cu) > l_cu:
        raise error("BAD_INPUT", f"se requiere l ≥ 0 y |m| ≤ l (l={l_cu}, m={m_cu})")
    hbar = _cte("hbar")
    hbar2 = hbar * hbar
    l2_val = hbar2 * l_cu * (l_cu + 1)
    lz_val = hbar * m_cu
    coef_subir = hbar * math.sqrt(l_cu * (l_cu + 1) - m_cu * (m_cu + 1))
    coef_bajar = hbar * math.sqrt(l_cu * (l_cu + 1) - m_cu * (m_cu - 1))
    # Segundo camino: L² = Lz² + ½(L+L− + L−L+) desde los productos de escalera
    prod_lmas_lmenos = coef_subir * coef_bajar if m_cu < l_cu else 0.0
    # L+|l,m> ∝ |l,m+1>; L− sobre ése devuelve el factor de bajada desde m+1:
    if m_cu < l_cu:
        prod_subir_bajar = coef_subir * (hbar * math.sqrt(l_cu * (l_cu + 1) - (m_cu + 1) * m_cu))
    else:
        prod_subir_bajar = 0.0
    if m_cu > -l_cu:
        prod_bajar_subir = coef_bajar * (hbar * math.sqrt(l_cu * (l_cu + 1) - (m_cu - 1) * m_cu))
    else:
        prod_bajar_subir = 0.0
    l2_alt = lz_val * lz_val + 0.5 * (prod_subir_bajar + prod_bajar_subir)
    ident_escalera = coef_bajar * coef_bajar - coef_subir * coef_subir
    verificado = (math.isclose(l2_val, l2_alt, rel_tol=1e-12)
                  and math.isclose(ident_escalera, 2.0 * m_cu * hbar2, rel_tol=1e-12, abs_tol=1e-30))
    traza.add(
        kind="metodo", rule="cuantica.momento_angular_escalera",
        label="Momento angular orbital (L², Lz, L±)",
        before=f"l={l_cu}, m={m_cu}",
        after=f"L²={l2_val:.6g} (J·s)², Lz={lz_val:.6g} J·s, L+={coef_subir:.6g}",
        why="Algebra de momento angular; segundo camino: L^2 reconstruido desde productos de escalera.",
    )
    return {
        "valores": {
            "L2_valor_propio": l2_val,
            "Lz_valor_propio": lz_val,
            "coeficiente_Lmas": coef_subir,
            "coeficiente_Lmenos": coef_bajar,
            "m_tras_subir": float(m_cu + 1),
            "m_tras_bajar": float(m_cu - 1),
            "numero_cuantico_l": float(l_cu),
            "numero_cuantico_m": float(m_cu),
        },
        "unidades": {
            "L2_valor_propio": "(J s)^2",
            "Lz_valor_propio": "J s",
            "coeficiente_Lmas": "J s",
            "coeficiente_Lmenos": "J s",
            "m_tras_subir": "1",
            "m_tras_bajar": "1",
            "numero_cuantico_l": "1",
            "numero_cuantico_m": "1",
        },
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "identidad_L2_escalera", f"L2={l2_val:.6g}, reconstruido={l2_alt:.6g}"),
        "hipotesis": (
            ("momento_angular_orbital_lm_valido", "cumplida"),
            ("representacion_irreducible_l_fija", "asumida"),
        ),
    }


def rotor_rigido_energetico(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Rotor rígido cuántico: niveles rotacionales y degeneración (PHY-QNT-001).

    E_l = ħ²·l(l+1)/(2I) con I suministrado; degeneración 2l+1.
    Segundo camino: enumeración explícita de los m = −l..l (conteo) y la
    identidad de espaciado E_l − E_{l−1} = ħ²·l/I entre niveles consecutivos.
    """
    if "momento_inercia_kg_m2" in entrada or "masa1_u" not in entrada:
        inercia = num(entrada, "momento_inercia_kg_m2")
    else:  # molécula diatómica: I = μ·r²
        m1, m2, r = (num(entrada, k) for k in ("masa1_u", "masa2_u", "distancia_m"))
        if min(m1, m2, r) <= 0:
            raise error("BAD_INPUT", "masas y distancia deben ser > 0")
        u_kg = _cte("u_mev") * 1e6 * _cte("e") / _cte("c") ** 2
        inercia = m1 * m2 / (m1 + m2) * u_kg * r * r
    l_crudo = req(entrada, "l")
    if isinstance(l_crudo, bool) or not isinstance(l_crudo, (int, float)) \
            or int(l_crudo) != l_crudo or int(l_crudo) < 0:
        raise error("BAD_INPUT", f"«l» debe ser un entero ≥ 0, llegó {l_crudo!r}")
    l_cu = int(l_crudo)
    if l_cu > 100_000:
        raise error("DOMAIN", f"«l» demasiado grande para enumerar los estados (máximo 100000), llegó {l_cu}")
    if inercia <= 0:
        raise error("BAD_INPUT", "momento_inercia_kg_m2 debe ser > 0")
    hbar = _cte("hbar")
    energia = hbar * hbar * l_cu * (l_cu + 1) / (2.0 * inercia)
    degeneracion = 2 * l_cu + 1
    conteo_m = sum(1 for _m in range(-l_cu, l_cu + 1))
    e_anterior = hbar * hbar * (l_cu - 1) * l_cu / (2.0 * inercia) if l_cu >= 1 else 0.0
    espaciado_esp = hbar * hbar * l_cu / inercia if l_cu >= 1 else energia
    verificado = (conteo_m == degeneracion
                  and math.isclose(energia - e_anterior, espaciado_esp, rel_tol=1e-12))
    traza.add(
        kind="metodo", rule="cuantica.rotor_rigido",
        label="Rotor rígido cuántico (niveles rotacionales)",
        before=f"I={inercia:g} kg·m², l={l_cu}",
        after=f"E={energia:.6g} J, degeneración={degeneracion}",
        why="Espectro del rotor libre; segundo camino: enumeracion de m y espaciado entre niveles.",
    )
    return {
        "valores": {
            "energia_J": energia,
            "energia_eV": energia / _cte("e"),
            "degeneracion": float(degeneracion),
            "espaciado_al_anterior_J": energia - e_anterior,
            "numero_cuantico_l": float(l_cu),
        },
        "unidades": {
            "energia_J": "J",
            "energia_eV": "eV",
            "degeneracion": "1",
            "espaciado_al_anterior_J": "J",
            "numero_cuantico_l": "1",
        },
        "sello": Seal(VERIFIED if verificado else (veredicto_con_redondeo(energia - e_anterior, espaciado_esp, energia) if conteo_m == degeneracion else DISCREPANT), "conteo_m_y_espaciado", f"conteo={conteo_m}, degeneración={degeneracion}"),
        "hipotesis": (
            ("rotor_rigido_libre", "cumplida"),
            ("momento_inercia_suministrado", "cumplida"),
        ),
    }


def particula_caja_3d(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Partícula en caja 3D: nivel (nx,ny,nz) y degeneración (PHY-QNT-001).

    E = (π²ħ²/2m)·(nx²/Lx² + ny²/Ly² + nz²/Lz²) con lados y masa suministrados.
    Degeneración por enumeración declarada: ternas (a,b,c) de enteros
    positivos en [1, 2·max(nx,ny,nz)+2] con la misma energía (tol. rel.).
    Segundo camino: E reconstruida desde Σ p_i²/2m con p_i = πħ·n_i/L_i.
    """
    if entrada.get("rapidez_m_s") is not None:
        return modos_inversos.numero_cuantico_caja_1d(entrada, traza, _cte("hbar"))
    masa = num(entrada, "masa_kg")
    lx = num(entrada, "longitud_x_m")
    ly = num(entrada, "longitud_y_m")
    lz = num(entrada, "longitud_z_m")
    def _ent(clave: str) -> int:
        crudo = req(entrada, clave)
        if isinstance(crudo, bool) or not isinstance(crudo, (int, float)) or int(crudo) != crudo or int(crudo) < 1:
            raise error("BAD_INPUT", f"«{clave}» debe ser un entero ≥ 1, llegó {crudo!r}")
        return int(crudo)
    nx, ny, nz = _ent("nx"), _ent("ny"), _ent("nz")
    if min(masa, lx, ly, lz) <= 0:
        raise error("BAD_INPUT", "masa y longitudes deben ser > 0")
    hbar = _cte("hbar")
    prefactor = (math.pi * hbar) ** 2 / (2.0 * masa)
    energia = prefactor * (nx * nx / (lx * lx) + ny * ny / (ly * ly) + nz * nz / (lz * lz))
    px, py, pz = math.pi * hbar * nx / lx, math.pi * hbar * ny / ly, math.pi * hbar * nz / lz
    energia_alt = (px * px + py * py + pz * pz) / (2.0 * masa)
    if max(nx, ny, nz) > 1000:
        raise error("BAD_INPUT", "números cuánticos ≤ 1000 (presupuesto de la enumeración de la degeneración)")
    total = energia / prefactor
    a_max = int(math.sqrt(total) * lx * (1.0 + 1e-9))
    b_max = int(math.sqrt(total) * ly * (1.0 + 1e-9))
    if a_max * b_max > 4_000_000:
        raise error("BAD_INPUT", "caja demasiado desproporcionada para enumerar la degeneración (más de 4e6 parejas)")
    limite = max(a_max, b_max, 1)
    degeneracion = 0
    for a in range(1, a_max + 1):
        for b in range(1, b_max + 1):
            # para cada (a, b) solo puede cuadrar el c entero más próximo a la solución
            resto = total - a * a / (lx * lx) - b * b / (ly * ly)
            if resto <= 0:
                continue
            c_ = round(math.sqrt(resto) * lz)
            if c_ >= 1:
                e_abc = prefactor * (a * a / (lx * lx) + b * b / (ly * ly) + c_ * c_ / (lz * lz))
                if math.isclose(e_abc, energia, rel_tol=1e-12):
                    degeneracion += 1
    verificado = math.isclose(energia, energia_alt, rel_tol=1e-12) and degeneracion >= 1
    traza.add(
        kind="metodo", rule="cuantica.particula_caja_3d",
        label="Partícula en caja 3D (nivel y degeneración)",
        before=f"n=({nx},{ny},{nz}), L=({lx:g},{ly:g},{lz:g}) m",
        after=f"E={energia:.6g} J, degeneración (enumerada)={degeneracion}",
        why="Autoestados del pozo infinito 3D; segundo camino: energia desde sum p_i^2/2m y degeneracion por enumeracion.",
    )
    return {
        "valores": {
            "energia_J": energia,
            "energia_eV": energia / _cte("e"),
            "degeneracion_enumerada": float(degeneracion),
            "limite_busqueda_degeneracion": float(limite),
            "nx": float(nx), "ny": float(ny), "nz": float(nz),
        },
        "unidades": {
            "energia_J": "J",
            "energia_eV": "eV",
            "degeneracion_enumerada": "1",
            "limite_busqueda_degeneracion": "1",
            "nx": "1", "ny": "1", "nz": "1",
        },
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "momentos_y_enumeracion", f"E={energia:.6g} J, enumerada={degeneracion}"),
        "hipotesis": (
            ("pozo_infinito_3d", "cumplida"),
            ("degeneracion_por_enumeracion_acotada", "asumida"),
        ),
    }


def _momentos_radiales(n: int, l: int) -> list[float]:
    """∫ rho^k · f d(rho), k = 0..3, con f = rho^2l e^-rho [L_{n-l-1}^{2l+1}(rho)]^2 (Simpson)."""
    grado, alfa = n - l - 1, 2 * l + 1
    tope = 6.0 * n + 60.0
    pasos = 6000
    h = tope / pasos
    # sobre toda la malla a la vez; potencia y exponencial con las de ``math`` (las de numpy pueden
    # diferir en el último bit) y suma acumulada en orden, como el bucle punto a punto
    rho = np.arange(pasos + 1, dtype=float) * h
    puntos = rho.tolist()
    anterior, actual = np.zeros(pasos + 1), np.ones(pasos + 1)
    for k in range(grado):
        anterior, actual = actual, ((2 * k + 1 + alfa - rho) * actual - (k + alfa) * anterior) / (k + 1)
    potencia = np.array([r ** (2 * l) for r in puntos])
    peso = np.full(pasos + 1, 2.0)
    peso[1::2] = 4.0
    peso[0] = peso[-1] = 1.0
    termino = potencia * np.array([math.exp(-r) for r in puntos]) * actual * actual * peso
    momentos = []
    for _ in range(4):
        momentos.append(float(np.add.accumulate(termino * h / 3.0)[-1]))
        termino = termino * rho
    return momentos


def esperanzas_hidrogenoides(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Valores esperados hidrogenoides ⟨r⟩, ⟨1/r⟩, ⟨1/r²⟩, ⟨T⟩ (PHY-QNT-001).

    Desde (Z, n, l) suministrados, con a₀ de la constante de Rydberg
    catalogada (a₀ = 1/(R∞·α²)... vía ħ/(m_e·c·α) no catalogado: se usa
    a₀ = λ_C,e/(2π·α) con α² = 4π·α·ħ/(e²... no: α se deriva de
    ke_coulomb: α = e²/(4πε₀ħc) = ke_coulomb·e²/(ħc)).
    Fórmulas exactas conocidas:
      ⟨1/r⟩ = Z/(a₀n²), ⟨r⟩ = (a₀/2Z)·[3n² − l(l+1)],
      ⟨1/r²⟩ = Z²/(a₀²n³(l+1/2)), ⟨T⟩ = −E_n (virial).
    Segundo camino: relación de Kramers con s=0,
    (1/n²) − (a₀/Z)·⟨1/r⟩ = 0, y ⟨T⟩ = −E_n = −(Z²·R∞·hc)/n².
    """
    def _ent(clave: str, minimo: int) -> int:
        crudo = req(entrada, clave)
        if isinstance(crudo, bool) or not isinstance(crudo, (int, float)) or int(crudo) != crudo or int(crudo) < minimo:
            raise error("BAD_INPUT", f"«{clave}» debe ser un entero ≥ {minimo}, llegó {crudo!r}")
        return int(crudo)
    z_at = _ent("Z", 1)
    n_nivel = _ent("n", 1)
    l_cu = _ent("l", 0)
    if l_cu > n_nivel - 1:
        raise error("BAD_INPUT", f"se requiere l ≤ n−1 (n={n_nivel}, l={l_cu})")
    hbar = _cte("hbar")
    c_luz = _cte("c")
    e_carga = _cte("e")
    alfa = _cte("ke_coulomb") * e_carga * e_carga / (hbar * c_luz)
    a0 = hbar / (_cte("m_e") * c_luz * alfa)
    inv_r = z_at / (a0 * n_nivel * n_nivel)
    r_medio = (a0 / (2.0 * z_at)) * (3.0 * n_nivel * n_nivel - l_cu * (l_cu + 1))
    inv_r2 = (z_at * z_at) / (a0 * a0 * n_nivel ** 3 * (l_cu + 0.5))
    e_nivel = -_cte("rydberg") * _cte("h") * c_luz * z_at * z_at / (n_nivel * n_nivel)
    t_medio = -e_nivel
    comprobado = n_nivel <= 25
    error_rel = 0.0
    if comprobado:
        m0, m1, m2, m3 = _momentos_radiales(n_nivel, l_cu)
        escala_r = n_nivel * a0 / (2.0 * z_at)
        numericos = (escala_r * m3 / m2, m1 / m2 / escala_r, m0 / m2 / escala_r**2)
        error_rel = max(abs(x / y - 1.0) for x, y in zip(numericos, (r_medio, inv_r, inv_r2)))
    verificado = error_rel <= 1e-6
    estado = NUMERIC_ONLY if not comprobado else (VERIFIED if verificado else DISCREPANT)
    traza.add(
        kind="metodo", rule="cuantica.esperanzas_hidrogenoides",
        label="Valores esperados hidrogenoides (⟨r⟩, ⟨1/r⟩, ⟨1/r²⟩, ⟨T⟩)",
        before=f"Z={z_at}, n={n_nivel}, l={l_cu}",
        after=f"⟨r⟩={r_medio:.6g} m, ⟨T⟩={t_medio:.6g} J",
        why="Formulas exactas de Kramers; segundo camino: integracion numerica de las funciones de onda radiales (n <= 25).",
    )
    return {
        "valores": {
            "r_medio_m": r_medio,
            "uno_sobre_r_medio_1_m": inv_r,
            "uno_sobre_r2_medio_1_m2": inv_r2,
            "energia_cinetica_media_J": t_medio,
            "energia_nivel_eV": e_nivel / e_carga,
            "radio_bohr_a0_m": a0,
        },
        "unidades": {
            "r_medio_m": "m",
            "uno_sobre_r_medio_1_m": "1/m",
            "uno_sobre_r2_medio_1_m2": "1/m^2",
            "energia_cinetica_media_J": "J",
            "energia_nivel_eV": "eV",
            "radio_bohr_a0_m": "m",
        },
        "sello": Seal(estado, "integracion_radial",
                      f"error relativo={error_rel:.3e}" if comprobado else "n > 25: sin integración de contraste"),
        "hipotesis": (
            ("atomo_hidrogenoide_no_relativista", "asumida"),
            ("autoestado_nlm_suministrado", "cumplida"),
        ),
    }


def pozo_finito_1d_enlazados(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Pozo finito simetrico 1D: estados ligados (PHY-QNT-001).

    Pozo de profundidad V0 en |x| < a y 0 fuera; estados ligados -V0 < E < 0.
    Con xi = k*a, eta = kappa*a y R^2 = 2*m*V0*a^2/hbar^2, la condicion de
    empalme unificada por indice s (0 = fundamental, par/impar alternos) es
    xi*tan(xi - s*pi/2) = eta, con xi^2 + eta^2 = R^2. Se resuelve por
    biseccion en (s*pi/2, min((s+1)*pi/2, R)).
    Segundo camino: la misma energia reconstruida desde k interior
    (E = hbar^2 k^2/2m - V0) y desde kappa exterior (E = -hbar^2 kappa^2/2m),
    y el conteo de estados ligados por umbrales s*pi/2 < R frente a la
    formula cerrada floor(2R/pi) + 1.
    """
    masa = num(entrada, "masa_kg")
    semi = num(entrada, "semi_ancho_a_m")
    v0 = num(entrada, "profundidad_v0_J")
    crudo = req(entrada, "indice_estado_s")
    if isinstance(crudo, bool) or not isinstance(crudo, (int, float))             or int(crudo) != crudo or int(crudo) < 0:
        raise error("BAD_INPUT", f"indice_estado_s debe ser un entero >= 0, llego {crudo!r}")
    s = int(crudo)
    if min(masa, semi, v0) <= 0:
        raise error("BAD_INPUT", "masa_kg, semi_ancho_a_m y profundidad_v0_J deben ser > 0")
    hbar = _cte("hbar")
    r_param = math.sqrt(2.0 * masa * v0 * semi * semi) / hbar
    if r_param > 1e6:
        raise error("BAD_INPUT", f"R = {r_param:.3g}: el pozo tiene millones de estados ligados; fuera de presupuesto")
    conteo = 1
    candidato = 1
    while candidato * math.pi / 2.0 < r_param:
        conteo += 1
        candidato += 1
    conteo_cerrado = int(math.floor(2.0 * r_param / math.pi)) + 1
    if s >= conteo:
        raise error("BAD_INPUT",
                    f"no existe el estado ligado s={s}: R={r_param:.6g} solo admite {conteo} estados ligados")
    lo = s * math.pi / 2.0
    hi = min((s + 1) * math.pi / 2.0, r_param)
    def g(x: float) -> float:
        return x * math.tan(x - lo) - math.sqrt(max(r_param * r_param - x * x, 0.0))
    x0 = lo + (hi - lo) * 1e-12
    x1 = hi - (hi - lo) * 1e-12
    for _ in range(200):
        xm = 0.5 * (x0 + x1)
        if g(xm) > 0.0:
            x1 = xm
        else:
            x0 = xm
    xi = 0.5 * (x0 + x1)
    eta = math.sqrt(max(r_param * r_param - xi * xi, 0.0))
    residuo = xi * math.tan(xi - lo) - eta
    k_int = xi / semi
    kappa_ext = eta / semi
    e_desde_k = hbar * hbar * k_int * k_int / (2.0 * masa) - v0
    e_desde_kappa = -hbar * hbar * kappa_ext * kappa_ext / (2.0 * masa)
    verificado = (conteo == conteo_cerrado
                  and abs(e_desde_k - e_desde_kappa) <= 1e-9 * v0
                  and abs(residuo) < 1e-6
                  and -v0 < e_desde_k < 0.0)
    traza.add(
        kind="metodo", rule="cuantica.pozo_finito_enlazados",
        label="Pozo finito 1D: estado ligado por biseccion en xi/eta",
        before=f"m={masa:g} kg, a={semi:g} m, V0={v0:.6g} J, s={s}",
        after=f"E={e_desde_k:.6g} J, R={r_param:.6g}, estados ligados={conteo}",
        why="Condicion de empalme del pozo finito; segundo camino: energia desde k interior y desde kappa exterior, y conteo por umbrales.",
    )
    return {
        "valores": {
            "energia_J": e_desde_k,
            "energia_eV": e_desde_k / _cte("e"),
            "energia_desde_fondo_J": e_desde_k + v0,
            "k_interior_1_m": k_int,
            "kappa_exterior_1_m": kappa_ext,
            "xi": xi,
            "eta": eta,
            "parametro_R": r_param,
            "numero_estados_ligados": float(conteo),
            "indice_estado_s": float(s),
            "es_par": 1.0 if s % 2 == 0 else 0.0,
        },
        "unidades": {
            "energia_J": "J",
            "energia_eV": "eV",
            "energia_desde_fondo_J": "J",
            "k_interior_1_m": "1/m",
            "kappa_exterior_1_m": "1/m",
            "xi": "1",
            "eta": "1",
            "parametro_R": "1",
            "numero_estados_ligados": "1",
            "indice_estado_s": "1",
            "es_par": "1",
        },
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "k_interior_kappa_exterior", f"E={e_desde_k:.6g} J, residuo={residuo:.3e}"),
        "hipotesis": (
            ("pozo_finito_simetrico_1d", "cumplida"),
            ("estado_ligado_suministrado", "cumplida"),
        ),
    }


def oscilador_3d_isotropo(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Oscilador armonico 3D isotropo: niveles y degeneracion (PHY-QNT-001).

    E = hbar*omega*(N + 3/2) con N = 2*nr + l, degeneracion total
    (N+1)(N+2)/2 y <r^2> = (hbar/(m*omega))*(N + 3/2), con omega y m
    suministrados. Segundo camino: enumeracion explicita de las ternas
    (nr', l', m') con 2*nr' + l' = N (total y a l fijo), <r^2> reconstruido
    desde la descomposicion cartesiana (N, 0, 0) y el espaciado hbar*omega
    entre niveles N consecutivos.
    """
    masa = num(entrada, "masa_kg")
    omega = num(entrada, "frecuencia_angular_rad_s")
    def _ent(clave: str) -> int:
        crudo = req(entrada, clave)
        if isinstance(crudo, bool) or not isinstance(crudo, (int, float))                 or int(crudo) != crudo or int(crudo) < 0:
            raise error("BAD_INPUT", f"{clave} debe ser un entero >= 0, llego {crudo!r}")
        return int(crudo)
    nr = _ent("nr")
    l_cu = _ent("l")
    if min(masa, omega) <= 0:
        raise error("BAD_INPUT", "masa_kg y frecuencia_angular_rad_s deben ser > 0")
    hbar = _cte("hbar")
    n_tot = 2 * nr + l_cu
    if n_tot > 1_000_000:
        raise error("BAD_INPUT", "2·nr + l ≤ 1000000 (presupuesto de la enumeración de la degeneración)")
    energia = hbar * omega * (n_tot + 1.5)
    b_long = math.sqrt(hbar / (masa * omega))
    r2_medio = b_long * b_long * (n_tot + 1.5)
    deg_total = 0
    for nr_p in range(0, n_tot // 2 + 1):
        l_p = n_tot - 2 * nr_p
        deg_total += len(range(-l_p, l_p + 1))
    deg_total_esp = (n_tot + 1) * (n_tot + 2) // 2
    deg_l_fijo = sum(1 for _m in range(-l_cu, l_cu + 1))
    r2_cart = b_long * b_long * (((n_tot + 0.5) + 0.5) + 0.5)
    espaciado_ok = True
    if n_tot >= 1:
        espaciado_ok = math.isclose(energia - hbar * omega * (n_tot + 0.5), hbar * omega, rel_tol=1e-12)
    verificado = (deg_total == deg_total_esp and deg_l_fijo == 2 * l_cu + 1
                  and math.isclose(r2_medio, r2_cart, rel_tol=1e-12) and espaciado_ok)
    traza.add(
        kind="metodo", rule="cuantica.oscilador_3d_isotropo",
        label="Oscilador 3D isotropo (nivel N=2nr+l y degeneracion enumerada)",
        before=f"m={masa:g} kg, omega={omega:g} rad/s, nr={nr}, l={l_cu}",
        after=f"E={energia:.6g} J, N={n_tot}, degeneracion enumerada={deg_total}",
        why="Autoestados del oscilador isotropo 3D; segundo camino: enumeracion de (nr,l,m), r2 cartesiano y espaciado hbar*omega.",
    )
    return {
        "valores": {
            "energia_J": energia,
            "energia_eV": energia / _cte("e"),
            "numero_total_N": float(n_tot),
            "degeneracion_total_enumerada": float(deg_total),
            "degeneracion_l_fijo_enumerada": float(deg_l_fijo),
            "longitud_oscilador_b_m": b_long,
            "r2_medio_m2": r2_medio,
            "nr": float(nr),
            "l": float(l_cu),
        },
        "unidades": {
            "energia_J": "J",
            "energia_eV": "eV",
            "numero_total_N": "1",
            "degeneracion_total_enumerada": "1",
            "degeneracion_l_fijo_enumerada": "1",
            "longitud_oscilador_b_m": "m",
            "r2_medio_m2": "m^2",
            "nr": "1",
            "l": "1",
        },
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "enumeracion_nr_l_m", f"N={n_tot}, enumerada={deg_total}, esperada={deg_total_esp}"),
        "hipotesis": (
            ("oscilador_3d_isotropo", "cumplida"),
            ("sin_acoplamiento_espin_orbital", "asumida"),
        ),
    }


def acoplamiento_momento_angular(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Acoplamiento de dos momentos angulares: espectro J (PHY-QNT-001).

    Para j1 y j2 (enteros o semienteros >= 0) suministrados, el momento
    angular total puede tomar J = |j1-j2|, |j1-j2|+1, ..., j1+j2.
    Sin una interaccion suministrada no hay energias: esta operacion da
    solo el espectro de valores permitidos y sus dimensiones.
    Segundo camino: la identidad de dimensiones sum_J (2J+1) enumerada
    sobre los valores permitidos frente al producto (2j1+1)(2j2+1), y el
    numero de valores min(j1,j2)+1 con Jmax-Jmin = 2*min(j1,j2).
    """
    def _doble(clave: str) -> int:
        crudo = req(entrada, clave)
        if isinstance(crudo, bool) or not isinstance(crudo, (int, float))                 or not math.isfinite(float(crudo)) or float(crudo) < 0:
            raise error("BAD_INPUT", f"{clave} debe ser un entero o semientero >= 0, llego {crudo!r}")
        doble = 2.0 * float(crudo)
        if int(doble) != doble:
            raise error("BAD_INPUT", f"{clave} debe ser un entero o semientero >= 0, llego {crudo!r}")
        return int(doble)
    d1 = _doble("j1")
    d2 = _doble("j2")
    jmin_d = abs(d1 - d2)
    jmax_d = d1 + d2
    valores_d = list(range(jmin_d, jmax_d + 1, 2))
    numero = len(valores_d)
    dim_suma = sum(v + 1 for v in valores_d)
    dim_producto = (d1 + 1) * (d2 + 1)
    verificado = (dim_suma == dim_producto and numero == min(d1, d2) + 1
                  and (jmax_d - jmin_d) == 2 * min(d1, d2))
    traza.add(
        kind="metodo", rule="cuantica.acoplamiento_momento_angular",
        label="Acoplamiento j1 x j2: valores J permitidos y dimensiones",
        before=f"j1={d1 / 2:g}, j2={d2 / 2:g}",
        after=f"J de {jmin_d / 2:g} a {jmax_d / 2:g} ({numero} valores), dimension {dim_producto}",
        why="Regla de suma de momentos angulares sin interaccion (sin energias); segundo camino: identidad de dimensiones enumerada frente al producto.",
    )
    return {
        "valores": {
            "j1": d1 / 2.0,
            "j2": d2 / 2.0,
            "J_minimo": jmin_d / 2.0,
            "J_maximo": jmax_d / 2.0,
            "numero_valores_J": float(numero),
            "dimension_total_producto": float(dim_producto),
            "dimension_suma_comprobada": float(dim_suma),
            "degeneracion_j_maximo": float(jmax_d + 1),
            "paso_J": 1.0,
        },
        "unidades": {
            "j1": "1",
            "j2": "1",
            "J_minimo": "1",
            "J_maximo": "1",
            "numero_valores_J": "1",
            "dimension_total_producto": "1",
            "dimension_suma_comprobada": "1",
            "degeneracion_j_maximo": "1",
            "paso_J": "1",
        },
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "suma_dimensiones_2Jmas1", f"suma={dim_suma}, producto={dim_producto}"),
        "hipotesis": (
            ("acoplamiento_sin_interaccion_sin_energias", "asumida"),
            ("j1_j2_enteros_o_semienteros", "cumplida"),
        ),
    }


def sistema_dos_estados_cuantico(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Sistema cuantico de dos estados: autovalores y evolucion (PHY-QNT-001).

    Hamiltoniano real simetrico 2x2 suministrado (h11, h22, h12 en J) y
    estado inicial real normalizado (c1, c2) en la misma base. Con
    media = (h11+h22)/2, delta = (h11-h22)/2 y R = sqrt(delta^2+h12^2),
    los autovalores son media +/- R y la evolucion exacta (serie
    espectral, M^2 = R^2 I para M = H - media*I) es
        c(t) = exp(-i*media*t/hbar) * [cos(Rt/hbar) I - i sin(Rt/hbar) M/R] c(0)
    (si R = 0, H es proporcional a la identidad y solo cambia la fase
    global). Las probabilities de Rabi se leen de |c_i(t)|^2.
    Segundo camino: la energia esperada <H> calculada desde las
    amplitudes en t=0 coincide con la calculada en t (la evolucion es
    unitaria y conserva <H>), y los autovalores satisfacen traza y
    determinante del Hamiltoniano.
    """
    h11 = num(entrada, "h11_J")
    h22 = num(entrada, "h22_J")
    h12 = num(entrada, "h12_J")
    c1_0 = num(entrada, "amplitud1_inicial")
    c2_0 = num(entrada, "amplitud2_inicial")
    tiempo = num(entrada, "tiempo_s")
    if tiempo < 0:
        raise error("BAD_INPUT", "tiempo_s debe ser >= 0")
    norma2 = c1_0 * c1_0 + c2_0 * c2_0
    if not math.isclose(norma2, 1.0, rel_tol=0.0, abs_tol=1e-9):
        raise error("BAD_INPUT",
                    f"el estado inicial debe estar normalizado (|c1|^2+|c2|^2=1), llego suma={norma2:.6g}")
    hbar = _cte("hbar")
    media = 0.5 * (h11 + h22)
    delta = 0.5 * (h11 - h22)
    radio = math.sqrt(delta * delta + h12 * h12)
    e_menos = media - radio
    e_mas = media + radio
    frec_rabi = (e_mas - e_menos) / hbar
    if radio == 0.0:
        # H = media * I: solo fase global
        fase = media * tiempo / hbar
        cos_f, sin_f = math.cos(fase), math.sin(fase)
        r1_real = c1_0 * cos_f
        r1_imag = -c1_0 * sin_f
        r2_real = c2_0 * cos_f
        r2_imag = -c2_0 * sin_f
    else:
        fase = media * tiempo / hbar
        phi = radio * tiempo / hbar
        cos_p, sin_p = math.cos(phi), math.sin(phi)
        a11 = cos_p - 1j * (delta / radio) * sin_p
        a12 = -1j * (h12 / radio) * sin_p
        a21 = a12
        a22 = cos_p + 1j * (delta / radio) * sin_p
        b1 = a11 * c1_0 + a12 * c2_0
        b2 = a21 * c1_0 + a22 * c2_0
        cos_f, sin_f = math.cos(fase), math.sin(fase)
        fase_c = complex(cos_f, -sin_f)
        z1 = fase_c * b1
        z2 = fase_c * b2
        r1_real, r1_imag = z1.real, z1.imag
        r2_real, r2_imag = z2.real, z2.imag
    def energia_esperada(r1: float, i1: float, r2: float, i2: float) -> float:
        # <H> = h11|c1|^2 + h22|c2|^2 + 2 h12 Re(c1* conj(c2))
        return (h11 * (r1 * r1 + i1 * i1) + h22 * (r2 * r2 + i2 * i2)
                + 2.0 * h12 * (r1 * r2 + i1 * i2))
    energia0 = energia_esperada(c1_0, 0.0, c2_0, 0.0)
    energia_t = energia_esperada(r1_real, r1_imag, r2_real, r2_imag)
    prob1 = r1_real * r1_real + r1_imag * r1_imag
    prob2 = r2_real * r2_real + r2_imag * r2_imag
    escala = max(abs(h11), abs(h22), abs(h12))
    verificado = (abs(e_menos + e_mas - (h11 + h22)) <= 1e-12 * escala
                  and abs(e_menos * e_mas - (h11 * h22 - h12 * h12)) <= 1e-12 * escala * escala
                  and abs(prob1 + prob2 - 1.0) <= 1e-12
                  and abs(energia_t - energia0) <= 1e-12 * escala)
    angulo_mezcla = 0.5 * math.atan2(2.0 * h12, h11 - h22) if (h11 != h22 or h12 != 0) else 0.0
    traza.add(
        kind="metodo", rule="cuantica.sistema_dos_estados",
        label="Sistema de dos estados: autovalores y evolucion exacta",
        before=f"H=[[{h11:g},{h12:g}],[{h12:g},{h22:g}]] J, t={tiempo:g} s",
        after=f"E-= {e_menos:.6g} J, E+={e_mas:.6g} J, P1(t)={prob1:.6g}",
        why="Diagonalizacion analitica 2x2 y exponencial espectral exacta; segundo camino: traza/determinante y conservacion de la energia esperada con norma unitaria.",
    )
    return {
        "valores": {
            "energia_nivel_menos_J": e_menos,
            "energia_nivel_mas_J": e_mas,
            "angulo_mezcla_rad": angulo_mezcla,
            "frecuencia_rabi_rad_s": frec_rabi,
            "amplitud1_real_tiempo": r1_real,
            "amplitud1_imaginaria_tiempo": r1_imag,
            "amplitud2_real_tiempo": r2_real,
            "amplitud2_imaginaria_tiempo": r2_imag,
            "probabilidad1_tiempo": prob1,
            "probabilidad2_tiempo": prob2,
            "energia_esperada_tiempo_J": energia_t,
        },
        "unidades": {
            "energia_nivel_menos_J": "J",
            "energia_nivel_mas_J": "J",
            "angulo_mezcla_rad": "rad",
            "frecuencia_rabi_rad_s": "rad/s",
            "amplitud1_real_tiempo": "1",
            "amplitud1_imaginaria_tiempo": "1",
            "amplitud2_real_tiempo": "1",
            "amplitud2_imaginaria_tiempo": "1",
            "probabilidad1_tiempo": "1",
            "probabilidad2_tiempo": "1",
            "energia_esperada_tiempo_J": "J",
        },
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "energia_esperada_conservada", f"<H>(0)={energia0:.6g} J, <H>(t)={energia_t:.6g} J"),
        "hipotesis": (
            ("hamiltoniano_real_simetrico_suministrado", "cumplida"),
            ("estado_inicial_real_normalizado", "cumplida"),
            ("sistema_cerrado_sin_decoherencia", "asumida"),
        ),
    }


def sistema_tres_niveles_cuantico(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Sistema cuantico de tres niveles: autovalores Jacobi y evolucion (PHY-QNT-001).

    Hamiltoniano real simetrico 3x3 suministrado (h11,h22,h33,h12,h13,h23
    en J) y estado inicial real normalizado (a1,a2,a3). Los autovalores y
    autovectores se calculan por rotaciones de Jacobi ciclicas (barridos
    sobre los pares (1,2),(1,3),(2,3) hasta que la norma fuera de la
    diagonal es despreciable frente a la escala del Hamiltoniano),
    ordenados ascendentemente; la evolucion exacta es la descomposicion
    espectral c(t) = V exp(-iEt/hbar) V^T c(0) (valida tambien con
    autovalores degenerados: cualquier base ortonormal del autoespacio
    da el mismo proyector espectral).
    Segundo camino: traza y determinante de los autovalores frente al
    Hamiltoniano, norma conservada y energia esperada <H> conservada
    entre t=0 y t. En los tests, las amplitudes se contrastan contra la
    serie de Taylor de exp(-iHt/hbar) escrita en el propio test.
    """
    h11 = num(entrada, "h11_J")
    h22 = num(entrada, "h22_J")
    h33 = num(entrada, "h33_J")
    h12 = num(entrada, "h12_J")
    h13 = num(entrada, "h13_J")
    h23 = num(entrada, "h23_J")
    amps = [num(entrada, f"amplitud{i}_inicial") for i in (1, 2, 3)]
    tiempo = num(entrada, "tiempo_s")
    if tiempo < 0:
        raise error("BAD_INPUT", "tiempo_s debe ser >= 0")
    norma2 = sum(a * a for a in amps)
    if not math.isclose(norma2, 1.0, rel_tol=0.0, abs_tol=1e-9):
        raise error("BAD_INPUT",
                    f"el estado inicial debe estar normalizado (suma |ai|^2=1), llego suma={norma2:.6g}")
    hbar = _cte("hbar")
    H = [[h11, h12, h13], [h12, h22, h23], [h13, h23, h33]]
    escala = max([abs(H[i][j]) for i in range(3) for j in range(3)] + [0.0])

    def _matmul(A, B):
        return [[sum(A[i][k] * B[k][j] for k in range(3)) for j in range(3)] for i in range(3)]

    def _traspuesta(A):
        return [[A[j][i] for j in range(3)] for i in range(3)]

    A = [fila[:] for fila in H]
    V = [[1.0 if i == j else 0.0 for j in range(3)] for i in range(3)]
    if escala > 0:
        convergido = False
        for _barrido in range(100):
            fuera = math.sqrt(A[0][1] ** 2 + A[0][2] ** 2 + A[1][2] ** 2)
            if fuera <= 1e-15 * escala:
                convergido = True
                break
            for pp, qq in ((0, 1), (0, 2), (1, 2)):
                apq = A[pp][qq]
                if apq == 0.0:
                    continue
                app, aqq = A[pp][pp], A[qq][qq]
                tau = (aqq - app) / (2.0 * apq)
                if tau >= 0:
                    tt = 1.0 / (tau + math.sqrt(1.0 + tau * tau))
                else:
                    tt = -1.0 / (-tau + math.sqrt(1.0 + tau * tau))
                cos_r = 1.0 / math.sqrt(1.0 + tt * tt)
                sin_r = tt * cos_r
                J = [[1.0 if i == j else 0.0 for j in range(3)] for i in range(3)]
                J[pp][pp] = cos_r
                J[qq][qq] = cos_r
                J[pp][qq] = sin_r
                J[qq][pp] = -sin_r
                A = _matmul(_traspuesta(J), _matmul(A, J))
                V = _matmul(V, J)
        if not convergido and math.sqrt(A[0][1] ** 2 + A[0][2] ** 2 + A[1][2] ** 2) > 1e-12 * escala:
            raise error("BAD_INPUT", "las rotaciones de Jacobi no convergieron para este Hamiltoniano")
    autovalores = [A[i][i] for i in range(3)]
    orden = sorted(range(3), key=lambda k: autovalores[k])
    evals = [autovalores[k] for k in orden]
    # Columnas de V reordenadas como autovectores de los autovalores ordenados
    vecs = [[V[i][k] for k in orden] for i in range(3)]
    d = [sum(vecs[i][n] * amps[i] for i in range(3)) for n in range(3)]
    coeffs = []
    for n in range(3):
        fase = evals[n] * tiempo / hbar
        coeffs.append(d[n] * complex(math.cos(fase), -math.sin(fase)))
    c_t = [sum(vecs[i][n] * coeffs[n] for n in range(3)) for i in range(3)]
    def _energia_esperada(vals):
        # vals: lista de complejos; <H> real simetrico
        total = 0.0
        for i in range(3):
            for j in range(3):
                total += H[i][j] * (vals[i].conjugate() * vals[j]).real
        return total
    energia0 = _energia_esperada([complex(a, 0.0) for a in amps])
    energia_t = _energia_esperada(c_t)
    probs = [z.real * z.real + z.imag * z.imag for z in c_t]
    det_h = (h11 * (h22 * h33 - h23 * h23) - h12 * (h12 * h33 - h23 * h13)
             + h13 * (h12 * h23 - h22 * h13))
    prod_e = evals[0] * evals[1] * evals[2]
    tol_e = 1e-12 * max(escala, 1e-300)
    verificado = (abs(sum(evals) - (h11 + h22 + h33)) <= 1e-12 * max(escala, abs(sum(evals)), 1e-300)
                  and abs(prod_e - det_h) <= 1e-9 * max(escala ** 3, abs(det_h), 1e-300)
                  and abs(sum(probs) - 1.0) <= 1e-12
                  and abs(energia_t - energia0) <= 1e-9 * max(escala, abs(energia0), 1e-300))
    traza.add(
        kind="metodo", rule="cuantica.sistema_tres_niveles",
        label="Sistema de tres niveles: Jacobi y evolucion espectral",
        before=f"t={tiempo:g} s, h diag=({h11:g},{h22:g},{h33:g}) J",
        after=f"E=({evals[0]:.6g},{evals[1]:.6g},{evals[2]:.6g}) J, P1(t)={probs[0]:.6g}",
        why="Diagonalizacion de Jacobi y exponencial espectral exacta; segundo camino: traza/determinante, norma y energia esperada conservadas.",
    )
    return {
        "valores": {
            "energia_nivel1_J": evals[0],
            "energia_nivel2_J": evals[1],
            "energia_nivel3_J": evals[2],
            "amplitud1_real_tiempo": c_t[0].real,
            "amplitud1_imaginaria_tiempo": c_t[0].imag,
            "amplitud2_real_tiempo": c_t[1].real,
            "amplitud2_imaginaria_tiempo": c_t[1].imag,
            "amplitud3_real_tiempo": c_t[2].real,
            "amplitud3_imaginaria_tiempo": c_t[2].imag,
            "probabilidad1_tiempo": probs[0],
            "probabilidad2_tiempo": probs[1],
            "probabilidad3_tiempo": probs[2],
            "energia_esperada_tiempo_J": energia_t,
        },
        "unidades": {
            "energia_nivel1_J": "J",
            "energia_nivel2_J": "J",
            "energia_nivel3_J": "J",
            "amplitud1_real_tiempo": "1",
            "amplitud1_imaginaria_tiempo": "1",
            "amplitud2_real_tiempo": "1",
            "amplitud2_imaginaria_tiempo": "1",
            "amplitud3_real_tiempo": "1",
            "amplitud3_imaginaria_tiempo": "1",
            "probabilidad1_tiempo": "1",
            "probabilidad2_tiempo": "1",
            "probabilidad3_tiempo": "1",
            "energia_esperada_tiempo_J": "J",
        },
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "traza_det_energia_tres_niveles", f"<H>(0)={energia0:.6g} J, <H>(t)={energia_t:.6g} J"),
        "hipotesis": (
            ("hamiltoniano_real_simetrico_suministrado", "cumplida"),
            ("estado_inicial_real_normalizado", "cumplida"),
            ("sistema_cerrado_sin_decoherencia", "asumida"),
        ),
    }


def sistema_n_niveles_cuantico(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Sistema cuantico de N niveles: Jacobi generalizado y evolucion espectral (PHY-QNT-001).

    Hamiltoniano real simetrico NxN suministrado como lista de listas
    `hamiltoniano_J` (N>=2, validada simetria) y estado inicial real
    normalizado `amplitudes_iniciales` (longitud N) a un `tiempo_s` >= 0.
    Autovalores/autovectores por rotaciones de Jacobi ciclicas
    generalizadas (barridos sobre todos los pares hasta norma fuera de
    la diagonal despreciable frente a la escala; error declarado si no
    converge), ordenados ascendentemente; evolucion exacta espectral
    c(t) = V exp(-iEt/hbar) V^T c(0), valida tambien con degeneracion.
    Generaliza sistema_dos_estados_cuantico y sistema_tres_niveles_cuantico.
    Segundo camino: traza y residuo H·v − E·v de cada autopar
    frente al Hamiltoniano, norma conservada y energia esperada
    conservada entre 0 y t; en los tests, reducciones N=2/N=3 contra
    las ops dedicadas y serie de Taylor 4x4 independiente.
    """
    crudo_h = req(entrada, "hamiltoniano_J")
    if not isinstance(crudo_h, (list, tuple)) or len(crudo_h) < 2:
        raise error("BAD_INPUT", "hamiltoniano_J debe ser una lista de listas NxN con N >= 2")
    n_niv = len(crudo_h)
    try:
        H = [[float(v) for v in fila] for fila in crudo_h]
    except (TypeError, ValueError):
        raise error("BAD_INPUT", "hamiltoniano_J debe ser numerico") from None
    if any(not isinstance(fila, (list, tuple)) or len(fila) != n_niv for fila in crudo_h):
        raise error("BAD_INPUT", "hamiltoniano_J debe ser cuadrado (NxN)")
    if any(not math.isfinite(H[i][j]) for i in range(n_niv) for j in range(n_niv)):
        raise error("BAD_INPUT", "hamiltoniano_J debe ser finito")
    escala = max(abs(H[i][j]) for i in range(n_niv) for j in range(n_niv))
    for i in range(n_niv):
        for j in range(i + 1, n_niv):
            if abs(H[i][j] - H[j][i]) > 1e-12 * max(escala, abs(H[i][j]), abs(H[j][i]), 1e-300):
                raise error("BAD_INPUT", "hamiltoniano_J debe ser simetrico")
    crudo_a = req(entrada, "amplitudes_iniciales")
    if not isinstance(crudo_a, (list, tuple)) or len(crudo_a) != n_niv:
        raise error("BAD_INPUT", "amplitudes_iniciales debe tener longitud N")
    try:
        amps = [float(v) for v in crudo_a]
    except (TypeError, ValueError):
        raise error("BAD_INPUT", "amplitudes_iniciales debe ser numerica") from None
    if any(not math.isfinite(a) for a in amps):
        raise error("BAD_INPUT", "amplitudes_iniciales debe ser finita")
    tiempo = num(entrada, "tiempo_s")
    if tiempo < 0:
        raise error("BAD_INPUT", "tiempo_s debe ser >= 0")
    norma2 = sum(a * a for a in amps)
    if not math.isclose(norma2, 1.0, rel_tol=0.0, abs_tol=1e-9):
        raise error("BAD_INPUT",
                    f"el estado inicial debe estar normalizado (suma |ai|^2=1), llego suma={norma2:.6g}")
    hbar = _cte("hbar")

    A = [fila[:] for fila in H]
    if n_niv > 60:
        raise error("BAD_INPUT", "como máximo 60 niveles")
    V = [[1.0 if i == j else 0.0 for j in range(n_niv)] for i in range(n_niv)]
    if escala > 0:
        convergido = False
        for _barrido in range(100):
            fuera = math.sqrt(sum(A[i][j] ** 2 for i in range(n_niv) for j in range(i + 1, n_niv)))
            if fuera <= 1e-15 * escala:
                convergido = True
                break
            for pp in range(n_niv):
                for qq in range(pp + 1, n_niv):
                    apq = A[pp][qq]
                    if apq == 0.0:
                        continue
                    app, aqq = A[pp][pp], A[qq][qq]
                    tau = (aqq - app) / (2.0 * apq)
                    if tau >= 0:
                        tt = 1.0 / (tau + math.sqrt(1.0 + tau * tau))
                    else:
                        tt = -1.0 / (-tau + math.sqrt(1.0 + tau * tau))
                    cos_r = 1.0 / math.sqrt(1.0 + tt * tt)
                    sin_r = tt * cos_r
                    for M in (A, V):          # columnas: M·J
                        for fila in M:
                            fp, fq = fila[pp], fila[qq]
                            fila[pp], fila[qq] = cos_r * fp - sin_r * fq, sin_r * fp + cos_r * fq
                    fp_, fq_ = A[pp], A[qq]       # filas: J^T·A
                    A[pp] = [cos_r * x - sin_r * y for x, y in zip(fp_, fq_)]
                    A[qq] = [sin_r * x + cos_r * y for x, y in zip(fp_, fq_)]
                    A[pp][qq] = A[qq][pp] = 0.0
        fuera_fin = math.sqrt(sum(A[i][j] ** 2 for i in range(n_niv) for j in range(i + 1, n_niv)))
        if not convergido and fuera_fin > 1e-12 * escala:
            raise error("BAD_INPUT", "las rotaciones de Jacobi no convergieron para este Hamiltoniano")
    autovalores = [A[i][i] for i in range(n_niv)]
    orden = sorted(range(n_niv), key=lambda k: autovalores[k])
    evals = [autovalores[k] for k in orden]
    vecs = [[V[i][k] for k in orden] for i in range(n_niv)]
    d = [sum(vecs[i][n] * amps[i] for i in range(n_niv)) for n in range(n_niv)]
    coeffs = []
    for n in range(n_niv):
        fase = evals[n] * tiempo / hbar
        coeffs.append(d[n] * complex(math.cos(fase), -math.sin(fase)))
    c_t = [sum(vecs[i][n] * coeffs[n] for n in range(n_niv)) for i in range(n_niv)]

    def _energia_esperada(vals) -> float:
        total = 0.0
        for i in range(n_niv):
            for j in range(n_niv):
                total += H[i][j] * (vals[i].conjugate() * vals[j]).real
        return total

    energia0 = _energia_esperada([complex(a, 0.0) for a in amps])
    energia_t = _energia_esperada(c_t)
    probs = [z.real * z.real + z.imag * z.imag for z in c_t]

    traza_h = sum(H[i][i] for i in range(n_niv))
    # cada autopar se comprueba contra el Hamiltoniano original: H v = E v
    residuo = max(abs(sum(H[i][k] * vecs[k][n] for k in range(n_niv)) - evals[n] * vecs[i][n])
                  for n in range(n_niv) for i in range(n_niv))
    verificado = (abs(sum(evals) - traza_h) <= 1e-12 * n_niv * escala
                  and residuo <= 1e-9 * escala
                  and abs(sum(probs) - 1.0) <= 1e-12 * n_niv
                  and abs(energia_t - energia0) <= 1e-9 * escala)
    traza.add(
        kind="metodo", rule="cuantica.sistema_n_niveles",
        label="Sistema de N niveles: Jacobi generalizado y evolucion espectral",
        before=f"N={n_niv}, t={tiempo:g} s",
        after=f"E1={evals[0]:.6g} J, EN={evals[-1]:.6g} J, P1(t)={probs[0]:.6g}",
        why="Diagonalizacion de Jacobi generalizada y exponencial espectral exacta; segundo camino: traza y residuo H·v = E·v, norma y energia esperada conservadas.",
    )
    valores: dict[str, float] = {}
    unidades: dict[str, str] = {}
    for i in range(n_niv):
        valores[f"energia_nivel{i + 1}_J"] = evals[i]
        unidades[f"energia_nivel{i + 1}_J"] = "J"
        valores[f"amplitud{i + 1}_real_tiempo"] = c_t[i].real
        unidades[f"amplitud{i + 1}_real_tiempo"] = "1"
        valores[f"amplitud{i + 1}_imaginaria_tiempo"] = c_t[i].imag
        unidades[f"amplitud{i + 1}_imaginaria_tiempo"] = "1"
        valores[f"probabilidad{i + 1}_tiempo"] = probs[i]
        unidades[f"probabilidad{i + 1}_tiempo"] = "1"
    valores["energia_esperada_tiempo_J"] = energia_t
    unidades["energia_esperada_tiempo_J"] = "J"
    valores["numero_niveles"] = float(n_niv)
    unidades["numero_niveles"] = "1"
    return {
        "valores": valores,
        "unidades": unidades,
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "autopares_energia_n_niveles", f"<H>(0)={energia0:.6g} J, <H>(t)={energia_t:.6g} J"),
        "hipotesis": (
            ("hamiltoniano_real_simetrico_suministrado", "cumplida"),
            ("estado_inicial_real_normalizado", "cumplida"),
            ("sistema_cerrado_sin_decoherencia", "asumida"),
        ),
    }


def degeneracion_sistema_cuantico(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Degeneracion de los sistemas canonicos demostrada por enumeracion (PHY-QNT-001).

    Sistemas y formulas cerradas (sin campo magnetico ni interacciones que
    rompan la simetria): hidrogenoide n^2 (pares (l,m) con l<n), hidrogenoide
    con espin 2n^2, oscilador 3D isotropo (N+1)(N+2)/2 con N=nx+ny+nz, rotor
    rigido 2l+1 (m=-l..l) y caja 3D cubica (todas las ternas con la misma nx²+ny²+nz²;
    caja no cubica declarada fuera de alcance). Segundo camino: enumeracion
    explicita de los estados del nivel, contada sin usar la formula cerrada.
    """
    sistema = req(entrada, "sistema")
    if not isinstance(sistema, str):
        raise error("BAD_INPUT", f"'sistema' debe ser texto, llego {sistema!r}")

    def _entero(clave: str, minimo: int) -> int:
        crudo = req(entrada, clave)
        if isinstance(crudo, bool) or not isinstance(crudo, (int, float)) \
                or int(crudo) != crudo or int(crudo) < minimo:
            raise error("BAD_INPUT", f"'{clave}' debe ser un entero >= {minimo}, llego {crudo!r}")
        if int(crudo) > 2000:
            raise error("DOMAIN", f"'{clave}' demasiado grande para enumerar los estados (máximo 2000)")
        return int(crudo)

    params: dict[str, float] = {}
    if sistema in ("hidrogenoide", "hidrogenoide_con_espin"):
        n_cu = _entero("n_principal", 1)
        factor_espin = 2 if sistema == "hidrogenoide_con_espin" else 1
        formula = factor_espin * n_cu * n_cu
        enumerada = factor_espin * sum(2 * l_nivel + 1 for l_nivel in range(n_cu))
        desc_formula = "2n^2" if factor_espin == 2 else "n^2"
        params = {"n_principal": float(n_cu)}
        detalle = f"n={n_cu}, {'con espin' if factor_espin == 2 else 'sin espin'}"
    elif sistema == "oscilador_3d_isotropo":
        orden_n = _entero("orden_total_N", 0)
        formula = (orden_n + 1) * (orden_n + 2) // 2
        enumerada = sum(1 for nx_osc in range(orden_n + 1) for _ny in range(orden_n + 1 - nx_osc))
        desc_formula = "(N+1)(N+2)/2"
        params = {"orden_total_N": float(orden_n)}
        detalle = f"N={orden_n}"
    elif sistema == "rotor_rigido":
        l_cu = _entero("l", 0)
        formula = 2 * l_cu + 1
        enumerada = sum(1 for _m in range(-l_cu, l_cu + 1))
        desc_formula = "2l+1"
        params = {"l": float(l_cu)}
        detalle = f"l={l_cu}"
    elif sistema == "caja_3d_cubica":
        nx_c = _entero("nx", 1)
        ny_c = _entero("ny", 1)
        nz_c = _entero("nz", 1)
        suma = nx_c * nx_c + ny_c * ny_c + nz_c * nz_c
        raiz = math.isqrt(suma)
        if raiz > 2000:
            raise error("BAD_INPUT", "números cuánticos demasiado grandes para enumerar la degeneración")
        formula = 0
        for a in range(1, raiz + 1):
            for b in range(1, raiz + 1):
                resto = suma - a * a - b * b
                if resto >= 1 and math.isqrt(resto) ** 2 == resto:
                    formula += 1
        # segundo camino: ternas ordenadas a <= b <= c y sus permutaciones
        enumerada = 0
        for a in range(1, raiz + 1):
            for b in range(a, raiz + 1):
                resto = suma - a * a - b * b
                if resto >= b * b and math.isqrt(resto) ** 2 == resto:
                    c_ = math.isqrt(resto)
                    enumerada += 1 if a == c_ else (3 if a == b or b == c_ else 6)
        desc_formula = "ternas con la misma suma de cuadrados"
        params = {"nx": float(nx_c), "ny": float(ny_c), "nz": float(nz_c)}
        detalle = f"(nx,ny,nz)=({nx_c},{ny_c},{nz_c})"
    else:
        raise error("BAD_INPUT", f"sistema desconocido: {sistema!r}; validos: hidrogenoide, hidrogenoide_con_espin, oscilador_3d_isotropo, rotor_rigido, caja_3d_cubica")
    verificado = formula == enumerada
    traza.add(
        kind="metodo", rule="cuantica.degeneracion_unificada",
        label=f"Degeneracion unificada ({sistema})",
        before=f"sistema={sistema}, {detalle}",
        after=f"degeneracion={formula} ({desc_formula}), enumerada={enumerada}",
        why="Formula cerrada del nivel; segundo camino: enumeracion explicita de los estados del nivel sin usar la formula.",
    )
    valores: dict[str, Any] = {
        "degeneracion": float(formula),
        "degeneracion_enumerada": float(enumerada),
        "sistema": sistema,
        "formula": desc_formula,
    }
    valores.update(params)
    return {
        "valores": valores,
        "unidades": {k: "1" for k in valores if k not in ("sistema", "formula")},
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "formula_vs_enumeracion_explicita", f"formula={formula}, enumerada={enumerada}"),
        "hipotesis": (
            ("sin_campo_ni_interacciones_que_rompan_la_simetria", "asumida"),
        ),
    }
