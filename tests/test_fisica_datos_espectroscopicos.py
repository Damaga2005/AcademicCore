# SPDX-License-Identifier: MIT
"""Dataset espectroscopico CO (NIST CCCBDB) validado a traves del motor.

El motor (niveles_moleculares_orden_superior) resuelve; el test solo
transcribe la entrada desde el dataset con fuente y el valor oficial de
comparacion (fundamental CCCBDB = 2143 cm-1, entero tabulado; por eso la
tolerancia absoluta es 0.5 cm-1, el redondeo de la fuente).
"""

from __future__ import annotations

import pytest

from academic_core.domain.circuits.physics import datos_espectroscopicos as ds
from academic_core.domain.circuits.physics.calculadoras import calcular


def _calc(op, entrada):
    return calcular({"operacion": op, "entrada": entrada})


def test_co_procedencia_y_valores_transcritos():
    assert ds.PROCEDENCIA_CO["url"].startswith("https://cccbdb.nist.gov/")
    assert ds.PROCEDENCIA_CO["referencia_constantes"] == "2007Iri:389 (segun la tabla CCCBDB)"
    assert ds.CO["omega_e_cm1"] == pytest.approx(2169.756, rel=1e-12)
    assert ds.CO["omega_e_x_e_cm1"] == pytest.approx(13.28803, rel=1e-12)
    assert ds.CO["B_e_cm1"] == pytest.approx(1.931602, rel=1e-12)


def test_co_conversion_a_hz():
    e = ds.entrada_co_orden_superior()
    assert e["frecuencia_vibracion_Hz"] == pytest.approx(2169.756 * 100 * 299792458.0, rel=1e-12)
    assert e["constante_anarmonicidad_xe"] == pytest.approx(13.28803 / 2169.756, rel=1e-12)
    assert e["constante_y_e"] == pytest.approx(0.0104109 / 2169.756, rel=1e-12)
    assert e["constante_rotacional_Hz"] == pytest.approx(1.931602 * 100 * 299792458.0, rel=1e-12)


def test_co_fundamental_vibracional_contra_cccbdb():
    # Intervalo vibracional puro G(1)-G(0) (rotacion anulada, declarado)
    # calculado por el motor frente al fundamental oficial CCCBDB (2143 cm-1).
    r = _calc("niveles_moleculares_orden_superior", ds.entrada_co_orden_superior(incluir_rotacion=False))
    assert r.ok
    n_onda = 1.0 / (r.valores["lambda_m"] * 100.0)
    assert n_onda == pytest.approx(ds.CO["fundamental_cm1"], abs=0.5)


def test_co_rama_r0_con_rotacion_a_mano():
    # Consistencia interna: R(0) completo frente a la formula a mano desde
    # las constantes del dataset (no es el oraculo independiente; lo es el
    # fundamental anterior). d_nu = omega_e(1-2xe+3.25ye) + 2Be - 3alpha_e.
    r = _calc("niveles_moleculares_orden_superior", ds.entrada_co_orden_superior())
    assert r.ok
    xe = ds.CO["omega_e_x_e_cm1"] / ds.CO["omega_e_cm1"]
    ye = ds.CO["omega_e_y_e_cm1"] / ds.CO["omega_e_cm1"]
    esperado = (ds.CO["omega_e_cm1"] * (1.0 - 2.0 * xe + 3.25 * ye)
                + 2.0 * ds.CO["B_e_cm1"] - 3.0 * ds.CO["alpha_e_cm1"])
    n_onda = 1.0 / (r.valores["lambda_m"] * 100.0)
    assert n_onda == pytest.approx(esperado, rel=1e-9)


def test_dataset_diatomicas_consistencia_y_fundamentales():
    # Cobertura: todas las neutras completas de la tabla CCCBDB (125 al
    # transcribir; se exige >=120 para no acoplar el test a la fecha de acceso).
    assert len(ds.DIATOMICAS) >= 120
    assert ds.PROCEDENCIA_TABLA["url"].startswith("https://cccbdb.nist.gov/")
    for formula, datos in ds.DIATOMICAS.items():
        # Consistencia interna motor vs formula a mano desde las constantes
        # del dataset (intervalo vibracional puro, rotacion anulada).
        r = _calc("niveles_moleculares_orden_superior", ds.entrada_diatomica_orden_superior(formula, incluir_rotacion=False))
        assert r.ok, formula
        ye_cm = datos["omega_e_y_e_cm1"] or 0.0
        esperado = datos["omega_e_cm1"] - 2.0 * datos["omega_e_x_e_cm1"] + 3.25 * ye_cm
        n_onda = 1.0 / (r.valores["lambda_m"] * 100.0)
        assert n_onda == pytest.approx(esperado, rel=1e-9), formula
        # Oraculo independiente donde hay ficha individual CCCBDB: el ZPE
        # "from fundamental vibrations" de la ficha es fundamental/2; se
        # exige acuerdo a 1.0 cm-1 (redondeo a 0.1 del ZPE publicado x2).
        zpe_fund = datos.get("zpe_from_fundamentals_cm1")
        if zpe_fund is not None:
            assert abs(n_onda - 2.0 * zpe_fund) <= 1.0, formula


def test_co_exomol_coeficientes():
    # Ajuste Dunham de CO desde niveles ExoMol Li2015 (derivado declarado):
    # omega_e y x_e concuerdan con CCCBDB dentro de tolerancia de ajuste;
    # z_e y f_e son los coeficientes nuevos mas alla de CCCBDB.
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert "Li2015" in dx.PROCEDENCIA_CO_EXOMOL["fuente"]
    assert dx.PROCEDENCIA_CO_EXOMOL["residuo_max_cm1_dominio_ajuste"] == pytest.approx(0.023357047161880473, rel=1e-9)
    entrada = dx.entrada_co_cuarto_orden(0, 0, "R")
    assert entrada["frecuencia_vibracion_Hz"] / (100 * 299792458.0) == pytest.approx(2169.8123, abs=0.05)
    assert entrada["constante_anarmonicidad_xe"] == pytest.approx(13.28803 / 2169.756, abs=1e-6)
    assert entrada["constante_z_e"] != 0.0 and abs(entrada["constante_z_e"]) < 1e-6
    assert abs(entrada["constante_f_e"]) < 1e-8
    assert entrada["constante_rotacional_Hz"] / (100 * 299792458.0) == pytest.approx(1.9312666, abs=0.001)


def test_co_exomol_niveles_spots():
    # Niveles transcritos del fichero de estados Li2015 (E en cm-1):
    # (v,J) = (1,0) 2143.2711, (1,1) 2147.0811, (0,1) 3.845, (3,5) 6406.5342.
    # Tolerancia: residuo maximo del ajuste en su dominio (0.0234 cm-1).
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.nivel_co_cm1(1, 0) == pytest.approx(2143.2711, abs=0.05)
    assert dx.nivel_co_cm1(1, 1) == pytest.approx(2147.0811, abs=0.05)
    assert dx.nivel_co_cm1(0, 1) == pytest.approx(3.845, abs=0.01)
    assert dx.nivel_co_cm1(3, 5) == pytest.approx(6406.5342, abs=0.05)
    assert dx.nivel_co_cm1(0, 0) == pytest.approx(0.0, abs=1e-9)


def test_co_cuarto_orden_desde_exomol():
    # El motor resuelve; el test solo transcribe niveles oficiales Li2015.
    # R(0) desde (0,0): numero de onda = E(1,1)-E(0,0) = 2147.0811 cm-1.
    # P(1) desde (1,1): E(2,0)-E(1,1) = 4260.0622-2147.0811 = 2112.9811 cm-1.
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    r = _calc("niveles_moleculares_cuarto_orden", dx.entrada_co_cuarto_orden(0, 0, "R"))
    assert r.ok
    assert 1.0 / (r.valores["lambda_m"] * 100.0) == pytest.approx(2147.0811, abs=0.05)
    r2 = _calc("niveles_moleculares_cuarto_orden", dx.entrada_co_cuarto_orden(1, 1, "P"))
    assert r2.ok
    assert 1.0 / (r2.valores["lambda_m"] * 100.0) == pytest.approx(2112.9811, abs=0.05)


def test_co_sexto_desde_exomol():
    # Ajuste a sexto orden (grado 7 vibracional + jj^7): niveles spot del
    # fichero Li2015 y transicion R(0) a traves del motor de sexto orden.
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.nivel_co_sexto_cm1(1, 1) == pytest.approx(2147.0811, abs=0.05)
    assert dx.nivel_co_sexto_cm1(3, 5) == pytest.approx(6406.5342, abs=0.05)
    assert dx.PROCEDENCIA_CO_SEXTO["residuo_max_cm1_dominio_v9_J40"] == pytest.approx(0.023383686483157362, rel=1e-9)
    r = _calc("niveles_moleculares_sexto_orden", dx.entrada_co_sexto_orden(0, 0, "R"))
    assert r.ok
    assert 1.0 / (r.valores["lambda_m"] * 100.0) == pytest.approx(2147.0811, abs=0.05)


def test_hf_cuarto_desde_exomol():
    # HF Coxon-Hajig: niveles spot transcritos (E en cm-1): (1,1)=4000.989136,
    # (0,1)=41.110982; motor de cuarto orden R(0) contra E(1,1)-E(0,0).
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.nivel_hf_cm1(1, 1) == pytest.approx(4000.989136, abs=0.05)
    assert dx.nivel_hf_cm1(0, 1) == pytest.approx(41.110982, abs=0.05)
    r = _calc("niveles_moleculares_cuarto_orden", dx.entrada_hf_cuarto_orden(0, 0, "R"))
    assert r.ok
    assert 1.0 / (r.valores["lambda_m"] * 100.0) == pytest.approx(4000.989136, abs=0.05)


def test_hf_dominio_declarado():
    # El ajuste HF es de dominio bajo declarado (v<=2, J<=10): el residuo
    # maximo medido en ese dominio se conserva en la procedencia.
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.PROCEDENCIA_HF_EXOMOL["residuo_max_cm1_dominio_v2_J10"] == pytest.approx(1.0070508529352082, rel=1e-9)
    assert "v<=2" in dx.PROCEDENCIA_HF_EXOMOL["dominio"]
    assert dx.HF_CRUDOS_CM1["A1"] == pytest.approx(4138.1748, abs=0.01)


def test_alh_cuarto_desde_exomol():
    # Niveles transcritos de AlHambra (27Al1H, X1Sigma+): E(1,1)=1637.302492
    # y E(0,1)=12.591906 cm-1; R(0) del motor contra E(1,1)-E(0,0).
    # Tolerancias dentro del dominio declarado (residuo max. 0.113 cm-1).
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.nivel_alh_cm1(1, 1) == pytest.approx(1637.302492, abs=0.05)
    assert dx.nivel_alh_cm1(0, 1) == pytest.approx(12.591906, abs=0.05)
    assert dx.nivel_alh_cm1(1, 0) == pytest.approx(1625.061501, abs=0.05)
    r = _calc("niveles_moleculares_cuarto_orden", dx.entrada_alh_cuarto_orden(0, 0, "R"))
    assert r.ok
    assert 1.0 / (r.valores["lambda_m"] * 100.0) == pytest.approx(1637.302492, abs=0.05)


def test_alh_dominio_declarado():
    # Dominio bajo honesto: a v>=2 los niveles estan perturbados y el
    # ajuste no se presenta fuera de v<=1/J<=10.
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.PROCEDENCIA_ALH_EXOMOL["residuo_max_cm1_dominio_v1_J10"] == pytest.approx(0.11273884384468147, rel=1e-9)
    assert "v<=1" in dx.PROCEDENCIA_ALH_EXOMOL["dominio"]
    assert dx.ALH_CRUDOS_CM1["A1"] == pytest.approx(1682.3825607282886, rel=1e-12)


def test_c2_cuarto_desde_exomol():
    # Niveles transcritos de 8states (C2 X1Sigmag+): (1,2)=1838.238745,
    # (0,2)=10.874961, (2,2)=3637.327786 cm-1. Tolerancia 0.05 cm-1 dentro
    # del dominio declarado (residuo maximo del ajuste: 0.205 cm-1).
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.nivel_c2_cm1(1, 2) == pytest.approx(1838.238745, abs=0.05)
    assert dx.nivel_c2_cm1(0, 2) == pytest.approx(10.874961, abs=0.05)
    assert dx.nivel_c2_cm1(2, 2) == pytest.approx(3637.327786, abs=0.05)
    assert dx.PROCEDENCIA_C2_EXOMOL["residuo_max_cm1_dominio_v4_J20"] == pytest.approx(0.20504964601059328, rel=1e-9)


def test_c2_transicion_formal_motor():
    # Homonuclear: en la fuente solo hay J par; la transicion R(2) del
    # motor cae en (1,3) ausente por paridad. Se verifica la coherencia
    # motor-modelo (forma declarada), no un nivel de la fuente.
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    r = _calc("niveles_moleculares_cuarto_orden", dx.entrada_c2_cuarto_orden(0, 2, "R"))
    assert r.ok
    esperado = dx.nivel_c2_cm1(1, 3) - dx.nivel_c2_cm1(0, 2)
    assert 1.0 / (r.valores["lambda_m"] * 100.0) == pytest.approx(esperado, rel=1e-9)


def test_sis_cuarto_desde_exomol():
    # Niveles transcritos UCTY (28Si32S): (1,1)=745.079035,
    # (0,1)=0.605581, (2,2)=1485.588577 cm-1. R(0) del motor contra E(1,1).
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.nivel_sis_cm1(1, 1) == pytest.approx(745.079035, abs=0.02)
    assert dx.nivel_sis_cm1(0, 1) == pytest.approx(0.605581, abs=0.005)
    assert dx.nivel_sis_cm1(2, 2) == pytest.approx(1485.588577, abs=0.02)
    r = _calc("niveles_moleculares_cuarto_orden", dx.entrada_sis_cuarto_orden(0, 0, "R"))
    assert r.ok
    assert 1.0 / (r.valores["lambda_m"] * 100.0) == pytest.approx(745.079035, abs=0.02)


def test_sis_sexto_desde_exomol():
    # Mismo ajuste a sexto orden: spot (1,1) y R(0) del motor de sexto orden
    # contra el nivel transcrito, con el residuo de dominio en procedencia.
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.nivel_sis_sexto_cm1(1, 1) == pytest.approx(745.079035, abs=0.02)
    assert dx.PROCEDENCIA_SIS_SEXTO["residuo_max_cm1_dominio"] == pytest.approx(0.006414409363060258, rel=1e-9)
    r = _calc("niveles_moleculares_sexto_orden", dx.entrada_sis_sexto_orden(0, 0, "R"))
    assert r.ok
    assert 1.0 / (r.valores["lambda_m"] * 100.0) == pytest.approx(745.079035, abs=0.02)


def test_sis_procedencia_residuos():
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert "UCTY" in dx.PROCEDENCIA_SIS_EXOMOL["fuente"]
    assert dx.PROCEDENCIA_SIS_EXOMOL["residuo_max_cm1_dominio"] == pytest.approx(0.006387821279531636, rel=1e-9)
    assert dx.SIS_CRUDOS_CM1["A1"] == pytest.approx(749.6455, abs=0.01)


def test_cs_cuarto_desde_exomol():
    # Niveles transcritos JnK (12C32S): (1,1)=1273.783714,
    # (0,1)=1.634485, (2,2)=2536.184801 cm-1. R(0) contra E(1,1).
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.nivel_cs_cm1(1, 1) == pytest.approx(1273.783714, abs=0.02)
    assert dx.nivel_cs_cm1(0, 1) == pytest.approx(1.634485, abs=0.005)
    assert dx.nivel_cs_cm1(2, 2) == pytest.approx(2536.184801, abs=0.02)
    r = _calc("niveles_moleculares_cuarto_orden", dx.entrada_cs_cuarto_orden(0, 0, "R"))
    assert r.ok
    assert 1.0 / (r.valores["lambda_m"] * 100.0) == pytest.approx(1273.783714, abs=0.02)


def test_cs_sexto_desde_exomol():
    # Mismo ajuste a sexto orden: spot (2,2) y R(0) contra el nivel JnK.
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.nivel_cs_sexto_cm1(2, 2) == pytest.approx(2536.184801, abs=0.02)
    assert dx.PROCEDENCIA_CS_SEXTO["residuo_max_cm1_dominio"] == pytest.approx(0.07768096904510458, rel=1e-9)
    r = _calc("niveles_moleculares_sexto_orden", dx.entrada_cs_sexto_orden(0, 0, "R"))
    assert r.ok
    assert 1.0 / (r.valores["lambda_m"] * 100.0) == pytest.approx(1273.783714, abs=0.02)


def test_cs_procedencia_residuos():
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert "JnK" in dx.PROCEDENCIA_CS_EXOMOL["fuente"]
    assert dx.PROCEDENCIA_CS_EXOMOL["residuo_max_cm1_dominio"] == pytest.approx(0.06345934721684898, rel=1e-9)
    assert dx.CS_CRUDOS_CM1["A1"] == pytest.approx(1285.1548, abs=0.01)


def test_sio_cuarto_desde_exomol():
    # Niveles transcritos EBJT (28Si16O): (1,1)=1231.054986,
    # (0,1)=1.448467, (2,2)=2451.621727 cm-1. R(0) contra E(1,1).
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.nivel_sio_cm1(1, 1) == pytest.approx(1231.054986, abs=0.02)
    assert dx.nivel_sio_cm1(0, 1) == pytest.approx(1.448467, abs=0.005)
    assert dx.nivel_sio_cm1(2, 2) == pytest.approx(2451.621727, abs=0.02)
    r = _calc("niveles_moleculares_cuarto_orden", dx.entrada_sio_cuarto_orden(0, 0, "R"))
    assert r.ok
    assert 1.0 / (r.valores["lambda_m"] * 100.0) == pytest.approx(1231.054986, abs=0.02)


def test_sio_sexto_desde_exomol():
    # Mismo ajuste a sexto orden: spot (2,2) y R(0) contra el nivel EBJT.
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.nivel_sio_sexto_cm1(2, 2) == pytest.approx(2451.621727, abs=0.02)
    assert dx.PROCEDENCIA_SIO_SEXTO["residuo_max_cm1_dominio"] == pytest.approx(0.05206582068876742, rel=1e-9)
    r = _calc("niveles_moleculares_sexto_orden", dx.entrada_sio_sexto_orden(0, 0, "R"))
    assert r.ok
    assert 1.0 / (r.valores["lambda_m"] * 100.0) == pytest.approx(1231.054986, abs=0.02)


def test_sio_procedencia_residuos():
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert "EBJT" in dx.PROCEDENCIA_SIO_EXOMOL["fuente"]
    assert dx.PROCEDENCIA_SIO_EXOMOL["residuo_max_cm1_dominio"] == pytest.approx(0.05240982967529817, rel=1e-9)
    assert dx.SIO_CRUDOS_CM1["A1"] == pytest.approx(1241.5491, abs=0.01)


def test_pn_cuarto_desde_exomol():
    # Niveles transcritos YYLT (31P14N): (1,1)=1324.70497,
    # (0,1)=1.567437, (2,2)=2637.074165 cm-1. R(0) contra E(1,1).
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.nivel_pn_cm1(1, 1) == pytest.approx(1324.70497, abs=0.02)
    assert dx.nivel_pn_cm1(0, 1) == pytest.approx(1.567437, abs=0.005)
    assert dx.nivel_pn_cm1(2, 2) == pytest.approx(2637.074165, abs=0.02)
    r = _calc("niveles_moleculares_cuarto_orden", dx.entrada_pn_cuarto_orden(0, 0, "R"))
    assert r.ok
    assert 1.0 / (r.valores["lambda_m"] * 100.0) == pytest.approx(1324.70497, abs=0.02)


def test_pn_sexto_desde_exomol():
    # Mismo ajuste a sexto orden: spot (2,2) y R(0) contra el nivel YYLT.
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.nivel_pn_sexto_cm1(2, 2) == pytest.approx(2637.074165, abs=0.02)
    assert dx.PROCEDENCIA_PN_SEXTO["residuo_max_cm1_dominio"] == pytest.approx(0.3140059566449054, rel=1e-9)
    r = _calc("niveles_moleculares_sexto_orden", dx.entrada_pn_sexto_orden(0, 0, "R"))
    assert r.ok
    assert 1.0 / (r.valores["lambda_m"] * 100.0) == pytest.approx(1324.70497, abs=0.02)


def test_pn_procedencia_residuos():
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert "YYLT" in dx.PROCEDENCIA_PN_EXOMOL["fuente"]
    assert dx.PROCEDENCIA_PN_EXOMOL["residuo_max_cm1_dominio"] == pytest.approx(0.31401153274055105, rel=1e-9)
    assert dx.PN_CRUDOS_CM1["A1"] == pytest.approx(1336.9871, abs=0.01)


def test_mgo_cuarto_desde_exomol():
    # Niveles transcritos LiTY (24Mg16O): (1,1)=775.87108,
    # (0,1)=1.144048, (2,2)=1542.505391 cm-1. R(0) contra E(1,1).
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.nivel_mgo_cm1(1, 1) == pytest.approx(775.87108, abs=0.05)
    assert dx.nivel_mgo_cm1(0, 1) == pytest.approx(1.144048, abs=0.01)
    assert dx.nivel_mgo_cm1(2, 2) == pytest.approx(1542.505391, abs=0.05)
    r = _calc("niveles_moleculares_cuarto_orden", dx.entrada_mgo_cuarto_orden(0, 0, "R"))
    assert r.ok
    assert 1.0 / (r.valores["lambda_m"] * 100.0) == pytest.approx(775.87108, abs=0.05)


def test_mgo_dominio_declarado():
    # El nivel v=6 de LiTY esta perturbado (salto en G(v)): el ajuste se
    # declara solo para v<=4/J<=20 con el residuo medido en la procedencia.
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.PROCEDENCIA_MGO_EXOMOL["residuo_max_cm1_dominio_v4_J20"] == pytest.approx(0.165510081557386, rel=1e-9)
    assert "v<=4" in dx.PROCEDENCIA_MGO_EXOMOL["dominio"]
    assert dx.MGO_CRUDOS_CM1["A1"] == pytest.approx(782.0620953890462, rel=1e-12)


def test_nacl_cuarto_desde_exomol():
    # Niveles transcritos Barton (23Na35Cl): (1,1)=361.287167,
    # (0,1)=0.434501, (2,2)=719.497392 cm-1. R(0) contra E(1,1).
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.nivel_nacl_cm1(1, 1) == pytest.approx(361.287167, abs=0.02)
    assert dx.nivel_nacl_cm1(0, 1) == pytest.approx(0.434501, abs=0.005)
    assert dx.nivel_nacl_cm1(2, 2) == pytest.approx(719.497392, abs=0.02)
    r = _calc("niveles_moleculares_cuarto_orden", dx.entrada_nacl_cuarto_orden(0, 0, "R"))
    assert r.ok
    assert 1.0 / (r.valores["lambda_m"] * 100.0) == pytest.approx(361.287167, abs=0.02)


def test_nacl_sexto_desde_exomol():
    # Mismo ajuste a sexto orden: spot (2,2) y R(0) contra el nivel Barton.
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.nivel_nacl_sexto_cm1(2, 2) == pytest.approx(719.497392, abs=0.02)
    assert dx.PROCEDENCIA_NACL_SEXTO["residuo_max_cm1_dominio"] == pytest.approx(0.11019948637749621, rel=1e-9)
    r = _calc("niveles_moleculares_sexto_orden", dx.entrada_nacl_sexto_orden(0, 0, "R"))
    assert r.ok
    assert 1.0 / (r.valores["lambda_m"] * 100.0) == pytest.approx(361.287167, abs=0.02)


def test_nacl_procedencia_residuos():
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert "Barton" in dx.PROCEDENCIA_NACL_EXOMOL["fuente"]
    assert dx.PROCEDENCIA_NACL_EXOMOL["residuo_max_cm1_dominio"] == pytest.approx(0.11019447015132755, rel=1e-9)
    assert dx.NACL_CRUDOS_CM1["A1"] == pytest.approx(364.3882, abs=0.01)


def test_lih_cuarto_desde_exomol():
    # Niveles transcritos CLT (7Li1H): (1,1)=1374.877,
    # (0,1)=14.8251, (2,2)=2717.9939 cm-1. R(0) contra E(1,1).
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.nivel_lih_cm1(1, 1) == pytest.approx(1374.877, abs=0.02)
    assert dx.nivel_lih_cm1(0, 1) == pytest.approx(14.8251, abs=0.005)
    assert dx.nivel_lih_cm1(2, 2) == pytest.approx(2717.9939, abs=0.02)
    r = _calc("niveles_moleculares_cuarto_orden", dx.entrada_lih_cuarto_orden(0, 0, "R"))
    assert r.ok
    assert 1.0 / (r.valores["lambda_m"] * 100.0) == pytest.approx(1374.877, abs=0.02)


def test_lih_dominio_declarado():
    # Dominio bajo declarado v<=2/J<=10: fuera de el la expansion no
    # representa CLT (residuo medido 122.58 cm-1 en v<=9/J<=40).
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.PROCEDENCIA_LIH_EXOMOL["residuo_max_cm1_dominio_v2_J10"] == pytest.approx(0.2543978292492284, rel=1e-9)
    assert "v<=2" in dx.PROCEDENCIA_LIH_EXOMOL["dominio"]
    assert dx.LIH_CRUDOS_CM1["A1"] == pytest.approx(1406.3197, abs=0.01)


def test_kcl_cuarto_desde_exomol():
    # Niveles transcritos Barton (39K35Cl): (1,1)=277.759558,
    # (0,1)=0.256466, (2,2)=553.400405 cm-1. R(0) contra E(1,1).
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.nivel_kcl_cm1(1, 1) == pytest.approx(277.759558, abs=0.02)
    assert dx.nivel_kcl_cm1(0, 1) == pytest.approx(0.256466, abs=0.005)
    assert dx.nivel_kcl_cm1(2, 2) == pytest.approx(553.400405, abs=0.02)
    r = _calc("niveles_moleculares_cuarto_orden", dx.entrada_kcl_cuarto_orden(0, 0, "R"))
    assert r.ok
    assert 1.0 / (r.valores["lambda_m"] * 100.0) == pytest.approx(277.759558, abs=0.02)


def test_kcl_sexto_desde_exomol():
    # Mismo ajuste a sexto orden: spot (2,2) y R(0) contra el nivel Barton.
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.nivel_kcl_sexto_cm1(2, 2) == pytest.approx(553.400405, abs=0.02)
    assert dx.PROCEDENCIA_KCL_SEXTO["residuo_max_cm1_dominio"] == pytest.approx(0.03459486467363604, rel=1e-9)
    r = _calc("niveles_moleculares_sexto_orden", dx.entrada_kcl_sexto_orden(0, 0, "R"))
    assert r.ok
    assert 1.0 / (r.valores["lambda_m"] * 100.0) == pytest.approx(277.759558, abs=0.02)


def test_kcl_procedencia_residuos():
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert "Barton" in dx.PROCEDENCIA_KCL_EXOMOL["fuente"]
    assert dx.PROCEDENCIA_KCL_EXOMOL["residuo_max_cm1_dominio"] == pytest.approx(0.03459785664563242, rel=1e-9)
    assert dx.KCL_CRUDOS_CM1["A1"] == pytest.approx(279.8925, abs=0.01)


def test_nah_cuarto_desde_exomol():
    # Niveles transcritos Rivlin (23Na1H): (1,1)=1142.499841,
    # (0,1)=9.668285, (2,2)=2255.597788 cm-1. R(0) contra E(1,1).
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.nivel_nah_cm1(1, 1) == pytest.approx(1142.499841, abs=0.02)
    assert dx.nivel_nah_cm1(0, 1) == pytest.approx(9.668285, abs=0.005)
    assert dx.nivel_nah_cm1(2, 2) == pytest.approx(2255.597788, abs=0.02)
    r = _calc("niveles_moleculares_cuarto_orden", dx.entrada_nah_cuarto_orden(0, 0, "R"))
    assert r.ok
    assert 1.0 / (r.valores["lambda_m"] * 100.0) == pytest.approx(1142.499841, abs=0.02)


def test_nah_dominio_declarado():
    # Dominio bajo declarado v<=2/J<=10: fuera de el la expansion no
    # representa Rivlin (residuo medido 28.44 cm-1 en v<=9/J<=40).
    # Solo el isotopologo principal 23Na1H; el registro 23Na2H es NaD.
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.PROCEDENCIA_NAH_EXOMOL["residuo_max_cm1_dominio_v2_J10"] == pytest.approx(0.09361477445236233, rel=1e-9)
    assert "v<=2" in dx.PROCEDENCIA_NAH_EXOMOL["dominio"]
    assert "23Na2H" in dx.PROCEDENCIA_NAH_EXOMOL["dominio"]
    assert dx.NAH_CRUDOS_CM1["A1"] == pytest.approx(1171.7452, abs=0.01)


def test_sch_cuarto_desde_exomol():
    # Niveles transcritos LYT (45Sc1H), solo dentro del dominio declarado
    # v<=1/J<=10: (1,1)=1557.540746, (0,1)=10.725894 cm-1. R(0) vs E(1,1).
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.nivel_sch_cm1(1, 1) == pytest.approx(1557.540746, abs=0.02)
    assert dx.nivel_sch_cm1(0, 1) == pytest.approx(10.725894, abs=0.005)
    r = _calc("niveles_moleculares_cuarto_orden", dx.entrada_sch_cuarto_orden(0, 0, "R"))
    assert r.ok
    assert 1.0 / (r.valores["lambda_m"] * 100.0) == pytest.approx(1557.540746, abs=0.02)


