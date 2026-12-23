"""CI-11 limitaciones: ESR en calc_dcdc, frontera CCM/DCM de Ćuk/SEPIC, balance de flujo PW-12 y batería con perfil variable (PW-21)."""
from decimal import Decimal as D

from academic_core.domain.circuits.circuits.convertidores import calc_dcdc
from academic_core.domain.circuits.circuits.magneticos import calc_balance_flujo
from academic_core.domain.circuits.circuits.tecnologia import calc_bateria_thevenin


def test_esr_buck_ripio_serie():
    r = calc_dcdc("buck", "12 V", "100 kHz", "100 uH", "47 uF", "10 ohm", d="0.5", esr="0.1 ohm")
    assert r.sello.ok
    assert abs(float(r.valor["dVC_esr"]) - 0.3 * 0.1) < 1e-12
    assert abs(float(r.valor["dVC_total"]) - float(r.valor["dVC"]) - 0.03) < 1e-12


def test_esr_sepic_diodo_de_salida():
    r = calc_dcdc("sepic", "12 V", "100 kHz", "100 uH", "47 uF", "10 ohm", d="0.5",
                  l2="100 uH", c1="47 uF", esr="0.05 ohm")
    assert r.sello.ok
    assert abs(float(r.valor["dVC_esr"]) - (1.2 + 0.3) * 0.05) < 1e-9


def test_esr_cero_por_defecto_no_cambia_nada():
    r = calc_dcdc("buck", "12 V", "100 kHz", "100 uH", "47 uF", "10 ohm", d="0.5")
    assert r.valor["dVC_esr"] == 0 and r.valor["dVC_total"] == r.valor["dVC"]


def test_sepic_ccm_frontera_l1_l2():
    r = calc_dcdc("sepic", "12 V", "100 kHz", "100 uH", "47 uF", "10 ohm", d="0.5",
                  l2="100 uH", c1="47 uF")
    assert r.valor["modo"] == "CCM" and r.valor["modo_L1"] == "CCM" and r.valor["modo_L2"] == "CCM"
    assert r.valor["K_L2"] == D(2) and r.valor["Kcrit_L2"] == D("0.5")


def test_sepic_dcm_detectado_y_declarado():
    r = calc_dcdc("sepic", "12 V", "100 kHz", "10 uH", "47 uF", "100 ohm", d="0.5",
                  l2="10 uH", c1="47 uF")
    assert r.valor["modo_L2"] == "DCM" and r.valor["modo"] == "DCM"
    assert not r.sello.ok


def test_balance_flujo_desbalance_satura():
    r = calc_balance_flujo("12 V", "0.4", "0.4", "100 kHz", "10", "100 mm2", "0.3", "1000", "1.02")
    assert r.sello.ok
    assert abs(float(r.valor["dB_ciclo"]) - (-0.00096)) < 1e-12
    assert abs(float(r.valor["deriva_total"]) - (-0.96)) < 1e-9
    assert abs(float(r.valor["ciclos_a_bsat"]) - 312.5) < 1e-6
    assert r.valor["satura"] is True


def test_balance_flujo_equilibrado_no_deriva():
    r = calc_balance_flujo("12 V", "0.4", "0.4", "100 kHz", "10", "100 mm2", "0.3", "1000")
    assert r.sello.ok
    assert r.valor["dB_ciclo"] == 0 and r.valor["ciclos_a_bsat"] is None
    assert r.valor["satura"] is False


def test_bateria_perfil_variable_conserva_la_carga():
    kw = {"voc_lleno": "12.6 V", "voc_vacio": "10 V"}
    r = calc_bateria_thevenin("10", "0.1 ohm", "0.05 ohm", "1000 F",
                              [("2 A", "3600 s"), ("5 A", "1800 s")], "1", **kw)
    assert r.sello.ok
    assert r.valor["SOC_final"] == D("0.55")
    r1 = calc_bateria_thevenin("10", "0.1 ohm", "0.05 ohm", "1000 F",
                               [("3.6 A", "4500 s")], "1", **kw)
    assert r1.valor["SOC_final"] == r.valor["SOC_final"]
    assert r1.valor["Vterminal_final"] != r.valor["Vterminal_final"]
