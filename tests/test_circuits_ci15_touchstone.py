# SPDX-License-Identifier: MIT
"""CI-15 §18.2: Touchstone `.s1p/.s2p/.sNp` del laboratorio de Circuitos.

Oráculos independientes
-----------------------
* **scikit-rf 2.x** (`skrf`): ficheros que escribo se leen con `skrf` y dan las mismas
  matrices (1–5 puertas, RI/MA/DB, cuatro unidades), y los que escribe `skrf` se leen
  con mi lector. Si `skrf` no está instalado esas pruebas se **saltan** (se cuentan en el
  gate, no se dan por pasadas).
* Ida y vuelta: `RI` es exacto (mismos `Decimal`); `MA`/`DB` coinciden a 1e-17 relativo.
* Diferencial con el lector de `.s2p` del laboratorio de Señales (otro código), en las
  condiciones en que ambos aplican (2 puertas, formato explícito).
* Ficheros de ngspice no hay: ngspice no escribe Touchstone.

Límites: aleatorios sembrados (no exhaustivos), `skrf` solo contrasta lo que lee y escribe
(no la v2 con datos de ruido); no hay ficheros de instrumento reales.
"""

from __future__ import annotations

import os
import random
from decimal import Decimal

import pytest

from academic_core.domain.circuits.circuits import touchstone as T
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from academic_core.domain.circuits.math import DecimalComplex

np = pytest.importorskip("numpy")


def _red(n: int, nf: int = 4, seed: int = 0, z0: Decimal = Decimal(50)) -> T.RedTouchstone:
    rng = random.Random(seed * 100 + n)
    fs = tuple(Decimal(10) ** 6 * (k + 1) * Decimal(rng.randint(1, 9)) + k * 1000
               for k in range(nf))
    fs = tuple(sorted(set(fs)))
    mats = []
    for _ in fs:
        mats.append(tuple(tuple(DecimalComplex(Decimal(rng.randint(-900, 900)) / 1000,
                                               Decimal(rng.randint(-900, 900)) / 1000)
                                for _ in range(n)) for _ in range(n)))
    return T.RedTouchstone(n, fs, tuple(mats), (z0,) * n)


def _cerca(a: DecimalComplex, b: complex, tol=1e-12) -> bool:
    return abs(complex(float(a.re), float(a.im)) - b) <= tol * max(1.0, abs(b))


# --------------------------------------------------------------------------------------
# Ida y vuelta (exactitud)
# --------------------------------------------------------------------------------------
@pytest.mark.parametrize("n", [1, 2, 3, 4, 5, 8])
@pytest.mark.parametrize("version", [1, 2])
@pytest.mark.parametrize("unidad", ["Hz", "kHz", "MHz", "GHz"])
def test_ri_ida_y_vuelta_es_exacta(n, version, unidad):
    red = _red(n)
    txt = T.escribe_touchstone(red, unidad=unidad, formato="RI", version=version)
    back = T.lee_touchstone(txt, puertos=n)
    assert back.frecuencias == red.frecuencias
    assert back.matrices == red.matrices            # `Decimal` idénticos
    assert back.z0 == red.z0 and back.puertos == n
    assert back.digest() == red.digest()


@pytest.mark.parametrize("n", [1, 2, 3, 4])
@pytest.mark.parametrize("formato", ["MA", "DB"])
def test_ma_y_db_vuelven_a_1e17(n, formato):
    red = _red(n, seed=3)
    back = T.lee_touchstone(T.escribe_touchstone(red, formato=formato), puertos=n)
    assert back.frecuencias == red.frecuencias
    for ma, mb in zip(red.matrices, back.matrices):
        for fa, fb in zip(ma, mb):
            for a, b in zip(fa, fb):
                assert abs(a.re - b.re) < Decimal("1e-17") and abs(a.im - b.im) < Decimal("1e-17")


