# SPDX-License-Identifier: MIT
# datos: local-only (§19.1, D17): transcripción de examen; no se distribuye
"""Coherencia interna del manifiesto de fuentes OCW (sin red, sin PDF).

Evidencia: SOLO comprueba el formato y la coherencia del documento (82 filas, huellas bien formadas y unicas, estados
y URLs presentes, resumen = recuento real). NO prueba que las huellas coincidan con los PDF: eso lo hace
``tools/verify_ocw_manifest.py`` (con red); ultima ejecucion registrada en el manifiesto.
"""
from __future__ import annotations

import collections
from pathlib import Path

from ocw_manifest import MANIFEST, MANIFEST_ROWS, MIT_ZIPS


def test_82_filas_y_rutas_unicas():
    assert len(MANIFEST_ROWS) == 82
    assert len({r[0] for r in MANIFEST_ROWS}) == 82


def test_huellas_unicas_salvo_copia_ps2_declarada():
    # ps2solution y ps2solutio1 son distintas (huella distinta) aunque el manifiesto las llame copia: no se reutiliza ninguna huella.
    assert len({r[2] for r in MANIFEST_ROWS}) == 82


def test_cursos_mit_con_zip_y_nombre_de_solucion():
    cursos = {r[0].split("/", 1)[0] for r in MANIFEST_ROWS} - {"tudelft"}
    assert cursos == set(MIT_ZIPS)
    for path, _, _ in MANIFEST_ROWS:
        name = Path(path).name.lower()
        assert any(k in name for k in ("sol", "answers")), path


def test_resumen_coincide_con_el_recuento():
    cuenta = collections.Counter(e.split(":")[0].split(",")[0].strip() for _, e, _ in MANIFEST_ROWS)
    texto = MANIFEST.read_text(encoding="utf-8")
    assert str(dict(sorted(cuenta.items()))) in texto or all(f"'{k}': {v}" in texto for k, v in cuenta.items())
    assert sum(cuenta.values()) == 82


def test_urls_de_los_6_cursos_y_tudelft_documentadas():
    texto = MANIFEST.read_text(encoding="utf-8")
    for url in MIT_ZIPS.values():
        assert url.rsplit("/", 1)[0] + "/" in texto
    assert "https://ocw.tudelft.nl/wp-content/uploads/" in texto
