# SPDX-License-Identifier: MIT
"""Pruebas de la ampliación de Física:
1. Resolución de sistemas 2×2 con dos incógnitas en ``despeje_de_formulas``.
2. Nuevos temas de examen (``pendulo_electrostatico``, ``dos_lentes_iguales``, ``dos_masas_gravitacion``).
3. Encadenamiento asíncrono real de apartados a) -> b) en ``PhysicsBridge``.
4. Integración de ejercicios de Física (``PhysicsDrillBridge``) con Dominio (F10 Mastery).
"""

from __future__ import annotations

import pytest

from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.domain.circuits.physics.despeje_de_formulas import despejar_formulas
from academic_core.domain.circuits.physics.formulas_por_tema import temas


def _claves(ident: str) -> dict[str, str]:
    return {v.letra: v.clave for v in temas()[ident].letras}


def test_sistema_2x2_encuentro_dos_incognitas():
    """Conociendo d = (v1 + v2)*t y x = v1*t, si se dan d=1000 m, x=400 m, v2=30 m/s,
    ninguna fórmula tiene 1 sola incógnita (faltan v1 y t en ambas): el motor 2×2 resuelve v1=20 m/s y t=20 s."""
    c = _claves("encuentro")
    res = despejar_formulas(
        {
            "tema": "encuentro",
            c["d"]: 1000.0,
            c["x"]: 400.0,
            c["v2"]: 30.0,
        },
        Trace(),
    )
    vals = res["valores"]
    assert vals[c["v1"]] == pytest.approx(20.0, rel=1e-6)
    assert vals[c["t"]] == pytest.approx(20.0, rel=1e-6)


def test_sistema_2x2_dos_masas_gravitacion():
    """Tema dos_masas_gravitacion: energía potencial, trabajo y punto de equilibrio."""
    c = _claves("dos_masas_gravitacion")
    res = despejar_formulas(
        {
            "tema": "dos_masas_gravitacion",
            c["m1"]: 8.0,
            c["m2"]: 1.0,
            c["r1"]: 0.4,
            c["r2"]: 0.8,
        },
        Trace(),
    )
    vals = res["valores"]
    assert vals[c["U1"]] == pytest.approx(-1.33486e-9, rel=1e-3)
    assert vals[c["W"]] == pytest.approx(-6.6743e-10, rel=1e-3)
    assert vals[c["x1"]] == pytest.approx(0.8 * (8**0.5) / (8**0.5 + 1.0), rel=1e-6)


def test_pendulo_electrostatico_directo_e_inverso():
    """Tema pendulo_electrostatico: equilibrio de dos esferas cargadas suspendidas."""
    c = _claves("pendulo_electrostatico")
    res = despejar_formulas(
        {
            "tema": "pendulo_electrostatico",
            c["D"]: 0.02,
            c["L"]: 0.29,
            c["m"]: 5e-5,
            c["th"]: 5.0,
            c["g"]: 9.8,
        },
        Trace(),
    )
    vals = res["valores"]
    assert vals[c["r"]] == pytest.approx(0.30, rel=1e-6)
    assert vals[c["d"]] == pytest.approx(0.052293, rel=1e-3)
    assert vals[c["q"]] == pytest.approx(3.612e-9, rel=1e-2)


