# SPDX-License-Identifier: MIT
"""Oleada 1 del spec §9: nucleo comun (constantes, modelo/contrato, corrector,
materiales canonicos e inventario PHY). Casos nombrados y acotados a las
reglas declaradas en cada modulo; no prueba cobertura fisica general.
"""

from __future__ import annotations

import math
from decimal import Decimal

import pytest

from academic_core.domain.circuits.physics import (
    ModeloFisico,
    muestras,
    PeticionFisica,
    calcular,
    diagnosticar,
)
from academic_core.domain.circuits.physics import electrostatica, maxwell_ones, cuantica_estat_solid
from academic_core.domain.circuits.physics.constantes import CATALOGO, obtener, valor
from academic_core.domain.circuits.physics.inventario import MAPA_PHY, PHY_VALIDOS, phy_de_operacion
from academic_core.domain.circuits.physics.materiales import eg_ev, obtener_material


def _ref_oscilador():
    return calcular(PeticionFisica(
        operacion="oscilador_armonico_simple",
        entrada={"m": 0.3, "v0": 0.808, "a0": 6.53},
    ))


def _respuesta_completa(ref):
    return {
        k: (float(v), ref.unidades[k] if k in ref.unidades else "")
        for k, v in ref.valores.items()
        if isinstance(v, (int, float)) and not isinstance(v, bool)
    }


def test_constantes_exactas_y_procedencia():
    assert valor("c") == 299792458.0
    assert valor("h") == 6.62607015e-34
    assert obtener("c").incertidumbre == 0.0
    assert all(c.fuente for c in CATALOGO.values())
    with pytest.raises(KeyError):
        obtener("constante_inventada")


def test_modulos_usan_el_catalogo_canonico():
    assert electrostatica.EPSILON_0 == valor("eps0")
    assert maxwell_ones.C_LIGHT == valor("c")
    assert cuantica_estat_solid.H_BAR == valor("hbar")


def test_modelo_validar_cumplida_incumplida_asumida():
    modelo = ModeloFisico(hipotesis=(("a", "x"), ("b", "y"), ("c", "z")))
    evaluadas, avisos = modelo.validar({"a": True, "b": False})
    estado = dict(evaluadas)
    assert estado == {"a": "cumplida", "b": "incumplida", "c": "asumida"}
    assert any("incumplida" in a for a in avisos)
    assert any("asumida" in a for a in avisos)


def test_calcular_fusiona_modelo_en_hipotesis_y_avisos():
    r = calcular(PeticionFisica(
        operacion="oscilador_armonico_simple",
        entrada={"m": 0.3, "v0": 0.808, "a0": 6.53},
        modelo=ModeloFisico(hipotesis=(
            ("sistema_conservativo_lineal", "lineal"),
            ("rozamiento_nulo", "ideal"),
        )),
    ))
    estado = dict(r.hipotesis)
    assert estado["sistema_conservativo_lineal"] == "cumplida"
    assert estado["rozamiento_nulo"] == "asumida"
    assert any("rozamiento_nulo" in a for a in r.avisos)
    assert r.modelo is not None and r.modelo.constantes_version


def test_incertidumbre_en_propagacion_y_estadistica():
    r = calcular({"operacion": "propagacion_errores", "entrada": {
        "operacion": "suma", "a": 10.0, "delta_a": 0.1, "b": 2.0, "delta_b": 0.05}})
    assert r.incertidumbre["resultado"] == pytest.approx(0.15)
    assert "±" in r.como_texto()
    r2 = calcular({"operacion": "estadistica_experimental", "entrada": {
        "muestras": [1.0, 2.0, 3.0, 4.0]}})
    assert r2.incertidumbre["media_muestral"] == pytest.approx(
        r2.valores["error_estandar_media"])


def test_corrector_correcto_y_parcial():
    ref = _ref_oscilador()
    ok = diagnosticar(ref, _respuesta_completa(ref))
    assert ok.veredicto == "correcto" and ok.diagnosticos == ()
    resp = _respuesta_completa(ref)
    resp["omega0"] = (-resp["omega0"][0], resp["omega0"][1])
    parcial = diagnosticar(ref, resp)
    assert parcial.veredicto == "parcial"
    assert [d.categoria for d in parcial.diagnosticos] == ["signo"]