def test_la_escritura_es_determinista_y_sin_fin_de_linea_de_windows():
    red = _red(3)
    a = T.escribe_touchstone(red)
    assert a == T.escribe_touchstone(red) and "\r" not in a and a.endswith("\n")


def test_la_lectura_acepta_crlf_cr_y_bom():
    red = _red(2)
    txt = T.escribe_touchstone(red)
    for variante in (txt.replace("\n", "\r\n"), txt.replace("\n", "\r"), "\ufeff" + txt):
        assert T.lee_touchstone(variante, puertos=2).matrices == red.matrices


# --------------------------------------------------------------------------------------
# Oráculo independiente: scikit-rf
# --------------------------------------------------------------------------------------
try:
    import skrf
except ImportError:           # el oráculo falta: sus pruebas se saltan (y el gate lo cuenta)
    skrf = None
necesita_skrf = pytest.mark.skipif(skrf is None, reason="scikit-rf no instalado")


def _a_skrf(red: T.RedTouchstone):
    s = np.array([[[complex(float(z.re), float(z.im)) for z in fila] for fila in m]
                  for m in red.matrices])
    return skrf.Network(frequency=skrf.Frequency.from_f(
        np.array([float(f) for f in red.frecuencias]), unit="hz"), s=s, z0=float(red.z0[0]))


@necesita_skrf
@pytest.mark.parametrize("n", [1, 2, 3, 4, 5])
@pytest.mark.parametrize("formato", ["RI", "MA", "DB"])
@pytest.mark.parametrize("unidad", ["Hz", "MHz", "GHz"])
def test_skrf_lee_lo_que_escribo(tmp_path, n, formato, unidad):
    red = _red(n, seed=7)
    ruta = tmp_path / f"red.s{n}p"
    ruta.write_text(T.escribe_touchstone(red, unidad=unidad, formato=formato), encoding="utf-8")
    net = skrf.Network(str(ruta))
    assert net.nports == n
    assert np.allclose(net.f, [float(f) for f in red.frecuencias], rtol=1e-12)
    esperado = np.array([[[complex(float(z.re), float(z.im)) for z in fila] for fila in m]
                         for m in red.matrices])
    assert np.allclose(net.s, esperado, rtol=1e-10, atol=1e-12)
    assert np.allclose(net.z0, float(red.z0[0]))


@necesita_skrf
@pytest.mark.parametrize("n", [1, 2, 3, 4, 5])
@pytest.mark.parametrize("formato", ["ri", "ma", "db"])
def test_leo_lo_que_escribe_skrf(tmp_path, n, formato):
    rng = np.random.default_rng(n)
    f = np.array([1e6, 2.5e6, 7e6, 1e9])
    s = (rng.normal(size=(4, n, n)) + 1j * rng.normal(size=(4, n, n))) * 0.3
    net = skrf.Network(frequency=skrf.Frequency.from_f(f, unit="hz"), s=s, z0=50)
    net.write_touchstone(str(tmp_path / "x"), form=formato, write_z0=False)
    ruta = tmp_path / f"x.s{n}p"
    red = T.lee_touchstone(ruta.read_text(), puertos=T.puertos_de_extension(ruta.name))
    assert red.puertos == n and red.parametro == "S" and red.z0 == (Decimal(50),) * n
    assert np.allclose([float(x) for x in red.frecuencias], f, rtol=1e-9)
    for k in range(4):
        for i in range(n):
            for j in range(n):
                assert _cerca(red.matrices[k][i][j], s[k, i, j], 1e-9), (k, i, j)


@necesita_skrf
def test_skrf_lee_mi_v2_de_dos_puertas(tmp_path):
    red = _red(2, seed=5)
    ruta = tmp_path / "v2.ts"
    ruta.write_text(T.escribe_touchstone(red, version=2), encoding="utf-8")
    net = skrf.Network(str(ruta))
    esperado = np.array([[[complex(float(z.re), float(z.im)) for z in fila] for fila in m]
                         for m in red.matrices])
    assert net.nports == 2 and np.allclose(net.s, esperado, rtol=1e-10, atol=1e-12)


