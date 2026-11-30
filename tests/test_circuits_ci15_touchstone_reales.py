# SPDX-License-Identifier: MIT
"""CI-15 §5.2 (2026-11-28): Touchstone **reales** de otras marcas y de un instrumento.

Ficheros (no se copian al repositorio: se descargan fijados por sha256, o se leen de
``ACORE_TOUCHSTONE_DIR``):

* **Johanson Technology** (fabricante): condensadores serie C (QCCF), condensadores L en
  *shunt-through* **medidos con un VNA HP 8720C** (2003) y bobinas bobinadas L-07W; 999 a 20 001
  frecuencias, hasta 3 MB.
* **HFSS 11, 14 y 2018 / Ansys** (simulador EM), del corpus de pruebas de scikit-rf (BSD-3).

Oráculos: **scikit-rf** (`skrf.Network`, lector independiente; mismas frecuencias y |ΔS| < 1e-12)
y la física de cada pieza: el condensador en serie y la bobina en serie son **recíprocos**
(S21 = S12) y **pasivos** (|S11|² + |S21|² ≤ 1, con la holgura del ruido de medida); a baja frecuencia el condensador en serie
bloquea (|S21| ≪ 1) y la bobina deja pasar (|S21| ≈ 1).

Hallazgo: HFSS guarda en **comentarios** una impedancia de puerto por frecuencia («Data is not
renormalized») y scikit-rf la usa; el lector del laboratorio no la lee (no es de la
especificación) y ahora **avisa**. Dos ficheros de scikit-rf con R compleja en la línea de opciones
(`R (50+50j)`, extensión de scikit-rf) se rehúsan: la especificación pide una R real.

Límite: siguen sin ficheros reales en Y/Z/H/G (todos estos son S) y sin modo mixto.
"""

from __future__ import annotations

import hashlib
import os
import urllib.parse
import urllib.request
from pathlib import Path

import pytest

from academic_core.domain.circuits.circuits import touchstone as T
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida

JT = "https://www.johansontechnology.com/docs/"
SK = "https://raw.githubusercontent.com/scikit-rf/scikit-rf/master/skrf/io/tests/"
FICHEROS = {
    "QCCF0R1_H-SER.s2p": (JT + "3857/", "0aa0351557c964a75467878da2f137b83b5a56db55ca179c423a5576f97bac0c", "C"),
    "QCCF1R0_H-SER.s2p": (JT + "3858/", "e2f29e6cbd09bd5b38a2e78befa045de3b54f0d45c352e2a41281fdf3fd0894b", "C"),
    "QCCF1R5_H-SER.s2p": (JT + "3859/", "0f0f5ebba5149fd252b71b4c97b5e065d1360790b94d2514c3881f86b0764fa2", "C"),
    "R05L0R2_SNT.s2p": (JT + "212/", "f4cf33aa5c0ed8219576949e52d34b1d67666007d83326add8230a028fce645b", "shunt"),
    "R05L0R3_SNT.s2p": (JT + "211/", "8116fcab4d729e5d28eaf1465684dc796c5cadc8988905640dcde0bf5727bc6c", "shunt"),
    "R05L0R4_SNT.s2p": (JT + "210/", "57c59c3309c13aa77179b21195e13b380111dbf4b1a2796cb08f32636159a66e", "shunt"),
    "L-07W1N0-SER.s2p": (JT + "3979/", "b52000223a0d89316802d8e56020fafcc339f80491271fe5c09712dd54157166", "L"),
    "L-07W1N2-SER.s2p": (JT + "3980/", "3c3761d0890d836a49d20d3efba540cd0e37bea69e4d85655732ac2f32ac9522", "L"),
    "L-07W1N8-SER.s2p": (JT + "3981/", "a353a2b67890c350c4e1edef4087dd23ebf71e1ca4b49edd8a25c7b2dfc8ee48", "L"),
    "hfss_oneport.s1p": (SK, "70a2c6869f40d673b15a33e55df7d5ea0fb8d436b6f7a25eb5786706c253049b", "hfss"),
    "hfss_twoport.s2p": (SK, "b961f9415b179480193eefb1594b56e21541253075cecc4a202593264a5f365a", "hfss"),
    "ansys_modal_data.s2p": (SK, "98ee1da153b371c855acef769a3bb6315f84fdac58a02073f97ad4bdc0965bd0", "hfss"),
    "ansys_terminal_data.s2p": (SK, "c44fee43ef7ee58fcfeac664161e0d829097f91e7454f7ab507c6c4a2bbdd59f", "hfss"),
    "simple_touchstone.s2p": (SK, "7253d2d163bfcd448b03c75d30054bad6b6d2f79d7de492303b1fb0c205b38f4", "R compleja"),
    "double_option_line.s2p": (SK, "071287ae16c36827336a793a4a93fe0abedb0f397f7fe57a4311af42ff5e00ce", "R compleja"),
}