def test_corrector_dimensional_factor_y_magnitud():
    ref = _ref_oscilador()
    base = _respuesta_completa(ref)
    dim = dict(base)
    dim["omega0"] = (base["omega0"][0], "kg")
    assert any(d.categoria == "dimensional" for d in diagnosticar(ref, dim).diagnosticos)
    fac = dict(base)
    fac["omega0"] = (2 * base["omega0"][0], base["omega0"][1])
    assert any(d.categoria == "algebraico" for d in diagnosticar(ref, fac).diagnosticos)
    mag = dict(base)
    mag["omega0"] = (10000 * base["omega0"][0], base["omega0"][1])
    assert any(d.categoria == "magnitud" for d in diagnosticar(ref, mag).diagnosticos)


def test_corrector_convierte_unidades_y_detecta_ausencia():
    ref = _ref_oscilador()
    resp = _respuesta_completa(ref)
    omega = base_val = resp["omega0"][0]
    resp["omega0"] = (omega * 60.0 / (2.0 * math.pi), "rpm")
    resultado = diagnosticar(ref, resp)
    assert all(d.clave != "omega0" for d in resultado.diagnosticos)
    del resp["omega0"]
    sin_omega = diagnosticar(ref, resp)
    assert any(d.categoria == "procedimiento_incompleto" and d.clave == "omega0"
               for d in sin_omega.diagnosticos)
    sin_desarrollo = diagnosticar(ref, _respuesta_completa(ref), procedimiento_aportado=False)
    assert any(d.categoria == "procedimiento" for d in sin_desarrollo.diagnosticos)


def test_materiales_canonicos_y_eg_varshni():
    assert eg_ev("Si", 300.0) == pytest.approx(1.17 - 4.73e-4 * 300 ** 2 / (300 + 636), rel=1e-12)
    assert obtener_material("GaAs").eg_300_ev == 1.424
    with pytest.raises(ValueError):
        eg_ev("Si", 300.0, x=0.2)
    with pytest.raises(KeyError):
        obtener_material("InP")  # sin conjunto completo con fuente (GaN ya incorporado, §9.181)


def test_circuits_materiales_se_derivan_del_catalogo():
    from academic_core.domain.circuits.circuits.fisica_semiconductores import MATERIALES
    assert set(MATERIALES) == set(obtener_material("Si").id for _ in [0]) | {"Si", "Ge", "GaAs", "GaN"}
    assert MATERIALES["Si"].eg == Decimal("1.12")
    assert MATERIALES["GaN"].eg == Decimal("3.39")
    assert MATERIALES["GaAs"].nc == Decimal("4.7e17")
    assert MATERIALES["Ge"].varshni[1] == Decimal("0.0004774")


def test_inventario_phy_cubre_exactamente_el_registro():
    from academic_core.domain.circuits.physics import OPERACIONES
    assert set(MAPA_PHY) == set(OPERACIONES)
    assert set(MAPA_PHY.values()) <= PHY_VALIDOS
    assert phy_de_operacion("ciclo_otto") == "PHY-TER-002"
    assert phy_de_operacion("calculadora_semiconductors_fermi_i_dopatge") == "PHY-MAT-001"
    with pytest.raises(KeyError):
        phy_de_operacion("operacion_inventada")


def test_unidades_motor_comun_compuestas_y_especiales():
    from academic_core.domain.circuits.physics.unidades import convertir, parse_unidad

    assert parse_unidad("m/s")[0] == (0, 1, -1, 0, 0, 0, 0)
    assert parse_unidad("eV")[1] == pytest.approx(1.602176634e-19)
    assert convertir(36.0, "km/h", "m/s") == pytest.approx(10.0)
    assert convertir(27.0, "°C", "K") == pytest.approx(300.15)
    assert convertir(1.0, "kg", "m") is None


def test_num_acepta_cantidades_explicitas():
    r = calcular(PeticionFisica(
        operacion="oscilador_armonico_simple",
        entrada={"m": {"valor": 300, "unidad": "g"}, "v0": "36 km/h", "a0": 6.53},
    ))
    assert r.valores["velocidad_maxima_v0"] == pytest.approx(10.0)
    entrada = dict(muestras.MUESTRAS["calculadora_schrodinger_pou_i_tunel"])
    entrada["ancho_pozo_nm"] = {"valor": 2e-9, "unidad": "m"}
    r2 = calcular(PeticionFisica(operacion="calculadora_schrodinger_pou_i_tunel", entrada=entrada))
    assert r2.valores["ancho_pozo_nm"] == pytest.approx(2.0)
    entrada["ancho_pozo_nm"] = {"valor": 2, "unidad": "kg"}
    with pytest.raises(Exception) as excinfo:
        calcular(PeticionFisica(operacion="calculadora_schrodinger_pou_i_tunel", entrada=entrada))
    assert "incompatible" in str(excinfo.value)