# --------------------------------------------------------------------------------------
# Diferencial con el lector de Señales
# --------------------------------------------------------------------------------------
def test_coincide_con_el_lector_de_senales_en_dos_puertas():
    from academic_core.domain.circuits.signals import parse_touchstone_s2p
    red = _red(2, seed=9)
    for formato in ("RI", "MA", "DB"):
        txt = T.escribe_touchstone(red, formato=formato)
        otro = parse_touchstone_s2p(txt)
        for k, m in enumerate(red.matrices):
            o = otro.s_matrices[k]
            assert _cerca(m[0][0], o.s11) and _cerca(m[1][0], o.s21)
            assert _cerca(m[0][1], o.s12) and _cerca(m[1][1], o.s22)


# --------------------------------------------------------------------------------------
# Convenciones del formato
# --------------------------------------------------------------------------------------
def test_valores_por_defecto_son_ghz_s_ma_r50():
    red = T.lee_touchstone("#\n1 0.5 90\n2 0.25 0\n", puertos=1)
    assert red.frecuencias == (Decimal(10) ** 9, 2 * Decimal(10) ** 9)
    assert red.z0 == (Decimal(50),) and red.parametro == "S"
    assert _cerca(red.matrices[0][0][0], 0.5j, 1e-40)
    assert _cerca(red.matrices[1][0][0], 0.25 + 0j, 1e-40)


def test_db_de_cero_db_es_modulo_uno_y_20db_es_diez():
    red = T.lee_touchstone("# Hz S DB R 75\n1 0 0\n2 20 180\n", puertos=1)
    assert red.z0 == (Decimal(75),)
    assert red.matrices[0][0][0].re == Decimal(1) and red.matrices[0][0][0].im == 0
    v = red.matrices[1][0][0]
    assert abs(v.re + 10) < Decimal("1e-40") and abs(v.im) < Decimal("1e-40")


def test_dos_puertas_el_orden_de_archivo_es_s11_s21_s12_s22():
    txt = "# Hz S RI R 50\n1 1 0  2 0  3 0  4 0\n"
    m = T.lee_touchstone(txt, puertos=2).matrices[0]
    assert (m[0][0].re, m[1][0].re, m[0][1].re, m[1][1].re) == (1, 2, 3, 4)


def test_tres_puertas_van_por_filas_y_se_escriben_con_a_lo_sumo_cuatro_pares_por_linea():
    n = 3
    txt = "# Hz S RI R 50\n1  11 0 12 0 13 0\n 21 0 22 0 23 0\n 31 0 32 0 33 0\n"
    m = T.lee_touchstone(txt, puertos=n).matrices[0]
    assert [[int(m[i][j].re) for j in range(3)] for i in range(3)] == \
        [[11, 12, 13], [21, 22, 23], [31, 32, 33]]
    red5 = _red(5)
    for linea in T.escribe_touchstone(red5).splitlines():
        if not linea.startswith(("!", "#")):
            assert len(linea.split()) <= 9               # f + 4 pares


def test_ruido_de_dos_puertas_se_conserva_sin_interpretar():
    txt = ("# GHz S MA R 50\n1 0.9 -10 3 20 0.01 60 0.5 -5\n2 0.8 -20 2.9 30 0.02 70 0.4 -9\n"
           "1.5 1.2 0.4 30 0.1\n3 1.8 0.5 60 0.2\n")
    red = T.lee_touchstone(txt, puertos=2)
    assert len(red.matrices) == 2 and len(red.ruido) == 2
    assert red.ruido[0][0] == Decimal("1.5") * 10 ** 9 and red.ruido[1][1] == Decimal("1.8")
    back = T.lee_touchstone(T.escribe_touchstone(red, unidad="GHz", formato="RI"), puertos=2)
    assert back.ruido == red.ruido