def test_sch_dominio_declarado():
    # Dominio minimo declarado v<=1/J<=10: el estado X de LYT esta
    # perturbado (residuo estandar medido 4452.56 cm-1 en v<=9/J<=40).
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.PROCEDENCIA_SCH_EXOMOL["residuo_max_cm1_dominio_v1_J10"] == pytest.approx(0.1391145911120475, rel=1e-9)
    assert "v<=1" in dx.PROCEDENCIA_SCH_EXOMOL["dominio"]
    assert dx.SCH_CRUDOS_CM1["A1"] == pytest.approx(1641.0383, abs=0.01)


def test_nad_cuarto_desde_exomol():
    # Niveles transcritos Rivlin (23Na2H, NaD): (1,1)=830.952968,
    # (0,1)=5.06224, (2,2)=1646.448791 cm-1. R(0) contra E(1,1).
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.nivel_nad_cm1(1, 1) == pytest.approx(830.952968, abs=0.02)
    assert dx.nivel_nad_cm1(0, 1) == pytest.approx(5.06224, abs=0.005)
    assert dx.nivel_nad_cm1(2, 2) == pytest.approx(1646.448791, abs=0.02)
    r = _calc("niveles_moleculares_cuarto_orden", dx.entrada_nad_cuarto_orden(0, 0, "R"))
    assert r.ok
    assert 1.0 / (r.valores["lambda_m"] * 100.0) == pytest.approx(830.952968, abs=0.02)


def test_nad_dominio_declarado():
    # Isotopologo 23Na2H (NaD), distinto del 23Na1H de la seccion 9.210.
    # Dominio bajo v<=2/J<=10: fuera de el, residuo medido 11.37 cm-1.
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.PROCEDENCIA_NAD_EXOMOL["residuo_max_cm1_dominio_v2_J10"] == pytest.approx(0.020498617385328544, rel=1e-9)
    assert "v<=2" in dx.PROCEDENCIA_NAD_EXOMOL["dominio"]
    assert "23Na2H" in dx.PROCEDENCIA_NAD_EXOMOL["isotopologo"]
    assert dx.NAD_CRUDOS_CM1["A1"] == pytest.approx(846.4288, abs=0.01)


def test_cao_cuarto_desde_exomol():
    # Niveles transcritos VBATHY (40Ca16O): (1,1)=723.331221,
    # (0,1)=0.885622, (2,2)=1437.8171 cm-1. R(0) contra E(1,1) (tol 0.05).
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.nivel_cao_cm1(1, 1) == pytest.approx(723.331221, abs=0.05)
    assert dx.nivel_cao_cm1(0, 1) == pytest.approx(0.885622, abs=0.005)
    assert dx.nivel_cao_cm1(2, 2) == pytest.approx(1437.8171, abs=0.05)
    r = _calc("niveles_moleculares_cuarto_orden", dx.entrada_cao_cuarto_orden(0, 0, "R"))
    assert r.ok
    assert 1.0 / (r.valores["lambda_m"] * 100.0) == pytest.approx(723.331221, abs=0.05)


def test_cao_sexto_desde_exomol():
    # Mismo ajuste a sexto orden: spot (2,2) y R(0) contra el nivel VBATHY.
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.nivel_cao_sexto_cm1(2, 2) == pytest.approx(1437.8171, abs=0.05)
    assert dx.PROCEDENCIA_CAO_SEXTO["residuo_max_cm1_dominio"] == pytest.approx(0.24354158854202979, rel=1e-9)
    r = _calc("niveles_moleculares_sexto_orden", dx.entrada_cao_sexto_orden(0, 0, "R"))
    assert r.ok
    assert 1.0 / (r.valores["lambda_m"] * 100.0) == pytest.approx(723.331221, abs=0.05)


def test_cao_procedencia_residuos():
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert "VBATHY" in dx.PROCEDENCIA_CAO_EXOMOL["fuente"]
    assert dx.PROCEDENCIA_CAO_EXOMOL["residuo_max_cm1_dominio"] == pytest.approx(0.19261861863742524, rel=1e-9)
    assert dx.CAO_CRUDOS_CM1["A1"] == pytest.approx(732.0852, abs=0.01)


def test_heh_cuarto_desde_exomol():
    # Niveles ligados transcritos ADJSAAM (4He1H+), dominio v<=1/J<=6:
    # (1,1)=2972.586816, (0,1)=67.054763 cm-1. R(0) contra E(1,1).
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.nivel_heh_cm1(1, 1) == pytest.approx(2972.586816, abs=0.02)
    assert dx.nivel_heh_cm1(0, 1) == pytest.approx(67.054763, abs=0.005)
    r = _calc("niveles_moleculares_cuarto_orden", dx.entrada_heh_cuarto_orden(0, 0, "R"))
    assert r.ok
    assert 1.0 / (r.valores["lambda_m"] * 100.0) == pytest.approx(2972.586816, abs=0.02)


def test_heh_dominio_declarado():
    # Cation molecular 4He1H+; dominio minimo v<=1/J<=6 (fuera de el la
    # expansion falla: 187.13 cm-1 medidos en v<=4/J<=20).
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.PROCEDENCIA_HEH_EXOMOL["residuo_max_cm1_dominio_v1_J6"] == pytest.approx(0.30467060347928054, rel=1e-9)
    assert "v<=1" in dx.PROCEDENCIA_HEH_EXOMOL["dominio"]
    assert "cation" in dx.PROCEDENCIA_HEH_EXOMOL["isotopologo"]
    assert dx.HEH_CRUDOS_CM1["A1"] == pytest.approx(3218.9193, abs=0.01)


def test_heh3_cuarto_desde_exomol():
    # Niveles ligados transcritos ADJSAAM (3He1H+), dominio v<=1/J<=6:
    # (1,1)=3060.469917, (0,1)=71.369657 cm-1. R(0) contra E(1,1).
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.nivel_heh3_cm1(1, 1) == pytest.approx(3060.469917, abs=0.02)
    assert dx.nivel_heh3_cm1(0, 1) == pytest.approx(71.369657, abs=0.005)
    r = _calc("niveles_moleculares_cuarto_orden", dx.entrada_heh3_cuarto_orden(0, 0, "R"))
    assert r.ok
    assert 1.0 / (r.valores["lambda_m"] * 100.0) == pytest.approx(3060.469917, abs=0.02)


def test_heh3_dominio_declarado():
    # Isotopologo 3He1H+ (distinto del 4He1H+ de la seccion 9.215);
    # dominio minimo v<=1/J<=6 (225.53 cm-1 medidos en v<=4/J<=20).
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.PROCEDENCIA_HEH3_EXOMOL["residuo_max_cm1_dominio_v1_J6"] == pytest.approx(0.3512569801223435, rel=1e-9)
    assert "v<=1" in dx.PROCEDENCIA_HEH3_EXOMOL["dominio"]
    assert "3He1H+" in dx.PROCEDENCIA_HEH3_EXOMOL["isotopologo"]
    assert dx.HEH3_CRUDOS_CM1["A1"] == pytest.approx(3323.2893, abs=0.01)


def test_hehd_cuarto_desde_exomol():
    # Niveles ligados transcritos ADJSAAM (4He2H+, HeD+), dominio v<=2/J<=6:
    # (1,1)=2348.667146, (0,1)=40.677227, (2,2)=4543.425257 cm-1. R(0) vs E(1,1).
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.nivel_hehd_cm1(1, 1) == pytest.approx(2348.667146, abs=0.02)
    assert dx.nivel_hehd_cm1(0, 1) == pytest.approx(40.677227, abs=0.005)
    assert dx.nivel_hehd_cm1(2, 2) == pytest.approx(4543.425257, abs=0.02)
    r = _calc("niveles_moleculares_cuarto_orden", dx.entrada_hehd_cuarto_orden(0, 0, "R"))
    assert r.ok
    assert 1.0 / (r.valores["lambda_m"] * 100.0) == pytest.approx(2348.667146, abs=0.02)


def test_hehd_dominio_declarado():
    # Isotopologo deuterado 4He2H+ (del 4He1H+ de la seccion 9.215);
    # dominio v<=2/J<=6 (17.13 cm-1 medidos en v<=4/J<=20).
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.PROCEDENCIA_HEHD_EXOMOL["residuo_max_cm1_dominio_v2_J6"] == pytest.approx(0.19984318319131944, rel=1e-9)
    assert "v<=2" in dx.PROCEDENCIA_HEHD_EXOMOL["dominio"]
    assert "4He2H+" in dx.PROCEDENCIA_HEHD_EXOMOL["isotopologo"]
    assert dx.HEHD_CRUDOS_CM1["A1"] == pytest.approx(2495.5818, abs=0.01)


def test_hdp_cuarto_desde_exomol():
    # Niveles ligados transcritos ADJSAAM (1H2H+, HD+), dominio v<=1/J<=6:
    # (1,1)=1954.837664, (0,1)=43.862874 cm-1. R(0) contra E(1,1).
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.nivel_hdp_cm1(1, 1) == pytest.approx(1954.837664, abs=0.02)
    assert dx.nivel_hdp_cm1(0, 1) == pytest.approx(43.862874, abs=0.005)
    r = _calc("niveles_moleculares_cuarto_orden", dx.entrada_hdp_cuarto_orden(0, 0, "R"))
    assert r.ok
    assert 1.0 / (r.valores["lambda_m"] * 100.0) == pytest.approx(1954.837664, abs=0.02)


def test_hdp_dominio_declarado():
    # Cation molecular 1H2H+; dominio minimo v<=1/J<=6 (112.01 cm-1
    # medidos en v<=4/J<=20, solo niveles b).
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.PROCEDENCIA_HDP_EXOMOL["residuo_max_cm1_dominio_v1_J6"] == pytest.approx(0.34458521964461397, rel=1e-9)
    assert "v<=1" in dx.PROCEDENCIA_HDP_EXOMOL["dominio"]
    assert "1H2H+" in dx.PROCEDENCIA_HDP_EXOMOL["isotopologo"]
    assert dx.HDP_CRUDOS_CM1["A1"] == pytest.approx(2012.216, abs=0.01)


def test_he3d_cuarto_desde_exomol():
    # Niveles ligados transcritos ADJSAAM (3He2H+), dominio v<=2/J<=6:
    # (1,1)=2465.581051, (0,1)=45.055511, (2,2)=4759.730896 cm-1. R(0) vs E(1,1).
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.nivel_he3d_cm1(1, 1) == pytest.approx(2465.581051, abs=0.02)
    assert dx.nivel_he3d_cm1(0, 1) == pytest.approx(45.055511, abs=0.005)
    assert dx.nivel_he3d_cm1(2, 2) == pytest.approx(4759.730896, abs=0.02)
    r = _calc("niveles_moleculares_cuarto_orden", dx.entrada_he3d_cuarto_orden(0, 0, "R"))
    assert r.ok
    assert 1.0 / (r.valores["lambda_m"] * 100.0) == pytest.approx(2465.581051, abs=0.02)


def test_he3d_dominio_declarado():
    # Cation molecular 3He2H+; dominio v<=2/J<=6 (33.73 cm-1 medidos
    # en v<=4/J<=20, solo niveles b).
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.PROCEDENCIA_HE3D_EXOMOL["residuo_max_cm1_dominio_v2_J6"] == pytest.approx(0.2570700571521911, rel=1e-9)
    assert "v<=2" in dx.PROCEDENCIA_HE3D_EXOMOL["dominio"]
    assert "3He2H+" in dx.PROCEDENCIA_HE3D_EXOMOL["isotopologo"]
    assert dx.HE3D_CRUDOS_CM1["A1"] == pytest.approx(2628.7713, abs=0.01)


def test_c2_13_cuarto_desde_exomol():
    # Niveles transcritos 8states (13C2), dominio v<=2/J<=10:
    # (1,1)=1759.938404, (0,1)=3.343343, (2,2)=3497.036542 cm-1. R(0) vs E(1,1).
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.nivel_c2_13_cm1(1, 1) == pytest.approx(1759.938404, abs=0.02)
    assert dx.nivel_c2_13_cm1(0, 1) == pytest.approx(3.343343, abs=0.005)
    assert dx.nivel_c2_13_cm1(2, 2) == pytest.approx(3497.036542, abs=0.02)
    r = _calc("niveles_moleculares_cuarto_orden", dx.entrada_c2_13_cuarto_orden(0, 0, "R"))
    assert r.ok
    assert 1.0 / (r.valores["lambda_m"] * 100.0) == pytest.approx(1759.938404, abs=0.02)


def test_c2_13_dominio_declarado():
    # Isotopologo 13C2 del C2 de la seccion 9.200; dominio bajo declarado
    # v<=2/J<=10 (9.92 cm-1 medidos con el ajuste estandar).
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.PROCEDENCIA_C2_13_EXOMOL["residuo_max_cm1_dominio_v2_J10"] == pytest.approx(0.1521545702264291, rel=1e-9)
    assert "v<=2" in dx.PROCEDENCIA_C2_13_EXOMOL["dominio"]
    assert "13C2" in dx.PROCEDENCIA_C2_13_EXOMOL["isotopologo"]
    assert dx.C2_13_CRUDOS_CM1["A1"] == pytest.approx(1782.0441, abs=0.01)


def test_kcl41_cuarto_desde_exomol():
    # Niveles transcritos Barton (41K35Cl): (1,1)=274.560981,
    # (0,1)=0.250557, (2,2)=547.051878 cm-1. R(0) contra E(1,1).
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.nivel_kcl41_cm1(1, 1) == pytest.approx(274.560981, abs=0.02)
    assert dx.nivel_kcl41_cm1(0, 1) == pytest.approx(0.250557, abs=0.005)
    assert dx.nivel_kcl41_cm1(2, 2) == pytest.approx(547.051878, abs=0.02)
    r = _calc("niveles_moleculares_cuarto_orden", dx.entrada_kcl41_cuarto_orden(0, 0, "R"))
    assert r.ok
    assert 1.0 / (r.valores["lambda_m"] * 100.0) == pytest.approx(274.560981, abs=0.02)


def test_kcl41_sexto_desde_exomol():
    # Mismo ajuste a sexto orden: spot (2,2) y R(0) contra el nivel Barton.
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.nivel_kcl41_sexto_cm1(2, 2) == pytest.approx(547.051878, abs=0.02)
    assert dx.PROCEDENCIA_KCL41_SEXTO["residuo_max_cm1_dominio"] == pytest.approx(0.03300564708888487, rel=1e-9)
    r = _calc("niveles_moleculares_sexto_orden", dx.entrada_kcl41_sexto_orden(0, 0, "R"))
    assert r.ok
    assert 1.0 / (r.valores["lambda_m"] * 100.0) == pytest.approx(274.560981, abs=0.02)


def test_kcl41_procedencia_residuos():
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert "Barton" in dx.PROCEDENCIA_KCL41_EXOMOL["fuente"]
    assert "41K35Cl" in dx.PROCEDENCIA_KCL41_EXOMOL["isotopologo"]
    assert dx.PROCEDENCIA_KCL41_EXOMOL["residuo_max_cm1_dominio"] == pytest.approx(0.033011639673532045, rel=1e-9)
    assert dx.KCL41_CRUDOS_CM1["A1"] == pytest.approx(276.6448, abs=0.01)


def test_nacl37_cuarto_desde_exomol():
    # Niveles transcritos Barton (23Na37Cl): (1,1)=357.42808,
    # (0,1)=0.425207, (2,2)=711.844749 cm-1. R(0) contra E(1,1).
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.nivel_nacl37_cm1(1, 1) == pytest.approx(357.42808, abs=0.02)
    assert dx.nivel_nacl37_cm1(0, 1) == pytest.approx(0.425207, abs=0.005)
    assert dx.nivel_nacl37_cm1(2, 2) == pytest.approx(711.844749, abs=0.02)
    r = _calc("niveles_moleculares_cuarto_orden", dx.entrada_nacl37_cuarto_orden(0, 0, "R"))
    assert r.ok
    assert 1.0 / (r.valores["lambda_m"] * 100.0) == pytest.approx(357.42808, abs=0.02)


def test_nacl37_sexto_desde_exomol():
    # Mismo ajuste a sexto orden: spot (2,2) y R(0) contra el nivel Barton.
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.nivel_nacl37_sexto_cm1(2, 2) == pytest.approx(711.844749, abs=0.02)
    assert dx.PROCEDENCIA_NACL37_SEXTO["residuo_max_cm1_dominio"] == pytest.approx(0.10539355747596346, rel=1e-9)
    r = _calc("niveles_moleculares_sexto_orden", dx.entrada_nacl37_sexto_orden(0, 0, "R"))
    assert r.ok
    assert 1.0 / (r.valores["lambda_m"] * 100.0) == pytest.approx(357.42808, abs=0.02)


def test_nacl37_procedencia_residuos():
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert "Barton" in dx.PROCEDENCIA_NACL37_EXOMOL["fuente"]
    assert "23Na37Cl" in dx.PROCEDENCIA_NACL37_EXOMOL["isotopologo"]
    assert dx.PROCEDENCIA_NACL37_EXOMOL["residuo_max_cm1_dominio"] == pytest.approx(0.10540036240263362, rel=1e-9)
    assert dx.NACL37_CRUDOS_CM1["A1"] == pytest.approx(360.46284582435914, rel=1e-12)


def test_kcl37_cuarto_desde_exomol():
    # Niveles transcritos Barton (39K37Cl): (1,1)=273.806909,
    # (0,1)=0.249175, (2,2)=545.555117 cm-1. R(0) contra E(1,1).
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.nivel_kcl37_cm1(1, 1) == pytest.approx(273.806909, abs=0.02)
    assert dx.nivel_kcl37_cm1(0, 1) == pytest.approx(0.249175, abs=0.005)
    assert dx.nivel_kcl37_cm1(2, 2) == pytest.approx(545.555117, abs=0.02)
    r = _calc("niveles_moleculares_cuarto_orden", dx.entrada_kcl37_cuarto_orden(0, 0, "R"))
    assert r.ok
    assert 1.0 / (r.valores["lambda_m"] * 100.0) == pytest.approx(273.806909, abs=0.02)


def test_kcl37_sexto_desde_exomol():
    # Mismo ajuste a sexto orden: spot (2,2) y R(0) contra el nivel Barton.
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.nivel_kcl37_sexto_cm1(2, 2) == pytest.approx(545.555117, abs=0.02)
    assert dx.PROCEDENCIA_KCL37_SEXTO["residuo_max_cm1_dominio"] == pytest.approx(0.03264857669819321, rel=1e-9)
    r = _calc("niveles_moleculares_sexto_orden", dx.entrada_kcl37_sexto_orden(0, 0, "R"))
    assert r.ok
    assert 1.0 / (r.valores["lambda_m"] * 100.0) == pytest.approx(273.806909, abs=0.02)


def test_kcl37_procedencia_residuos():
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert "Barton" in dx.PROCEDENCIA_KCL37_EXOMOL["fuente"]
    assert "39K37Cl" in dx.PROCEDENCIA_KCL37_EXOMOL["isotopologo"]
    assert dx.PROCEDENCIA_KCL37_EXOMOL["residuo_max_cm1_dominio"] == pytest.approx(0.03264977677326897, rel=1e-9)
    assert dx.KCL37_CRUDOS_CM1["A1"] == pytest.approx(275.8793, abs=0.01)


def test_kcl4137_cuarto_desde_exomol():
    # Niveles transcritos Barton (41K37Cl): (1,1)=270.560524,
    # (0,1)=0.243266, (2,2)=539.110985 cm-1. R(0) contra E(1,1).
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.nivel_kcl4137_cm1(1, 1) == pytest.approx(270.560524, abs=0.02)
    assert dx.nivel_kcl4137_cm1(0, 1) == pytest.approx(0.243266, abs=0.005)
    assert dx.nivel_kcl4137_cm1(2, 2) == pytest.approx(539.110985, abs=0.02)
    r = _calc("niveles_moleculares_cuarto_orden", dx.entrada_kcl4137_cuarto_orden(0, 0, "R"))
    assert r.ok
    assert 1.0 / (r.valores["lambda_m"] * 100.0) == pytest.approx(270.560524, abs=0.02)


def test_kcl4137_sexto_desde_exomol():
    # Mismo ajuste a sexto orden: spot (2,2) y R(0) contra el nivel Barton.
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.nivel_kcl4137_sexto_cm1(2, 2) == pytest.approx(539.110985, abs=0.02)
    assert dx.PROCEDENCIA_KCL4137_SEXTO["residuo_max_cm1_dominio"] == pytest.approx(0.03110973764296432, rel=1e-9)
    r = _calc("niveles_moleculares_sexto_orden", dx.entrada_kcl4137_sexto_orden(0, 0, "R"))
    assert r.ok
    assert 1.0 / (r.valores["lambda_m"] * 100.0) == pytest.approx(270.560524, abs=0.02)


def test_kcl4137_procedencia_residuos():
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert "Barton" in dx.PROCEDENCIA_KCL4137_EXOMOL["fuente"]
    assert "41K37Cl" in dx.PROCEDENCIA_KCL4137_EXOMOL["isotopologo"]
    assert dx.PROCEDENCIA_KCL4137_EXOMOL["residuo_max_cm1_dominio"] == pytest.approx(0.03110945722391989, rel=1e-9)
    assert dx.KCL4137_CRUDOS_CM1["A1"] == pytest.approx(272.5838, abs=0.01)


def test_alh26_cuarto_desde_exomol():
    # Niveles transcritos AlHambra (26Al1H), dominio v<=1/J<=10:
    # (1,1)=1638.399396, (0,1)=12.617218 cm-1. R(0) contra E(1,1).
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.nivel_alh26_cm1(1, 1) == pytest.approx(1638.399396, abs=0.02)
    assert dx.nivel_alh26_cm1(0, 1) == pytest.approx(12.617218, abs=0.005)
    r = _calc("niveles_moleculares_cuarto_orden", dx.entrada_alh26_cuarto_orden(0, 0, "R"))
    assert r.ok
    assert 1.0 / (r.valores["lambda_m"] * 100.0) == pytest.approx(1638.399396, abs=0.02)


def test_alh26_dominio_declarado():
    # Isotopologo 26Al1H del AlH de la seccion 9.199; dominio bajo
    # v<=1/J<=10 (v>=2 perturbado; 5221.81 cm-1 medidos con el estandar).
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.PROCEDENCIA_ALH26_EXOMOL["residuo_max_cm1_dominio_v1_J10"] == pytest.approx(0.03798129161873476, rel=1e-9)
    assert "v<=1" in dx.PROCEDENCIA_ALH26_EXOMOL["dominio"]
    assert "26Al1H" in dx.PROCEDENCIA_ALH26_EXOMOL["isotopologo"]
    assert dx.ALH26_CRUDOS_CM1["A1"] == pytest.approx(1683.5301, abs=0.01)


def test_ald_cuarto_desde_exomol():
    # Niveles transcritos AlHambra (27Al2H, AlD), dominio v<=2/J<=10:
    # (1,1)=1188.370789, (0,1)=6.566756, (2,2)=2353.452055 cm-1. R(0) vs E(1,1).
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.nivel_ald_cm1(1, 1) == pytest.approx(1188.370789, abs=0.02)
    assert dx.nivel_ald_cm1(0, 1) == pytest.approx(6.566756, abs=0.005)
    assert dx.nivel_ald_cm1(2, 2) == pytest.approx(2353.452055, abs=0.02)
    r = _calc("niveles_moleculares_cuarto_orden", dx.entrada_ald_cuarto_orden(0, 0, "R"))
    assert r.ok
    assert 1.0 / (r.valores["lambda_m"] * 100.0) == pytest.approx(1188.370789, abs=0.02)


def test_ald_dominio_declarado():
    # Isotopologo deuterado 27Al2H del AlH de la seccion 9.199; dominio
    # v<=2/J<=10 (1521.64 cm-1 medidos con el ajuste estandar).
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.PROCEDENCIA_ALD_EXOMOL["residuo_max_cm1_dominio_v2_J10"] == pytest.approx(0.035504843917351536, rel=1e-9)
    assert "v<=2" in dx.PROCEDENCIA_ALD_EXOMOL["dominio"]
    assert "27Al2H" in dx.PROCEDENCIA_ALD_EXOMOL["isotopologo"]
    assert dx.ALD_CRUDOS_CM1["A1"] == pytest.approx(1211.7639, abs=0.01)


def test_hcl_cuarto_desde_iao():
    # Niveles relativos transcritos del Anexo 4 de Velichko-Mikhailenko
    # 2018 (H35Cl, Tvj-T00), dominio v<=2/J<=10: (1,1)=2906.2463097,
    # (0,1)=20.8782861, (2,2)=5726.9713099 cm-1. R(0) contra E(1,1).
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.nivel_hcl_cm1(1, 1) == pytest.approx(2906.2463097, abs=0.02)
    assert dx.nivel_hcl_cm1(0, 1) == pytest.approx(20.8782861, abs=0.005)
    assert dx.nivel_hcl_cm1(2, 2) == pytest.approx(5726.9713099, abs=0.02)
    r = _calc("niveles_moleculares_cuarto_orden", dx.entrada_hcl_cuarto_orden(0, 0, "R"))
    assert r.ok
    assert 1.0 / (r.valores["lambda_m"] * 100.0) == pytest.approx(2906.2463097, abs=0.02)


def test_hcl_dominio_declarado():
    # Fuente IAO (Velichko-Mikhailenko 2018, Anexos 1/4), no ExoMol.
    # Dominio v<=2/J<=10 (26.7 cm-1 medidos en v<=8/J<=40).
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.PROCEDENCIA_HCL_IAO["residuo_max_cm1_dominio_v2_J10"] == pytest.approx(0.11866857060431357, rel=1e-9)
    assert "v<=2" in dx.PROCEDENCIA_HCL_IAO["dominio"]
    assert "H35Cl" in dx.PROCEDENCIA_HCL_IAO["isotopologo"]
    assert dx.HCL_CRUDOS_CM1["A1"] == pytest.approx(2990.8945, abs=0.01)


def test_hcl37_cuarto_desde_iao():
    # Niveles relativos transcritos del Anexo 4 (H37Cl, Tvj-T00), dominio
    # v<=2/J<=10: (1,1)=2904.1103164, (0,1)=20.8469254,
    # (2,2)=5722.8298307 cm-1. R(0) contra E(1,1).
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.nivel_hcl37_cm1(1, 1) == pytest.approx(2904.1103164, abs=0.02)
    assert dx.nivel_hcl37_cm1(0, 1) == pytest.approx(20.8469254, abs=0.005)
    assert dx.nivel_hcl37_cm1(2, 2) == pytest.approx(5722.8298307, abs=0.02)
    r = _calc("niveles_moleculares_cuarto_orden", dx.entrada_hcl37_cuarto_orden(0, 0, "R"))
    assert r.ok
    assert 1.0 / (r.valores["lambda_m"] * 100.0) == pytest.approx(2904.1103164, abs=0.02)


def test_hcl37_dominio_declarado():
    # Isotopologo H37Cl del HCl de la seccion 9.233 (misma fuente IAO);
    # dominio v<=2/J<=10 (26.65 cm-1 medidos en v<=8/J<=40).
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.PROCEDENCIA_HCL37_IAO["residuo_max_cm1_dominio_v2_J10"] == pytest.approx(0.11827806829660403, rel=1e-9)
    assert "v<=2" in dx.PROCEDENCIA_HCL37_IAO["dominio"]
    assert "H37Cl" in dx.PROCEDENCIA_HCL37_IAO["isotopologo"]
    assert dx.HCL37_CRUDOS_CM1["A1"] == pytest.approx(2988.6301, abs=0.01)


def test_dcl_cuarto_desde_iao():
    # Niveles relativos transcritos del Anexo 4 (D35Cl, Tvj-T00), dominio
    # v<=2/J<=10: (1,1)=2101.6178701, (0,1)=10.7839841,
    # (2,2)=4159.434444 cm-1. R(0) contra E(1,1).
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.nivel_dcl_cm1(1, 1) == pytest.approx(2101.6178701, abs=0.02)
    assert dx.nivel_dcl_cm1(0, 1) == pytest.approx(10.7839841, abs=0.005)
    assert dx.nivel_dcl_cm1(2, 2) == pytest.approx(4159.434444, abs=0.02)
    r = _calc("niveles_moleculares_cuarto_orden", dx.entrada_dcl_cuarto_orden(0, 0, "R"))
    assert r.ok
    assert 1.0 / (r.valores["lambda_m"] * 100.0) == pytest.approx(2101.6178701, abs=0.02)


def test_dcl_dominio_declarado():
    # Isotopologo D35Cl del HCl de la seccion 9.233 (misma fuente IAO);
    # dominio v<=2/J<=10 (7.89 cm-1 medidos en v<=8/J<=40).
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.PROCEDENCIA_DCL_IAO["residuo_max_cm1_dominio_v2_J10"] == pytest.approx(0.0278520472411401, rel=1e-9)
    assert "v<=2" in dx.PROCEDENCIA_DCL_IAO["dominio"]
    assert "D35Cl" in dx.PROCEDENCIA_DCL_IAO["isotopologo"]
    assert dx.DCL_CRUDOS_CM1["A1"] == pytest.approx(2145.1185, abs=0.01)


def test_dcl37_cuarto_desde_iao():
    # Niveles relativos transcritos del Anexo 4 (D37Cl, Tvj-T00), dominio
    # v<=2/J<=10: (1,1)=2098.5878397, (0,1)=10.7524244,
    # (2,2)=4153.503944 cm-1. R(0) contra E(1,1).
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.nivel_dcl37_cm1(1, 1) == pytest.approx(2098.5878397, abs=0.02)
    assert dx.nivel_dcl37_cm1(0, 1) == pytest.approx(10.7524244, abs=0.005)
    assert dx.nivel_dcl37_cm1(2, 2) == pytest.approx(4153.503944, abs=0.02)
    r = _calc("niveles_moleculares_cuarto_orden", dx.entrada_dcl37_cuarto_orden(0, 0, "R"))
    assert r.ok
    assert 1.0 / (r.valores["lambda_m"] * 100.0) == pytest.approx(2098.5878397, abs=0.02)