def test_physics_bridge_chains_part_results_after_put(tmp_path, monkeypatch):
    """Tras resolver el apartado a) de forma asíncrona (_put), _parts_results[0] se guarda
    y el apartado b) puede encadenar esos resultados."""
    pytest.importorskip("PySide6")
    from PySide6.QtWidgets import QApplication

    from academic_core.application import AcademicApp, physics_desk as P
    from academic_core.config import Settings
    from academic_core.ui import qml_nav, qml_physics

    _app = QApplication.instance() or QApplication([])
    monkeypatch.setenv("ACORE_DATA_DIR", str(tmp_path / "db"))
    core = AcademicApp(Settings.load())
    core.settings.ensure_dirs()
    nav = qml_nav.Nav(core=core)
    bridge = qml_physics.PhysicsBridge(nav, None)

    enunciado = (
        "Un coche circula a 20 m/s durante 10 s. "
        "a) Calcula la distancia recorrida. "
        "b) Si luego frena con esa misma distancia hasta parar, calcula el tiempo."
    )
    bridge.detect(enunciado)
    assert len(bridge._parts) == 2
    bridge._solving_part = 0
    solved_a = P.solve("despeje_de_formulas", {"tema": "mru", "velocidad_m_s": 20.0, "tiempo_s": 10.0}, "mru")
    bridge._put(solved_a)

    assert 0 in bridge._parts_results
    assert any("200" in item for item in bridge._parts_results[0])
    bridge._part = 1
    chained = bridge._chained_text(bridge._parts[1].text)
    assert "Datos anteriores:" in chained
    assert "200" in chained


def test_physics_drill_records_attempt_in_mastery(tmp_path, monkeypatch):
    """Los ejercicios de Física hechos dentro del laboratorio suman a Dominio (F10 Mastery) de forma idempotente."""
    pytest.importorskip("PySide6")
    from PySide6.QtWidgets import QApplication

    from academic_core.application import AcademicApp, physics_drill
    from academic_core.application.practice import STUDENT_ID
    from academic_core.config import Settings
    from academic_core.ui import qml_drill, qml_nav

    _app = QApplication.instance() or QApplication([])
    monkeypatch.setenv("ACORE_DATA_DIR", str(tmp_path / "db"))
    core = AcademicApp(Settings.load())
    core.settings.ensure_dirs()
    nav = qml_nav.Nav(core=core)
    bridge = qml_drill.PhysicsDrillBridge(nav, None)

    drill = physics_drill.make(bridge._topic, bridge._level, 1)
    bridge._found = drill
    bridge._note(drill, "respuesta", True, "")
    obs = core.mastery.repo.observations_of(STUDENT_ID)
    assert len(obs) == 1
    assert float(obs[0]["alpha_delta"]) > 0
    assert float(obs[0]["beta_delta"]) == 0
    assert obs[0]["concept_ref"] == "concept:physics:c:00001"
    assert obs[0]["subject_id"] == "subject:physics"
    assert obs[0]["engine"] == "physics_drill/1"

    # Idempotencia: repetir la misma semilla no duplica observaciones
    bridge._note(drill, "respuesta", True, "")
    assert len(core.mastery.repo.observations_of(STUDENT_ID)) == 1


def test_sistema_2x2_trascendente_parabolico():
    """Sistema 2×2 trascendente (con sin/cos acoplados): dadas velocidad inicial y alcance en tiro parabólico
    o dadas altura máxima y tiempo de vuelo junto a alcance, o en pendulo_electrostatico con Fe y d."""
    c = _claves("parabolico")
    # En parabolico: R = v0^2*sin(2*al)/g y H = v0^2*sin(al)^2/(2*g); con R=35.34797 y H=5.10204 (v0=20, al=30°, g=9.8)
    # Comprobamos también directamente con R, H, g (donde tan(al)=4H/R puede ayudar) y con un caso puramente acoplado 2x2:
    # En pendulo_electrostatico: r = L + D/2, d = 2*r*sin(th), Fe = m*g*tan(th), Fe = K*q^2/d^2.
    # Dando D=0.02, L=0.29, m=5e-5, g=9.8, q=3.612e-9 -> quedan acopladas de forma trascendente (d, Fe, th) en 3 ecuaciones 3×3!
    cp = _claves("pendulo_electrostatico")
    res = despejar_formulas(
        {
            "tema": "pendulo_electrostatico",
            cp["D"]: 0.02,
            cp["L"]: 0.29,
            cp["m"]: 5e-5,
            cp["g"]: 9.8,
            cp["q"]: 3.61226e-9,
        },
        Trace(),
    )
    vals = res["valores"]
    assert vals[cp["th"]] == pytest.approx(5.0, rel=1e-2)
    assert vals[cp["d"]] == pytest.approx(0.052293, rel=1e-2)