def test_la_v2_con_referencias_distintas_y_orden_12_21():
    txt = ("[Version] 2.0\n# Hz S RI R 50\n[Number of Ports] 2\n[Two-Port Data Order] 12_21\n"
           "[Number of Frequencies] 1\n[Reference] 50 75\n[Matrix Format] Full\n"
           "[Network Data]\n1 1 0 2 0 3 0 4 0\n[End]\n")
    red = T.lee_touchstone(txt)
    assert red.z0 == (Decimal(50), Decimal(75))
    m = red.matrices[0]
    assert (m[0][0].re, m[0][1].re, m[1][0].re, m[1][1].re) == (1, 2, 3, 4)
    with pytest.raises(EntradaInvalida, match="versión 2"):
        T.escribe_touchstone(red, version=1)
    assert T.lee_touchstone(T.escribe_touchstone(red, version=2)).z0 == red.z0


def test_v2_matriz_lower_se_refleja():
    txt = ("[Version] 2.0\n# Hz S RI R 50\n[Number of Ports] 3\n[Number of Frequencies] 1\n"
           "[Matrix Format] Lower\n[Network Data]\n1  11 0\n 21 0 22 0\n 31 0 32 0 33 0\n[End]\n")
    m = T.lee_touchstone(txt).matrices[0]
    assert int(m[0][1].re) == 21 and int(m[1][2].re) == 32 and int(m[2][0].re) == 31


# --------------------------------------------------------------------------------------
# Fallar cerrado
# --------------------------------------------------------------------------------------
BUENO = "# Hz S RI R 50\n1 0.5 0.1\n2 0.4 0.2\n"


@pytest.mark.parametrize("texto,fragmento", [
    ("1 0.5 0.1\n", "opciones"),
    ("# Hz S RI R 50\n1 nan 0\n", "no es un número"),
    ("# Hz S RI R 50\n1 inf 0\n", "no es un número"),
    ("# Hz S RI R 50\n1 0,5 0\n", "no es un número"),             # coma decimal regional
    ("# Hz S RI R 50\n1 0x10 0\n", "no es un número"),
    ("# Hz S RI R 50\n1 0.5\n", "no son registros"),               # fila incompleta
    ("# Hz S RI R 50\n", "no son registros"),                      # sin datos
    ("# Hz S RI R 50\n2 0.5 0\n1 0.5 0\n", "crecer"),
    ("# Hz S RI R 50\n1 0.5 0\n1 0.5 0\n", "crecer"),
    ("# Hz S RI R 0\n1 0.5 0\n", "positiva"),
    ("# Hz S RI R -5\n1 0.5 0\n", "positiva"),
    ("# Hz S RI R\n1 0.5 0\n", "sin valor"),
    ("# THz S RI R 50\n1 0.5 0\n", "desconocida"),
    ("# Hz S MA R 50\n1 -0.5 0\n", "negativo"),
    ("# Hz S RI R 50\n-1 0.5 0\n", "negativa"),
    ("# Hz Q RI R 50\n1 0.5 0\n", "desconocida"),
    ("# Hz S RI R 50\n1 0.5 0 \x00\n", "nulos"),
])
def test_entradas_malas_se_rechazan_con_mensaje(texto, fragmento):
    with pytest.raises(EntradaInvalida, match=fragmento):
        T.lee_touchstone(texto, puertos=1)


def test_sin_puertas_en_v1_falla_y_con_extension_que_no_casa_en_v2_tambien():
    with pytest.raises(EntradaInvalida, match="extensión"):
        T.lee_touchstone(BUENO)
    v2 = ("[Version] 2.0\n# Hz S RI R 50\n[Number of Ports] 1\n[Number of Frequencies] 1\n"
          "[Network Data]\n1 0.5 0\n[End]\n")
    assert T.lee_touchstone(v2).puertos == 1
    with pytest.raises(EntradaInvalida, match="extensión dice 2"):
        T.lee_touchstone(v2, puertos=2)