def test_dcl37_dominio_declarado():
    # Isotopologo D37Cl del HCl (misma fuente IAO); dominio declarado
    # v<=2/J<=10 (7.87 cm-1 medidos en v<=8/J<=40).
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.PROCEDENCIA_DCL37_IAO["residuo_max_cm1_dominio_v2_J10"] == pytest.approx(0.02767416831193259, rel=1e-9)
    assert "v<=2" in dx.PROCEDENCIA_DCL37_IAO["dominio"]
    assert "D37Cl" in dx.PROCEDENCIA_DCL37_IAO["isotopologo"]
    assert dx.DCL37_CRUDOS_CM1["A1"] == pytest.approx(2141.9603, abs=0.01)


def test_tcl_cuarto_desde_iao():
    # Niveles relativos transcritos del Anexo 4 (T35Cl, Tvj-T00), dominio
    # v<=2/J<=10: (1,1)=1746.7366856, (0,1)=7.409924,
    # (2,2)=3463.4830117 cm-1. R(0) contra E(1,1).
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.nivel_tcl_cm1(1, 1) == pytest.approx(1746.7366856, abs=0.02)
    assert dx.nivel_tcl_cm1(0, 1) == pytest.approx(7.409924, abs=0.005)
    assert dx.nivel_tcl_cm1(2, 2) == pytest.approx(3463.4830117, abs=0.02)
    r = _calc("niveles_moleculares_cuarto_orden", dx.entrada_tcl_cuarto_orden(0, 0, "R"))
    assert r.ok
    assert 1.0 / (r.valores["lambda_m"] * 100.0) == pytest.approx(1746.7366856, abs=0.02)


def test_tcl_dominio_declarado():
    # Isotopologo T35Cl del HCl (misma fuente IAO); dominio declarado
    # v<=2/J<=10 (4.64 cm-1 medidos en v<=8/J<=40).
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.PROCEDENCIA_TCL_IAO["residuo_max_cm1_dominio_v2_J10"] == pytest.approx(0.012550028342957376, rel=1e-9)
    assert "v<=2" in dx.PROCEDENCIA_TCL_IAO["dominio"]
    assert "T35Cl" in dx.PROCEDENCIA_TCL_IAO["isotopologo"]
    assert dx.TCL_CRUDOS_CM1["A1"] == pytest.approx(1776.5612, abs=0.01)


def test_tcl37_cuarto_desde_iao():
    # Niveles relativos transcritos del Anexo 4 (T37Cl, Tvj-T00), dominio
    # v<=2/J<=10: (1,1)=1743.0501326, (0,1)=7.3782777,
    # (2,2)=3456.2390953 cm-1. R(0) contra E(1,1).
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.nivel_tcl37_cm1(1, 1) == pytest.approx(1743.0501326, abs=0.02)
    assert dx.nivel_tcl37_cm1(0, 1) == pytest.approx(7.3782777, abs=0.005)
    assert dx.nivel_tcl37_cm1(2, 2) == pytest.approx(3456.2390953, abs=0.02)
    r = _calc("niveles_moleculares_cuarto_orden", dx.entrada_tcl37_cuarto_orden(0, 0, "R"))
    assert r.ok
    assert 1.0 / (r.valores["lambda_m"] * 100.0) == pytest.approx(1743.0501326, abs=0.02)


def test_tcl37_dominio_declarado():
    # Isotopologo T37Cl del HCl (misma fuente IAO); dominio declarado
    # v<=2/J<=10 (4.61 cm-1 medidos en v<=8/J<=40).
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.PROCEDENCIA_TCL37_IAO["residuo_max_cm1_dominio_v2_J10"] == pytest.approx(0.012447729913674266, rel=1e-9)
    assert "v<=2" in dx.PROCEDENCIA_TCL37_IAO["dominio"]
    assert "T37Cl" in dx.PROCEDENCIA_TCL37_IAO["isotopologo"]
    assert dx.TCL37_CRUDOS_CM1["A1"] == pytest.approx(1772.7466, abs=0.01)


def test_hcl_completo_desde_iao():
    # Op Dunham completo con los 44 Ylj transcritos del Anexo 1 (H35Cl).
    # R(0): E(1,1)-E(0,0) del Anexo 4 = 2906.2463097 cm-1.
    # P(1): E(2,0)-E(1,1) del Anexo 4 = 2761.7359441 cm-1.
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    r = _calc("niveles_moleculares_dunham_completo", dx.entrada_hcl_completo(0, 0, "R"))
    assert r.ok
    assert 1.0 / (r.valores["lambda_m"] * 100.0) == pytest.approx(2906.2463097, abs=0.001)
    rp = _calc("niveles_moleculares_dunham_completo", dx.entrada_hcl_completo(1, 1, "P"))
    assert rp.ok
    assert 1.0 / (rp.valores["lambda_m"] * 100.0) == pytest.approx(2761.7359441, abs=0.001)


def test_hcl_completo_procedencia():
    # Validacion cruzada medida: suma Dunham completa vs Anexo 4.
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.PROCEDENCIA_HCL_COMPLETO_IAO["residuo_max_cm1_vs_anexo4"] == pytest.approx(9.471114026382565e-08, rel=1e-9)
    assert dx.HCL_Y_COMPLETO_CM1["Y10"] == pytest.approx(2990.89447642, rel=1e-12)
    assert dx.HCL_Y_COMPLETO_CM1["Y01"] == pytest.approx(10.5932882573, rel=1e-12)


def test_hcl37_completo_desde_iao():
    # Op Dunham completo con los 44 Ylj transcritos del Anexo 1 (H37Cl).
    # R(0) contra E(1,1)-E(0,0) del Anexo 4 = 2904.1103164 cm-1.
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    r = _calc("niveles_moleculares_dunham_completo", dx.entrada_hcl37_completo(0, 0, "R"))
    assert r.ok
    assert 1.0 / (r.valores["lambda_m"] * 100.0) == pytest.approx(2904.1103164, abs=0.001)


def test_hcl37_completo_procedencia():
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.PROCEDENCIA_HCL37_COMPLETO_IAO["residuo_max_cm1_vs_anexo4"] == pytest.approx(8.611823432147503e-08, rel=1e-9)
    assert dx.HCL37_Y_COMPLETO_CM1["Y10"] == pytest.approx(2988.63011677, rel=1e-12)
    assert dx.HCL37_Y_COMPLETO_CM1["Y01"] > 0


def test_dcl_completo_desde_iao():
    # Op Dunham completo con los 44 Ylj transcritos del Anexo 1 (D35Cl).
    # R(0) contra E(1,1)-E(0,0) del Anexo 4 = 2101.6178701 cm-1.
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    r = _calc("niveles_moleculares_dunham_completo", dx.entrada_dcl_completo(0, 0, "R"))
    assert r.ok
    assert 1.0 / (r.valores["lambda_m"] * 100.0) == pytest.approx(2101.6178701, abs=0.001)


def test_dcl_completo_procedencia():
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.PROCEDENCIA_DCL_COMPLETO_IAO["residuo_max_cm1_vs_anexo4"] == pytest.approx(8.669667295180261e-08, rel=1e-9)
    assert dx.DCL_Y_COMPLETO_CM1["Y10"] == pytest.approx(2145.1185335, rel=1e-12)
    assert dx.DCL_Y_COMPLETO_CM1["Y01"] > 0


def test_dcl37_completo_desde_iao():
    # Op Dunham completo con los 44 Ylj transcritos del Anexo 1 (D37Cl).
    # R(0) contra E(1,1)-E(0,0) del Anexo 4 = 2098.5878397 cm-1.
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    r = _calc("niveles_moleculares_dunham_completo", dx.entrada_dcl37_completo(0, 0, "R"))
    assert r.ok
    assert 1.0 / (r.valores["lambda_m"] * 100.0) == pytest.approx(2098.5878397, abs=0.001)


def test_dcl37_completo_procedencia():
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.PROCEDENCIA_DCL37_COMPLETO_IAO["residuo_max_cm1_vs_anexo4"] == pytest.approx(5.7247234508395195e-08, rel=1e-9)
    assert dx.DCL37_Y_COMPLETO_CM1["Y10"] == pytest.approx(2141.96034231, rel=1e-12)
    assert dx.DCL37_Y_COMPLETO_CM1["Y01"] > 0


def test_tcl_completo_desde_iao():
    # Op Dunham completo con los 44 Ylj transcritos del Anexo 1 (T35Cl).
    # R(0) contra E(1,1)-E(0,0) del Anexo 4 = 1746.7366856 cm-1.
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    r = _calc("niveles_moleculares_dunham_completo", dx.entrada_tcl_completo(0, 0, "R"))
    assert r.ok
    assert 1.0 / (r.valores["lambda_m"] * 100.0) == pytest.approx(1746.7366856, abs=0.001)


def test_tcl_completo_procedencia():
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.PROCEDENCIA_TCL_COMPLETO_IAO["residuo_max_cm1_vs_anexo4"] == pytest.approx(8.443748811259866e-08, rel=1e-9)
    assert dx.TCL_Y_COMPLETO_CM1["Y10"] == pytest.approx(1776.56120127, rel=1e-12)
    assert dx.TCL_Y_COMPLETO_CM1["Y01"] > 0


def test_tcl37_completo_desde_iao():
    # Op Dunham completo con los 44 Ylj transcritos del Anexo 1 (T37Cl).
    # R(0) contra E(1,1)-E(0,0) del Anexo 4 = 1743.0501326 cm-1.
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    r = _calc("niveles_moleculares_dunham_completo", dx.entrada_tcl37_completo(0, 0, "R"))
    assert r.ok
    assert 1.0 / (r.valores["lambda_m"] * 100.0) == pytest.approx(1743.0501326, abs=0.001)


def test_tcl37_completo_procedencia():
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.PROCEDENCIA_TCL37_COMPLETO_IAO["residuo_max_cm1_vs_anexo4"] == pytest.approx(5.496985977515578e-08, rel=1e-9)
    assert dx.TCL37_Y_COMPLETO_CM1["Y10"] == pytest.approx(1772.74657336, rel=1e-12)
    assert dx.TCL37_Y_COMPLETO_CM1["Y01"] > 0


def test_n2_cuarto_desde_exomol():
    # Niveles X transcritos TRINITY (14N2), dominio v<=4/J<=20:
    # (1,1)=2333.855986, (0,1)=3.979161, (0,2)=11.937345 cm-1. R(0) vs E(1,1).
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.nivel_n2_cm1(1, 1) == pytest.approx(2333.855986, abs=0.02)
    assert dx.nivel_n2_cm1(0, 1) == pytest.approx(3.979161, abs=0.005)
    assert dx.nivel_n2_cm1(0, 2) == pytest.approx(11.937345, abs=0.005)
    r = _calc("niveles_moleculares_cuarto_orden", dx.entrada_n2_cuarto_orden(0, 0, "R"))
    assert r.ok
    assert 1.0 / (r.valores["lambda_m"] * 100.0) == pytest.approx(2333.855986, abs=0.02)


def test_n2_dominio_declarado():
    # Fuente TRINITY provisional (manuscript under review, declarado);
    # homonuclear sin filtro de espin nuclear en el fichero.
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.PROCEDENCIA_N2_EXOMOL["residuo_max_cm1_dominio_v4_J20"] == pytest.approx(0.02668203153189097, rel=1e-9)
    assert "v<=4" in dx.PROCEDENCIA_N2_EXOMOL["dominio"]
    assert "TRINITY" in dx.PROCEDENCIA_N2_EXOMOL["fuente"]
    assert dx.N2_CRUDOS_CM1["A1"] == pytest.approx(2358.5297, abs=0.01)


def test_n2_15_cuarto_desde_exomol():
    # Niveles X transcritos TRINITY (15N2), dominio v<=4/J<=20:
    # (1,1)=2255.762436, (0,1)=3.715192, (0,2)=11.145455 cm-1. R(0) contra E(1,1).
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.nivel_n2_15_cm1(1, 1) == pytest.approx(2255.762436, abs=0.02)
    assert dx.nivel_n2_15_cm1(0, 1) == pytest.approx(3.715192, abs=0.005)
    assert dx.nivel_n2_15_cm1(0, 2) == pytest.approx(11.145455, abs=0.005)
    r = _calc("niveles_moleculares_cuarto_orden", dx.entrada_n2_15_cuarto_orden(0, 0, "R"))
    assert r.ok
    assert 1.0 / (r.valores["lambda_m"] * 100.0) == pytest.approx(2255.762436, abs=0.02)


def test_n2_15_dominio_declarado():
    # Fuente TRINITY provisional (declarado en la procedencia).
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.PROCEDENCIA_N2_15_EXOMOL["residuo_max_cm1_dominio_v4_J20"] == pytest.approx(0.023078194044501288, rel=1e-9)
    assert "v<=4" in dx.PROCEDENCIA_N2_15_EXOMOL["dominio"]
    assert "15N2" in dx.PROCEDENCIA_N2_15_EXOMOL["isotopologo"]
    assert dx.N2_15_CRUDOS_CM1["A1"] == pytest.approx(2278.7922, abs=0.01)


def test_n2_1415_cuarto_desde_exomol():
    # Niveles X transcritos TRINITY (14N-15N), dominio v<=4/J<=20:
    # (1,1)=2295.151902, (0,1)=3.847183, (0,2)=11.54142 cm-1. R(0) contra E(1,1).
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.nivel_n2_1415_cm1(1, 1) == pytest.approx(2295.151902, abs=0.02)
    assert dx.nivel_n2_1415_cm1(0, 1) == pytest.approx(3.847183, abs=0.005)
    assert dx.nivel_n2_1415_cm1(0, 2) == pytest.approx(11.54142, abs=0.005)
    r = _calc("niveles_moleculares_cuarto_orden", dx.entrada_n2_1415_cuarto_orden(0, 0, "R"))
    assert r.ok
    assert 1.0 / (r.valores["lambda_m"] * 100.0) == pytest.approx(2295.151902, abs=0.02)


def test_n2_1415_dominio_declarado():
    # Fuente TRINITY provisional (declarado en la procedencia).
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.PROCEDENCIA_N2_1415_EXOMOL["residuo_max_cm1_dominio_v4_J20"] == pytest.approx(0.024851128955560853, rel=1e-9)
    assert "v<=4" in dx.PROCEDENCIA_N2_1415_EXOMOL["dominio"]
    assert "14N-15N" in dx.PROCEDENCIA_N2_1415_EXOMOL["isotopologo"]
    assert dx.N2_1415_CRUDOS_CM1["A1"] == pytest.approx(2319.0036, abs=0.01)


def test_co_completo_desde_pastorek():
    # Op Dunham completo con los 31 Ylj transcritos de la Tabla 1 de
    # Pastorek et al. 2021 (JQSRT). R(0) contra E(1,1)=2147.0811 cm-1
    # transcrito de los estados Li2015 de ExoMol (validacion cruzada).
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    r = _calc("niveles_moleculares_dunham_completo", dx.entrada_co_completo(0, 0, "R"))
    assert r.ok
    assert 1.0 / (r.valores["lambda_m"] * 100.0) == pytest.approx(2147.0811, abs=0.01)


def test_co_completo_procedencia():
    # Transcripcion literal (sin ajuste); residuo medido contra Li2015
    # en v<=9/J<=40 y terminos no publicados suministrados como 0.0.
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.PROCEDENCIA_CO_PASTOREK["residuo_max_cm1_vs_li2015"] == pytest.approx(0.016876015404704958, rel=1e-9)
    assert dx.CO_Y_COMPLETO_CM1["Y10"] == pytest.approx(2169.81435058, rel=1e-12)
    assert len(dx.entrada_co_completo(0, 0, "R")) == 47


def test_hf_completo_desde_horiai():
    # Op Dunham completo con los 41 Yij transcritos de la Tabla 4 de
    # Horiai-Uehara 2011 (HF). R(0) contra E(1,1)=4000.989136 cm-1
    # transcrito de los estados Coxon-Hajig (validacion cruzada).
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    r = _calc("niveles_moleculares_dunham_completo", dx.entrada_hf_completo(0, 0, "R"))
    assert r.ok
    assert 1.0 / (r.valores["lambda_m"] * 100.0) == pytest.approx(4000.989136, abs=0.01)


def test_hf_completo_procedencia():
    # Transcripcion literal (sin ajuste); residuo medido contra
    # Coxon-Hajig en v<=4/J<=20 y terminos no publicados a 0.0.
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.PROCEDENCIA_HF_HORIAI["residuo_max_cm1_vs_coxon_v4_J20"] == pytest.approx(0.0012472907783376286, rel=1e-9)
    assert dx.HF_Y_COMPLETO_CM1["Y10"] == pytest.approx(4138.381218, rel=1e-12)
    assert len(dx.entrada_hf_completo(0, 0, "R")) == 47


def test_df_completo_desde_horiai():
    # Op Dunham completo con los 41 Yij transcritos de la Tabla 4 de
    # Horiai-Uehara 2011 (DF). R(0) contra E(1,1)-E(0,0) derivado de la
    # Tabla 5 del mismo articulo (G1-G0 mas terminos B1/D1/H1/L1).
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    r = _calc("niveles_moleculares_dunham_completo", dx.entrada_df_completo(0, 0, "R"))
    assert r.ok
    assert 1.0 / (r.valores["lambda_m"] * 100.0) == pytest.approx(2927.7875428650136, abs=0.01)


def test_df_completo_procedencia():
    # Desviacion G(1)-G(0) del modelo contra la Tabla 5 (misma fuente).
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.PROCEDENCIA_DF_HORIAI["desviacion_g1_g0_vs_tabla5_cm1"] == pytest.approx(1.7626871340326034e-06, rel=1e-9)
    assert dx.DF_Y_COMPLETO_CM1["Y10"] == pytest.approx(3000.081232, rel=1e-12)
    assert len(dx.entrada_df_completo(0, 0, "R")) == 47


def test_nacl_completo_desde_cabezas():
    # Op Dunham completo con los Yij convertidos (Watson) de la Tabla 5
    # de Cabezas et al. 2016. R(0) contra la linea observada 1-0 J=1-0
    # de la Tabla 12 del articulo: 361.5828 cm-1.
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    r = _calc("niveles_moleculares_dunham_completo", dx.entrada_nacl_completo(0, 0, "R"))
    assert r.ok
    assert 1.0 / (r.valores["lambda_m"] * 100.0) == pytest.approx(361.5828, abs=0.01)


def test_nacl_completo_procedencia():
    # Conversion Uij->Yij (Watson, articulo) sin ajuste propio; residuo
    # maximo contra las lineas calculadas de las Tablas 7/12 (medido).
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.PROCEDENCIA_NACL_CABEZAS["residuo_max_cm1_vs_lineas_cabezas"] == pytest.approx(0.0006745958118585804, rel=1e-9)
    assert dx.NACL_Y_COMPLETO_CM1["Y10"] == pytest.approx(364.68430671475016, rel=1e-12)
    assert len(dx.entrada_nacl_completo(0, 0, "R")) == 47


def test_lif_cuarto_desde_exomol():
    # Niveles X transcritos MoLLIST (7Li19F), dominio v<=4/J<=20:
    # (1,1)=896.97, (0,1)=2.67, (1,0)=894.34 cm-1. R(0) contra E(1,1).
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.nivel_lif_cm1(1, 1) == pytest.approx(896.97, abs=0.02)
    assert dx.nivel_lif_cm1(0, 1) == pytest.approx(2.67, abs=0.005)
    assert dx.nivel_lif_cm1(1, 0) == pytest.approx(894.34, abs=0.02)
    r = _calc("niveles_moleculares_cuarto_orden", dx.entrada_lif_cuarto_orden(0, 0, "R"))
    assert r.ok
    assert 1.0 / (r.valores["lambda_m"] * 100.0) == pytest.approx(896.97, abs=0.02)


def test_lif_dominio_declarado():
    # Dominio v<=4/J<=20 declarado: fuera de el, residuo medido
    # 24.37 cm-1 en v<=9/J<=40 (el ajuste no representa MoLLIST ahi).
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.PROCEDENCIA_LIF_EXOMOL["residuo_max_cm1_dominio_v4_J20"] == pytest.approx(0.1646311772478839, rel=1e-9)
    assert "v<=4" in dx.PROCEDENCIA_LIF_EXOMOL["dominio"]
    assert "MoLLIST" in dx.PROCEDENCIA_LIF_EXOMOL["fuente"]
    assert dx.LIF_CRUDOS_CM1["A1"] == pytest.approx(910.5714, abs=0.01)


def test_naf_cuarto_desde_exomol():
    # Niveles X transcritos MoLLIST (23Na19F), dominio v<=4/J<=20:
    # (1,1)=529.4274, (0,1)=0.8693, (1,0)=528.5672 cm-1. R(0) contra E(1,1).
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.nivel_naf_cm1(1, 1) == pytest.approx(529.4274, abs=0.02)
    assert dx.nivel_naf_cm1(0, 1) == pytest.approx(0.8693, abs=0.005)
    assert dx.nivel_naf_cm1(1, 0) == pytest.approx(528.5672, abs=0.02)
    r = _calc("niveles_moleculares_cuarto_orden", dx.entrada_naf_cuarto_orden(0, 0, "R"))
    assert r.ok
    assert 1.0 / (r.valores["lambda_m"] * 100.0) == pytest.approx(529.4274, abs=0.02)


def test_naf_dominio_declarado():
    # Dominio v<=4/J<=20 declarado: fuera de el, residuo medido
    # 1.47 cm-1 en v<=9/J<=40 (el ajuste no representa MoLLIST ahi).
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.PROCEDENCIA_NAF_EXOMOL["residuo_max_cm1_dominio_v4_J20"] == pytest.approx(0.021958862036171922, rel=1e-9)
    assert "v<=4" in dx.PROCEDENCIA_NAF_EXOMOL["dominio"]
    assert "MoLLIST" in dx.PROCEDENCIA_NAF_EXOMOL["fuente"]
    assert dx.NAF_CRUDOS_CM1["A1"] == pytest.approx(535.6574, abs=0.01)


def test_kf_cuarto_desde_exomol():
    # Niveles X transcritos MoLLIST (39K19F), dominio v<=9/J<=40:
    # (1,1)=421.945699, (0,1)=0.5575, (1,0)=421.392792 cm-1. R(0) contra E(1,1).
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.nivel_kf_cm1(1, 1) == pytest.approx(421.945699, abs=0.02)
    assert dx.nivel_kf_cm1(0, 1) == pytest.approx(0.5575, abs=0.005)
    assert dx.nivel_kf_cm1(1, 0) == pytest.approx(421.392792, abs=0.02)
    r = _calc("niveles_moleculares_cuarto_orden", dx.entrada_kf_cuarto_orden(0, 0, "R"))
    assert r.ok
    assert 1.0 / (r.valores["lambda_m"] * 100.0) == pytest.approx(421.945699, abs=0.02)


def test_kf_dominio_declarado():
    # Dominio estandar v<=9/J<=40 declarado: fuera de el, residuo medido
    # 3.39 cm-1 en todo el fichero (v<=10/J<=110).
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.PROCEDENCIA_KF_EXOMOL["residuo_max_cm1_dominio_v9_J40"] == pytest.approx(0.14906119462148126, rel=1e-9)
    assert "v<=9" in dx.PROCEDENCIA_KF_EXOMOL["dominio"]
    assert "MoLLIST" in dx.PROCEDENCIA_KF_EXOMOL["fuente"]
    assert dx.KF_CRUDOS_CM1["A1"] == pytest.approx(426.2613, abs=0.01)


def test_licl_cuarto_desde_exomol():
    # Niveles X transcritos MoLLIST (7Li35Cl), dominio v<=4/J<=20:
    # (1,1)=635.464, (0,1)=1.405, (1,0)=634.075 cm-1. R(0) contra E(1,1).
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.nivel_licl_cm1(1, 1) == pytest.approx(635.464, abs=0.02)
    assert dx.nivel_licl_cm1(0, 1) == pytest.approx(1.405, abs=0.005)
    assert dx.nivel_licl_cm1(1, 0) == pytest.approx(634.075, abs=0.02)
    r = _calc("niveles_moleculares_cuarto_orden", dx.entrada_licl_cuarto_orden(0, 0, "R"))
    assert r.ok
    assert 1.0 / (r.valores["lambda_m"] * 100.0) == pytest.approx(635.464, abs=0.02)


def test_licl_dominio_declarado():
    # Dominio v<=4/J<=20 declarado: fuera de el, residuo medido
    # 10.68 cm-1 en v<=9/J<=40 (el ajuste no representa MoLLIST ahi).
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.PROCEDENCIA_LICL_EXOMOL["residuo_max_cm1_dominio_v4_J20"] == pytest.approx(0.03969970612797624, rel=1e-9)
    assert "v<=4" in dx.PROCEDENCIA_LICL_EXOMOL["dominio"]
    assert "MoLLIST" in dx.PROCEDENCIA_LICL_EXOMOL["fuente"]
    assert dx.LICL_CRUDOS_CM1["A1"] == pytest.approx(642.9574, abs=0.01)


def test_alf_cuarto_desde_exomol():
    # Niveles X transcritos MoLLIST (27Al19F), dominio v<=4/J<=20:
    # (1,1)=793.77781, (0,1)=1.09998, (1,0)=792.68773 cm-1. R(0) contra E(1,1).
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.nivel_alf_cm1(1, 1) == pytest.approx(793.77781, abs=0.02)
    assert dx.nivel_alf_cm1(0, 1) == pytest.approx(1.09998, abs=0.005)
    assert dx.nivel_alf_cm1(1, 0) == pytest.approx(792.68773, abs=0.02)
    r = _calc("niveles_moleculares_cuarto_orden", dx.entrada_alf_cuarto_orden(0, 0, "R"))
    assert r.ok
    assert 1.0 / (r.valores["lambda_m"] * 100.0) == pytest.approx(793.77781, abs=0.02)


def test_alf_dominio_declarado():
    # Dominio v<=4/J<=20 declarado: fuera de el, residuo medido
    # 1.47 cm-1 en v<=9/J<=40 (el ajuste no representa MoLLIST ahi).
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.PROCEDENCIA_ALF_EXOMOL["residuo_max_cm1_dominio_v4_J20"] == pytest.approx(0.015557952174731327, rel=1e-9)
    assert "v<=4" in dx.PROCEDENCIA_ALF_EXOMOL["dominio"]
    assert "MoLLIST" in dx.PROCEDENCIA_ALF_EXOMOL["fuente"]
    assert dx.ALF_CRUDOS_CM1["A1"] == pytest.approx(802.3225, abs=0.01)


def test_alcl_cuarto_desde_exomol():
    # Niveles X transcritos MoLLIST (27Al35Cl), dominio v<=9/J<=40:
    # (1,1)=478.07739, (0,1)=0.48625, (1,0)=477.59434 cm-1. R(0) contra E(1,1).
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.nivel_alcl_cm1(1, 1) == pytest.approx(478.07739, abs=0.02)
    assert dx.nivel_alcl_cm1(0, 1) == pytest.approx(0.48625, abs=0.005)
    assert dx.nivel_alcl_cm1(1, 0) == pytest.approx(477.59434, abs=0.02)
    r = _calc("niveles_moleculares_cuarto_orden", dx.entrada_alcl_cuarto_orden(0, 0, "R"))
    assert r.ok
    assert 1.0 / (r.valores["lambda_m"] * 100.0) == pytest.approx(478.07739, abs=0.02)


def test_alcl_dominio_declarado():
    # Dominio estandar v<=9/J<=40 declarado: fuera de el, residuo medido
    # 1553.85 cm-1 en todo el fichero (v<=11/J<=201).
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.PROCEDENCIA_ALCL_EXOMOL["residuo_max_cm1_dominio_v9_J40"] == pytest.approx(0.09711852529108, rel=1e-9)
    assert "v<=9" in dx.PROCEDENCIA_ALCL_EXOMOL["dominio"]
    assert "MoLLIST" in dx.PROCEDENCIA_ALCL_EXOMOL["fuente"]
    assert dx.ALCL_CRUDOS_CM1["A1"] == pytest.approx(481.7761, abs=0.01)


def test_kf41_cuarto_desde_exomol():
    # Niveles X transcritos MoLLIST (41K19F), dominio v<=9/J<=40:
    # (1,1)=418.592989, (0,1)=0.5486, (1,0)=418.048855 cm-1. R(0) contra E(1,1).
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.nivel_kf41_cm1(1, 1) == pytest.approx(418.592989, abs=0.02)
    assert dx.nivel_kf41_cm1(0, 1) == pytest.approx(0.5486, abs=0.005)
    assert dx.nivel_kf41_cm1(1, 0) == pytest.approx(418.048855, abs=0.02)
    r = _calc("niveles_moleculares_cuarto_orden", dx.entrada_kf41_cuarto_orden(0, 0, "R"))
    assert r.ok
    assert 1.0 / (r.valores["lambda_m"] * 100.0) == pytest.approx(418.592989, abs=0.02)


def test_kf41_dominio_declarado():
    # Isotopologo 41K19F, distinto del 39K19F de la seccion 9.267.
    # Dominio estandar v<=9/J<=40: fuera de el, residuo medido
    # 27.00 cm-1 en todo el fichero (v<=10/J<=109).
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.PROCEDENCIA_KF41_EXOMOL["residuo_max_cm1_dominio_v9_J40"] == pytest.approx(0.14536904378473992, rel=1e-9)
    assert "v<=9" in dx.PROCEDENCIA_KF41_EXOMOL["dominio"]
    assert "41K19F" in dx.PROCEDENCIA_KF41_EXOMOL["isotopologo"]
    assert dx.KF41_CRUDOS_CM1["A1"] == pytest.approx(422.84, abs=0.01)