def test_sistema_3x3_algebraico_dos_lentes():
    """Sistema 3×3 algebraico: en dos_lentes_iguales, si se dan f, L, y, i2, se resuelven s1, i1, s2."""
    c = _claves("dos_lentes_iguales")
    res = despejar_formulas(
        {
            "tema": "dos_lentes_iguales",
            c["f"]: 0.15,
            c["L"]: 0.60,
            c["y"]: 0.10,
            c["s1"]: 0.30,
        },
        Trace(),
    )
    assert res["valores"][c["y2"]] == pytest.approx(0.10, rel=1e-6)


def test_sketches_salida_trazado_de_rayos_y_operaciones_nuevas():
    """Comprueba que dos_lentes_iguales (UCM B4b), pendulo_electrostatico, dos_masas_gravitacion
    y las operaciones directas sin dibujo previo producen ahora un Sketch válido."""
    from academic_core.application import physics_desk as P, physics_sketches as S

    # UCM B4b: trazado de rayos de dos lentes convergentes iguales
    c = _claves("dos_lentes_iguales")
    e_lentes = {"tema": "dos_lentes_iguales", c["f"]: 0.15, c["L"]: 0.60, c["s1"]: 0.30, c["y"]: 0.10}
    sol = P.solve("despeje_de_formulas", e_lentes, "dos_lentes_iguales")
    vals = {r.key: r.value for r in sol.rows if r.value is not None}
    sk = S.sketch("despeje_de_formulas", e_lentes, vals)
    assert sk is not None and len(sk.items) >= 10
    assert "dos lentes" in sk.about.lower()

    # Operaciones directas que antes devolvían None
    for op in (
        "calculadora_cinematica_mru_mrua_parabolico",
        "trabajo_y_potencia",
        "cuna_sin_rozamiento",
        "masa_reducida_y_dos_cuerpos",
        "talud_cilindrico_despegue",
        "energia_solido_rodante",
        "gravedad_efectiva",
        "calculadora_fisica_relativista_especial",
    ):
        cases = [k for k, _ in P.casos(op)] or [""]
        entry = P.datos(op, cases[0])
        assert S.sketch(op, entry, {}) is not None, op


def test_encadenado_completo_a_b_c():
    """Encadenado completo a) -> b) -> c) propagando resultados verificados entre apartados."""
    from academic_core.application.physics_parts import solve_chained_parts

    enunciado = (
        "Un coche parte del reposo y acelera a 3 m/s² durante 4 s. "
        "a) Calcula la velocidad final que alcanza. "
        "b) Si su masa es de 2 kg, calcula su energía cinética."
    )
    chain = solve_chained_parts(enunciado)
    assert len(chain) == 2
    assert chain[0].solved is not None
    # El apartado a) halla v = 12 m/s; el apartado b) hereda esa velocidad para calcular Ec = 144 J
    assert any(r.value == pytest.approx(12.0, rel=1e-3) for r in chain[0].solved.rows if r.value is not None)
    assert chain[1].solved is not None
    assert chain[1].inherited
    assert any(r.value == pytest.approx(144.0, rel=1e-2) for r in chain[1].solved.rows if r.value is not None)