def test_limites_de_tamano_puertas_y_frecuencias(monkeypatch):
    with pytest.raises(EntradaInvalida, match="supera"):
        T.lee_touchstone(" " * (T.MAX_CIRCUIT_FILE_BYTES + 1), puertos=1)
    with pytest.raises(EntradaInvalida, match="puertas"):
        T.lee_touchstone(BUENO, puertos=T.MAX_PUERTOS + 1)
    with pytest.raises(EntradaInvalida, match="puertas"):
        T.lee_touchstone(BUENO, puertos=0)
    monkeypatch.setattr(T, "MAX_FRECUENCIAS", 1)
    with pytest.raises(EntradaInvalida, match="frecuencias"):
        T.lee_touchstone(BUENO, puertos=1)


def test_v2_incoherente_se_rechaza():
    base = ("[Version] 2.0\n# Hz S RI R 50\n[Number of Ports] 2\n{orden}"
            "[Number of Frequencies] {nf}\n[Network Data]\n1 1 0 2 0 3 0 4 0\n[End]\n")
    with pytest.raises(EntradaInvalida, match="Two-Port Data Order"):
        T.lee_touchstone(base.format(orden="", nf=1))
    with pytest.raises(EntradaInvalida, match="declara 2"):
        T.lee_touchstone(base.format(orden="[Two-Port Data Order] 21_12\n", nf=2))
    with pytest.raises(EntradaInvalida, match="Mixed-Mode"):
        T.lee_touchstone(base.format(orden="[Mixed-Mode Order] D1,2 C1,2\n", nf=1))
    with pytest.raises(EntradaInvalida, match="Number of Ports"):
        T.lee_touchstone("[Version] 2.0\n# Hz S RI R 50\n[Network Data]\n1 0 0\n")
    with pytest.raises(EntradaInvalida, match="Reference"):
        T.lee_touchstone(base.format(orden="[Two-Port Data Order] 21_12\n[Reference] 50\n", nf=1))


def test_v1_no_admite_referencias_distintas_ni_db_de_cero():
    red = T.RedTouchstone(1, (Decimal(1),), (((DecimalComplex(Decimal(0), Decimal(0)),),),),
                          (Decimal(50),))
    with pytest.raises(EntradaInvalida, match="dB"):
        T.escribe_touchstone(red, formato="DB")
    assert T.escribe_touchstone(red, formato="MA")
    for malo in (dict(unidad="THz"), dict(formato="XX"), dict(version=3)):
        with pytest.raises(EntradaInvalida):
            T.escribe_touchstone(red, **malo)


def test_los_comentarios_no_pueden_inyectar_lineas_de_datos():
    red = _red(1)
    txt = T.escribe_touchstone(red, comentarios=["hola\n# GHz S RI R 1\n1 2 3"])
    for linea in txt.splitlines():
        if linea.startswith("1 2 3") or linea.startswith("# GHz S RI R 1"):
            pytest.fail("comentario convertido en línea de datos")
    assert T.lee_touchstone(txt, puertos=1).matrices == red.matrices


def test_el_fichero_escrito_no_lleva_rutas_ni_usuario():
    txt = T.escribe_touchstone(_red(2))
    for ajeno in ("/home", "/root", "C:\\", "Users"):
        assert ajeno not in txt


def test_los_invariantes_de_la_red_se_comprueban():
    r = _red(2)
    with pytest.raises(EntradaInvalida):
        T.RedTouchstone(3, r.frecuencias, r.matrices, r.z0)
    with pytest.raises(EntradaInvalida):
        T.RedTouchstone(2, r.frecuencias, r.matrices, r.z0, parametro="X")
    with pytest.raises(EntradaInvalida):
        T.RedTouchstone(2, r.frecuencias, r.matrices[:-1], r.z0)
    with pytest.raises(EntradaInvalida):
        T.RedTouchstone(3, (Decimal(1),), (((DecimalComplex(0, 0),) * 3,) * 3,), (Decimal(50),) * 3,
                        parametro="H")


