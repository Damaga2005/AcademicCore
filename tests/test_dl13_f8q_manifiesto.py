# SPDX-License-Identifier: MIT
"""Criterio 8 de §18.2: «motor certificado intacto» por manifiesto SHA-256, sin git.

El manifiesto (`tests/f8q_manifiesto.json`) se generó desde el commit certificado `0cf3554`.
Esta prueba no necesita git; la segunda, cuando git y el commit están, comprueba que el
manifiesto es fiel al certificado (no se puede regenerar desde el árbol actual para que pase).
"""
import json
import os
import shutil

import pytest

from tests.f8q_intacto import (
    _RENOMBRADO,
    AHORA,
    MANIFIESTO,
    _git,
    _sha,
    cambios_f8q,
    cambios_por_manifiesto,
)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def test_el_motor_f8q_coincide_con_el_manifiesto():
    assert cambios_por_manifiesto(ROOT) == []


def test_el_manifiesto_es_el_del_certificado():
    with open(os.path.join(ROOT, MANIFIESTO), encoding="utf-8") as fh:
        doc = json.load(fh)
    lista = _git(ROOT, "ls-tree", "-r", "--name-only", f"{doc['certificado']}:"
                 f"{doc['paquete_certificado']}")
    if lista.returncode != 0:
        pytest.skip("sin git o sin el commit certificado (clon superficial): el manifiesto "
                    "no se puede contrastar aquí; la comparación sin git sí corre")
    nombres = lista.stdout.split()
    assert sorted(nombres) == sorted(doc["ficheros"])
    for n in nombres:
        t = _git(ROOT, "show", f"{doc['certificado']}:{doc['paquete_certificado']}/{n}").stdout
        assert _sha(t.replace("\r\n", "\n").replace(*_RENOMBRADO)) == doc["ficheros"][n], n
    assert cambios_f8q(ROOT) == []


def test_el_manifiesto_ve_un_cambio_un_fichero_de_mas_y_uno_de_menos(tmp_path):
    """Contraejemplos: copia del paquete con un byte cambiado, un fichero añadido y otro
    quitado; los tres se notan. Un CRLF en vez de LF no cuenta como cambio."""
    copia = tmp_path / "digital"
    shutil.copytree(os.path.join(ROOT, AHORA), copia,
                    ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    (tmp_path / "tests").mkdir()
    shutil.copy(os.path.join(ROOT, MANIFIESTO), tmp_path / MANIFIESTO)
    assert cambios_por_manifiesto(str(tmp_path), "digital") == []
    primero = min(copia.rglob("*.py"))
    texto = primero.read_text(encoding="utf-8")
    primero.write_bytes(texto.replace("\n", "\r\n").encode("utf-8"))
    assert cambios_por_manifiesto(str(tmp_path), "digital") == []
    primero.write_text(texto + "#\n", encoding="utf-8")
    (copia / "nuevo.py").write_text("", encoding="utf-8")
    ultimo = max(p for p in copia.rglob("*.py") if p not in (primero, copia / "nuevo.py"))
    ultimo.unlink()
    rel = lambda p: p.relative_to(copia).as_posix()
    assert cambios_por_manifiesto(str(tmp_path), "digital") == sorted(
        ["nuevo.py", rel(ultimo)]) + [rel(primero)]