def test_tipo_solucion_derivado_override_y_experimental():
    from academic_core.domain.circuits.mathlab.verify import VERIFIED, Seal
    from academic_core.domain.circuits.physics import calculadoras as calc_mod

    assert _ref_oscilador().tipo_solucion == "analitica"
    r_exp = calcular({"operacion": "estadistica_experimental",
                      "entrada": {"muestras": [1.0, 2.0, 3.0]}})
    assert r_exp.tipo_solucion == "experimental"
    assert "tipo de solución: experimental" in r_exp.como_texto()

    def _op_tmp(entrada, traza):
        return {"valores": {"x": 1.0}, "unidades": {},
                "sello": Seal(VERIFIED, "test", ""), "hipotesis": (),
                "tipo_solucion": "estimacion"}

    def _op_bad(entrada, traza):
        return {"valores": {"x": 1.0}, "unidades": {},
                "sello": Seal(VERIFIED, "test", ""), "hipotesis": (),
                "tipo_solucion": "inventado"}

    import pytest as _pt
    with _pt.MonkeyPatch.context() as mp:
        mp.setitem(calc_mod.OPERACIONES, "_tmp_tipo", _op_tmp)
        r = calcular(PeticionFisica(operacion="_tmp_tipo", entrada={}))
        assert r.tipo_solucion == "estimacion"
        mp.setitem(calc_mod.OPERACIONES, "_tmp_tipo", _op_bad)
        with _pt.raises(Exception) as excinfo:
            calcular(PeticionFisica(operacion="_tmp_tipo", entrada={}))
        assert "tipo_solucion no válido" in str(excinfo.value)


def test_resultado_dimensiones_y_valores_si():
    ref = _ref_oscilador()
    dims = ref.dimensiones()
    assert dims["omega0"] == (0, 0, -1, 0, 0, 0, 0)
    assert dims["m"] == (1, 0, 0, 0, 0, 0, 0)
    si = ref.valores_si()
    assert si["omega0"][0] == pytest.approx(ref.valores["omega0"])
    assert si["omega0"][1] == "1/s"


def test_inventario_simbolos_ui_gates_cubren_y_existen():
    import ast
    from pathlib import Path

    from academic_core.domain.circuits.physics import OPERACIONES as OPS
    from academic_core.domain.circuits.physics.inventario import (
        GATES_PHY,
        SIMBOLOS_PHY,
        UI_PHY,
    )

    root = Path(__file__).resolve().parents[1]
    phys = root / "src" / "academic_core" / "domain" / "circuits" / "physics"
    encontrados = set()
    for p in phys.glob("*.py"):
        tree = ast.parse(p.read_text(encoding="utf-8"))
        for nodo in tree.body:
            if isinstance(nodo, (ast.FunctionDef, ast.ClassDef)) \
                    and not nodo.name.startswith("_") and nodo.name not in OPS:
                encontrados.add(f"{p.stem}.{nodo.name}")
    assert encontrados <= set(SIMBOLOS_PHY), sorted(encontrados - set(SIMBOLOS_PHY))
    for datos in (SIMBOLOS_PHY, UI_PHY, GATES_PHY):
        for _clave, valor in datos.items():
            assert (root / valor[0]).exists(), valor[0]
    assert "ui/optoelectronica.LedPanel" in UI_PHY
    assert "GATE-F8K" in GATES_PHY