def test_licl37_cuarto_desde_exomol():
    # Niveles X transcritos MoLLIST (7Li37Cl), dominio v<=4/J<=20:
    # (1,1)=632.623, (0,1)=1.392, (1,0)=631.246 cm-1. R(0) contra E(1,1).
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.nivel_licl37_cm1(1, 1) == pytest.approx(632.623, abs=0.02)
    assert dx.nivel_licl37_cm1(0, 1) == pytest.approx(1.392, abs=0.005)
    assert dx.nivel_licl37_cm1(1, 0) == pytest.approx(631.246, abs=0.02)
    r = _calc("niveles_moleculares_cuarto_orden", dx.entrada_licl37_cuarto_orden(0, 0, "R"))
    assert r.ok
    assert 1.0 / (r.valores["lambda_m"] * 100.0) == pytest.approx(632.623, abs=0.02)


def test_licl37_dominio_declarado():
    # Isotopologo 7Li37Cl, distinto del 7Li35Cl de la seccion 9.268.
    # Dominio v<=4/J<=20 declarado: fuera de el, residuo medido
    # 27.59 cm-1 en v<=9/J<=40 (el ajuste no representa MoLLIST ahi).
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.PROCEDENCIA_LICL37_EXOMOL["residuo_max_cm1_dominio_v4_J20"] == pytest.approx(0.04080101799809199, rel=1e-9)
    assert "v<=4" in dx.PROCEDENCIA_LICL37_EXOMOL["dominio"]
    assert "7Li37Cl" in dx.PROCEDENCIA_LICL37_EXOMOL["isotopologo"]
    assert dx.LICL37_CRUDOS_CM1["A1"] == pytest.approx(640.0472, abs=0.01)


def test_alcl37_cuarto_desde_exomol():
    # Niveles X transcritos MoLLIST (27Al37Cl), dominio v<=9/J<=40:
    # (1,1)=472.46447, (0,1)=0.47482, (1,0)=471.99273 cm-1. R(0) contra E(1,1).
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.nivel_alcl37_cm1(1, 1) == pytest.approx(472.46447, abs=0.02)
    assert dx.nivel_alcl37_cm1(0, 1) == pytest.approx(0.47482, abs=0.005)
    assert dx.nivel_alcl37_cm1(1, 0) == pytest.approx(471.99273, abs=0.02)
    r = _calc("niveles_moleculares_cuarto_orden", dx.entrada_alcl37_cuarto_orden(0, 0, "R"))
    assert r.ok
    assert 1.0 / (r.valores["lambda_m"] * 100.0) == pytest.approx(472.46447, abs=0.02)


def test_alcl37_dominio_declarado():
    # Isotopologo 27Al37Cl, distinto del 27Al35Cl de la seccion 9.270.
    # Dominio estandar v<=9/J<=40: fuera de el, residuo medido
    # 4669.99 cm-1 en todo el fichero (v<=11/J<=201).
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.PROCEDENCIA_ALCL37_EXOMOL["residuo_max_cm1_dominio_v9_J40"] == pytest.approx(0.0925316455477514, rel=1e-9)
    assert "v<=9" in dx.PROCEDENCIA_ALCL37_EXOMOL["dominio"]
    assert "27Al37Cl" in dx.PROCEDENCIA_ALCL37_EXOMOL["isotopologo"]
    assert dx.ALCL37_CRUDOS_CM1["A1"] == pytest.approx(476.0764, abs=0.01)


def test_lif6_cuarto_desde_exomol():
    # Niveles X transcritos MoLLIST (6Li19F), dominio v<=4/J<=20:
    # (1,1)=949.066, (0,1)=2.993, (1,0)=946.12 cm-1. R(0) contra E(1,1).
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.nivel_lif6_cm1(1, 1) == pytest.approx(949.066, abs=0.02)
    assert dx.nivel_lif6_cm1(0, 1) == pytest.approx(2.993, abs=0.005)
    assert dx.nivel_lif6_cm1(1, 0) == pytest.approx(946.12, abs=0.02)
    r = _calc("niveles_moleculares_cuarto_orden", dx.entrada_lif6_cuarto_orden(0, 0, "R"))
    assert r.ok
    assert 1.0 / (r.valores["lambda_m"] * 100.0) == pytest.approx(949.066, abs=0.02)


def test_lif6_dominio_declarado():
    # Isotopologo 6Li19F, distinto del 7Li19F de la seccion 9.265.
    # Dominio v<=4/J<=20 declarado: fuera de el, residuo medido
    # 11.86 cm-1 en v<=9/J<=40 (el ajuste no representa MoLLIST ahi).
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.PROCEDENCIA_LIF6_EXOMOL["residuo_max_cm1_dominio_v4_J20"] == pytest.approx(0.2198633945781694, rel=1e-9)
    assert "v<=4" in dx.PROCEDENCIA_LIF6_EXOMOL["dominio"]
    assert "6Li19F" in dx.PROCEDENCIA_LIF6_EXOMOL["isotopologo"]
    assert dx.LIF6_CRUDOS_CM1["A1"] == pytest.approx(964.3138, abs=0.01)


def test_licl6_cuarto_desde_exomol():
    # Niveles X transcritos MoLLIST (6Li35Cl), dominio v<=4/J<=20:
    # (1,1)=677.538, (0,1)=1.599, (1,0)=675.958 cm-1. R(0) contra E(1,1).
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.nivel_licl6_cm1(1, 1) == pytest.approx(677.538, abs=0.02)
    assert dx.nivel_licl6_cm1(0, 1) == pytest.approx(1.599, abs=0.005)
    assert dx.nivel_licl6_cm1(1, 0) == pytest.approx(675.958, abs=0.02)
    r = _calc("niveles_moleculares_cuarto_orden", dx.entrada_licl6_cuarto_orden(0, 0, "R"))
    assert r.ok
    assert 1.0 / (r.valores["lambda_m"] * 100.0) == pytest.approx(677.538, abs=0.02)


def test_licl6_dominio_declarado():
    # Isotopologo 6Li35Cl, distinto del 7Li35Cl de la seccion 9.268.
    # Dominio v<=4/J<=20 declarado: fuera de el, residuo medido
    # 23.81 cm-1 en v<=9/J<=40 (el ajuste no representa MoLLIST ahi).
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.PROCEDENCIA_LICL6_EXOMOL["residuo_max_cm1_dominio_v4_J20"] == pytest.approx(0.0542322775681896, rel=1e-9)
    assert "v<=4" in dx.PROCEDENCIA_LICL6_EXOMOL["dominio"]
    assert "6Li35Cl" in dx.PROCEDENCIA_LICL6_EXOMOL["isotopologo"]
    assert dx.LICL6_CRUDOS_CM1["A1"] == pytest.approx(686.0678, abs=0.01)


def test_li6cl37_cuarto_desde_exomol():
    # Niveles X transcritos MoLLIST (6Li37Cl), dominio v<=4/J<=20:
    # (1,1)=674.88, (0,1)=1.587, (1,0)=673.313 cm-1. R(0) contra E(1,1).
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.nivel_li6cl37_cm1(1, 1) == pytest.approx(674.88, abs=0.02)
    assert dx.nivel_li6cl37_cm1(0, 1) == pytest.approx(1.587, abs=0.005)
    assert dx.nivel_li6cl37_cm1(1, 0) == pytest.approx(673.313, abs=0.02)
    r = _calc("niveles_moleculares_cuarto_orden", dx.entrada_li6cl37_cuarto_orden(0, 0, "R"))
    assert r.ok
    assert 1.0 / (r.valores["lambda_m"] * 100.0) == pytest.approx(674.88, abs=0.02)


def test_li6cl37_dominio_declarado():
    # Isotopologo 6Li37Cl, distinto del 7Li37Cl de la seccion 9.272.
    # Dominio v<=4/J<=20 declarado: fuera de el, residuo medido
    # 9.55 cm-1 en v<=9/J<=40 (el ajuste no representa MoLLIST ahi).
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.PROCEDENCIA_LI6CL37_EXOMOL["residuo_max_cm1_dominio_v4_J20"] == pytest.approx(0.054746887016790424, rel=1e-9)
    assert "v<=4" in dx.PROCEDENCIA_LI6CL37_EXOMOL["dominio"]
    assert "6Li37Cl" in dx.PROCEDENCIA_LI6CL37_EXOMOL["isotopologo"]
    assert dx.LI6CL37_CRUDOS_CM1["A1"] == pytest.approx(683.3433, abs=0.01)


def test_co13_cuarto_desde_exomol():
    # Niveles X transcritos Li2015 (13C16O), dominio v<=9/J<=40:
    # (1,1)=2099.7101, (0,1)=3.6759, (1,0)=2096.0669 cm-1. R(0) contra E(1,1).
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.nivel_co13_cm1(1, 1) == pytest.approx(2099.7101, abs=0.02)
    assert dx.nivel_co13_cm1(0, 1) == pytest.approx(3.6759, abs=0.005)
    assert dx.nivel_co13_cm1(1, 0) == pytest.approx(2096.0669, abs=0.02)
    r = _calc("niveles_moleculares_cuarto_orden", dx.entrada_co13_cuarto_orden(0, 0, "R"))
    assert r.ok
    assert 1.0 / (r.valores["lambda_m"] * 100.0) == pytest.approx(2099.7101, abs=0.02)


def test_co13_dominio_declarado():
    # Isotopologo 13C16O, distinto del 12C16O de la seccion 9.196.
    # Dominio estandar v<=9/J<=40: fuera de el, residuo medido
    # 1037.87 cm-1 en todo el fichero (v<=41/J<=151).
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.PROCEDENCIA_CO13_EXOMOL["residuo_max_cm1_dominio_v9_J40"] == pytest.approx(0.02015367952253655, rel=1e-9)
    assert "v<=9" in dx.PROCEDENCIA_CO13_EXOMOL["dominio"]
    assert "13C16O" in dx.PROCEDENCIA_CO13_EXOMOL["isotopologo"]
    assert dx.CO13_CRUDOS_CM1["A1"] == pytest.approx(2121.4386, abs=0.01)


def test_co18_cuarto_desde_exomol():
    # Niveles X transcritos Li2015 (12C18O), dominio v<=9/J<=40:
    # (1,1)=2095.751, (0,1)=3.6619, (1,0)=2092.1216 cm-1. R(0) contra E(1,1).
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.nivel_co18_cm1(1, 1) == pytest.approx(2095.751, abs=0.02)
    assert dx.nivel_co18_cm1(0, 1) == pytest.approx(3.6619, abs=0.005)
    assert dx.nivel_co18_cm1(1, 0) == pytest.approx(2092.1216, abs=0.02)
    r = _calc("niveles_moleculares_cuarto_orden", dx.entrada_co18_cuarto_orden(0, 0, "R"))
    assert r.ok
    assert 1.0 / (r.valores["lambda_m"] * 100.0) == pytest.approx(2095.751, abs=0.02)


def test_co18_dominio_declarado():
    # Isotopologo 12C18O, distinto del 12C16O de la seccion 9.196.
    # Dominio estandar v<=9/J<=40: fuera de el, residuo medido
    # 355.63 cm-1 en todo el fichero (v<=41/J<=151).
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.PROCEDENCIA_CO18_EXOMOL["residuo_max_cm1_dominio_v9_J40"] == pytest.approx(0.02029775114988297, rel=1e-9)
    assert "v<=9" in dx.PROCEDENCIA_CO18_EXOMOL["dominio"]
    assert "12C18O" in dx.PROCEDENCIA_CO18_EXOMOL["isotopologo"]
    assert dx.CO18_CRUDOS_CM1["A1"] == pytest.approx(2117.3968, abs=0.01)


def test_mg25o_cuarto_desde_exomol():
    # Niveles X transcritos LiTY (25Mg16O), dominio v<=4/J<=20:
    # (1,1)=769.703463, (0,1)=1.125759, (1,0)=768.588122 cm-1. R(0) contra E(1,1).
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.nivel_mg25o_cm1(1, 1) == pytest.approx(769.703463, abs=0.02)
    assert dx.nivel_mg25o_cm1(0, 1) == pytest.approx(1.125759, abs=0.005)
    assert dx.nivel_mg25o_cm1(1, 0) == pytest.approx(768.588122, abs=0.02)
    r = _calc("niveles_moleculares_cuarto_orden", dx.entrada_mg25o_cuarto_orden(0, 0, "R"))
    assert r.ok
    assert 1.0 / (r.valores["lambda_m"] * 100.0) == pytest.approx(769.703463, abs=0.02)


def test_mg25o_dominio_declarado():
    # Isotopologo 25Mg16O, distinto del 24Mg16O de la seccion 9.205.
    # Dominio v<=4/J<=20 declarado (v=6 perturbado fuera del ajuste
    # vibracional v<=5): fuera de el, residuo medido 219.29 cm-1 en v<=9/J<=40.
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.PROCEDENCIA_MG25O_EXOMOL["residuo_max_cm1_dominio_v4_J20"] == pytest.approx(0.1261920030838155, rel=1e-9)
    assert "v<=4" in dx.PROCEDENCIA_MG25O_EXOMOL["dominio"]
    assert "25Mg16O" in dx.PROCEDENCIA_MG25O_EXOMOL["isotopologo"]
    assert dx.MG25O_CRUDOS_CM1["A1"] == pytest.approx(775.9373, abs=0.01)


def test_mg26o_cuarto_desde_exomol():
    # Niveles X transcritos LiTY (26Mg16O), dominio v<=4/J<=20:
    # (1,1)=763.98749, (0,1)=1.108943, (1,0)=762.888733 cm-1. R(0) contra E(1,1).
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.nivel_mg26o_cm1(1, 1) == pytest.approx(763.98749, abs=0.02)
    assert dx.nivel_mg26o_cm1(0, 1) == pytest.approx(1.108943, abs=0.005)
    assert dx.nivel_mg26o_cm1(1, 0) == pytest.approx(762.888733, abs=0.02)
    r = _calc("niveles_moleculares_cuarto_orden", dx.entrada_mg26o_cuarto_orden(0, 0, "R"))
    assert r.ok
    assert 1.0 / (r.valores["lambda_m"] * 100.0) == pytest.approx(763.98749, abs=0.02)


def test_mg26o_dominio_declarado():
    # Isotopologo 26Mg16O, distinto del 24Mg16O de la seccion 9.205.
    # Dominio v<=4/J<=20 declarado (v=6 perturbado fuera del ajuste
    # vibracional v<=5): fuera de el, residuo medido 191.00 cm-1 en v<=9/J<=40.
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.PROCEDENCIA_MG26O_EXOMOL["residuo_max_cm1_dominio_v4_J20"] == pytest.approx(0.09922871123671939, rel=1e-9)
    assert "v<=4" in dx.PROCEDENCIA_MG26O_EXOMOL["dominio"]
    assert "26Mg16O" in dx.PROCEDENCIA_MG26O_EXOMOL["isotopologo"]
    assert dx.MG26O_CRUDOS_CM1["A1"] == pytest.approx(770.1496, abs=0.01)


def test_mg24o18_cuarto_desde_exomol():
    # Niveles X transcritos LiTY (24Mg18O), dominio v<=4/J<=20:
    # (1,1)=762.161468, (0,1)=1.103598, (1,0)=761.067982 cm-1. R(0) contra E(1,1).
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.nivel_mg24o18_cm1(1, 1) == pytest.approx(762.161468, abs=0.02)
    assert dx.nivel_mg24o18_cm1(0, 1) == pytest.approx(1.103598, abs=0.005)
    assert dx.nivel_mg24o18_cm1(1, 0) == pytest.approx(761.067982, abs=0.02)
    r = _calc("niveles_moleculares_cuarto_orden", dx.entrada_mg24o18_cuarto_orden(0, 0, "R"))
    assert r.ok
    assert 1.0 / (r.valores["lambda_m"] * 100.0) == pytest.approx(762.161468, abs=0.02)


def test_mg24o18_dominio_declarado():
    # Isotopologo 24Mg18O, distinto del 24Mg16O de la seccion 9.205.
    # Dominio v<=4/J<=20 declarado (v=6 perturbado fuera del ajuste
    # vibracional v<=5): fuera de el, residuo medido 184.83 cm-1 en v<=9/J<=40.
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.PROCEDENCIA_MG24O18_EXOMOL["residuo_max_cm1_dominio_v4_J20"] == pytest.approx(0.09208974805414982, rel=1e-9)
    assert "v<=4" in dx.PROCEDENCIA_MG24O18_EXOMOL["dominio"]
    assert "24Mg18O" in dx.PROCEDENCIA_MG24O18_EXOMOL["isotopologo"]
    assert dx.MG24O18_CRUDOS_CM1["A1"] == pytest.approx(768.2837, abs=0.01)


def test_si29o_cuarto_desde_exomol():
    # Niveles X transcritos EBJT (29Si16O), dominio v<=9/J<=40:
    # (1,1)=1223.372591, (0,1)=1.430323, (1,0)=1221.952147 cm-1. R(0) contra E(1,1).
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.nivel_si29o_cm1(1, 1) == pytest.approx(1223.372591, abs=0.02)
    assert dx.nivel_si29o_cm1(0, 1) == pytest.approx(1.430323, abs=0.005)
    assert dx.nivel_si29o_cm1(1, 0) == pytest.approx(1221.952147, abs=0.02)
    r = _calc("niveles_moleculares_cuarto_orden", dx.entrada_si29o_cuarto_orden(0, 0, "R"))
    assert r.ok
    assert 1.0 / (r.valores["lambda_m"] * 100.0) == pytest.approx(1223.372591, abs=0.02)


def test_si29o_dominio_declarado():
    # Isotopologo 29Si16O, distinto del 28Si16O de la seccion 9.203.
    # Dominio estandar v<=9/J<=40: fuera de el, residuo medido
    # 3767061.63 cm-1 en todo el fichero (v<=95/J<=410).
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.PROCEDENCIA_SI29O_EXOMOL["residuo_max_cm1_dominio_v9_J40"] == pytest.approx(0.051140237143272316, rel=1e-9)
    assert "v<=9" in dx.PROCEDENCIA_SI29O_EXOMOL["dominio"]
    assert "29Si16O" in dx.PROCEDENCIA_SI29O_EXOMOL["isotopologo"]
    assert dx.SI29O_CRUDOS_CM1["A1"] == pytest.approx(1233.7351, abs=0.01)


def test_si30o_cuarto_desde_exomol():
    # Niveles X transcritos EBJT (30Si16O), dominio v<=9/J<=40:
    # (1,1)=1216.173673, (0,1)=1.413426, (1,0)=1214.769951 cm-1. R(0) contra E(1,1).
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.nivel_si30o_cm1(1, 1) == pytest.approx(1216.173673, abs=0.02)
    assert dx.nivel_si30o_cm1(0, 1) == pytest.approx(1.413426, abs=0.005)
    assert dx.nivel_si30o_cm1(1, 0) == pytest.approx(1214.769951, abs=0.02)
    r = _calc("niveles_moleculares_cuarto_orden", dx.entrada_si30o_cuarto_orden(0, 0, "R"))
    assert r.ok
    assert 1.0 / (r.valores["lambda_m"] * 100.0) == pytest.approx(1216.173673, abs=0.02)


def test_si30o_dominio_declarado():
    # Isotopologo 30Si16O, distinto del 28Si16O de la seccion 9.203.
    # Dominio estandar v<=9/J<=40: fuera de el, residuo medido
    # 3155462.10 cm-1 en todo el fichero (v<=96/J<=413).
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.PROCEDENCIA_SI30O_EXOMOL["residuo_max_cm1_dominio_v9_J40"] == pytest.approx(0.04996192429848634, rel=1e-9)
    assert "v<=9" in dx.PROCEDENCIA_SI30O_EXOMOL["dominio"]
    assert "30Si16O" in dx.PROCEDENCIA_SI30O_EXOMOL["isotopologo"]
    assert dx.SI30O_CRUDOS_CM1["A1"] == pytest.approx(1226.4135, abs=0.01)


def test_si28o18_cuarto_desde_exomol():
    # Niveles X transcritos EBJT (28Si18O), dominio v<=9/J<=40:
    # (1,1)=1187.010228, (0,1)=1.346015, (1,0)=1185.67323 cm-1. R(0) contra E(1,1).
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.nivel_si28o18_cm1(1, 1) == pytest.approx(1187.010228, abs=0.02)
    assert dx.nivel_si28o18_cm1(0, 1) == pytest.approx(1.346015, abs=0.005)
    assert dx.nivel_si28o18_cm1(1, 0) == pytest.approx(1185.67323, abs=0.02)
    r = _calc("niveles_moleculares_cuarto_orden", dx.entrada_si28o18_cuarto_orden(0, 0, "R"))
    assert r.ok
    assert 1.0 / (r.valores["lambda_m"] * 100.0) == pytest.approx(1187.010228, abs=0.02)


def test_si28o18_dominio_declarado():
    # Isotopologo 28Si18O, distinto del 28Si16O de la seccion 9.203.
    # Dominio estandar v<=9/J<=40: fuera de el, residuo medido
    # 2502850.59 cm-1 en todo el fichero (v<=98/J<=423).
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.PROCEDENCIA_SI28O18_EXOMOL["residuo_max_cm1_dominio_v9_J40"] == pytest.approx(0.04533799249770709, rel=1e-9)
    assert "v<=9" in dx.PROCEDENCIA_SI28O18_EXOMOL["dominio"]
    assert "28Si18O" in dx.PROCEDENCIA_SI28O18_EXOMOL["isotopologo"]
    assert dx.SI28O18_CRUDOS_CM1["A1"] == pytest.approx(1196.761, abs=0.01)


def test_co1318_cuarto_desde_exomol():
    # Niveles X transcritos Li2015 (13C18O), dominio v<=9/J<=40:
    # (1,1)=2047.1543, (0,1)=3.4928, (1,0)=2043.6918 cm-1. R(0) contra E(1,1).
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.nivel_co1318_cm1(1, 1) == pytest.approx(2047.1543, abs=0.02)
    assert dx.nivel_co1318_cm1(0, 1) == pytest.approx(3.4928, abs=0.005)
    assert dx.nivel_co1318_cm1(1, 0) == pytest.approx(2043.6918, abs=0.02)
    r = _calc("niveles_moleculares_cuarto_orden", dx.entrada_co1318_cuarto_orden(0, 0, "R"))
    assert r.ok
    assert 1.0 / (r.valores["lambda_m"] * 100.0) == pytest.approx(2047.1543, abs=0.02)


def test_co1318_dominio_declarado():
    # Isotopologo 13C18O, distinto del 12C16O de la seccion 9.196.
    # Dominio estandar v<=9/J<=40: fuera de el, residuo medido
    # 518.70 cm-1 en todo el fichero (v<=41/J<=151).
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.PROCEDENCIA_CO1318_EXOMOL["residuo_max_cm1_dominio_v9_J40"] == pytest.approx(0.017620939525386348, rel=1e-9)
    assert "v<=9" in dx.PROCEDENCIA_CO1318_EXOMOL["dominio"]
    assert "13C18O" in dx.PROCEDENCIA_CO1318_EXOMOL["isotopologo"]
    assert dx.CO1318_CRUDOS_CM1["A1"] == pytest.approx(2067.7977, abs=0.01)


def test_co1217_cuarto_desde_exomol():
    # Niveles X transcritos Li2015 (12C17O), dominio v<=9/J<=40:
    # (1,1)=2120.0092, (0,1)=3.7479, (1,0)=2116.295 cm-1. R(0) contra E(1,1).
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.nivel_co1217_cm1(1, 1) == pytest.approx(2120.0092, abs=0.02)
    assert dx.nivel_co1217_cm1(0, 1) == pytest.approx(3.7479, abs=0.005)
    assert dx.nivel_co1217_cm1(1, 0) == pytest.approx(2116.295, abs=0.02)
    r = _calc("niveles_moleculares_cuarto_orden", dx.entrada_co1217_cuarto_orden(0, 0, "R"))
    assert r.ok
    assert 1.0 / (r.valores["lambda_m"] * 100.0) == pytest.approx(2120.0092, abs=0.02)


def test_co1217_dominio_declarado():
    # Isotopologo 12C17O, distinto del 12C16O de la seccion 9.196.
    # Dominio estandar v<=9/J<=40: fuera de el, residuo medido
    # 413.84 cm-1 en todo el fichero (v<=41/J<=151).
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.PROCEDENCIA_CO1217_EXOMOL["residuo_max_cm1_dominio_v9_J40"] == pytest.approx(0.02157858059672435, rel=1e-9)
    assert "v<=9" in dx.PROCEDENCIA_CO1217_EXOMOL["dominio"]
    assert "12C17O" in dx.PROCEDENCIA_CO1217_EXOMOL["isotopologo"]
    assert dx.CO1217_CRUDOS_CM1["A1"] == pytest.approx(2142.1646, abs=0.01)


def test_co1317_cuarto_desde_exomol():
    # Niveles X transcritos Li2015 (13C17O), dominio v<=9/J<=40:
    # (1,1)=2071.9994, (0,1)=3.5788, (1,0)=2068.4521 cm-1. R(0) contra E(1,1).
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.nivel_co1317_cm1(1, 1) == pytest.approx(2071.9994, abs=0.02)
    assert dx.nivel_co1317_cm1(0, 1) == pytest.approx(3.5788, abs=0.005)
    assert dx.nivel_co1317_cm1(1, 0) == pytest.approx(2068.4521, abs=0.02)
    r = _calc("niveles_moleculares_cuarto_orden", dx.entrada_co1317_cuarto_orden(0, 0, "R"))
    assert r.ok
    assert 1.0 / (r.valores["lambda_m"] * 100.0) == pytest.approx(2071.9994, abs=0.02)


def test_co1317_dominio_declarado():
    # Isotopologo 13C17O, distinto del 12C16O de la seccion 9.196.
    # Dominio estandar v<=9/J<=40: fuera de el, residuo medido
    # 755.31 cm-1 en todo el fichero (v<=41/J<=151).
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.PROCEDENCIA_CO1317_EXOMOL["residuo_max_cm1_dominio_v9_J40"] == pytest.approx(0.01899613865498395, rel=1e-9)
    assert "v<=9" in dx.PROCEDENCIA_CO1317_EXOMOL["dominio"]
    assert "13C17O" in dx.PROCEDENCIA_CO1317_EXOMOL["isotopologo"]
    assert dx.CO1317_CRUDOS_CM1["A1"] == pytest.approx(2093.1523, abs=0.01)


def test_cs13_cuarto_desde_exomol():
    # Niveles X transcritos JnK (13C32S), dominio minimo v<=1/J<=40:
    # (1,1)=1237.884152, (0,1)=1.506231, (1,0)=1236.315929 cm-1. R(0) contra E(1,1) (tol 0.05).
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.nivel_cs13_cm1(1, 1) == pytest.approx(1237.884152, abs=0.05)
    assert dx.nivel_cs13_cm1(0, 1) == pytest.approx(1.506231, abs=0.05)
    assert dx.nivel_cs13_cm1(1, 0) == pytest.approx(1236.315929, abs=0.02)
    r = _calc("niveles_moleculares_cuarto_orden", dx.entrada_cs13_cuarto_orden(0, 0, "R"))
    assert r.ok
    assert 1.0 / (r.valores["lambda_m"] * 100.0) == pytest.approx(1237.884152, abs=0.05)


def test_cs13_dominio_declarado():
    # Isotopologo 13C32S, distinto del 12C32S de la seccion 9.202.
    # Dominio minimo v<=1/J<=40 declarado (perturbacion en v=1):
    # fuera de el, residuo medido 0.57 cm-1 en v<=9/J<=40.
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.PROCEDENCIA_CS13_EXOMOL["residuo_max_cm1_dominio_v1_J40"] == pytest.approx(0.07254774527655172, rel=1e-9)
    assert "v<=1" in dx.PROCEDENCIA_CS13_EXOMOL["dominio"]
    assert "13C32S" in dx.PROCEDENCIA_CS13_EXOMOL["isotopologo"]
    assert dx.CS13_CRUDOS_CM1["A1"] == pytest.approx(1248.5796, abs=0.01)


def test_cs34_cuarto_desde_exomol():
    # Niveles X transcritos JnK (12C34S), dominio v<=9/J<=40:
    # (1,1)=1263.622624, (0,1)=1.608009, (1,0)=1262.026170 cm-1. R(0) contra E(1,1).
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.nivel_cs34_cm1(1, 1) == pytest.approx(1263.622624, abs=0.02)
    assert dx.nivel_cs34_cm1(0, 1) == pytest.approx(1.608009, abs=0.005)
    assert dx.nivel_cs34_cm1(1, 0) == pytest.approx(1262.026170, abs=0.02)
    r = _calc("niveles_moleculares_cuarto_orden", dx.entrada_cs34_cuarto_orden(0, 0, "R"))
    assert r.ok
    assert 1.0 / (r.valores["lambda_m"] * 100.0) == pytest.approx(1263.622624, abs=0.02)


def test_cs34_dominio_declarado():
    # Isotopologo 12C34S, distinto del 12C32S de la seccion 9.202.
    # Dominio estandar v<=9/J<=40: fuera de el, residuo medido
    # 5565.34 cm-1 en todo el fichero (v<=49/J<=258).
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.PROCEDENCIA_CS34_EXOMOL["residuo_max_cm1_dominio_v9_J40"] == pytest.approx(0.049519792692080955, rel=1e-9)
    assert "v<=9" in dx.PROCEDENCIA_CS34_EXOMOL["dominio"]
    assert "12C34S" in dx.PROCEDENCIA_CS34_EXOMOL["isotopologo"]
    assert dx.CS34_CRUDOS_CM1["A1"] == pytest.approx(1274.8093, abs=0.01)