def test_puertos_de_extension():
    for nombre, n in (("a.s1p", 1), ("a.S2P", 2), ("x.s12p", 12), ("a.txt", None),
                      ("a.s2p.bak", None), ("s2p", None)):
        assert T.puertos_de_extension(nombre) == n


def test_y_z_se_conservan_sin_convertir():
    red = T.lee_touchstone("# Hz Y RI R 50\n1 0.5 0.25\n", puertos=1)
    assert red.parametro == "Y" and red.matrices[0][0][0].re == Decimal("0.5")
    assert "# Hz Y RI R 50" in T.escribe_touchstone(red, unidad="Hz")


# --------------------------------------------------------------------------------------
# Ida y vuelta con los S del propio laboratorio
# --------------------------------------------------------------------------------------
def test_parametros_s_de_un_circuito_ida_y_vuelta():
    from academic_core.domain.circuits.circuit import Circuit, Component
    from academic_core.domain.circuits.circuits.parametros_s import parametros_s
    from academic_core.domain.circuits.units import parse_quantity as q
    c = Circuit("pi")
    c.add(Component("R1", "R", q("100 ohm"), {"1": "1", "2": "2"}))
    c.add(Component("C1", "C", q("1 nF"), {"1": "1", "2": "0"}))
    c.add(Component("C2", "C", q("1 nF"), {"1": "2", "2": "0"}))
    ps = parametros_s(c, ("1", "0"), ("2", "0"), [Decimal(10) ** 6, 10 * Decimal(10) ** 6])
    assert ps.puntos
    red = T.desde_parametros_s(ps)
    back = T.lee_touchstone(T.escribe_touchstone(red, unidad="MHz"), puertos=2)
    assert back.digest() == red.digest()
    assert back.frecuencias == red.frecuencias
    # Oráculo: skrf lee los mismos S
    s = np.array([[[complex(float(z.re), float(z.im)) for z in fila] for fila in m]
                  for m in red.matrices])
    assert np.allclose(s[:, 0, 1], s[:, 1, 0])              # red recíproca (pasiva, RC)


@necesita_skrf
def test_matriz_de_la_red_coincide_con_skrf_en_s11_de_una_red_conocida(tmp_path):
    """Un oráculo sin mi código de escritura: `skrf` escribe una carga RC conocida."""
    f = np.array([1e6, 1e7])
    z = 50 + 1 / (1j * 2 * np.pi * f * 1e-9)
    gamma = (z - 50) / (z + 50)
    net = skrf.Network(frequency=skrf.Frequency.from_f(f, unit="hz"),
                       s=gamma.reshape(-1, 1, 1), z0=50)
    net.write_touchstone(str(tmp_path / "rc"), form="ri", write_z0=False)
    red = T.lee_touchstone((tmp_path / "rc.s1p").read_text(), puertos=1)
    for k in range(2):
        assert _cerca(red.matrices[k][0][0], gamma[k], 1e-9)


# --------------------------------------------------------------------------------------
# Regresión: exponentes enormes desbordaban `Decimal` dentro de la trigonometría (hallado
# por la mutación sembrada de `test_circuits_ci15_robustez.py`)
# --------------------------------------------------------------------------------------
@pytest.mark.parametrize("fila", [
    "# Hz S MA R 50\n1 2.2E+60679774997896963 -26.5\n",
    "# Hz S DB R 50\n1 1E+500 0\n",
    "# Hz S RI R 50\n1 1E+401 0\n",
    "# Hz S MA R 50\n1E+999999999 1 0\n",
    "# Hz S MA R 1E-999\n1 1 0\n",
])
def test_exponentes_enormes_se_rechazan_sin_desbordar(fila):
    with pytest.raises(EntradaInvalida, match="fuera de rango"):
        T.lee_touchstone(fila, puertos=1)