def test_circuits_simbolos_cubren_los_all_de_semiconductores_y_optoelectronica():
    import ast as _ast
    from pathlib import Path as _P

    from academic_core.domain.circuits.physics.inventario import CIRCUITS_SIMBOLOS_PHY

    root = _P(__file__).resolve().parents[1]
    mods = {
        "fisica_semiconductores": "src/academic_core/domain/circuits/circuits/fisica_semiconductores.py",
        "semiconductores": "src/academic_core/domain/circuits/circuits/semiconductores.py",
        "optoelectronica": "src/academic_core/domain/circuits/circuits/optoelectronica.py",
    }
    for mod, rel in mods.items():
        tree = _ast.parse((root / rel).read_text(encoding="utf-8"))
        alls = []
        for nodo in tree.body:
            if isinstance(nodo, _ast.Assign) and getattr(nodo.targets[0], "id", "") == "__all__":
                alls = [e.value for e in nodo.value.elts if isinstance(e, _ast.Constant)]
        assert alls, mod
        for nombre in alls:
            assert f"{mod}.{nombre}" in CIRCUITS_SIMBOLOS_PHY, f"{mod}.{nombre}"
    for panel in ("HeterounionPanel", "LedPanel", "LaserPanel",
                  "FotodetectorPanel", "CelulaSolarPanel"):
        assert f"ui/optoelectronica.{panel}" in CIRCUITS_SIMBOLOS_PHY


def test_circuits_simbolos_enlazan_phy_cidev_tests_y_ficheros():
    import re as _re
    from pathlib import Path as _P

    from academic_core.domain.circuits.physics.inventario import (
        CIRCUITS_SIMBOLOS_PHY,
        PHY_VALIDOS,
    )

    root = _P(__file__).resolve().parents[1]
    sin_cidev = {"fisica_semiconductores.calc_cristal"}
    sin_tests = {"ui/optoelectronica.HeterounionPanel"}
    for clave, (fichero, phy, cidev, tests) in CIRCUITS_SIMBOLOS_PHY.items():
        assert (root / fichero).exists(), clave
        assert phy and all(p in PHY_VALIDOS for p in phy.split(",") if p), clave
        if clave in sin_cidev:
            assert cidev == "", clave
        else:
            assert cidev and all(_re.fullmatch(r"CI-DEV-\d+", c) for c in cidev.split(",")), clave
        if clave not in sin_tests:
            assert tests, clave
        for t in tests.split(",") if tests else ():
            assert (root / "tests" / t).exists(), (clave, t)

def test_gan_catalogo_con_fuente_ioffe():
    """GaN (wurtzita) en el catalogo canonico con conjunto completo de una
    unica fuente: Ioffe NSM Archive (bandstr/basic, acceso 2026-12-14)."""
    from academic_core.domain.circuits.physics.materiales import obtener_material
    gan = obtener_material("GaN")
    assert gan.fase == "cristalino (wurtzita)"
    assert gan.eg_300_ev == pytest.approx(3.39)
    assert gan.varshni == pytest.approx((3.47, 7.7e-4, 600.0))
    assert gan.nc_cm3_300 == pytest.approx(2.3e18)
    assert gan.nv_cm3_300 == pytest.approx(4.6e19)
    assert gan.eps_r == pytest.approx(8.9)
    assert "Ioffe" in gan.fuente and "Bougrov" in gan.fuente


def test_gan_varshni_reproduce_eg300_tabulado():
    # Bougrov: Eg(300) Varshni = 3.47 - 7.7e-4*90000/900 = 3.393 eV; el valor
    # tabulado en la misma fuente (Chow & Ghezzo) es 3.39 eV (2 decimales):
    # tolerancia declarada 0.01 eV por el redondeo de la fuente.
    from academic_core.domain.circuits.physics.materiales import eg_ev
    assert eg_ev("GaN", 300.0) == pytest.approx(3.393, abs=1e-9)
    assert abs(eg_ev("GaN", 300.0) - 3.39) <= 0.01


def test_gan_ni_desde_la_formula_de_la_fuente():
    # ni(300) no esta tabulado en Ioffe: el catalogo lo calcula con la
    # formula de la misma pagina, ni = sqrt(Nc*Nv)*exp(-Eg/2kT) con Eg el
    # de Varshni a 300 K. Segundo camino: recomputo aqui desde Nc/Nv del
    # catalogo y las constantes del catalogo de constantes.
    import math as _math
    from academic_core.domain.circuits.physics.constantes import valor as _valor
    from academic_core.domain.circuits.physics.materiales import eg_ev, obtener_material
    gan = obtener_material("GaN")
    kt_ev = _valor("k_B") / _valor("e") * 300.0
    esperado = _math.sqrt(gan.nc_cm3_300 * gan.nv_cm3_300) * _math.exp(
        -eg_ev("GaN", 300.0) / (2.0 * kt_ev))
    assert gan.ni_cm3_300 == pytest.approx(esperado, rel=1e-9)