pytestmark = pytest.mark.external


def _fichero(nombre: str, tmp_path_factory) -> Path:
    d = os.environ.get("ACORE_TOUCHSTONE_DIR")
    if d and (Path(d) / nombre).exists():
        ruta = Path(d) / nombre
    else:
        base, _sha, _k = FICHEROS[nombre]
        ruta = tmp_path_factory.getbasetemp() / nombre
        if not ruta.exists():
            try:
                with urllib.request.urlopen(base + urllib.parse.quote(nombre), timeout=60) as r:
                    ruta.write_bytes(r.read())
            except OSError as e:
                pytest.skip(f"sin acceso a {base}: {e}")
    assert hashlib.sha256(ruta.read_bytes()).hexdigest() == FICHEROS[nombre][1], f"{nombre} cambió"
    return ruta


def _puertos(nombre: str) -> int:
    return int(nombre.rsplit(".s", 1)[1][:-1])


def _np(red):
    np = pytest.importorskip("numpy")
    return np.array([[[complex(float(x.re), float(x.im)) for x in fila] for fila in m] for m in red.matrices])


LEIBLES = [n for n, (_b, _s, k) in FICHEROS.items() if k != "R compleja"]


@pytest.mark.parametrize("nombre", LEIBLES)
def test_coincide_con_scikit_rf(nombre, tmp_path_factory):
    skrf = pytest.importorskip("skrf")
    np = pytest.importorskip("numpy")
    ruta = _fichero(nombre, tmp_path_factory)
    red = T.lee_touchstone(ruta.read_text(encoding="latin-1"), puertos=_puertos(nombre))
    ref = skrf.Network(str(ruta))
    f = np.array([float(x) for x in red.frecuencias])
    assert f.shape == ref.f.shape and np.max(np.abs(f - ref.f)) <= 1e-9 * ref.f.max()
    assert np.max(np.abs(_np(red) - ref.s)) < 1e-12
    hfss = FICHEROS[nombre][2] == "hfss"
    assert any("impedancias de puerto por frecuencia" in a for a in red.avisos) is hfss


@pytest.mark.parametrize("nombre", [n for n, (_b, _s, k) in FICHEROS.items() if k in ("C", "L", "shunt")])
def test_fisica_reciproca_y_pasiva(nombre, tmp_path_factory):
    np = pytest.importorskip("numpy")
    red = T.lee_touchstone(_fichero(nombre, tmp_path_factory).read_text(encoding="latin-1"), puertos=2)
    s = _np(red)
    # cotas fijadas **después** de ver los datos (medidas: ruido del VNA y del de-embedding):
    # reciprocidad peor 2,4e-2 (mediana 2,3e-3) y |S11|²+|S21|² hasta 1,016 en el shunt-through.
    # No es un oráculo estricto: detecta un lector que cruce S12/S21 o lea mal el módulo.
    rec = np.abs(s[:, 1, 0] - s[:, 0, 1])
    assert np.max(rec) < 3e-2 and np.median(rec) < 5e-3
    potencia = np.abs(s[:, 0, 0]) ** 2 + np.abs(s[:, 1, 0]) ** 2
    assert np.max(potencia) <= 1.02


@pytest.mark.parametrize("nombre, k", [(n, k) for n, (_b, _s, k) in FICHEROS.items() if k in ("C", "L")])
def test_baja_frecuencia_c_bloquea_y_l_deja_pasar(nombre, k, tmp_path_factory):
    np = pytest.importorskip("numpy")
    red = T.lee_touchstone(_fichero(nombre, tmp_path_factory).read_text(encoding="latin-1"), puertos=2)
    s21 = abs(_np(red)[0, 1, 0])
    f0 = float(red.frecuencias[0])
    if k == "C":
        # 1 pF a f0: |Z| = 1/(2πf0C) ≫ 100 Ω ⇒ |S21| ≈ 2·50/|Z| ≪ 1 (cota holgada: < 0,2)
        assert s21 < 0.2, (f0, s21)
    else:
        assert s21 > 0.95, (f0, s21)


@pytest.mark.parametrize("nombre", ["simple_touchstone.s2p", "double_option_line.s2p"])
def test_r_compleja_en_la_linea_de_opciones_se_rehusa(nombre, tmp_path_factory):
    with pytest.raises(EntradaInvalida, match="no es un número"):
        T.lee_touchstone(_fichero(nombre, tmp_path_factory).read_text(encoding="latin-1"), puertos=2)