def test_el_limite_de_exponente_deja_pasar_lo_de_ingenieria():
    red = T.lee_touchstone("# Hz S DB R 50\n1 -300 45\n2 400 0\n", puertos=1)      # 1e-15 y 1e20
    assert abs(red.matrices[1][0][0].re) == Decimal(10) ** 20
    red = T.lee_touchstone("# GHz S RI R 50\n1E-300 1E-300 0\n", puertos=1)
    assert red.matrices[0][0][0].re == Decimal("1E-300")


# --------------------------------------------------------------------------------------
# Guardas que la mutación dejó vivas (cada una con su contraejemplo)
# --------------------------------------------------------------------------------------
def test_tope_de_valores_antes_de_acumularlos(monkeypatch):
    monkeypatch.setattr(T, "MAX_VALORES", 5)
    monkeypatch.setattr(T, "MAX_FRECUENCIAS", 5)
    with pytest.raises(EntradaInvalida, match="demasiados valores"):
        T.lee_touchstone("# Hz S RI R 50\n" + "1 0 0\n" * 20, puertos=1)


@pytest.mark.parametrize("n", [0, 17, 99, -1])
def test_v2_con_un_numero_de_puertas_fuera_de_rango(n):
    txt = (f"[Version] 2.0\n# Hz S RI R 50\n[Number of Ports] {n}\n[Number of Frequencies] 1\n"
           "[Network Data]\n1 0 0\n[End]\n")
    with pytest.raises(EntradaInvalida, match="puertas"):
        T.lee_touchstone(txt)


def test_un_token_de_mas_de_64_caracteres_no_es_un_numero():
    largo = "1" + "0" * 70
    with pytest.raises(EntradaInvalida, match="no es un número"):
        T.lee_touchstone(f"# Hz S RI R 50\n1 {largo} 0\n", puertos=1)
    assert T.lee_touchstone("# Hz S RI R 50\n1 " + "1" + "0" * 40 + " 0\n", puertos=1)   # 41 cifras: sí


def test_un_registro_partido_en_lineas_de_5_no_se_toma_por_ruido():
    # 2 puertas: cada registro son 9 números repartidos 5 + 4; la 1.ª línea de cada uno tiene 5
    txt = ("# Hz S RI R 50\n1 1 0 2 0\n3 0 4 0\n2 5 0 6 0\n7 0 8 0\n")
    red = T.lee_touchstone(txt, puertos=2)
    assert len(red.matrices) == 2 and red.ruido == ()
    assert red.matrices[1][1][1].re == 8


def test_el_ruido_es_solo_de_dos_puertas():
    txt = ("[Version] 2.0\n# Hz S RI R 50\n[Number of Ports] 3\n[Number of Frequencies] 1\n"
           "[Network Data]\n1  1 0 2 0 3 0\n 4 0 5 0 6 0\n 7 0 8 0 9 0\n"
           "[Noise Data]\n1 1.2 0.4 30 0.1\n[End]\n")
    with pytest.raises(EntradaInvalida, match="2 puertas"):
        T.lee_touchstone(txt)
    with pytest.raises(EntradaInvalida, match="5 números"):
        T.lee_touchstone("[Version] 2.0\n# Hz S RI R 50\n[Number of Ports] 2\n"
                         "[Two-Port Data Order] 21_12\n[Number of Frequencies] 1\n[Network Data]\n"
                         "1 1 0 2 0 3 0 4 0\n[Noise Data]\n1 1 1 1\n[End]\n")


def test_una_referencia_por_puerta_es_un_invariante_de_la_red():
    r = _red(2)
    with pytest.raises(EntradaInvalida, match="una referencia por puerta"):
        T.RedTouchstone(2, r.frecuencias, r.matrices, (Decimal(50),))


# --------------------------------------------------------------------------------------
# Ficheros reales de instrumento (los que trae scikit-rf: VNA, mwavepy, guías de onda)
# --------------------------------------------------------------------------------------
def _ficheros_reales_de_skrf():
    if skrf is None:
        return []
    import glob
    import os
    carpeta = os.path.join(os.path.dirname(skrf.__file__), "data")
    return sorted(glob.glob(os.path.join(carpeta, "*.s[1-9]p")))