@pytest.mark.parametrize("tol", [-1.0, float("nan"), float("inf"), True, "nan"])
def test_corrector_rechaza_tolerancias_invalidas(tol):
    ref = _ref_oscilador()
    with pytest.raises(ValueError, match="tolerancia_relativa"):
        diagnosticar(ref, _respuesta_completa(ref), tolerancia_relativa=tol)


def test_corrector_no_ignora_unidades_desconocidas():
    ref = _ref_oscilador()
    resp = _respuesta_completa(ref)
    resp["omega0"] = (resp["omega0"][0], "unidad-inventada")
    resultado = diagnosticar(ref, resp)
    assert any(d.clave == "omega0" and d.categoria == "unidad_no_reconocida"
               for d in resultado.diagnosticos)


@pytest.mark.parametrize("entrada", [float("nan"), float("inf"), True, object(), (1.0,), (1.0, "m", "extra")])
def test_corrector_clasifica_entradas_invalidas(entrada):
    ref = _ref_oscilador()
    resp = _respuesta_completa(ref)
    resp["omega0"] = entrada
    resultado = diagnosticar(ref, resp)
    assert any(d.clave == "omega0" and d.categoria == "entrada_invalida"
               for d in resultado.diagnosticos)


def test_corrector_detecta_unidad_ausente_y_convierte_temperaturas_afines():
    from academic_core.domain.circuits.physics.contrato import ResultadoFisica
    from academic_core.domain.circuits.physics.corrector import diagnosticar as corregir

    ref = ResultadoFisica(
        operacion="test_temperatura",
        valores={"temperatura": 300.0},
        unidades={"temperatura": "K"},
    )
    sin_unidad = corregir(ref, {"temperatura": 300.0})
    assert any(d.categoria == "unidad_ausente" for d in sin_unidad.diagnosticos)
    celsius = corregir(ref, {"temperatura": (26.85, "°C")})
    assert celsius.veredicto == "correcto"
    fahrenheit = corregir(ref, {"temperatura": (80.33, "°F")}, tolerancia_relativa=1e-3)
    assert fahrenheit.veredicto == "correcto"


def test_corrector_no_acepta_unidad_de_referencia_desconocida():
    from academic_core.domain.circuits.physics.contrato import ResultadoFisica
    from academic_core.domain.circuits.physics.corrector import diagnosticar as corregir

    ref = ResultadoFisica(operacion="test_unidad", valores={"x": 1.0}, unidades={"x": "unidad-rara"})
    resultado = corregir(ref, {"x": (1.0, "m")})
    assert any(d.categoria == "unidad_referencia_no_reconocida"
               for d in resultado.diagnosticos)
    # el mismo texto es la misma unidad: se compara el valor sin convertir
    assert corregir(ref, {"x": (1.0, "unidad-rara")}).veredicto == "correcto"
    assert corregir(ref, {"x": (2.0, "unidad-rara")}).veredicto == "incorrecto"


@pytest.mark.parametrize("sin_unidad", ["1", "-", "adimensional"])
def test_corrector_magnitudes_sin_unidad(sin_unidad):
    from academic_core.domain.circuits.physics.contrato import ResultadoFisica

    ref = ResultadoFisica(operacion="test_adim", valores={"eta": 0.5}, unidades={"eta": sin_unidad})
    for respuesta in (0.5, (0.5, None), (0.5, "1"), (50.0, "%")):
        assert diagnosticar(ref, {"eta": respuesta}).veredicto == "correcto", respuesta
    assert [d.categoria for d in diagnosticar(ref, {"eta": (0.5, "kg")}).diagnosticos] == [
        "unidad_sin_referencia"]


def test_corrector_referencia_cero_admite_redondeo():
    from academic_core.domain.circuits.physics.contrato import ResultadoFisica

    ref = ResultadoFisica(operacion="test_cero", valores={"x": 0.0}, unidades={"x": "m"})
    assert diagnosticar(ref, {"x": (1e-12, "m")}).veredicto == "correcto"
    assert diagnosticar(ref, {"x": (1.0, "m")}).veredicto == "incorrecto"