def test_sis29_cuarto_desde_exomol():
    # Niveles X transcritos UCTY (29Si32S), dominio v<=9/J<=40:
    # (1,1)=738.234945, (0,1)=0.594455, (1,0)=737.643356 cm-1. R(0) contra E(1,1).
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.nivel_sis29_cm1(1, 1) == pytest.approx(738.234945, abs=0.02)
    assert dx.nivel_sis29_cm1(0, 1) == pytest.approx(0.594455, abs=0.005)
    assert dx.nivel_sis29_cm1(1, 0) == pytest.approx(737.643356, abs=0.02)
    r = _calc("niveles_moleculares_cuarto_orden", dx.entrada_sis29_cuarto_orden(0, 0, "R"))
    assert r.ok
    assert 1.0 / (r.valores["lambda_m"] * 100.0) == pytest.approx(738.234945, abs=0.02)


def test_sis29_dominio_declarado():
    # Isotopologo 29Si32S, distinto del 28Si32S de la seccion 9.201.
    # Dominio estandar v<=9/J<=40: fuera de el, residuo medido
    # 2073.42 cm-1 en todo el fichero (v<=42/J<=257).
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.PROCEDENCIA_SIS29_EXOMOL["residuo_max_cm1_dominio_v9_J40"] == pytest.approx(0.0060917010605407995, rel=1e-9)
    assert "v<=9" in dx.PROCEDENCIA_SIS29_EXOMOL["dominio"]
    assert "29Si32S" in dx.PROCEDENCIA_SIS29_EXOMOL["isotopologo"]
    assert dx.SIS29_CRUDOS_CM1["A1"] == pytest.approx(742.7174, abs=0.01)


def test_sis30_cuarto_desde_exomol():
    # Niveles X transcritos UCTY (30Si32S), dominio v<=9/J<=40:
    # (1,1)=731.802845, (0,1)=0.584093, (1,0)=731.221544 cm-1. R(0) contra E(1,1).
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.nivel_sis30_cm1(1, 1) == pytest.approx(731.802845, abs=0.02)
    assert dx.nivel_sis30_cm1(0, 1) == pytest.approx(0.584093, abs=0.005)
    assert dx.nivel_sis30_cm1(1, 0) == pytest.approx(731.221544, abs=0.02)
    r = _calc("niveles_moleculares_cuarto_orden", dx.entrada_sis30_cuarto_orden(0, 0, "R"))
    assert r.ok
    assert 1.0 / (r.valores["lambda_m"] * 100.0) == pytest.approx(731.802845, abs=0.02)


def test_sis30_dominio_declarado():
    # Isotopologo 30Si32S, distinto del 28Si32S de la seccion 9.201.
    # Dominio estandar v<=9/J<=40: fuera de el, residuo medido
    # 1607.51 cm-1 en todo el fichero (v<=43/J<=257).
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.PROCEDENCIA_SIS30_EXOMOL["residuo_max_cm1_dominio_v9_J40"] == pytest.approx(0.005820090657834953, rel=1e-9)
    assert "v<=9" in dx.PROCEDENCIA_SIS30_EXOMOL["dominio"]
    assert "30Si32S" in dx.PROCEDENCIA_SIS30_EXOMOL["isotopologo"]
    assert dx.SIS30_CRUDOS_CM1["A1"] == pytest.approx(736.2071, abs=0.01)


def test_sis2834_cuarto_desde_exomol():
    # Niveles X transcritos UCTY (28Si34S), dominio v<=9/J<=40:
    # (1,1)=734.855522, (0,1)=0.588998, (1,0)=734.26935 cm-1. R(0) contra E(1,1).
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.nivel_sis2834_cm1(1, 1) == pytest.approx(734.855522, abs=0.02)
    assert dx.nivel_sis2834_cm1(0, 1) == pytest.approx(0.588998, abs=0.005)
    assert dx.nivel_sis2834_cm1(1, 0) == pytest.approx(734.26935, abs=0.02)
    r = _calc("niveles_moleculares_cuarto_orden", dx.entrada_sis2834_cuarto_orden(0, 0, "R"))
    assert r.ok
    assert 1.0 / (r.valores["lambda_m"] * 100.0) == pytest.approx(734.855522, abs=0.02)


def test_sis2834_dominio_declarado():
    # Isotopologo 28Si34S, distinto del 28Si32S de la seccion 9.201.
    # Dominio estandar v<=9/J<=40: fuera de el, residuo medido
    # 945.63 cm-1 en todo el fichero (v<=42/J<=257).
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.PROCEDENCIA_SIS2834_EXOMOL["residuo_max_cm1_dominio_v9_J40"] == pytest.approx(0.005955540359536826, rel=1e-9)
    assert "v<=9" in dx.PROCEDENCIA_SIS2834_EXOMOL["dominio"]
    assert "28Si34S" in dx.PROCEDENCIA_SIS2834_EXOMOL["isotopologo"]
    assert dx.SIS2834_CRUDOS_CM1["A1"] == pytest.approx(739.2969, abs=0.01)


def test_pn15_cuarto_desde_exomol():
    # Niveles X transcritos YYLT (31P15N), dominio v<=9/J<=40:
    # (1,1)=1294.309437, (0,1)=1.495811, (1,0)=1292.823954 cm-1. R(0) contra E(1,1).
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.nivel_pn15_cm1(1, 1) == pytest.approx(1294.309437, abs=0.02)
    assert dx.nivel_pn15_cm1(0, 1) == pytest.approx(1.495811, abs=0.005)
    assert dx.nivel_pn15_cm1(1, 0) == pytest.approx(1292.823954, abs=0.02)
    r = _calc("niveles_moleculares_cuarto_orden", dx.entrada_pn15_cuarto_orden(0, 0, "R"))
    assert r.ok
    assert 1.0 / (r.valores["lambda_m"] * 100.0) == pytest.approx(1294.309437, abs=0.02)


def test_pn15_dominio_declarado():
    # Isotopologo 31P15N, distinto del 31P14N de la seccion 9.204.
    # Dominio estandar v<=9/J<=40: fuera de el, residuo medido
    # 1267336.15 cm-1 en todo el fichero (v<=68/J<=366).
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.PROCEDENCIA_PN15_EXOMOL["residuo_max_cm1_dominio_v9_J40"] == pytest.approx(0.28250179348833626, rel=1e-9)
    assert "v<=9" in dx.PROCEDENCIA_PN15_EXOMOL["dominio"]
    assert "31P15N" in dx.PROCEDENCIA_PN15_EXOMOL["isotopologo"]
    assert dx.PN15_CRUDOS_CM1["A1"] == pytest.approx(1306.029, abs=0.01)


def test_si28o17_cuarto_desde_exomol():
    # Niveles X transcritos EBJT (28Si17O), dominio v<=9/J<=40:
    # (1,1)=1207.893465, (0,1)=1.394117, (1,0)=1206.508853 cm-1. R(0) contra E(1,1).
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.nivel_si28o17_cm1(1, 1) == pytest.approx(1207.893465, abs=0.02)
    assert dx.nivel_si28o17_cm1(0, 1) == pytest.approx(1.394117, abs=0.005)
    assert dx.nivel_si28o17_cm1(1, 0) == pytest.approx(1206.508853, abs=0.02)
    r = _calc("niveles_moleculares_cuarto_orden", dx.entrada_si28o17_cuarto_orden(0, 0, "R"))
    assert r.ok
    assert 1.0 / (r.valores["lambda_m"] * 100.0) == pytest.approx(1207.893465, abs=0.02)


def test_si28o17_dominio_declarado():
    # Isotopologo 28Si17O, distinto del 28Si16O de la seccion 9.203.
    # Dominio estandar v<=9/J<=40: fuera de el, residuo medido
    # 3048558.69 cm-1 en todo el fichero (v<=97/J<=416).
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.PROCEDENCIA_SI28O17_EXOMOL["residuo_max_cm1_dominio_v9_J40"] == pytest.approx(0.048622290354160214, rel=1e-9)
    assert "v<=9" in dx.PROCEDENCIA_SI28O17_EXOMOL["dominio"]
    assert "28Si17O" in dx.PROCEDENCIA_SI28O17_EXOMOL["isotopologo"]
    assert dx.SI28O17_CRUDOS_CM1["A1"] == pytest.approx(1217.9932, abs=0.01)


def test_cs1334_cuarto_desde_exomol():
    # Niveles X transcritos JnK (13C34S), dominio v<=9/J<=40:
    # (1,1)=1227.380294, (0,1)=1.516501, (1,0)=1225.87438 cm-1. R(0) contra E(1,1).
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.nivel_cs1334_cm1(1, 1) == pytest.approx(1227.380294, abs=0.02)
    assert dx.nivel_cs1334_cm1(0, 1) == pytest.approx(1.516501, abs=0.005)
    assert dx.nivel_cs1334_cm1(1, 0) == pytest.approx(1225.87438, abs=0.02)
    r = _calc("niveles_moleculares_cuarto_orden", dx.entrada_cs1334_cuarto_orden(0, 0, "R"))
    assert r.ok
    assert 1.0 / (r.valores["lambda_m"] * 100.0) == pytest.approx(1227.380294, abs=0.02)


def test_cs1334_dominio_declarado():
    # Isotopologo 13C34S, distinto del 12C32S de la seccion 9.202.
    # Dominio estandar v<=9/J<=40: fuera de el, residuo medido
    # 1435.90 cm-1 en todo el fichero (v<=49/J<=258).
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.PROCEDENCIA_CS1334_EXOMOL["residuo_max_cm1_dominio_v9_J40"] == pytest.approx(0.04015568822615023, rel=1e-9)
    assert "v<=9" in dx.PROCEDENCIA_CS1334_EXOMOL["dominio"]
    assert "13C34S" in dx.PROCEDENCIA_CS1334_EXOMOL["isotopologo"]
    assert dx.CS1334_CRUDOS_CM1["A1"] == pytest.approx(1237.925, abs=0.01)


def test_sis2934_cuarto_desde_exomol():
    # Niveles X transcritos UCTY (29Si34S), dominio v<=9/J<=40:
    # (1,1)=727.913536, (0,1)=0.57787, (1,0)=727.338412 cm-1. R(0) contra E(1,1).
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.nivel_sis2934_cm1(1, 1) == pytest.approx(727.913536, abs=0.02)
    assert dx.nivel_sis2934_cm1(0, 1) == pytest.approx(0.57787, abs=0.005)
    assert dx.nivel_sis2934_cm1(1, 0) == pytest.approx(727.338412, abs=0.02)
    r = _calc("niveles_moleculares_cuarto_orden", dx.entrada_sis2934_cuarto_orden(0, 0, "R"))
    assert r.ok
    assert 1.0 / (r.valores["lambda_m"] * 100.0) == pytest.approx(727.913536, abs=0.02)


def test_sis2934_dominio_declarado():
    # Isotopologo 29Si34S, distinto del 28Si32S de la seccion 9.201.
    # Dominio estandar v<=9/J<=40: fuera de el, residuo medido
    # 102.18 cm-1 en todo el fichero (v<=43/J<=257).
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.PROCEDENCIA_SIS2934_EXOMOL["residuo_max_cm1_dominio_v9_J40"] == pytest.approx(0.00567769653389405, rel=1e-9)
    assert "v<=9" in dx.PROCEDENCIA_SIS2934_EXOMOL["dominio"]
    assert "29Si34S" in dx.PROCEDENCIA_SIS2934_EXOMOL["isotopologo"]
    assert dx.SIS2934_CRUDOS_CM1["A1"] == pytest.approx(732.2709, abs=0.01)


def test_sis3034_cuarto_desde_exomol():
    # Niveles X transcritos UCTY (30Si34S), dominio v<=9/J<=40:
    # (1,1)=721.387691, (0,1)=0.567507, (1,0)=720.822857 cm-1. R(0) contra E(1,1).
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.nivel_sis3034_cm1(1, 1) == pytest.approx(721.387691, abs=0.02)
    assert dx.nivel_sis3034_cm1(0, 1) == pytest.approx(0.567507, abs=0.005)
    assert dx.nivel_sis3034_cm1(1, 0) == pytest.approx(720.822857, abs=0.02)
    r = _calc("niveles_moleculares_cuarto_orden", dx.entrada_sis3034_cuarto_orden(0, 0, "R"))
    assert r.ok
    assert 1.0 / (r.valores["lambda_m"] * 100.0) == pytest.approx(721.387691, abs=0.02)


def test_sis3034_dominio_declarado():
    # Isotopologo 30Si34S, distinto del 28Si32S de la seccion 9.201.
    # Dominio estandar v<=9/J<=40: fuera de el, residuo medido
    # 235.06 cm-1 en todo el fichero (v<=43/J<=257).
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.PROCEDENCIA_SIS3034_EXOMOL["residuo_max_cm1_dominio_v9_J40"] == pytest.approx(0.005451514156447956, rel=1e-9)
    assert "v<=9" in dx.PROCEDENCIA_SIS3034_EXOMOL["dominio"]
    assert "30Si34S" in dx.PROCEDENCIA_SIS3034_EXOMOL["isotopologo"]
    assert dx.SIS3034_CRUDOS_CM1["A1"] == pytest.approx(725.6669, abs=0.01)


def test_cs36_cuarto_desde_exomol():
    # Niveles X transcritos JnK (12C36S), dominio v<=9/J<=40:
    # (1,1)=1254.502866, (0,1)=1.584725, (1,0)=1252.92945 cm-1. R(0) contra E(1,1).
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.nivel_cs36_cm1(1, 1) == pytest.approx(1254.502866, abs=0.02)
    assert dx.nivel_cs36_cm1(0, 1) == pytest.approx(1.584725, abs=0.005)
    assert dx.nivel_cs36_cm1(1, 0) == pytest.approx(1252.92945, abs=0.02)
    r = _calc("niveles_moleculares_cuarto_orden", dx.entrada_cs36_cuarto_orden(0, 0, "R"))
    assert r.ok
    assert 1.0 / (r.valores["lambda_m"] * 100.0) == pytest.approx(1254.502866, abs=0.02)


def test_cs36_dominio_declarado():
    # Isotopologo 12C36S, distinto del 12C32S de la seccion 9.202.
    # Dominio estandar v<=9/J<=40: fuera de el, residuo medido
    # 6047.28 cm-1 en todo el fichero (v<=49/J<=258).
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.PROCEDENCIA_CS36_EXOMOL["residuo_max_cm1_dominio_v9_J40"] == pytest.approx(0.048058778385893675, rel=1e-9)
    assert "v<=9" in dx.PROCEDENCIA_CS36_EXOMOL["dominio"]
    assert "12C36S" in dx.PROCEDENCIA_CS36_EXOMOL["isotopologo"]
    assert dx.CS36_CRUDOS_CM1["A1"] == pytest.approx(1265.528, abs=0.01)


def test_sis2836_cuarto_desde_exomol():
    # Niveles X transcritos UCTY (28Si36S), dominio v<=9/J<=40:
    # (1,1)=725.62849, (0,1)=0.574229, (1,0)=725.056981 cm-1. R(0) contra E(1,1).
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.nivel_sis2836_cm1(1, 1) == pytest.approx(725.62849, abs=0.02)
    assert dx.nivel_sis2836_cm1(0, 1) == pytest.approx(0.574229, abs=0.005)
    assert dx.nivel_sis2836_cm1(1, 0) == pytest.approx(725.056981, abs=0.02)
    r = _calc("niveles_moleculares_cuarto_orden", dx.entrada_sis2836_cuarto_orden(0, 0, "R"))
    assert r.ok
    assert 1.0 / (r.valores["lambda_m"] * 100.0) == pytest.approx(725.62849, abs=0.02)


def test_sis2836_dominio_declarado():
    # Isotopologo 28Si36S, distinto del 28Si32S de la seccion 9.201.
    # Dominio estandar v<=9/J<=40: fuera de el, residuo medido
    # 2020.51 cm-1 en todo el fichero (v<=43/J<=257).
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.PROCEDENCIA_SIS2836_EXOMOL["residuo_max_cm1_dominio_v9_J40"] == pytest.approx(0.005625703880468791, rel=1e-9)
    assert "v<=9" in dx.PROCEDENCIA_SIS2836_EXOMOL["dominio"]
    assert "28Si36S" in dx.PROCEDENCIA_SIS2836_EXOMOL["isotopologo"]
    assert dx.SIS2836_CRUDOS_CM1["A1"] == pytest.approx(729.9584, abs=0.01)


def test_cs1233_cuarto_desde_exomol():
    # Niveles X transcritos JnK (12C33S), dominio v<=9/J<=40:
    # (1,1)=1268.552617, (0,1)=1.620671, (1,0)=1266.94364 cm-1. R(0) contra E(1,1).
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.nivel_cs1233_cm1(1, 1) == pytest.approx(1268.552617, abs=0.02)
    assert dx.nivel_cs1233_cm1(0, 1) == pytest.approx(1.620671, abs=0.005)
    assert dx.nivel_cs1233_cm1(1, 0) == pytest.approx(1266.94364, abs=0.02)
    r = _calc("niveles_moleculares_cuarto_orden", dx.entrada_cs1233_cuarto_orden(0, 0, "R"))
    assert r.ok
    assert 1.0 / (r.valores["lambda_m"] * 100.0) == pytest.approx(1268.552617, abs=0.02)


def test_cs1233_dominio_declarado():
    # Isotopologo 12C33S, distinto del 12C32S de la seccion 9.202.
    # Dominio estandar v<=9/J<=40: fuera de el, residuo medido
    # 3915.83 cm-1 en todo el fichero (v<=49/J<=258).
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.PROCEDENCIA_CS1233_EXOMOL["residuo_max_cm1_dominio_v9_J40"] == pytest.approx(0.05058223299056408, rel=1e-9)
    assert "v<=9" in dx.PROCEDENCIA_CS1233_EXOMOL["dominio"]
    assert "12C33S" in dx.PROCEDENCIA_CS1233_EXOMOL["isotopologo"]
    assert dx.CS1233_CRUDOS_CM1["A1"] == pytest.approx(1279.8279, abs=0.01)


def test_cs1333_cuarto_desde_exomol():
    # Niveles X transcritos JnK (13C33S), dominio v<=9/J<=40:
    # (1,1)=1232.459184, (0,1)=1.529159, (1,0)=1230.94074 cm-1. R(0) contra E(1,1).
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.nivel_cs1333_cm1(1, 1) == pytest.approx(1232.459184, abs=0.02)
    assert dx.nivel_cs1333_cm1(0, 1) == pytest.approx(1.529159, abs=0.005)
    assert dx.nivel_cs1333_cm1(1, 0) == pytest.approx(1230.94074, abs=0.02)
    r = _calc("niveles_moleculares_cuarto_orden", dx.entrada_cs1333_cuarto_orden(0, 0, "R"))
    assert r.ok
    assert 1.0 / (r.valores["lambda_m"] * 100.0) == pytest.approx(1232.459184, abs=0.02)


def test_cs1333_dominio_declarado():
    # Isotopologo 13C33S, distinto del 12C32S de la seccion 9.202.
    # Dominio estandar v<=9/J<=40: fuera de el, residuo medido
    # 5015.63 cm-1 en todo el fichero (v<=49/J<=258).
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.PROCEDENCIA_CS1333_EXOMOL["residuo_max_cm1_dominio_v9_J40"] == pytest.approx(0.041076659412283334, rel=1e-9)
    assert "v<=9" in dx.PROCEDENCIA_CS1333_EXOMOL["dominio"]
    assert "13C33S" in dx.PROCEDENCIA_CS1333_EXOMOL["isotopologo"]
    assert dx.CS1333_CRUDOS_CM1["A1"] == pytest.approx(1243.0931, abs=0.01)


def test_cs1336_cuarto_desde_exomol():
    # Niveles X transcritos JnK (13C36S), dominio v<=9/J<=40:
    # (1,1)=1218.005836, (0,1)=1.493207, (1,0)=1216.52297 cm-1. R(0) contra E(1,1).
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.nivel_cs1336_cm1(1, 1) == pytest.approx(1218.005836, abs=0.02)
    assert dx.nivel_cs1336_cm1(0, 1) == pytest.approx(1.493207, abs=0.005)
    assert dx.nivel_cs1336_cm1(1, 0) == pytest.approx(1216.52297, abs=0.02)
    r = _calc("niveles_moleculares_cuarto_orden", dx.entrada_cs1336_cuarto_orden(0, 0, "R"))
    assert r.ok
    assert 1.0 / (r.valores["lambda_m"] * 100.0) == pytest.approx(1218.005836, abs=0.02)


def test_cs1336_dominio_declarado():
    # Isotopologo 13C36S, distinto del 12C32S de la seccion 9.202.
    # Dominio estandar v<=9/J<=40: fuera de el, residuo medido
    # 1765.51 cm-1 en todo el fichero (v<=49/J<=259).
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.PROCEDENCIA_CS1336_EXOMOL["residuo_max_cm1_dominio_v9_J40"] == pytest.approx(0.03698404855276749, rel=1e-9)
    assert "v<=9" in dx.PROCEDENCIA_CS1336_EXOMOL["dominio"]
    assert "13C36S" in dx.PROCEDENCIA_CS1336_EXOMOL["isotopologo"]
    assert dx.CS1336_CRUDOS_CM1["A1"] == pytest.approx(1228.3978, abs=0.01)


def test_sis2936_cuarto_desde_exomol():
    # Niveles X transcritos UCTY (29Si36S), dominio v<=9/J<=40:
    # (1,1)=718.59574, (0,1)=0.563101, (1,0)=718.035281 cm-1. R(0) contra E(1,1).
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.nivel_sis2936_cm1(1, 1) == pytest.approx(718.59574, abs=0.02)
    assert dx.nivel_sis2936_cm1(0, 1) == pytest.approx(0.563101, abs=0.005)
    assert dx.nivel_sis2936_cm1(1, 0) == pytest.approx(718.035281, abs=0.02)
    r = _calc("niveles_moleculares_cuarto_orden", dx.entrada_sis2936_cuarto_orden(0, 0, "R"))
    assert r.ok
    assert 1.0 / (r.valores["lambda_m"] * 100.0) == pytest.approx(718.59574, abs=0.02)


def test_sis2936_dominio_declarado():
    # Isotopologo 29Si36S, distinto del 28Si32S de la seccion 9.201.
    # Dominio estandar v<=9/J<=40: fuera de el, residuo medido
    # 1509.34 cm-1 en todo el fichero (v<=43/J<=257).
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.PROCEDENCIA_SIS2936_EXOMOL["residuo_max_cm1_dominio_v9_J40"] == pytest.approx(0.00535998141640448, rel=1e-9)
    assert "v<=9" in dx.PROCEDENCIA_SIS2936_EXOMOL["dominio"]
    assert "29Si36S" in dx.PROCEDENCIA_SIS2936_EXOMOL["isotopologo"]
    assert dx.SIS2936_CRUDOS_CM1["A1"] == pytest.approx(722.8417, abs=0.01)


def test_sis3036_cuarto_desde_exomol():
    # Niveles X transcritos UCTY (30Si36S), dominio v<=9/J<=40:
    # (1,1)=711.982985, (0,1)=0.552737, (1,0)=711.432817 cm-1. R(0) contra E(1,1).
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.nivel_sis3036_cm1(1, 1) == pytest.approx(711.982985, abs=0.02)
    assert dx.nivel_sis3036_cm1(0, 1) == pytest.approx(0.552737, abs=0.005)
    assert dx.nivel_sis3036_cm1(1, 0) == pytest.approx(711.432817, abs=0.02)
    r = _calc("niveles_moleculares_cuarto_orden", dx.entrada_sis3036_cuarto_orden(0, 0, "R"))
    assert r.ok
    assert 1.0 / (r.valores["lambda_m"] * 100.0) == pytest.approx(711.982985, abs=0.02)


def test_sis3036_dominio_declarado():
    # Isotopologo 30Si36S, distinto del 28Si32S de la seccion 9.201.
    # Dominio estandar v<=9/J<=40: fuera de el, residuo medido
    # 4377.67 cm-1 en todo el fichero (v<=44/J<=257).
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.PROCEDENCIA_SIS3036_EXOMOL["residuo_max_cm1_dominio_v9_J40"] == pytest.approx(0.0051112374630974955, rel=1e-9)
    assert "v<=9" in dx.PROCEDENCIA_SIS3036_EXOMOL["dominio"]
    assert "30Si36S" in dx.PROCEDENCIA_SIS3036_EXOMOL["isotopologo"]
    assert dx.SIS3036_CRUDOS_CM1["A1"] == pytest.approx(716.1507, abs=0.01)


def test_sis2833_cuarto_desde_exomol():
    # Niveles X transcritos UCTY (28Si33S), dominio v<=9/J<=40:
    # (1,1)=739.822875, (0,1)=0.597027, (1,0)=739.228733 cm-1. R(0) contra E(1,1).
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.nivel_sis2833_cm1(1, 1) == pytest.approx(739.822875, abs=0.02)
    assert dx.nivel_sis2833_cm1(0, 1) == pytest.approx(0.597027, abs=0.005)
    assert dx.nivel_sis2833_cm1(1, 0) == pytest.approx(739.228733, abs=0.02)
    r = _calc("niveles_moleculares_cuarto_orden", dx.entrada_sis2833_cuarto_orden(0, 0, "R"))
    assert r.ok
    assert 1.0 / (r.valores["lambda_m"] * 100.0) == pytest.approx(739.822875, abs=0.02)


def test_sis2833_dominio_declarado():
    # Isotopologo 28Si33S, distinto del 28Si32S de la seccion 9.201.
    # Dominio estandar v<=9/J<=40: fuera de el, residuo medido
    # 1311.03 cm-1 en todo el fichero (v<=42/J<=257).
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.PROCEDENCIA_SIS2833_EXOMOL["residuo_max_cm1_dominio_v9_J40"] == pytest.approx(0.006192649102558789, rel=1e-9)
    assert "v<=9" in dx.PROCEDENCIA_SIS2833_EXOMOL["dominio"]
    assert "28Si33S" in dx.PROCEDENCIA_SIS2833_EXOMOL["isotopologo"]
    assert dx.SIS2833_CRUDOS_CM1["A1"] == pytest.approx(744.3248, abs=0.01)


def test_sis2933_cuarto_desde_exomol():
    # Niveles X transcritos UCTY (29Si33S), dominio v<=9/J<=40:
    # (1,1)=732.928795, (0,1)=0.585899, (1,0)=732.3457 cm-1. R(0) contra E(1,1).
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.nivel_sis2933_cm1(1, 1) == pytest.approx(732.928795, abs=0.02)
    assert dx.nivel_sis2933_cm1(0, 1) == pytest.approx(0.585899, abs=0.005)
    assert dx.nivel_sis2933_cm1(1, 0) == pytest.approx(732.3457, abs=0.02)
    r = _calc("niveles_moleculares_cuarto_orden", dx.entrada_sis2933_cuarto_orden(0, 0, "R"))
    assert r.ok
    assert 1.0 / (r.valores["lambda_m"] * 100.0) == pytest.approx(732.928795, abs=0.02)


def test_sis2933_dominio_declarado():
    # Isotopologo 29Si33S, distinto del 28Si32S de la seccion 9.201.
    # Dominio estandar v<=9/J<=40: fuera de el, residuo medido
    # 693.19 cm-1 en todo el fichero (v<=42/J<=257).
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.PROCEDENCIA_SIS2933_EXOMOL["residuo_max_cm1_dominio_v9_J40"] == pytest.approx(0.005915601032938866, rel=1e-9)
    assert "v<=9" in dx.PROCEDENCIA_SIS2933_EXOMOL["dominio"]
    assert "29Si33S" in dx.PROCEDENCIA_SIS2933_EXOMOL["isotopologo"]
    assert dx.SIS2933_CRUDOS_CM1["A1"] == pytest.approx(737.3467, abs=0.01)


def test_sis3033_cuarto_desde_exomol():
    # Niveles X transcritos UCTY (30Si33S), dominio v<=9/J<=40:
    # (1,1)=726.448854, (0,1)=0.575536, (1,0)=725.876048 cm-1. R(0) contra E(1,1).
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.nivel_sis3033_cm1(1, 1) == pytest.approx(726.448854, abs=0.02)
    assert dx.nivel_sis3033_cm1(0, 1) == pytest.approx(0.575536, abs=0.005)
    assert dx.nivel_sis3033_cm1(1, 0) == pytest.approx(725.876048, abs=0.02)
    r = _calc("niveles_moleculares_cuarto_orden", dx.entrada_sis3033_cuarto_orden(0, 0, "R"))
    assert r.ok
    assert 1.0 / (r.valores["lambda_m"] * 100.0) == pytest.approx(726.448854, abs=0.02)


def test_sis3033_dominio_declarado():
    # Isotopologo 30Si33S, distinto del 28Si32S de la seccion 9.201.
    # Dominio estandar v<=9/J<=40: fuera de el, residuo medido
    # 240.18 cm-1 en todo el fichero (v<=43/J<=257).
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.PROCEDENCIA_SIS3033_EXOMOL["residuo_max_cm1_dominio_v9_J40"] == pytest.approx(0.005647068868711358, rel=1e-9)
    assert "v<=9" in dx.PROCEDENCIA_SIS3033_EXOMOL["dominio"]
    assert "30Si33S" in dx.PROCEDENCIA_SIS3033_EXOMOL["isotopologo"]
    assert dx.SIS3033_CRUDOS_CM1["A1"] == pytest.approx(730.7886, abs=0.01)


def test_co13_sexto_desde_exomol():
    # Ajuste a sexto orden (grado 7 vibracional + jj^7): niveles spot del
    # fichero Li2015 (13C16O) y transicion R(0) a traves del motor de sexto orden.
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.nivel_co13_sexto_cm1(1, 1) == pytest.approx(2099.7101, abs=0.05)
    assert dx.nivel_co13_sexto_cm1(3, 5) == pytest.approx(6265.9801, abs=0.05)
    r = _calc("niveles_moleculares_sexto_orden", dx.entrada_co13_sexto_orden(0, 0, "R"))
    assert r.ok
    assert 1.0 / (r.valores["lambda_m"] * 100.0) == pytest.approx(2099.7101, abs=0.05)