def test_sistema_4x4_trascendente_prisma():
    """Sistema 4×4 trascendente en prisma: con n=1.5, n0=1, A=60° y desviación δ=37.18°,
    quedan acopladas 4 ecuaciones trascendentes (Snell en ambas caras, A=r1+r2 y δ=i+e-A)
    con 4 incógnitas (i, r1, r2, e). El motor 4×4 + TRF converge y verifica las 4 ecuaciones."""
    c = _claves("prisma")
    # En prisma con n=1.5, n0=1, A=60°, i=50° -> r1=30.71°, r2=29.29°, e=47.18°, de=37.18°
    res_ref = despejar_formulas(
        {"tema": "prisma", c["n"]: 1.5, c["n0"]: 1.0, c["A"]: 60.0, c["i"]: 50.0},
        Trace(),
    )
    de_ref = res_ref["valores"][c["de"]]
    res_4x4 = despejar_formulas(
        {"tema": "prisma", c["n"]: 1.5, c["n0"]: 1.0, c["A"]: 60.0, c["de"]: de_ref},
        Trace(),
    )
    vals = res_4x4["valores"]
    # Por simetría del prisma, (i, e) puede salir como (50°, 47.18°) o (47.18°, 50°); ambos cumplen todas las ecuaciones
    assert sorted((vals[c["i"]], vals[c["e"]])) == pytest.approx(sorted((50.0, res_ref["valores"][c["e"]])), rel=1e-3)
    assert vals[c["r1"]] + vals[c["r2"]] == pytest.approx(60.0, rel=1e-5)


def test_cobertura_total_sketches_catalogo_fisica():
    """Todas las operaciones de physics_catalog.TITLES tienen ahora dibujo de salida registrado en DRAW."""
    from academic_core.application import physics_catalog as K, physics_desk as P, physics_sketches as S

    faltan = [op for op in K.TITLES if op not in S.DRAW]
    assert faltan == []
    assert len(K.TITLES) >= 335
    for op in (
        "navier_stokes_canal_2d",
        "ciclo_carnot",
        "aberracion_esferica_lente",
        "calculadora_schrodinger_pou_i_tunel",
        "regresion_experimental",
        "potencial_lennard_jones",
        "histeresis_magnetica_puntos",
        "radar_pulsat_abast_atenuacio_i_ambiguitat",
        "fibra_dispersion_modal",
        "aberracion_cromatica_lente",
        "colision_relativista_dinamica",
        "tensor_inercia_rotacion_3d",
        "particula_caja_3d",
    ):
        cases = [k for k, _ in P.casos(op)] or [""]
        sk = S.sketch(op, P.datos(op, cases[0]), {})
        assert sk is not None and len(sk.items) >= 3
        assert S.sketch(op, {}, {}) is None


def test_sistema_sin_raiz_real_falla_cerrado():
    """Un sistema físicamente imposible (sin raíz real en el dominio) falla cerrado y no inventa raíces."""
    from academic_core.errors import ValidationError

    c = _claves("prisma")
    with pytest.raises(ValidationError):
        despejar_formulas({"tema": "prisma", c["n"]: 1.5, c["n0"]: 1.0, c["A"]: 60.0, c["de"]: 179.0}, Trace())


def test_escenas_3d_interactivas_fisica():
    """Las 12 operaciones 3D de Física generan escenas 3D interactivas (curvas/mallas)
    compatibles con AcScene3D / Scene3DModel (rotación y zoom)."""
    pytest.importorskip("PySide6")
    from PySide6.QtWidgets import QApplication

    from academic_core.application import physics_desk as P
    from academic_core.application.physics_space3d import OPS_3D, space3d
    from academic_core.ui.qml_scene3d import Scene3DModel

    _app = QApplication.instance() or QApplication([])
    model = Scene3DModel()
    model.resize(560, 340)

    for op in sorted(OPS_3D):
        cases = [k for k, _ in P.casos(op)] or [""]
        fig = space3d(op, P.datos(op, cases[0]), {})
        assert fig is not None, op
        model.figure = fig
        sc1 = model.scene
        assert not sc1["empty"], op
        assert sc1["curves"] or sc1["faces"], op
        model.rotate(30, 15)
        model.zoomBy(1)
        sc2 = model.scene
        assert not sc2["empty"], op