def test_corrector_acepta_la_respuesta_del_propio_motor_en_todo_el_registro():
    import math as _m

    from academic_core.domain.circuits.physics.muestras import MUESTRAS

    malos = []
    for op, entrada in MUESTRAS.items():
        ref = calcular({"operacion": op, "entrada": entrada})
        numeros = {k: v for k, v in ref.valores.items()
                   if isinstance(v, (int, float)) and not isinstance(v, bool)}
        resultado = diagnosticar(ref, {k: (v, ref.unidades.get(k)) for k, v in numeros.items()})
        # un resultado infinito no se puntúa (referencia_invalida); todo lo demás debe acertar
        if resultado.aciertos != sum(_m.isfinite(v) for v in numeros.values()):
            malos.append((op, [(d.clave, d.categoria) for d in resultado.diagnosticos]))
    assert len(MUESTRAS) == 332
    assert malos == []


def test_corrector_no_aplica_tolerancia_absoluta_de_un_si_a_magnitudes_pequenas():
    from dataclasses import replace
    ref = _ref_oscilador()
    valores = dict(ref.valores)
    unidades = dict(ref.unidades)
    valores["longitud_micro"] = 1e-12
    unidades["longitud_micro"] = "m"
    ref = replace(ref, valores=valores, unidades=unidades)
    respuesta = _respuesta_completa(ref)
    respuesta["longitud_micro"] = (1e-6, "m")
    resultado = diagnosticar(ref, respuesta, tolerancia_relativa=1e-3)
    assert any(d.clave == "longitud_micro" for d in resultado.diagnosticos)
    assert resultado.aciertos < resultado.total


def test_corrector_none_como_unidad_se_trata_como_unidad_ausente():
    ref = _ref_oscilador()
    respuesta = _respuesta_completa(ref)
    respuesta["omega0"] = (respuesta["omega0"][0], None)
    resultado = diagnosticar(ref, respuesta)
    assert any(d.clave == "omega0" and d.categoria == "unidad_ausente"
               for d in resultado.diagnosticos)


def test_corrector_clasifica_unidad_de_referencia_de_tipo_invalido():
    from dataclasses import replace
    ref = _ref_oscilador()
    unidades = dict(ref.unidades)
    unidades["omega0"] = object()
    ref = replace(ref, unidades=unidades)
    resultado = diagnosticar(ref, _respuesta_completa(ref))
    assert any(d.clave == "omega0" and d.categoria == "unidad_referencia_no_reconocida"
               for d in resultado.diagnosticos)


def test_corrector_detecta_unidades_dimensionalmente_incompatibles():
    ref = _ref_oscilador()
    respuesta = _respuesta_completa(ref)
    respuesta["omega0"] = (respuesta["omega0"][0], "kg")
    resultado = diagnosticar(ref, respuesta)
    assert any(d.clave == "omega0" and d.categoria == "dimensional"
               for d in resultado.diagnosticos)


def test_corrector_no_puntua_referencias_no_finitas_ni_no_representables():
    from dataclasses import replace
    ref = _ref_oscilador()
    for valor in (float("nan"), float("inf"), 10 ** 10000):
        valores = dict(ref.valores)
        valores["omega0"] = valor
        caso = replace(ref, valores=valores)
        resultado = diagnosticar(caso, {"omega0": (1.0, "rad/s")})
        assert any(d.clave == "omega0" and d.categoria == "referencia_invalida"
                   for d in resultado.diagnosticos)


@pytest.mark.parametrize("respuesta", [None, [], "texto", 3])
def test_corrector_exige_mapping_de_respuesta(respuesta):
    ref = _ref_oscilador()
    with pytest.raises(TypeError, match="mapping"):
        diagnosticar(ref, respuesta)


def test_un_dato_fuera_de_dominio_da_un_error_que_se_entiende():
    """Antes salía el «math domain error» de Python. Se nombra el dato negativo."""
    from academic_core.domain.circuits.physics.muestras import MUESTRAS
    from academic_core.domain.circuits.physics.calculadoras import calcular
    from academic_core.errors import ValidationError
    for op, dato in (("ona_plana_medi_permetivitat_i_potencia_ajustada", "epsilon_r"), ("escalfament_termic_pols_electromagnetic", "calor_especific_J_kg_K")):
        with pytest.raises(ValidationError, match=f"número negativo.*{dato}|{dato}.*(positiv|no puede ser negativ)"):
            calcular({"operacion": op, "entrada": {**MUESTRAS[op], dato: -1.0}})