def test_co13_sexto_dominio_declarado():
    # Dominio v<=9/J<=40 validado (vibracional grado 7 sobre v<=12), como el CO principal.
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.PROCEDENCIA_CO13_SEXTO["residuo_max_cm1_dominio_v9_J40"] == pytest.approx(0.01984615401715928, rel=1e-9)
    assert "v<=9" in dx.PROCEDENCIA_CO13_SEXTO["dominio"]
    assert dx.CO13_SEXTO_CRUDOS_CM1["A1"] == pytest.approx(2121.4393, abs=0.01)


def test_co18_sexto_desde_exomol():
    # Ajuste a sexto orden (grado 7 vibracional + jj^7): niveles spot del
    # fichero Li2015 (12C18O) y transicion R(0) a traves del motor de sexto orden.
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.nivel_co18_sexto_cm1(1, 1) == pytest.approx(2095.751, abs=0.05)
    assert dx.nivel_co18_sexto_cm1(3, 5) == pytest.approx(6254.2311, abs=0.05)
    r = _calc("niveles_moleculares_sexto_orden", dx.entrada_co18_sexto_orden(0, 0, "R"))
    assert r.ok
    assert 1.0 / (r.valores["lambda_m"] * 100.0) == pytest.approx(2095.751, abs=0.05)


def test_co18_sexto_dominio_declarado():
    # Dominio v<=9/J<=40 validado (vibracional grado 7 sobre v<=12), como el CO principal.
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.PROCEDENCIA_CO18_SEXTO["residuo_max_cm1_dominio_v9_J40"] == pytest.approx(0.020699274642538512, rel=1e-9)
    assert "v<=9" in dx.PROCEDENCIA_CO18_SEXTO["dominio"]
    assert dx.CO18_SEXTO_CRUDOS_CM1["A1"] == pytest.approx(2117.3973, abs=0.01)


def test_co1318_sexto_desde_exomol():
    # Ajuste a sexto orden (grado 7 vibracional + jj^7): niveles spot del
    # fichero Li2015 (13C18O) y transicion R(0) a traves del motor de sexto orden.
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.nivel_co1318_sexto_cm1(1, 1) == pytest.approx(2047.1543, abs=0.05)
    assert dx.nivel_co1318_sexto_cm1(3, 5) == pytest.approx(6109.9978, abs=0.05)
    r = _calc("niveles_moleculares_sexto_orden", dx.entrada_co1318_sexto_orden(0, 0, "R"))
    assert r.ok
    assert 1.0 / (r.valores["lambda_m"] * 100.0) == pytest.approx(2047.1543, abs=0.05)


def test_co1318_sexto_dominio_declarado():
    # Dominio v<=9/J<=40 validado (vibracional grado 7 sobre v<=12), como el CO principal.
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.PROCEDENCIA_CO1318_SEXTO["residuo_max_cm1_dominio_v9_J40"] == pytest.approx(0.017147880097581947, rel=1e-9)
    assert "v<=9" in dx.PROCEDENCIA_CO1318_SEXTO["dominio"]
    assert dx.CO1318_SEXTO_CRUDOS_CM1["A1"] == pytest.approx(2067.7977, abs=0.01)


def test_co1217_sexto_desde_exomol():
    # Ajuste a sexto orden (grado 7 vibracional + jj^7): niveles spot del
    # fichero Li2015 (12C17O) y transicion R(0) a traves del motor de sexto orden.
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.nivel_co1217_sexto_cm1(1, 1) == pytest.approx(2120.0092, abs=0.05)
    assert dx.nivel_co1217_sexto_cm1(3, 5) == pytest.approx(6326.2139, abs=0.05)
    r = _calc("niveles_moleculares_sexto_orden", dx.entrada_co1217_sexto_orden(0, 0, "R"))
    assert r.ok
    assert 1.0 / (r.valores["lambda_m"] * 100.0) == pytest.approx(2120.0092, abs=0.05)


def test_co1217_sexto_dominio_declarado():
    # Dominio v<=9/J<=40 validado (vibracional grado 7 sobre v<=12), como el CO principal.
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.PROCEDENCIA_CO1217_SEXTO["residuo_max_cm1_dominio_v9_J40"] == pytest.approx(0.021550723546624795, rel=1e-9)
    assert "v<=9" in dx.PROCEDENCIA_CO1217_SEXTO["dominio"]
    assert dx.CO1217_SEXTO_CRUDOS_CM1["A1"] == pytest.approx(2142.1647, abs=0.01)


def test_co1317_sexto_desde_exomol():
    # Ajuste a sexto orden (grado 7 vibracional + jj^7): niveles spot del
    # fichero Li2015 (13C17O) y transicion R(0) a traves del motor de sexto orden.
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.nivel_co1317_sexto_cm1(1, 1) == pytest.approx(2071.9994, abs=0.05)
    assert dx.nivel_co1317_sexto_cm1(3, 5) == pytest.approx(6183.7423, abs=0.05)
    r = _calc("niveles_moleculares_sexto_orden", dx.entrada_co1317_sexto_orden(0, 0, "R"))
    assert r.ok
    assert 1.0 / (r.valores["lambda_m"] * 100.0) == pytest.approx(2071.9994, abs=0.05)


def test_co1317_sexto_dominio_declarado():
    # Dominio v<=9/J<=40 validado (vibracional grado 7 sobre v<=12), como el CO principal.
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.PROCEDENCIA_CO1317_SEXTO["residuo_max_cm1_dominio_v9_J40"] == pytest.approx(0.018689050291413878, rel=1e-9)
    assert "v<=9" in dx.PROCEDENCIA_CO1317_SEXTO["dominio"]
    assert dx.CO1317_SEXTO_CRUDOS_CM1["A1"] == pytest.approx(2093.153, abs=0.01)


def test_cs34_sexto_desde_exomol():
    # Ajuste a sexto orden (grado 7 vibracional + jj^7): niveles spot del
    # fichero JnK (12C34S) y transicion R(0) a traves del motor de sexto orden.
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.nivel_cs34_sexto_cm1(1, 1) == pytest.approx(1263.622624, abs=0.05)
    assert dx.nivel_cs34_sexto_cm1(3, 5) == pytest.approx(3771.411524, abs=0.05)
    r = _calc("niveles_moleculares_sexto_orden", dx.entrada_cs34_sexto_orden(0, 0, "R"))
    assert r.ok
    assert 1.0 / (r.valores["lambda_m"] * 100.0) == pytest.approx(1263.622624, abs=0.05)


def test_cs34_sexto_dominio_declarado():
    # Dominio v<=9/J<=40 validado (vibracional grado 7 sobre v<=12), como el CS principal.
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.PROCEDENCIA_CS34_SEXTO["residuo_max_cm1_dominio_v9_J40"] == pytest.approx(0.049255166048169485, rel=1e-9)
    assert "v<=9" in dx.PROCEDENCIA_CS34_SEXTO["dominio"]
    assert dx.CS34_SEXTO_CRUDOS_CM1["A1"] == pytest.approx(1274.8101, abs=0.01)


def test_cs1334_sexto_desde_exomol():
    # Ajuste a sexto orden (grado 7 vibracional + jj^7): niveles spot del
    # fichero JnK (13C34S) y transicion R(0) a traves del motor de sexto orden.
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.nivel_cs1334_sexto_cm1(1, 1) == pytest.approx(1227.380294, abs=0.05)
    assert dx.nivel_cs1334_sexto_cm1(3, 5) == pytest.approx(3663.812825, abs=0.05)
    r = _calc("niveles_moleculares_sexto_orden", dx.entrada_cs1334_sexto_orden(0, 0, "R"))
    assert r.ok
    assert 1.0 / (r.valores["lambda_m"] * 100.0) == pytest.approx(1227.380294, abs=0.05)


def test_cs1334_sexto_dominio_declarado():
    # Dominio v<=9/J<=40 validado (vibracional grado 7 sobre v<=12), como el CS principal.
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.PROCEDENCIA_CS1334_SEXTO["residuo_max_cm1_dominio_v9_J40"] == pytest.approx(0.04053674179340305, rel=1e-9)
    assert "v<=9" in dx.PROCEDENCIA_CS1334_SEXTO["dominio"]
    assert dx.CS1334_SEXTO_CRUDOS_CM1["A1"] == pytest.approx(1237.9328, abs=0.01)


def test_cs1233_sexto_desde_exomol():
    # Ajuste a sexto orden (grado 7 vibracional + jj^7): niveles spot del
    # fichero JnK (12C33S) y transicion R(0) a traves del motor de sexto orden.
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.nivel_cs1233_sexto_cm1(1, 1) == pytest.approx(1268.552617, abs=0.05)
    assert dx.nivel_cs1233_sexto_cm1(3, 5) == pytest.approx(3786.046285, abs=0.05)
    r = _calc("niveles_moleculares_sexto_orden", dx.entrada_cs1233_sexto_orden(0, 0, "R"))
    assert r.ok
    assert 1.0 / (r.valores["lambda_m"] * 100.0) == pytest.approx(1268.552617, abs=0.05)


def test_cs1233_sexto_dominio_declarado():
    # Dominio v<=9/J<=40 validado (vibracional grado 7 sobre v<=12), como el CS principal.
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.PROCEDENCIA_CS1233_SEXTO["residuo_max_cm1_dominio_v9_J40"] == pytest.approx(0.05032825658781803, rel=1e-9)
    assert "v<=9" in dx.PROCEDENCIA_CS1233_SEXTO["dominio"]
    assert dx.CS1233_SEXTO_CRUDOS_CM1["A1"] == pytest.approx(1279.828, abs=0.01)


def test_cs1333_sexto_desde_exomol():
    # Ajuste a sexto orden (grado 7 vibracional + jj^7): niveles spot del
    # fichero JnK (13C33S) y transicion R(0) a traves del motor de sexto orden.
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.nivel_cs1333_sexto_cm1(1, 1) == pytest.approx(1232.459184, abs=0.05)
    assert dx.nivel_cs1333_sexto_cm1(3, 5) == pytest.approx(3678.894461, abs=0.05)
    r = _calc("niveles_moleculares_sexto_orden", dx.entrada_cs1333_sexto_orden(0, 0, "R"))
    assert r.ok
    assert 1.0 / (r.valores["lambda_m"] * 100.0) == pytest.approx(1232.459184, abs=0.05)


def test_cs1333_sexto_dominio_declarado():
    # Dominio v<=9/J<=40 validado (vibracional grado 7 sobre v<=12), como el CS principal.
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.PROCEDENCIA_CS1333_SEXTO["residuo_max_cm1_dominio_v9_J40"] == pytest.approx(0.04105631749735039, rel=1e-9)
    assert "v<=9" in dx.PROCEDENCIA_CS1333_SEXTO["dominio"]
    assert dx.CS1333_SEXTO_CRUDOS_CM1["A1"] == pytest.approx(1243.1025, abs=0.01)


def test_cs36_sexto_desde_exomol():
    # Ajuste a sexto orden (grado 7 vibracional + jj^7): niveles spot del
    # fichero JnK (12C36S) y transicion R(0) a traves del motor de sexto orden.
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.nivel_cs36_sexto_cm1(1, 1) == pytest.approx(1254.502866, abs=0.05)
    assert dx.nivel_cs36_sexto_cm1(3, 5) == pytest.approx(3744.337727, abs=0.05)
    r = _calc("niveles_moleculares_sexto_orden", dx.entrada_cs36_sexto_orden(0, 0, "R"))
    assert r.ok
    assert 1.0 / (r.valores["lambda_m"] * 100.0) == pytest.approx(1254.502866, abs=0.05)


def test_cs36_sexto_dominio_declarado():
    # Dominio v<=9/J<=40 validado (vibracional grado 7 sobre v<=12), como el CS principal.
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.PROCEDENCIA_CS36_SEXTO["residuo_max_cm1_dominio_v9_J40"] == pytest.approx(0.04781600510432327, rel=1e-9)
    assert "v<=9" in dx.PROCEDENCIA_CS36_SEXTO["dominio"]
    assert dx.CS36_SEXTO_CRUDOS_CM1["A1"] == pytest.approx(1265.5273, abs=0.01)


def test_cs1336_sexto_desde_exomol():
    # Ajuste a sexto orden (grado 7 vibracional + jj^7): niveles spot del
    # fichero JnK (13C36S) y transicion R(0) a traves del motor de sexto orden.
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.nivel_cs1336_sexto_cm1(1, 1) == pytest.approx(1218.005836, abs=0.05)
    assert dx.nivel_cs1336_sexto_cm1(3, 5) == pytest.approx(3635.902588, abs=0.05)
    r = _calc("niveles_moleculares_sexto_orden", dx.entrada_cs1336_sexto_orden(0, 0, "R"))
    assert r.ok
    assert 1.0 / (r.valores["lambda_m"] * 100.0) == pytest.approx(1218.005836, abs=0.05)


def test_cs1336_sexto_dominio_declarado():
    # Dominio v<=9/J<=40 validado (vibracional grado 7 sobre v<=12), como el CS principal.
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.PROCEDENCIA_CS1336_SEXTO["residuo_max_cm1_dominio_v9_J40"] == pytest.approx(0.038600053572736215, rel=1e-9)
    assert "v<=9" in dx.PROCEDENCIA_CS1336_SEXTO["dominio"]
    assert dx.CS1336_SEXTO_CRUDOS_CM1["A1"] == pytest.approx(1228.5533, abs=0.01)


def test_sis29_sexto_desde_exomol():
    # Ajuste a sexto orden (grado 7 vibracional + jj^7): niveles spot del
    # fichero UCTY (29Si32S) y transicion R(0) a traves del motor de sexto orden.
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.nivel_sis29_sexto_cm1(1, 1) == pytest.approx(738.234945, abs=0.05)
    assert dx.nivel_sis29_sexto_cm1(3, 5) == pytest.approx(2206.518278, abs=0.05)
    r = _calc("niveles_moleculares_sexto_orden", dx.entrada_sis29_sexto_orden(0, 0, "R"))
    assert r.ok
    assert 1.0 / (r.valores["lambda_m"] * 100.0) == pytest.approx(738.234945, abs=0.05)


def test_sis29_sexto_dominio_declarado():
    # Dominio v<=9/J<=40 validado (vibracional grado 7 sobre v<=12), como el SiS principal.
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.PROCEDENCIA_SIS29_SEXTO["residuo_max_cm1_dominio_v9_J40"] == pytest.approx(0.006104205804149387, rel=1e-9)
    assert "v<=9" in dx.PROCEDENCIA_SIS29_SEXTO["dominio"]
    assert dx.SIS29_SEXTO_CRUDOS_CM1["A1"] == pytest.approx(742.7175, abs=0.01)


def test_sis30_sexto_desde_exomol():
    # Ajuste a sexto orden (grado 7 vibracional + jj^7): niveles spot del
    # fichero UCTY (30Si32S) y transicion R(0) a traves del motor de sexto orden.
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.nivel_sis30_sexto_cm1(1, 1) == pytest.approx(731.802845, abs=0.05)
    assert dx.nivel_sis30_sexto_cm1(3, 5) == pytest.approx(2187.365711, abs=0.05)
    r = _calc("niveles_moleculares_sexto_orden", dx.entrada_sis30_sexto_orden(0, 0, "R"))
    assert r.ok
    assert 1.0 / (r.valores["lambda_m"] * 100.0) == pytest.approx(731.802845, abs=0.05)


def test_sis30_sexto_dominio_declarado():
    # Dominio v<=9/J<=40 validado (vibracional grado 7 sobre v<=12), como el SiS principal.
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.PROCEDENCIA_SIS30_SEXTO["residuo_max_cm1_dominio_v9_J40"] == pytest.approx(0.00583316776828724, rel=1e-9)
    assert "v<=9" in dx.PROCEDENCIA_SIS30_SEXTO["dominio"]
    assert dx.SIS30_SEXTO_CRUDOS_CM1["A1"] == pytest.approx(736.2072, abs=0.01)


def test_sis2834_sexto_desde_exomol():
    # Ajuste a sexto orden (grado 7 vibracional + jj^7): niveles spot del
    # fichero UCTY (28Si34S) y transicion R(0) a traves del motor de sexto orden.
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.nivel_sis2834_sexto_cm1(1, 1) == pytest.approx(734.855522, abs=0.05)
    assert dx.nivel_sis2834_sexto_cm1(3, 5) == pytest.approx(2196.455564, abs=0.05)
    r = _calc("niveles_moleculares_sexto_orden", dx.entrada_sis2834_sexto_orden(0, 0, "R"))
    assert r.ok
    assert 1.0 / (r.valores["lambda_m"] * 100.0) == pytest.approx(734.855522, abs=0.05)


def test_sis2834_sexto_dominio_declarado():
    # Dominio v<=9/J<=40 validado (vibracional grado 7 sobre v<=12), como el SiS principal.
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.PROCEDENCIA_SIS2834_SEXTO["residuo_max_cm1_dominio_v9_J40"] == pytest.approx(0.005969410791294649, rel=1e-9)
    assert "v<=9" in dx.PROCEDENCIA_SIS2834_SEXTO["dominio"]
    assert dx.SIS2834_SEXTO_CRUDOS_CM1["A1"] == pytest.approx(739.2969, abs=0.01)


def test_sis2934_sexto_desde_exomol():
    # Ajuste a sexto orden (grado 7 vibracional + jj^7): niveles spot del
    # fichero UCTY (29Si34S) y transicion R(0) a traves del motor de sexto orden.
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.nivel_sis2934_sexto_cm1(1, 1) == pytest.approx(727.913536, abs=0.05)
    assert dx.nivel_sis2934_sexto_cm1(3, 5) == pytest.approx(2175.783906, abs=0.05)
    r = _calc("niveles_moleculares_sexto_orden", dx.entrada_sis2934_sexto_orden(0, 0, "R"))
    assert r.ok
    assert 1.0 / (r.valores["lambda_m"] * 100.0) == pytest.approx(727.913536, abs=0.05)


def test_sis2934_sexto_dominio_declarado():
    # Dominio v<=9/J<=40 validado (vibracional grado 7 sobre v<=12), como el SiS principal.
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.PROCEDENCIA_SIS2934_SEXTO["residuo_max_cm1_dominio_v9_J40"] == pytest.approx(0.005684844431016245, rel=1e-9)
    assert "v<=9" in dx.PROCEDENCIA_SIS2934_SEXTO["dominio"]
    assert dx.SIS2934_SEXTO_CRUDOS_CM1["A1"] == pytest.approx(732.2710, abs=0.01)


def test_sis3034_sexto_desde_exomol():
    # Ajuste a sexto orden (grado 7 vibracional + jj^7): niveles spot del
    # fichero UCTY (30Si34S) y transicion R(0) a traves del motor de sexto orden.
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.nivel_sis3034_sexto_cm1(1, 1) == pytest.approx(721.387691, abs=0.05)
    assert dx.nivel_sis3034_sexto_cm1(3, 5) == pytest.approx(2156.350113, abs=0.05)
    r = _calc("niveles_moleculares_sexto_orden", dx.entrada_sis3034_sexto_orden(0, 0, "R"))
    assert r.ok
    assert 1.0 / (r.valores["lambda_m"] * 100.0) == pytest.approx(721.387691, abs=0.05)


def test_sis3034_sexto_dominio_declarado():
    # Dominio v<=9/J<=40 validado (vibracional grado 7 sobre v<=12), como el SiS principal.
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.PROCEDENCIA_SIS3034_SEXTO["residuo_max_cm1_dominio_v9_J40"] == pytest.approx(0.00544329610420391, rel=1e-9)
    assert "v<=9" in dx.PROCEDENCIA_SIS3034_SEXTO["dominio"]
    assert dx.SIS3034_SEXTO_CRUDOS_CM1["A1"] == pytest.approx(725.6667, abs=0.01)


def test_sis2836_sexto_desde_exomol():
    # Ajuste a sexto orden (grado 7 vibracional + jj^7): niveles spot del
    # fichero UCTY (28Si36S) y transicion R(0) a traves del motor de sexto orden.
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.nivel_sis2836_sexto_cm1(1, 1) == pytest.approx(725.62849, abs=0.05)
    assert dx.nivel_sis2836_sexto_cm1(3, 5) == pytest.approx(2168.979171, abs=0.05)
    r = _calc("niveles_moleculares_sexto_orden", dx.entrada_sis2836_sexto_orden(0, 0, "R"))
    assert r.ok
    assert 1.0 / (r.valores["lambda_m"] * 100.0) == pytest.approx(725.62849, abs=0.05)


def test_sis2836_sexto_dominio_declarado():
    # Dominio v<=9/J<=40 validado (vibracional grado 7 sobre v<=12), como el SiS principal.
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.PROCEDENCIA_SIS2836_SEXTO["residuo_max_cm1_dominio_v9_J40"] == pytest.approx(0.005619451844722789, rel=1e-9)
    assert "v<=9" in dx.PROCEDENCIA_SIS2836_SEXTO["dominio"]
    assert dx.SIS2836_SEXTO_CRUDOS_CM1["A1"] == pytest.approx(729.9583, abs=0.01)


def test_sis2936_sexto_desde_exomol():
    # Ajuste a sexto orden (grado 7 vibracional + jj^7): niveles spot del
    # fichero UCTY (29Si36S) y transicion R(0) a traves del motor de sexto orden.
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.nivel_sis2936_sexto_cm1(1, 1) == pytest.approx(718.59574, abs=0.05)
    assert dx.nivel_sis2936_sexto_cm1(3, 5) == pytest.approx(2148.035227, abs=0.05)
    r = _calc("niveles_moleculares_sexto_orden", dx.entrada_sis2936_sexto_orden(0, 0, "R"))
    assert r.ok
    assert 1.0 / (r.valores["lambda_m"] * 100.0) == pytest.approx(718.59574, abs=0.05)


def test_sis2936_sexto_dominio_declarado():
    # Dominio v<=9/J<=40 validado (vibracional grado 7 sobre v<=12), como el SiS principal.
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.PROCEDENCIA_SIS2936_SEXTO["residuo_max_cm1_dominio_v9_J40"] == pytest.approx(0.005350980865841848, rel=1e-9)
    assert "v<=9" in dx.PROCEDENCIA_SIS2936_SEXTO["dominio"]
    assert dx.SIS2936_SEXTO_CRUDOS_CM1["A1"] == pytest.approx(722.8415, abs=0.01)


def test_sis3036_sexto_desde_exomol():
    # Ajuste a sexto orden (grado 7 vibracional + jj^7): niveles spot del
    # fichero UCTY (30Si36S) y transicion R(0) a traves del motor de sexto orden.
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.nivel_sis3036_sexto_cm1(1, 1) == pytest.approx(711.982985, abs=0.05)
    assert dx.nivel_sis3036_sexto_cm1(3, 5) == pytest.approx(2128.340629, abs=0.05)
    r = _calc("niveles_moleculares_sexto_orden", dx.entrada_sis3036_sexto_orden(0, 0, "R"))
    assert r.ok
    assert 1.0 / (r.valores["lambda_m"] * 100.0) == pytest.approx(711.982985, abs=0.05)


def test_sis3036_sexto_dominio_declarado():
    # Dominio v<=9/J<=40 validado (vibracional grado 7 sobre v<=12), como el SiS principal.
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.PROCEDENCIA_SIS3036_SEXTO["residuo_max_cm1_dominio_v9_J40"] == pytest.approx(0.005101662083689007, rel=1e-9)
    assert "v<=9" in dx.PROCEDENCIA_SIS3036_SEXTO["dominio"]
    assert dx.SIS3036_SEXTO_CRUDOS_CM1["A1"] == pytest.approx(716.1505, abs=0.01)


def test_sis2833_sexto_desde_exomol():
    # Ajuste a sexto orden (grado 7 vibracional + jj^7): niveles spot del
    # fichero UCTY (28Si33S) y transicion R(0) a traves del motor de sexto orden.
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.nivel_sis2833_sexto_cm1(1, 1) == pytest.approx(739.822875, abs=0.05)
    assert dx.nivel_sis2833_sexto_cm1(3, 5) == pytest.approx(2211.246328, abs=0.05)
    r = _calc("niveles_moleculares_sexto_orden", dx.entrada_sis2833_sexto_orden(0, 0, "R"))
    assert r.ok
    assert 1.0 / (r.valores["lambda_m"] * 100.0) == pytest.approx(739.822875, abs=0.05)


def test_sis2833_sexto_dominio_declarado():
    # Dominio v<=9/J<=40 validado (vibracional grado 7 sobre v<=12), como el SiS principal.
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.PROCEDENCIA_SIS2833_SEXTO["residuo_max_cm1_dominio_v9_J40"] == pytest.approx(0.006181899741932284, rel=1e-9)
    assert "v<=9" in dx.PROCEDENCIA_SIS2833_SEXTO["dominio"]
    assert dx.SIS2833_SEXTO_CRUDOS_CM1["A1"] == pytest.approx(744.3248, abs=0.01)


def test_sis2933_sexto_desde_exomol():
    # Ajuste a sexto orden (grado 7 vibracional + jj^7): niveles spot del
    # fichero UCTY (29Si33S) y transicion R(0) a traves del motor de sexto orden.
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.nivel_sis2933_sexto_cm1(1, 1) == pytest.approx(732.928795, abs=0.05)
    assert dx.nivel_sis2933_sexto_cm1(3, 5) == pytest.approx(2190.718443, abs=0.05)
    r = _calc("niveles_moleculares_sexto_orden", dx.entrada_sis2933_sexto_orden(0, 0, "R"))
    assert r.ok
    assert 1.0 / (r.valores["lambda_m"] * 100.0) == pytest.approx(732.928795, abs=0.05)


def test_sis2933_sexto_dominio_declarado():
    # Dominio v<=9/J<=40 validado (vibracional grado 7 sobre v<=12), como el SiS principal.
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.PROCEDENCIA_SIS2933_SEXTO["residuo_max_cm1_dominio_v9_J40"] == pytest.approx(0.005907861958803551, rel=1e-9)
    assert "v<=9" in dx.PROCEDENCIA_SIS2933_SEXTO["dominio"]
    assert dx.SIS2933_SEXTO_CRUDOS_CM1["A1"] == pytest.approx(737.3467, abs=0.01)


def test_sis3033_sexto_desde_exomol():
    # Ajuste a sexto orden (grado 7 vibracional + jj^7): niveles spot del
    # fichero UCTY (30Si33S) y transicion R(0) a traves del motor de sexto orden.
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.nivel_sis3033_sexto_cm1(1, 1) == pytest.approx(726.448854, abs=0.05)
    assert dx.nivel_sis3033_sexto_cm1(3, 5) == pytest.approx(2171.422331, abs=0.05)
    r = _calc("niveles_moleculares_sexto_orden", dx.entrada_sis3033_sexto_orden(0, 0, "R"))
    assert r.ok
    assert 1.0 / (r.valores["lambda_m"] * 100.0) == pytest.approx(726.448854, abs=0.05)


def test_sis3033_sexto_dominio_declarado():
    # Dominio v<=9/J<=40 validado (vibracional grado 7 sobre v<=12), como el SiS principal.
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.PROCEDENCIA_SIS3033_SEXTO["residuo_max_cm1_dominio_v9_J40"] == pytest.approx(0.005639993994009274, rel=1e-9)
    assert "v<=9" in dx.PROCEDENCIA_SIS3033_SEXTO["dominio"]
    assert dx.SIS3033_SEXTO_CRUDOS_CM1["A1"] == pytest.approx(730.7885, abs=0.01)


def test_si29o_sexto_desde_exomol():
    # Ajuste a sexto orden (grado 7 vibracional + jj^7): niveles spot del
    # fichero EBJT (29Si16O) y transicion R(0) a traves del motor de sexto orden.
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.nivel_si29o_sexto_cm1(1, 1) == pytest.approx(1223.372591, abs=0.05)
    assert dx.nivel_si29o_sexto_cm1(3, 5) == pytest.approx(3651.66006, abs=0.05)
    r = _calc("niveles_moleculares_sexto_orden", dx.entrada_si29o_sexto_orden(0, 0, "R"))
    assert r.ok
    assert 1.0 / (r.valores["lambda_m"] * 100.0) == pytest.approx(1223.372591, abs=0.05)


def test_si29o_sexto_dominio_declarado():
    # Dominio v<=9/J<=40 validado (vibracional grado 7 sobre v<=12), como el SiO principal.
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.PROCEDENCIA_SI29O_SEXTO["residuo_max_cm1_dominio_v9_J40"] == pytest.approx(0.05090100456163782, rel=1e-9)
    assert "v<=9" in dx.PROCEDENCIA_SI29O_SEXTO["dominio"]
    assert dx.SI29O_SEXTO_CRUDOS_CM1["A1"] == pytest.approx(1233.7351, abs=0.01)


def test_si30o_sexto_desde_exomol():
    # Ajuste a sexto orden (grado 7 vibracional + jj^7): niveles spot del
    # fichero EBJT (30Si16O) y transicion R(0) a traves del motor de sexto orden.
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.nivel_si30o_sexto_cm1(1, 1) == pytest.approx(1216.173673, abs=0.05)
    assert dx.nivel_si30o_sexto_cm1(3, 5) == pytest.approx(3630.283339, abs=0.05)
    r = _calc("niveles_moleculares_sexto_orden", dx.entrada_si30o_sexto_orden(0, 0, "R"))
    assert r.ok
    assert 1.0 / (r.valores["lambda_m"] * 100.0) == pytest.approx(1216.173673, abs=0.05)


def test_si30o_sexto_dominio_declarado():
    # Dominio v<=9/J<=40 validado (vibracional grado 7 sobre v<=12), como el SiO principal.
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.PROCEDENCIA_SI30O_SEXTO["residuo_max_cm1_dominio_v9_J40"] == pytest.approx(0.04981080283710071, rel=1e-9)
    assert "v<=9" in dx.PROCEDENCIA_SI30O_SEXTO["dominio"]
    assert dx.SI30O_SEXTO_CRUDOS_CM1["A1"] == pytest.approx(1226.4136, abs=0.01)