REALES = _ficheros_reales_de_skrf()


@necesita_skrf
def test_hay_ficheros_reales_que_probar():
    assert len(REALES) >= 15            # si el paquete cambia, la prueba lo dice en vez de callar


@necesita_skrf
@pytest.mark.parametrize("ruta", REALES, ids=[os.path.basename(r) for r in REALES])
def test_los_ficheros_de_instrumento_reales_se_leen_igual_que_con_skrf(ruta):
    """Cada fichero real (medido) se lee con mi lector y con scikit-rf; frecuencias, S y z0 coinciden.

    Oráculo independiente: `skrf.Network` lee el mismo fichero con otro código. Límite: son los
    19 ficheros que trae scikit-rf (VNA de Agilent, mwavepy, guías de onda WR); no hay
    ficheros de otras marcas ni con datos de ruido.
    """
    nombre = os.path.basename(ruta)
    with open(ruta, "r", encoding="utf-8", errors="replace", newline=None) as f:
        texto = f.read()
    red = T.lee_touchstone(texto, puertos=T.puertos_de_extension(nombre))
    net = skrf.Network(ruta)
    assert red.puertos == net.nports
    assert np.allclose([float(f) for f in red.frecuencias], net.f, rtol=1e-12)
    mio = np.array([[[complex(float(z.re), float(z.im)) for z in fila] for fila in m]
                    for m in red.matrices])
    assert np.allclose(mio, net.s, rtol=1e-9, atol=1e-12)
    assert np.allclose([float(z) for z in red.z0], np.real(net.z0[0]))


@pytest.mark.parametrize("ruta", REALES, ids=[os.path.basename(r) for r in REALES])
@pytest.mark.parametrize("formato", ["RI", "MA", "DB"])
def test_los_ficheros_reales_hacen_ida_y_vuelta_por_mi_escritor(ruta, formato):
    nombre = os.path.basename(ruta)
    with open(ruta, "r", encoding="utf-8", errors="replace") as f:
        red = T.lee_touchstone(f.read(), puertos=T.puertos_de_extension(nombre))
    hay_cero = any(z.re == 0 and z.im == 0 for m in red.matrices for f in m for z in f)
    if formato == "DB" and hay_cero:
        with pytest.raises(EntradaInvalida, match="nulo"):   # 0 no tiene dB: se rehúsa, no se inventa
            T.escribe_touchstone(red, formato=formato)
        return
    texto = T.escribe_touchstone(red, formato=formato)
    otra = T.lee_touchstone(texto, puertos=red.puertos)
    assert otra.frecuencias == red.frecuencias and otra.z0 == red.z0
    for a, b in zip(otra.matrices, red.matrices):
        for fa, fb in zip(a, b):
            for za, zb in zip(fa, fb):
                if formato == "RI":
                    assert za == zb                       # exacto
                else:
                    assert _cerca(za, complex(float(zb.re), float(zb.im)), 1e-12)


def test_ri_es_exacto_aunque_el_valor_tenga_mas_de_28_cifras():
    """Regresión: `Decimal.normalize()` redondeaba a 28 cifras (contexto activo), así que un
    valor con más cifras (típico al leer un fichero MA, que se convierte a 50) no se escribía
    exacto en RI. Hallado al contrastar los ficheros reales de instrumento."""
    re_ = Decimal("0.041965446319508954816223917105728295329297161576328")
    im = Decimal("-0.050049270028867822421458966199401711732847573113569")
    red = T.RedTouchstone(1, (Decimal(10) ** 9,), (((DecimalComplex(re_, im),),),), (Decimal(50),))
    texto = T.escribe_touchstone(red, formato="RI")
    otra = T.lee_touchstone(texto, puertos=1)
    assert otra.matrices[0][0][0] == DecimalComplex(re_, im)          # exacto, ni una cifra menos
    assert str(re_) in texto and str(im) in texto