def test_si28o18_sexto_desde_exomol():
    # Ajuste a sexto orden (grado 7 vibracional + jj^7): niveles spot del
    # fichero EBJT (28Si18O) y transicion R(0) a traves del motor de sexto orden.
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.nivel_si28o18_sexto_cm1(1, 1) == pytest.approx(1187.010228, abs=0.05)
    assert dx.nivel_si28o18_sexto_cm1(3, 5) == pytest.approx(3543.670461, abs=0.05)
    r = _calc("niveles_moleculares_sexto_orden", dx.entrada_si28o18_sexto_orden(0, 0, "R"))
    assert r.ok
    assert 1.0 / (r.valores["lambda_m"] * 100.0) == pytest.approx(1187.010228, abs=0.05)


def test_si28o18_sexto_dominio_declarado():
    # Dominio v<=9/J<=40 validado (vibracional grado 7 sobre v<=12), como el SiO principal.
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.PROCEDENCIA_SI28O18_SEXTO["residuo_max_cm1_dominio_v9_J40"] == pytest.approx(0.045228958083043835, rel=1e-9)
    assert "v<=9" in dx.PROCEDENCIA_SI28O18_SEXTO["dominio"]
    assert dx.SI28O18_SEXTO_CRUDOS_CM1["A1"] == pytest.approx(1196.7608, abs=0.01)


def test_si28o17_sexto_desde_exomol():
    # Ajuste a sexto orden (grado 7 vibracional + jj^7): niveles spot del
    # fichero EBJT (28Si17O) y transicion R(0) a traves del motor de sexto orden.
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.nivel_si28o17_sexto_cm1(1, 1) == pytest.approx(1207.893465, abs=0.05)
    assert dx.nivel_si28o17_sexto_cm1(3, 5) == pytest.approx(3605.694113, abs=0.05)
    r = _calc("niveles_moleculares_sexto_orden", dx.entrada_si28o17_sexto_orden(0, 0, "R"))
    assert r.ok
    assert 1.0 / (r.valores["lambda_m"] * 100.0) == pytest.approx(1207.893465, abs=0.05)


def test_si28o17_sexto_dominio_declarado():
    # Dominio v<=9/J<=40 validado (vibracional grado 7 sobre v<=12), como el SiO principal.
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.PROCEDENCIA_SI28O17_SEXTO["residuo_max_cm1_dominio_v9_J40"] == pytest.approx(0.04848822713483969, rel=1e-9)
    assert "v<=9" in dx.PROCEDENCIA_SI28O17_SEXTO["dominio"]
    assert dx.SI28O17_SEXTO_CRUDOS_CM1["A1"] == pytest.approx(1217.9933, abs=0.01)


def test_pn15_sexto_desde_exomol():
    # Ajuste a sexto orden (grado 7 vibracional + jj^7): niveles spot del
    # fichero YYLT (31P15N) y transicion R(0) a traves del motor de sexto orden.
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.nivel_pn15_sexto_cm1(1, 1) == pytest.approx(1294.309437, abs=0.05)
    assert dx.nivel_pn15_sexto_cm1(3, 5) == pytest.approx(3860.752007, abs=0.05)
    r = _calc("niveles_moleculares_sexto_orden", dx.entrada_pn15_sexto_orden(0, 0, "R"))
    assert r.ok
    assert 1.0 / (r.valores["lambda_m"] * 100.0) == pytest.approx(1294.309437, abs=0.05)


def test_pn15_sexto_dominio_declarado():
    # Dominio v<=9/J<=40 validado (vibracional grado 7 sobre v<=12), como el PN principal.
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.PROCEDENCIA_PN15_SEXTO["residuo_max_cm1_dominio_v9_J40"] == pytest.approx(0.2824943893319869, rel=1e-9)
    assert "v<=9" in dx.PROCEDENCIA_PN15_SEXTO["dominio"]
    assert dx.PN15_SEXTO_CRUDOS_CM1["A1"] == pytest.approx(1306.0408, abs=0.01)


def test_mg25o_sexto_desde_exomol():
    # Extension a sexto orden en dominio bajo (rotacional jj^7; vibracional
    # grado 5 sobre v<=5 como en cuarto): niveles spot del fichero LiTY
    # (25Mg16O) y transicion R(0) por el motor de sexto orden.
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.nivel_mg25o_sexto_cm1(1, 1) == pytest.approx(769.703463, abs=0.05)
    assert dx.nivel_mg25o_sexto_cm1(3, 5) == pytest.approx(2291.537123, abs=0.05)
    r = _calc("niveles_moleculares_sexto_orden", dx.entrada_mg25o_sexto_orden(0, 0, "R"))
    assert r.ok
    assert 1.0 / (r.valores["lambda_m"] * 100.0) == pytest.approx(769.703463, abs=0.05)


def test_mg25o_sexto_dominio_declarado():
    # Dominio bajo v<=4/J<=20 validado (vibracional grado 5 sobre v<=5), como el MgO principal a cuarto orden.
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.PROCEDENCIA_MG25O_SEXTO["residuo_max_cm1_dominio_v4_J20"] == pytest.approx(0.1261977968474639, rel=1e-9)
    assert "v<=4" in dx.PROCEDENCIA_MG25O_SEXTO["dominio"]
    assert dx.MG25O_SEXTO_CRUDOS_CM1["A1"] == pytest.approx(775.9373, abs=0.01)
    assert dx.MG25O_SEXTO_CRUDOS_CM1["A6"] == 0.0 and dx.MG25O_SEXTO_CRUDOS_CM1["A7"] == 0.0


def test_mg26o_sexto_desde_exomol():
    # Extension a sexto orden en dominio bajo (rotacional jj^7; vibracional
    # grado 5 sobre v<=5 como en cuarto): niveles spot del fichero LiTY
    # (26Mg16O) y transicion R(0) por el motor de sexto orden.
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.nivel_mg26o_sexto_cm1(1, 1) == pytest.approx(763.98749, abs=0.05)
    assert dx.nivel_mg26o_sexto_cm1(3, 5) == pytest.approx(2274.682954, abs=0.05)
    r = _calc("niveles_moleculares_sexto_orden", dx.entrada_mg26o_sexto_orden(0, 0, "R"))
    assert r.ok
    assert 1.0 / (r.valores["lambda_m"] * 100.0) == pytest.approx(763.98749, abs=0.05)


def test_mg26o_sexto_dominio_declarado():
    # Dominio bajo v<=4/J<=20 validado (vibracional grado 5 sobre v<=5), como el MgO principal a cuarto orden.
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.PROCEDENCIA_MG26O_SEXTO["residuo_max_cm1_dominio_v4_J20"] == pytest.approx(0.09922097122489504, rel=1e-9)
    assert "v<=4" in dx.PROCEDENCIA_MG26O_SEXTO["dominio"]
    assert dx.MG26O_SEXTO_CRUDOS_CM1["A1"] == pytest.approx(770.1496, abs=0.01)
    assert dx.MG26O_SEXTO_CRUDOS_CM1["A6"] == 0.0 and dx.MG26O_SEXTO_CRUDOS_CM1["A7"] == 0.0


def test_mg24o18_sexto_desde_exomol():
    # Extension a sexto orden en dominio bajo (rotacional jj^7; vibracional
    # grado 5 sobre v<=5 como en cuarto): niveles spot del fichero LiTY
    # (24Mg18O) y transicion R(0) por el motor de sexto orden.
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.nivel_mg24o18_sexto_cm1(1, 1) == pytest.approx(762.161468, abs=0.05)
    assert dx.nivel_mg24o18_sexto_cm1(3, 5) == pytest.approx(2269.297239, abs=0.05)
    r = _calc("niveles_moleculares_sexto_orden", dx.entrada_mg24o18_sexto_orden(0, 0, "R"))
    assert r.ok
    assert 1.0 / (r.valores["lambda_m"] * 100.0) == pytest.approx(762.161468, abs=0.05)


def test_mg24o18_sexto_dominio_declarado():
    # Dominio bajo v<=4/J<=20 validado (vibracional grado 5 sobre v<=5), como el MgO principal a cuarto orden.
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.PROCEDENCIA_MG24O18_SEXTO["residuo_max_cm1_dominio_v4_J20"] == pytest.approx(0.0920895438680418, rel=1e-9)
    assert "v<=4" in dx.PROCEDENCIA_MG24O18_SEXTO["dominio"]
    assert dx.MG24O18_SEXTO_CRUDOS_CM1["A1"] == pytest.approx(768.2837, abs=0.01)
    assert dx.MG24O18_SEXTO_CRUDOS_CM1["A6"] == 0.0 and dx.MG24O18_SEXTO_CRUDOS_CM1["A7"] == 0.0


def test_mgo_sexto_desde_exomol():
    # Extension a sexto orden en dominio bajo (rotacional jj^7; vibracional
    # grado 5 sobre v<=5 como en cuarto): niveles spot del fichero LiTY
    # (MgO principal) y transicion R(0) por el motor de sexto orden.
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.nivel_mgo_sexto_cm1(1, 1) == pytest.approx(775.87108, abs=0.05)
    assert dx.nivel_mgo_sexto_cm1(3, 5) == pytest.approx(2309.714329, abs=0.05)
    r = _calc("niveles_moleculares_sexto_orden", dx.entrada_mgo_sexto_orden(0, 0, "R"))
    assert r.ok
    assert 1.0 / (r.valores["lambda_m"] * 100.0) == pytest.approx(775.87108, abs=0.05)


def test_mgo_sexto_dominio_declarado():
    # Dominio bajo v<=4/J<=20 validado (vibracional grado 5 sobre v<=5), como el MgO a cuarto orden.
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.PROCEDENCIA_MGO_SEXTO["residuo_max_cm1_dominio_v4_J20"] == pytest.approx(0.16551486824573658, rel=1e-9)
    assert "v<=4" in dx.PROCEDENCIA_MGO_SEXTO["dominio"]
    assert dx.MGO_SEXTO_CRUDOS_CM1["A1"] == pytest.approx(782.0621, abs=0.01)
    assert dx.MGO_SEXTO_CRUDOS_CM1["A6"] == 0.0 and dx.MGO_SEXTO_CRUDOS_CM1["A7"] == 0.0


def test_licl37_sexto_desde_exomol():
    # Ajuste a sexto orden (grado 7 vibracional sobre v<=11 + jj^7): niveles
    # spot del fichero MoLLIST (7Li37Cl) y transicion R(0) por el motor de sexto orden.
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.nivel_licl37_sexto_cm1(1, 1) == pytest.approx(632.623, abs=0.05)
    assert dx.nivel_licl37_sexto_cm1(3, 5) == pytest.approx(1887.986, abs=0.05)
    r = _calc("niveles_moleculares_sexto_orden", dx.entrada_licl37_sexto_orden(0, 0, "R"))
    assert r.ok
    assert 1.0 / (r.valores["lambda_m"] * 100.0) == pytest.approx(632.623, abs=0.05)


def test_licl37_sexto_dominio_declarado():
    # Dominio v<=4/J<=20 validado (vibracional grado 7 sobre v<=11), como el LiCl principal.
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.PROCEDENCIA_LICL37_SEXTO["residuo_max_cm1_dominio_v4_J20"] == pytest.approx(0.0468787432478166, rel=1e-9)
    assert "v<=4" in dx.PROCEDENCIA_LICL37_SEXTO["dominio"]
    assert dx.LICL37_SEXTO_CRUDOS_CM1["A1"] == pytest.approx(640.0502, abs=0.01)


def test_alcl37_sexto_desde_exomol():
    # Ajuste a sexto orden (grado 7 vibracional sobre v<=11 + jj^7): niveles
    # spot del fichero MoLLIST (27Al37Cl) y transicion R(0) por el motor de sexto orden.
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.nivel_alcl37_sexto_cm1(1, 1) == pytest.approx(472.46447, abs=0.05)
    assert dx.nivel_alcl37_sexto_cm1(3, 5) == pytest.approx(1410.85703, abs=0.05)
    r = _calc("niveles_moleculares_sexto_orden", dx.entrada_alcl37_sexto_orden(0, 0, "R"))
    assert r.ok
    assert 1.0 / (r.valores["lambda_m"] * 100.0) == pytest.approx(472.46447, abs=0.05)


def test_alcl37_sexto_dominio_declarado():
    # Dominio v<=9/J<=40 validado (vibracional grado 7 sobre v<=11), como el AlCl principal.
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.PROCEDENCIA_ALCL37_SEXTO["residuo_max_cm1_dominio_v9_J40"] == pytest.approx(0.09254708516527899, rel=1e-9)
    assert "v<=9" in dx.PROCEDENCIA_ALCL37_SEXTO["dominio"]
    assert dx.ALCL37_SEXTO_CRUDOS_CM1["A1"] == pytest.approx(476.0763, abs=0.01)


def test_lif6_sexto_desde_exomol():
    # Ajuste a sexto orden (grado 7 vibracional sobre v<=11 + jj^7): niveles
    # spot del fichero MoLLIST (6Li19F) y transicion R(0) por el motor de sexto orden.
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.nivel_lif6_sexto_cm1(1, 1) == pytest.approx(949.066, abs=0.05)
    assert dx.nivel_lif6_sexto_cm1(3, 5) == pytest.approx(2828.101, abs=0.05)
    r = _calc("niveles_moleculares_sexto_orden", dx.entrada_lif6_sexto_orden(0, 0, "R"))
    assert r.ok
    assert 1.0 / (r.valores["lambda_m"] * 100.0) == pytest.approx(949.066, abs=0.05)


def test_lif6_sexto_dominio_declarado():
    # Dominio v<=4/J<=20 validado (vibracional grado 7 sobre v<=11), como el LiF principal.
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.PROCEDENCIA_LIF6_SEXTO["residuo_max_cm1_dominio_v4_J20"] == pytest.approx(0.22432686793945322, rel=1e-9)
    assert "v<=4" in dx.PROCEDENCIA_LIF6_SEXTO["dominio"]
    assert dx.LIF6_SEXTO_CRUDOS_CM1["A1"] == pytest.approx(964.3046, abs=0.01)


def test_licl6_sexto_desde_exomol():
    # Ajuste a sexto orden (grado 7 vibracional sobre v<=11 + jj^7): niveles
    # spot del fichero MoLLIST (6Li35Cl) y transicion R(0) por el motor de sexto orden.
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.nivel_licl6_sexto_cm1(1, 1) == pytest.approx(677.538, abs=0.05)
    assert dx.nivel_licl6_sexto_cm1(3, 5) == pytest.approx(2021.251, abs=0.05)
    r = _calc("niveles_moleculares_sexto_orden", dx.entrada_licl6_sexto_orden(0, 0, "R"))
    assert r.ok
    assert 1.0 / (r.valores["lambda_m"] * 100.0) == pytest.approx(677.538, abs=0.05)


def test_licl6_sexto_dominio_declarado():
    # Dominio v<=4/J<=20 validado (vibracional grado 7 sobre v<=11), como el LiCl principal.
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.PROCEDENCIA_LICL6_SEXTO["residuo_max_cm1_dominio_v4_J20"] == pytest.approx(0.06198861401480826, rel=1e-9)
    assert "v<=4" in dx.PROCEDENCIA_LICL6_SEXTO["dominio"]
    assert dx.LICL6_SEXTO_CRUDOS_CM1["A1"] == pytest.approx(686.0643, abs=0.01)


def test_li6cl37_sexto_desde_exomol():
    # Ajuste a sexto orden (grado 7 vibracional sobre v<=11 + jj^7): niveles
    # spot del fichero MoLLIST (6Li37Cl) y transicion R(0) por el motor de sexto orden.
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.nivel_li6cl37_sexto_cm1(1, 1) == pytest.approx(674.88, abs=0.05)
    assert dx.nivel_li6cl37_sexto_cm1(3, 5) == pytest.approx(2013.369, abs=0.05)
    r = _calc("niveles_moleculares_sexto_orden", dx.entrada_li6cl37_sexto_orden(0, 0, "R"))
    assert r.ok
    assert 1.0 / (r.valores["lambda_m"] * 100.0) == pytest.approx(674.88, abs=0.05)


def test_li6cl37_sexto_dominio_declarado():
    # Dominio v<=4/J<=20 validado (vibracional grado 7 sobre v<=11), como el LiCl principal.
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.PROCEDENCIA_LI6CL37_SEXTO["residuo_max_cm1_dominio_v4_J20"] == pytest.approx(0.0639985075840741, rel=1e-9)
    assert "v<=4" in dx.PROCEDENCIA_LI6CL37_SEXTO["dominio"]
    assert dx.LI6CL37_SEXTO_CRUDOS_CM1["A1"] == pytest.approx(683.3429, abs=0.01)


def test_kf41_sexto_desde_exomol():
    # Ajuste a sexto orden (grado 7 vibracional sobre v<=10 + jj^7): niveles
    # spot del fichero MoLLIST (41K19F) y transicion R(0) por el motor de sexto orden.
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.nivel_kf41_sexto_cm1(1, 1) == pytest.approx(418.592989, abs=0.05)
    assert dx.nivel_kf41_sexto_cm1(3, 5) == pytest.approx(1248.012435, abs=0.05)
    r = _calc("niveles_moleculares_sexto_orden", dx.entrada_kf41_sexto_orden(0, 0, "R"))
    assert r.ok
    assert 1.0 / (r.valores["lambda_m"] * 100.0) == pytest.approx(418.592989, abs=0.05)


def test_kf41_sexto_dominio_declarado():
    # Dominio v<=9/J<=40 validado (vibracional grado 7 sobre v<=10), como el KF principal.
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.PROCEDENCIA_KF41_SEXTO["residuo_max_cm1_dominio_v9_J40"] == pytest.approx(0.14563624433958466, rel=1e-9)
    assert "v<=9" in dx.PROCEDENCIA_KF41_SEXTO["dominio"]
    assert dx.KF41_SEXTO_CRUDOS_CM1["A1"] == pytest.approx(422.84, abs=0.01)


def test_kf_sexto_desde_exomol():
    # Ajuste a sexto orden (grado 7 vibracional sobre v<=10 + jj^7): niveles
    # spot del fichero MoLLIST (KF principal) y transicion R(0) por el motor de sexto orden.
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.nivel_kf_sexto_cm1(1, 1) == pytest.approx(421.945699, abs=0.05)
    assert dx.nivel_kf_sexto_cm1(3, 5) == pytest.approx(1257.944893, abs=0.05)
    r = _calc("niveles_moleculares_sexto_orden", dx.entrada_kf_sexto_orden(0, 0, "R"))
    assert r.ok
    assert 1.0 / (r.valores["lambda_m"] * 100.0) == pytest.approx(421.945699, abs=0.05)


def test_kf_sexto_dominio_declarado():
    # Dominio v<=9/J<=40 validado (vibracional grado 7 sobre v<=10), como el KF a cuarto orden.
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.PROCEDENCIA_KF_SEXTO["residuo_max_cm1_dominio_v9_J40"] == pytest.approx(0.14961724693603173, rel=1e-9)
    assert "v<=9" in dx.PROCEDENCIA_KF_SEXTO["dominio"]
    assert dx.KF_SEXTO_CRUDOS_CM1["A1"] == pytest.approx(426.2804, abs=0.01)


def test_alcl_sexto_desde_exomol():
    # Ajuste a sexto orden (grado 7 vibracional sobre v<=11 + jj^7): niveles
    # spot del fichero MoLLIST (AlCl principal) y transicion R(0) por el motor de sexto orden.
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.nivel_alcl_sexto_cm1(1, 1) == pytest.approx(478.07739, abs=0.05)
    assert dx.nivel_alcl_sexto_cm1(3, 5) == pytest.approx(1427.53904, abs=0.05)
    r = _calc("niveles_moleculares_sexto_orden", dx.entrada_alcl_sexto_orden(0, 0, "R"))
    assert r.ok
    assert 1.0 / (r.valores["lambda_m"] * 100.0) == pytest.approx(478.07739, abs=0.05)


def test_alcl_sexto_dominio_declarado():
    # Dominio v<=9/J<=40 validado (vibracional grado 7 sobre v<=11), como el AlCl a cuarto orden.
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.PROCEDENCIA_ALCL_SEXTO["residuo_max_cm1_dominio_v9_J40"] == pytest.approx(0.09716082619979716, rel=1e-9)
    assert "v<=9" in dx.PROCEDENCIA_ALCL_SEXTO["dominio"]
    assert dx.ALCL_SEXTO_CRUDOS_CM1["A1"] == pytest.approx(481.7761, abs=0.01)


def test_lif_sexto_desde_exomol():
    # Ajuste a sexto orden (grado 7 vibracional sobre v<=11 + jj^7): niveles
    # spot del fichero MoLLIST (LiF principal) y transicion R(0) por el motor de sexto orden.
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.nivel_lif_sexto_cm1(1, 1) == pytest.approx(896.97, abs=0.05)
    assert dx.nivel_lif_sexto_cm1(3, 5) == pytest.approx(2673.887, abs=0.05)
    r = _calc("niveles_moleculares_sexto_orden", dx.entrada_lif_sexto_orden(0, 0, "R"))
    assert r.ok
    assert 1.0 / (r.valores["lambda_m"] * 100.0) == pytest.approx(896.97, abs=0.05)


def test_lif_sexto_dominio_declarado():
    # Dominio v<=4/J<=20 validado (vibracional grado 7 sobre v<=11), como el LiF a cuarto orden.
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.PROCEDENCIA_LIF_SEXTO["residuo_max_cm1_dominio_v4_J20"] == pytest.approx(0.16396663023942892, rel=1e-9)
    assert "v<=4" in dx.PROCEDENCIA_LIF_SEXTO["dominio"]
    assert dx.LIF_SEXTO_CRUDOS_CM1["A1"] == pytest.approx(910.57, abs=0.01)


def test_naf_sexto_desde_exomol():
    # Ajuste a sexto orden (grado 7 vibracional sobre v<=10 + jj^7): niveles
    # spot del fichero MoLLIST (NaF principal) y transicion R(0) por el motor de sexto orden.
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.nivel_naf_sexto_cm1(1, 1) == pytest.approx(529.4274, abs=0.05)
    assert dx.nivel_naf_sexto_cm1(3, 5) == pytest.approx(1577.4885, abs=0.05)
    r = _calc("niveles_moleculares_sexto_orden", dx.entrada_naf_sexto_orden(0, 0, "R"))
    assert r.ok
    assert 1.0 / (r.valores["lambda_m"] * 100.0) == pytest.approx(529.4274, abs=0.05)


def test_naf_sexto_dominio_declarado():
    # Dominio v<=4/J<=20 validado (vibracional grado 7 sobre v<=10), como el NaF a cuarto orden.
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.PROCEDENCIA_NAF_SEXTO["residuo_max_cm1_dominio_v4_J20"] == pytest.approx(0.021462983895162324, rel=1e-9)
    assert "v<=4" in dx.PROCEDENCIA_NAF_SEXTO["dominio"]
    assert dx.NAF_SEXTO_CRUDOS_CM1["A1"] == pytest.approx(535.66, abs=0.01)


def test_licl_sexto_desde_exomol():
    # Ajuste a sexto orden (grado 7 vibracional sobre v<=11 + jj^7): niveles
    # spot del fichero MoLLIST (LiCl principal) y transicion R(0) por el motor de sexto orden.
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.nivel_licl_sexto_cm1(1, 1) == pytest.approx(635.464, abs=0.05)
    assert dx.nivel_licl_sexto_cm1(3, 5) == pytest.approx(1896.419, abs=0.05)
    r = _calc("niveles_moleculares_sexto_orden", dx.entrada_licl_sexto_orden(0, 0, "R"))
    assert r.ok
    assert 1.0 / (r.valores["lambda_m"] * 100.0) == pytest.approx(635.464, abs=0.05)


def test_licl_sexto_dominio_declarado():
    # Dominio v<=4/J<=20 validado (vibracional grado 7 sobre v<=11), como el LiCl a cuarto orden.
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.PROCEDENCIA_LICL_SEXTO["residuo_max_cm1_dominio_v4_J20"] == pytest.approx(0.03710996753534346, rel=1e-9)
    assert "v<=4" in dx.PROCEDENCIA_LICL_SEXTO["dominio"]
    assert dx.LICL_SEXTO_CRUDOS_CM1["A1"] == pytest.approx(642.9571, abs=0.01)


def test_alf_sexto_desde_exomol():
    # Ajuste a sexto orden (grado 7 vibracional sobre v<=11 + jj^7): niveles
    # spot del fichero MoLLIST (AlF principal) y transicion R(0) por el motor de sexto orden.
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.nivel_alf_sexto_cm1(1, 1) == pytest.approx(793.77781, abs=0.05)
    assert dx.nivel_alf_sexto_cm1(3, 5) == pytest.approx(2365.66232, abs=0.05)
    r = _calc("niveles_moleculares_sexto_orden", dx.entrada_alf_sexto_orden(0, 0, "R"))
    assert r.ok
    assert 1.0 / (r.valores["lambda_m"] * 100.0) == pytest.approx(793.77781, abs=0.05)


def test_alf_sexto_dominio_declarado():
    # Dominio v<=4/J<=20 validado (vibracional grado 7 sobre v<=11), como el AlF a cuarto orden.
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.PROCEDENCIA_ALF_SEXTO["residuo_max_cm1_dominio_v4_J20"] == pytest.approx(0.015544204372872628, rel=1e-9)
    assert "v<=4" in dx.PROCEDENCIA_ALF_SEXTO["dominio"]
    assert dx.ALF_SEXTO_CRUDOS_CM1["A1"] == pytest.approx(802.3225, abs=0.01)


def test_cs13_sexto_desde_exomol():
    # Extension a sexto orden en dominio minimo (rotacional jj^7 sobre v<=1;
    # vibracional grado 5 sobre v<=5 como en cuarto): niveles spot del
    # fichero JnK (13C32S) y transicion R(0) por el motor de sexto orden.
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.nivel_cs13_sexto_cm1(1, 1) == pytest.approx(1237.884152, abs=0.05)
    assert dx.nivel_cs13_sexto_cm1(0, 1) == pytest.approx(1.506231, abs=0.05)
    r = _calc("niveles_moleculares_sexto_orden", dx.entrada_cs13_sexto_orden(0, 0, "R"))
    assert r.ok
    assert 1.0 / (r.valores["lambda_m"] * 100.0) == pytest.approx(1237.884152, abs=0.05)


def test_cs13_sexto_dominio_declarado():
    # Dominio minimo v<=1/J<=40 validado (perturbacion en v=1), como el 13C32S a cuarto orden.
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.PROCEDENCIA_CS13_SEXTO["residuo_max_cm1_dominio_v1_J40"] == pytest.approx(0.11901342799728809, rel=1e-9)
    assert "v<=1" in dx.PROCEDENCIA_CS13_SEXTO["dominio"]
    assert dx.CS13_SEXTO_CRUDOS_CM1["A1"] == pytest.approx(1248.5796, abs=0.01)
    assert dx.CS13_SEXTO_CRUDOS_CM1["A6"] == 0.0 and dx.CS13_SEXTO_CRUDOS_CM1["A7"] == 0.0


def test_alh_sexto_desde_exomol():
    # Extension a sexto orden en dominio minimo (rotacional jj^7 sobre v<=1/J<=10;
    # vibracional grado 5 sobre v<=8 como en cuarto): niveles spot del fichero
    # AlHambra (AlH) y transicion R(0) por el motor de sexto orden.
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.nivel_alh_sexto_cm1(1, 1) == pytest.approx(1637.302492, abs=0.05)
    assert dx.nivel_alh_sexto_cm1(0, 1) == pytest.approx(12.591906, abs=0.05)
    r = _calc("niveles_moleculares_sexto_orden", dx.entrada_alh_sexto_orden(0, 0, "R"))
    assert r.ok
    assert 1.0 / (r.valores["lambda_m"] * 100.0) == pytest.approx(1637.302492, abs=0.05)


def test_alh_sexto_dominio_declarado():
    # Dominio minimo v<=1/J<=10 validado (v>=2 perturbado), como el AlH a cuarto orden.
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.PROCEDENCIA_ALH_SEXTO["residuo_max_cm1_dominio_v1_J10"] == pytest.approx(0.07111038687298787, rel=1e-9)
    assert "v<=1" in dx.PROCEDENCIA_ALH_SEXTO["dominio"]
    assert dx.ALH_SEXTO_CRUDOS_CM1["A1"] == pytest.approx(1682.3826, abs=0.01)
    assert dx.ALH_SEXTO_CRUDOS_CM1["A6"] == 0.0 and dx.ALH_SEXTO_CRUDOS_CM1["A7"] == 0.0


def test_lih_sexto_desde_exomol():
    # Extension a sexto orden en dominio minimo (rotacional jj^7 sobre v<=2/J<=10;
    # vibracional grado 5 sobre v<=6 como en cuarto): niveles spot del fichero
    # CLT (LiH) y transicion R(0) por el motor de sexto orden.
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.nivel_lih_sexto_cm1(1, 1) == pytest.approx(1374.877, abs=0.05)
    assert dx.nivel_lih_sexto_cm1(0, 1) == pytest.approx(14.8251, abs=0.05)
    r = _calc("niveles_moleculares_sexto_orden", dx.entrada_lih_sexto_orden(0, 0, "R"))
    assert r.ok
    assert 1.0 / (r.valores["lambda_m"] * 100.0) == pytest.approx(1374.877, abs=0.05)


def test_lih_sexto_dominio_declarado():
    # Dominio minimo v<=2/J<=10 validado (vibracional grado 5 sobre v<=6), como el LiH a cuarto orden.
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.PROCEDENCIA_LIH_SEXTO["residuo_max_cm1_dominio_v2_J10"] == pytest.approx(0.25396725808286646, rel=1e-9)
    assert "v<=2" in dx.PROCEDENCIA_LIH_SEXTO["dominio"]
    assert dx.LIH_SEXTO_CRUDOS_CM1["A1"] == pytest.approx(1406.3197, abs=0.01)
    assert dx.LIH_SEXTO_CRUDOS_CM1["A6"] == 0.0 and dx.LIH_SEXTO_CRUDOS_CM1["A7"] == 0.0


def test_c2_sexto_desde_exomol():
    # Niveles transcritos de 8states (C2 X1Sigmag+): (1,2)=1838.238745,
    # (0,2)=10.874961 cm-1. Tolerancia 0.05 cm-1 en niveles spot dentro del
    # dominio declarado (residuo maximo del ajuste en el dominio: ver procedencia).
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.nivel_c2_sexto_cm1(1, 2) == pytest.approx(1838.238745, abs=0.05)
    assert dx.nivel_c2_sexto_cm1(0, 2) == pytest.approx(10.874961, abs=0.05)
    assert dx.PROCEDENCIA_C2_SEXTO["residuo_max_cm1_dominio_v4_J20"] == pytest.approx(0.2726108558490523, rel=1e-9)
    assert "v<=4" in dx.PROCEDENCIA_C2_SEXTO["dominio"]
    assert dx.C2_SEXTO_CRUDOS_CM1["A6"] == 0.0 and dx.C2_SEXTO_CRUDOS_CM1["A7"] == 0.0


def test_c2_sexto_transicion_formal_motor():
    # Homonuclear: en la fuente solo hay J par; la transicion R(2) del motor
    # cae en (1,3) ausente por paridad. Se verifica la coherencia motor-modelo
    # (forma declarada), como en el C2 a cuarto orden.
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    r = _calc("niveles_moleculares_sexto_orden", dx.entrada_c2_sexto_orden(0, 2, "R"))
    assert r.ok
    esperado = dx.nivel_c2_sexto_cm1(1, 3) - dx.nivel_c2_sexto_cm1(0, 2)
    assert 1.0 / (r.valores["lambda_m"] * 100.0) == pytest.approx(esperado, rel=1e-9)


def test_alh26_sexto_desde_exomol():
    # Extension a sexto orden en dominio minimo (rotacional jj^7 sobre v<=1/J<=10;
    # vibracional grado 5 sobre v<=6 como en cuarto): niveles spot del fichero
    # AlHambra (26AlH) y transicion R(0) por el motor de sexto orden.
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.nivel_alh26_sexto_cm1(1, 1) == pytest.approx(1638.399396, abs=0.05)
    assert dx.nivel_alh26_sexto_cm1(0, 1) == pytest.approx(12.617218, abs=0.05)
    r = _calc("niveles_moleculares_sexto_orden", dx.entrada_alh26_sexto_orden(0, 0, "R"))
    assert r.ok
    assert 1.0 / (r.valores["lambda_m"] * 100.0) == pytest.approx(1638.399396, abs=0.05)


def test_alh26_sexto_dominio_declarado():
    # Dominio minimo v<=1/J<=10 validado (v>=2 perturbado), como el 26AlH a cuarto orden.
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.PROCEDENCIA_ALH26_SEXTO["residuo_max_cm1_dominio_v1_J10"] == pytest.approx(0.03797788108772693, rel=1e-9)
    assert "v<=1" in dx.PROCEDENCIA_ALH26_SEXTO["dominio"]
    assert dx.ALH26_SEXTO_CRUDOS_CM1["A1"] == pytest.approx(1683.5301, abs=0.01)
    assert dx.ALH26_SEXTO_CRUDOS_CM1["A6"] == 0.0 and dx.ALH26_SEXTO_CRUDOS_CM1["A7"] == 0.0


def test_nah_sexto_desde_exomol():
    # Extension a sexto orden en dominio bajo (rotacional jj^7 sobre v<=2/J<=10;
    # vibracional grado 5 sobre v<=6 como en cuarto): niveles spot del fichero
    # Rivlin (NaH) y transicion R(0) por el motor de sexto orden.
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.nivel_nah_sexto_cm1(1, 1) == pytest.approx(1142.499841, abs=0.05)
    assert dx.nivel_nah_sexto_cm1(0, 1) == pytest.approx(9.668285, abs=0.05)
    r = _calc("niveles_moleculares_sexto_orden", dx.entrada_nah_sexto_orden(0, 0, "R"))
    assert r.ok
    assert 1.0 / (r.valores["lambda_m"] * 100.0) == pytest.approx(1142.499841, abs=0.05)


def test_nah_sexto_dominio_declarado():
    # Dominio bajo v<=2/J<=10 validado (vibracional grado 5 sobre v<=6), como el NaH a cuarto orden.
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.PROCEDENCIA_NAH_SEXTO["residuo_max_cm1_dominio_v2_J10"] == pytest.approx(0.09360730748085189, rel=1e-9)
    assert "v<=2" in dx.PROCEDENCIA_NAH_SEXTO["dominio"]
    assert dx.NAH_SEXTO_CRUDOS_CM1["A1"] == pytest.approx(1171.7452, abs=0.01)
    assert dx.NAH_SEXTO_CRUDOS_CM1["A6"] == 0.0 and dx.NAH_SEXTO_CRUDOS_CM1["A7"] == 0.0


def test_c2_13_sexto_desde_exomol():
    # Extension a sexto orden en dominio bajo (rotacional jj^7 sobre v<=2/J<=10;
    # vibracional grado 5 sobre v<=6 como en cuarto): niveles spot del fichero
    # 8states (13C2) y transicion R(0) por el motor de sexto orden.
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.nivel_c2_13_sexto_cm1(1, 1) == pytest.approx(1759.938404, abs=0.05)
    assert dx.nivel_c2_13_sexto_cm1(0, 1) == pytest.approx(3.343343, abs=0.05)
    r = _calc("niveles_moleculares_sexto_orden", dx.entrada_c2_13_sexto_orden(0, 0, "R"))
    assert r.ok
    assert 1.0 / (r.valores["lambda_m"] * 100.0) == pytest.approx(1759.938404, abs=0.05)


def test_c2_13_sexto_dominio_declarado():
    # Dominio bajo v<=2/J<=10 validado (vibracional grado 5 sobre v<=6), como el 13C2 a cuarto orden.
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.PROCEDENCIA_C2_13_SEXTO["residuo_max_cm1_dominio_v2_J10"] == pytest.approx(0.3397556686362293, rel=1e-9)
    assert "v<=2" in dx.PROCEDENCIA_C2_13_SEXTO["dominio"]
    assert dx.C2_13_SEXTO_CRUDOS_CM1["A1"] == pytest.approx(1782.0441, abs=0.01)
    assert dx.C2_13_SEXTO_CRUDOS_CM1["A6"] == 0.0 and dx.C2_13_SEXTO_CRUDOS_CM1["A7"] == 0.0


def test_nad_sexto_desde_exomol():
    # Extension a sexto orden en dominio bajo (rotacional jj^7 sobre v<=2/J<=10;
    # vibracional grado 5 sobre v<=6 como en cuarto): niveles spot del fichero
    # Rivlin (NaD) y transicion R(0) por el motor de sexto orden.
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.nivel_nad_sexto_cm1(1, 1) == pytest.approx(830.952968, abs=0.05)
    assert dx.nivel_nad_sexto_cm1(0, 1) == pytest.approx(5.06224, abs=0.05)
    r = _calc("niveles_moleculares_sexto_orden", dx.entrada_nad_sexto_orden(0, 0, "R"))
    assert r.ok
    assert 1.0 / (r.valores["lambda_m"] * 100.0) == pytest.approx(830.952968, abs=0.05)


def test_nad_sexto_dominio_declarado():
    # Dominio bajo v<=2/J<=10 validado (vibracional grado 5 sobre v<=6), como el NaD a cuarto orden.
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.PROCEDENCIA_NAD_SEXTO["residuo_max_cm1_dominio_v2_J10"] == pytest.approx(0.02050467949720769, rel=1e-9)
    assert "v<=2" in dx.PROCEDENCIA_NAD_SEXTO["dominio"]
    assert dx.NAD_SEXTO_CRUDOS_CM1["A1"] == pytest.approx(846.4288, abs=0.01)
    assert dx.NAD_SEXTO_CRUDOS_CM1["A6"] == 0.0 and dx.NAD_SEXTO_CRUDOS_CM1["A7"] == 0.0


def test_sch_sexto_desde_exomol():
    # Extension a sexto orden en dominio minimo (rotacional jj^7 sobre v<=1/J<=10;
    # vibracional grado 5 sobre v<=5 como en cuarto): niveles spot del fichero
    # LYT (ScH) y transicion R(0) por el motor de sexto orden.
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.nivel_sch_sexto_cm1(1, 1) == pytest.approx(1557.540746, abs=0.05)
    assert dx.nivel_sch_sexto_cm1(0, 1) == pytest.approx(10.725894, abs=0.05)
    r = _calc("niveles_moleculares_sexto_orden", dx.entrada_sch_sexto_orden(0, 0, "R"))
    assert r.ok
    assert 1.0 / (r.valores["lambda_m"] * 100.0) == pytest.approx(1557.540746, abs=0.05)


def test_sch_sexto_dominio_declarado():
    # Dominio minimo v<=1/J<=10 validado (estado X perturbado), como el ScH a cuarto orden.
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.PROCEDENCIA_SCH_SEXTO["residuo_max_cm1_dominio_v1_J10"] == pytest.approx(0.14265388967578474, rel=1e-9)
    assert "v<=1" in dx.PROCEDENCIA_SCH_SEXTO["dominio"]
    assert dx.SCH_SEXTO_CRUDOS_CM1["A1"] == pytest.approx(1641.0383, abs=0.01)
    assert dx.SCH_SEXTO_CRUDOS_CM1["A6"] == 0.0 and dx.SCH_SEXTO_CRUDOS_CM1["A7"] == 0.0


def test_ald_sexto_desde_exomol():
    # Extension a sexto orden en dominio bajo (rotacional jj^7 sobre v<=2/J<=10;
    # vibracional grado 5 sobre v<=6 como en cuarto): niveles spot del fichero
    # AlHambra (AlD) y transicion R(0) por el motor de sexto orden.
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.nivel_ald_sexto_cm1(1, 1) == pytest.approx(1188.370789, abs=0.05)
    assert dx.nivel_ald_sexto_cm1(0, 1) == pytest.approx(6.566756, abs=0.05)
    r = _calc("niveles_moleculares_sexto_orden", dx.entrada_ald_sexto_orden(0, 0, "R"))
    assert r.ok
    assert 1.0 / (r.valores["lambda_m"] * 100.0) == pytest.approx(1188.370789, abs=0.05)


def test_ald_sexto_dominio_declarado():
    # Dominio bajo v<=2/J<=10 validado (vibracional grado 5 sobre v<=6), como el AlD a cuarto orden.
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.PROCEDENCIA_ALD_SEXTO["residuo_max_cm1_dominio_v2_J10"] == pytest.approx(0.03550484833158407, rel=1e-9)
    assert "v<=2" in dx.PROCEDENCIA_ALD_SEXTO["dominio"]
    assert dx.ALD_SEXTO_CRUDOS_CM1["A1"] == pytest.approx(1211.7639, abs=0.01)
    assert dx.ALD_SEXTO_CRUDOS_CM1["A6"] == 0.0 and dx.ALD_SEXTO_CRUDOS_CM1["A7"] == 0.0


def test_n2_sexto_desde_exomol():
    # Extension a sexto orden en dominio bajo (rotacional jj^7 sobre v<=4/J<=20;
    # vibracional grado 5 sobre v<=8 como en cuarto): niveles spot del fichero
    # TRINITY (N2) y transicion R(0) por el motor de sexto orden.
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.nivel_n2_sexto_cm1(1, 1) == pytest.approx(2333.855986, abs=0.05)
    assert dx.nivel_n2_sexto_cm1(0, 1) == pytest.approx(3.979161, abs=0.05)
    r = _calc("niveles_moleculares_sexto_orden", dx.entrada_n2_sexto_orden(0, 0, "R"))
    assert r.ok
    assert 1.0 / (r.valores["lambda_m"] * 100.0) == pytest.approx(2333.855986, abs=0.05)


def test_n2_sexto_dominio_declarado():
    # Dominio bajo v<=4/J<=20 validado (vibracional grado 5 sobre v<=8), como el N2 a cuarto orden.
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.PROCEDENCIA_N2_SEXTO["residuo_max_cm1_dominio_v4_J20"] == pytest.approx(0.02668111108323501, rel=1e-9)
    assert "v<=4" in dx.PROCEDENCIA_N2_SEXTO["dominio"]
    assert dx.N2_SEXTO_CRUDOS_CM1["A1"] == pytest.approx(2358.5297, abs=0.01)
    assert dx.N2_SEXTO_CRUDOS_CM1["A6"] == 0.0 and dx.N2_SEXTO_CRUDOS_CM1["A7"] == 0.0


def test_n2_1415_sexto_desde_exomol():
    # Extension a sexto orden en dominio bajo (rotacional jj^7 sobre v<=4/J<=20;
    # vibracional grado 5 sobre v<=8 como en cuarto): niveles spot del fichero
    # TRINITY (14N15N) y transicion R(0) por el motor de sexto orden.
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.nivel_n2_1415_sexto_cm1(1, 1) == pytest.approx(2295.151902, abs=0.05)
    assert dx.nivel_n2_1415_sexto_cm1(0, 1) == pytest.approx(3.847183, abs=0.05)
    r = _calc("niveles_moleculares_sexto_orden", dx.entrada_n2_1415_sexto_orden(0, 0, "R"))
    assert r.ok
    assert 1.0 / (r.valores["lambda_m"] * 100.0) == pytest.approx(2295.151902, abs=0.05)


def test_n2_1415_sexto_dominio_declarado():
    # Dominio bajo v<=4/J<=20 validado (vibracional grado 5 sobre v<=8), como el 14N15N a cuarto orden.
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.PROCEDENCIA_N2_1415_SEXTO["residuo_max_cm1_dominio_v4_J20"] == pytest.approx(0.024849044188158587, rel=1e-9)
    assert "v<=4" in dx.PROCEDENCIA_N2_1415_SEXTO["dominio"]
    assert dx.N2_1415_SEXTO_CRUDOS_CM1["A1"] == pytest.approx(2319.0036, abs=0.01)
    assert dx.N2_1415_SEXTO_CRUDOS_CM1["A6"] == 0.0 and dx.N2_1415_SEXTO_CRUDOS_CM1["A7"] == 0.0


def test_n2_15_sexto_desde_exomol():
    # Extension a sexto orden en dominio bajo (rotacional jj^7 sobre v<=4/J<=20;
    # vibracional grado 5 sobre v<=8 como en cuarto): niveles spot del fichero
    # TRINITY (15N2) y transicion R(0) por el motor de sexto orden.
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.nivel_n2_15_sexto_cm1(1, 1) == pytest.approx(2255.762436, abs=0.05)
    assert dx.nivel_n2_15_sexto_cm1(0, 1) == pytest.approx(3.715192, abs=0.05)
    r = _calc("niveles_moleculares_sexto_orden", dx.entrada_n2_15_sexto_orden(0, 0, "R"))
    assert r.ok
    assert 1.0 / (r.valores["lambda_m"] * 100.0) == pytest.approx(2255.762436, abs=0.05)


def test_n2_15_sexto_dominio_declarado():
    # Dominio bajo v<=4/J<=20 validado (vibracional grado 5 sobre v<=8), como el 15N2 a cuarto orden.
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.PROCEDENCIA_N2_15_SEXTO["residuo_max_cm1_dominio_v4_J20"] == pytest.approx(0.023081360246578697, rel=1e-9)
    assert "v<=4" in dx.PROCEDENCIA_N2_15_SEXTO["dominio"]
    assert dx.N2_15_SEXTO_CRUDOS_CM1["A1"] == pytest.approx(2278.7922, abs=0.01)
    assert dx.N2_15_SEXTO_CRUDOS_CM1["A6"] == 0.0 and dx.N2_15_SEXTO_CRUDOS_CM1["A7"] == 0.0


def test_heh_sexto_desde_exomol():
    # Extension a sexto orden en dominio minimo (rotacional jj^7 sobre v<=1/J<=6;
    # vibracional grado 5 sobre v<=5 como en cuarto): niveles spot del fichero
    # ADJSAAM (HeH+ principal, solo ligados b) y transicion R(0) por el motor de sexto orden.
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.nivel_heh_sexto_cm1(1, 1) == pytest.approx(2972.586816, abs=0.05)
    assert dx.nivel_heh_sexto_cm1(0, 1) == pytest.approx(67.054763, abs=0.05)
    r = _calc("niveles_moleculares_sexto_orden", dx.entrada_heh_sexto_orden(0, 0, "R"))
    assert r.ok
    assert 1.0 / (r.valores["lambda_m"] * 100.0) == pytest.approx(2972.586816, abs=0.05)


def test_heh_sexto_dominio_declarado():
    # Dominio minimo v<=1/J<=6 validado (vibracional grado 5 sobre v<=5), como el HeH+ a cuarto orden.
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.PROCEDENCIA_HEH_SEXTO["residuo_max_cm1_dominio_v1_J6"] == pytest.approx(0.3046721252203497, rel=1e-9)
    assert "v<=1" in dx.PROCEDENCIA_HEH_SEXTO["dominio"]
    assert dx.HEH_SEXTO_CRUDOS_CM1["A1"] == pytest.approx(3218.9193, abs=0.01)
    assert dx.HEH_SEXTO_CRUDOS_CM1["A6"] == 0.0 and dx.HEH_SEXTO_CRUDOS_CM1["A7"] == 0.0


def test_heh3_sexto_desde_exomol():
    # Extension a sexto orden en dominio minimo (rotacional jj^7 sobre v<=1/J<=6;
    # vibracional grado 5 sobre v<=5 como en cuarto): niveles spot del fichero
    # ADJSAAM (3HeH+, solo ligados b) y transicion R(0) por el motor de sexto orden.
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.nivel_heh3_sexto_cm1(1, 1) == pytest.approx(3060.469917, abs=0.05)
    assert dx.nivel_heh3_sexto_cm1(0, 1) == pytest.approx(71.369657, abs=0.05)
    r = _calc("niveles_moleculares_sexto_orden", dx.entrada_heh3_sexto_orden(0, 0, "R"))
    assert r.ok
    assert 1.0 / (r.valores["lambda_m"] * 100.0) == pytest.approx(3060.469917, abs=0.05)


def test_heh3_sexto_dominio_declarado():
    # Dominio minimo v<=1/J<=6 validado (vibracional grado 5 sobre v<=5), como el 3HeH+ a cuarto orden.
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.PROCEDENCIA_HEH3_SEXTO["residuo_max_cm1_dominio_v1_J6"] == pytest.approx(0.35126743638647895, rel=1e-9)
    assert "v<=1" in dx.PROCEDENCIA_HEH3_SEXTO["dominio"]
    assert dx.HEH3_SEXTO_CRUDOS_CM1["A1"] == pytest.approx(3323.2893, abs=0.01)
    assert dx.HEH3_SEXTO_CRUDOS_CM1["A6"] == 0.0 and dx.HEH3_SEXTO_CRUDOS_CM1["A7"] == 0.0


def test_hehd_sexto_desde_exomol():
    # Extension a sexto orden en dominio declarado (rotacional jj^7 sobre v<=2/J<=6;
    # vibracional grado 5 sobre v<=5 como en cuarto): niveles spot del fichero
    # ADJSAAM (HeD+, solo ligados b) y transicion R(0) por el motor de sexto orden.
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.nivel_hehd_sexto_cm1(1, 1) == pytest.approx(2348.667146, abs=0.05)
    assert dx.nivel_hehd_sexto_cm1(0, 1) == pytest.approx(40.677227, abs=0.05)
    r = _calc("niveles_moleculares_sexto_orden", dx.entrada_hehd_sexto_orden(0, 0, "R"))
    assert r.ok
    assert 1.0 / (r.valores["lambda_m"] * 100.0) == pytest.approx(2348.667146, abs=0.05)


def test_hehd_sexto_dominio_declarado():
    # Dominio v<=2/J<=6 validado (vibracional grado 5 sobre v<=5), como el HeD+ a cuarto orden.
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.PROCEDENCIA_HEHD_SEXTO["residuo_max_cm1_dominio_v2_J6"] == pytest.approx(0.1998435263809597, rel=1e-9)
    assert "v<=2" in dx.PROCEDENCIA_HEHD_SEXTO["dominio"]
    assert dx.HEHD_SEXTO_CRUDOS_CM1["A1"] == pytest.approx(2495.5818, abs=0.01)
    assert dx.HEHD_SEXTO_CRUDOS_CM1["A6"] == 0.0 and dx.HEHD_SEXTO_CRUDOS_CM1["A7"] == 0.0


def test_hdp_sexto_desde_exomol():
    # Extension a sexto orden en dominio minimo (rotacional jj^7 sobre v<=1/J<=6;
    # vibracional grado 5 sobre v<=5 como en cuarto): niveles spot del fichero
    # ADJSAAM (HD+, solo ligados b) y transicion R(0) por el motor de sexto orden.
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.nivel_hdp_sexto_cm1(1, 1) == pytest.approx(1954.837664, abs=0.05)
    assert dx.nivel_hdp_sexto_cm1(0, 1) == pytest.approx(43.862874, abs=0.05)
    r = _calc("niveles_moleculares_sexto_orden", dx.entrada_hdp_sexto_orden(0, 0, "R"))
    assert r.ok
    assert 1.0 / (r.valores["lambda_m"] * 100.0) == pytest.approx(1954.837664, abs=0.05)


def test_hdp_sexto_dominio_declarado():
    # Dominio minimo v<=1/J<=6 validado (vibracional grado 5 sobre v<=5), como el HD+ a cuarto orden.
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.PROCEDENCIA_HDP_SEXTO["residuo_max_cm1_dominio_v1_J6"] == pytest.approx(0.3445995054648847, rel=1e-9)
    assert "v<=1" in dx.PROCEDENCIA_HDP_SEXTO["dominio"]
    assert dx.HDP_SEXTO_CRUDOS_CM1["A1"] == pytest.approx(2012.216, abs=0.01)
    assert dx.HDP_SEXTO_CRUDOS_CM1["A6"] == 0.0 and dx.HDP_SEXTO_CRUDOS_CM1["A7"] == 0.0


def test_he3d_sexto_desde_exomol():
    # Extension a sexto orden en dominio declarado (rotacional jj^7 sobre v<=2/J<=6;
    # vibracional grado 5 sobre v<=5 como en cuarto): niveles spot del fichero
    # ADJSAAM (3HeD+, solo ligados b) y transicion R(0) por el motor de sexto orden.
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.nivel_he3d_sexto_cm1(1, 1) == pytest.approx(2465.581051, abs=0.05)
    assert dx.nivel_he3d_sexto_cm1(0, 1) == pytest.approx(45.055511, abs=0.05)
    r = _calc("niveles_moleculares_sexto_orden", dx.entrada_he3d_sexto_orden(0, 0, "R"))
    assert r.ok
    assert 1.0 / (r.valores["lambda_m"] * 100.0) == pytest.approx(2465.581051, abs=0.05)


def test_he3d_sexto_dominio_declarado():
    # Dominio v<=2/J<=6 validado (vibracional grado 5 sobre v<=5), como el 3HeD+ a cuarto orden.
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.PROCEDENCIA_HE3D_SEXTO["residuo_max_cm1_dominio_v2_J6"] == pytest.approx(0.2570719720295074, rel=1e-9)
    assert "v<=2" in dx.PROCEDENCIA_HE3D_SEXTO["dominio"]
    assert dx.HE3D_SEXTO_CRUDOS_CM1["A1"] == pytest.approx(2628.7713, abs=0.01)
    assert dx.HE3D_SEXTO_CRUDOS_CM1["A6"] == 0.0 and dx.HE3D_SEXTO_CRUDOS_CM1["A7"] == 0.0


def test_lihp_cuarto_desde_exomol():
    # Ajuste a cuarto orden en dominio minimo (vibracional grado 5 sobre v<=5,
    # rotacional jj^5 sobre v<=1/J<=6): niveles spot del fichero CLT (LiH+) y
    # transicion R(0) a traves del motor de cuarto orden.
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.nivel_lihp_cm1(1, 1) == pytest.approx(360.9897, abs=0.05)
    assert dx.nivel_lihp_cm1(0, 1) == pytest.approx(7.4988, abs=0.05)
    r = _calc("niveles_moleculares_cuarto_orden", dx.entrada_lihp_cuarto_orden(0, 0, "R"))
    assert r.ok
    assert 1.0 / (r.valores["lambda_m"] * 100.0) == pytest.approx(360.9897, abs=0.05)


def test_lihp_dominio_declarado():
    # Dominio minimo v<=1/J<=6 validado (vibracional grado 5 sobre v<=5), como los cationes ADJSAAM.
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.PROCEDENCIA_LIHP_EXOMOL["residuo_max_cm1_dominio_v1_J6"] == pytest.approx(0.2513544300100534, rel=1e-9)
    assert "v<=1" in dx.PROCEDENCIA_LIHP_EXOMOL["dominio"]
    assert dx.LIHP_CRUDOS_CM1["A1"] == pytest.approx(443.0285, abs=0.01)


def test_lihp_sexto_desde_exomol():
    # Extension a sexto orden en dominio minimo (rotacional jj^7 sobre v<=1/J<=6;
    # vibracional grado 5 sobre v<=5 como en cuarto): niveles spot del fichero
    # CLT (LiH+) y transicion R(0) por el motor de sexto orden.
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.nivel_lihp_sexto_cm1(1, 1) == pytest.approx(360.9897, abs=0.05)
    assert dx.nivel_lihp_sexto_cm1(0, 1) == pytest.approx(7.4988, abs=0.05)
    r = _calc("niveles_moleculares_sexto_orden", dx.entrada_lihp_sexto_orden(0, 0, "R"))
    assert r.ok
    assert 1.0 / (r.valores["lambda_m"] * 100.0) == pytest.approx(360.9897, abs=0.05)


def test_lihp_sexto_dominio_declarado():
    # Dominio minimo v<=1/J<=6 validado (vibracional grado 5 sobre v<=5), como el LiH+ a cuarto orden.
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.PROCEDENCIA_LIHP_SEXTO["residuo_max_cm1_dominio_v1_J6"] == pytest.approx(0.2514182346148175, rel=1e-9)
    assert "v<=1" in dx.PROCEDENCIA_LIHP_SEXTO["dominio"]
    assert dx.LIHP_SEXTO_CRUDOS_CM1["A1"] == pytest.approx(443.0285, abs=0.01)
    assert dx.LIHP_SEXTO_CRUDOS_CM1["A6"] == 0.0 and dx.LIHP_SEXTO_CRUDOS_CM1["A7"] == 0.0


def test_c2_1213_cuarto_desde_exomol():
    # Ajuste a cuarto orden en dominio bajo (vibracional grado 5 sobre v<=8,
    # rotacional jj^5 sobre v<=2/J<=10): niveles spot del fichero 8states
    # (12C13C) y transicion R(0) a traves del motor de cuarto orden.
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.nivel_c2_1213_cm1(1, 1) == pytest.approx(1795.869001, abs=0.05)
    assert dx.nivel_c2_1213_cm1(0, 1) == pytest.approx(3.482769, abs=0.05)
    r = _calc("niveles_moleculares_cuarto_orden", dx.entrada_c2_1213_cuarto_orden(0, 0, "R"))
    assert r.ok
    assert 1.0 / (r.valores["lambda_m"] * 100.0) == pytest.approx(1795.869001, abs=0.05)


def test_c2_1213_dominio_declarado():
    # Dominio bajo v<=2/J<=10 validado (vibracional grado 5 sobre v<=8), como el 13C2 a cuarto orden.
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.PROCEDENCIA_C2_1213_EXOMOL["residuo_max_cm1_dominio_v2_J10"] == pytest.approx(0.15240839477473855, rel=1e-9)
    assert "v<=2" in dx.PROCEDENCIA_C2_1213_EXOMOL["dominio"]
    assert dx.C2_1213_CRUDOS_CM1["A1"] == pytest.approx(1818.7707, abs=0.01)


def test_c2_1213_sexto_desde_exomol():
    # Extension a sexto orden en dominio bajo (rotacional jj^7 sobre v<=2/J<=10;
    # vibracional grado 5 sobre v<=8 como en cuarto): niveles spot del fichero
    # 8states (12C13C) y transicion R(0) por el motor de sexto orden.
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.nivel_c2_1213_sexto_cm1(1, 1) == pytest.approx(1795.869001, abs=0.05)
    assert dx.nivel_c2_1213_sexto_cm1(0, 1) == pytest.approx(3.482769, abs=0.05)
    r = _calc("niveles_moleculares_sexto_orden", dx.entrada_c2_1213_sexto_orden(0, 0, "R"))
    assert r.ok
    assert 1.0 / (r.valores["lambda_m"] * 100.0) == pytest.approx(1795.869001, abs=0.05)


def test_c2_1213_sexto_dominio_declarado():
    # Dominio bajo v<=2/J<=10 validado (vibracional grado 5 sobre v<=8), como el 12C13C a cuarto orden.
    from academic_core.domain.circuits.physics import datos_dunham_exomol as dx
    assert dx.PROCEDENCIA_C2_1213_SEXTO["residuo_max_cm1_dominio_v2_J10"] == pytest.approx(0.33999748336225366, rel=1e-9)
    assert "v<=2" in dx.PROCEDENCIA_C2_13_SEXTO["dominio"] if False else "v<=2" in dx.PROCEDENCIA_C2_1213_SEXTO["dominio"]
    assert dx.C2_1213_SEXTO_CRUDOS_CM1["A1"] == pytest.approx(1818.7707, abs=0.01)
    assert dx.C2_1213_SEXTO_CRUDOS_CM1["A6"] == 0.0 and dx.C2_1213_SEXTO_CRUDOS_CM1["A7"] == 0.0
