"""Caché de mapas de la UIT (``infrastructure.itu_maps``): verificación y fallo cerrado, sin red.

Se sustituye el registro por un conjunto falso (un ZIP pequeño creado aquí) y la descarga por
una función que copia bytes locales, para comprobar: huella del ZIP, huella de cada fichero,
fichero de la caché corrupto que se rehace, ZIP anidado, ``download=False`` sin caché y error
de red como «no disponible».
"""

from __future__ import annotations

import hashlib
import io
import zipfile

import pytest

from academic_core.infrastructure import itu_maps as M


def _zip(files: dict) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        for name, data in files.items():
            zf.writestr(name, data)
    return buf.getvalue()


def _sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


@pytest.fixture
def fake(tmp_path, monkeypatch):
    inner = _zip({"R.TXT": b"9 9\n9 9\n"})
    payload = _zip({"A.TXT": b"1 2\n3 4\n", "inner.zip": inner})
    ds = M.Dataset(name="fake", url="https://example.invalid/fake.zip", zip_sha256=_sha(payload),
                   members={"A.TXT": _sha(b"1 2\n3 4\n"), "inner.zip/R.TXT": _sha(b"9 9\n9 9\n")})
    monkeypatch.setitem(M.DATASETS, "fake", ds)
    monkeypatch.setenv("ACADEMIC_CORE_ITU_MAPS", str(tmp_path))
    calls = []

    def fake_download(d, target):
        calls.append(d.name)
        target.parent.mkdir(parents=True, exist_ok=True)
        data = state["payload"]
        if _sha(data) != d.zip_sha256:
            raise M.ItuMapsError("SHA-256 del ZIP descargado no coincide")
        target.write_bytes(data)

    state = {"payload": payload}
    monkeypatch.setattr(M, "_download", fake_download)
    return tmp_path, calls, state


def test_descarga_verifica_y_extrae(fake):
    root, calls, _ = fake
    assert M.read_member_text("fake", "A.TXT") == "1 2\n3 4\n"
    assert M.read_member_text("fake", "inner.zip/R.TXT") == "9 9\n9 9\n"
    assert calls == ["fake"]                       # el segundo sale del ZIP ya en caché
    assert M.read_member_text("fake", "A.TXT", download=False) == "1 2\n3 4\n"


def test_fichero_corrupto_en_cache_se_rehace(fake):
    root, calls, _ = fake
    p = M.ensure_member("fake", "A.TXT")
    p.write_bytes(b"manipulado")
    assert M.read_member_text("fake", "A.TXT") == "1 2\n3 4\n"


def test_zip_con_otra_huella_falla_cerrado(fake):
    root, calls, state = fake
    state["payload"] = _zip({"A.TXT": b"0 0\n0 0\n"})
    with pytest.raises(M.ItuMapsError):
        M.ensure_member("fake", "A.TXT")
    assert not (root / "fake" / "A.TXT").exists()


def test_miembro_con_otra_huella_falla_cerrado(fake, monkeypatch):
    root, calls, state = fake
    ds = M.DATASETS["fake"]
    monkeypatch.setitem(M.DATASETS, "fake", M.Dataset(ds.name, ds.url, ds.zip_sha256,
                                                      {"A.TXT": "0" * 64}))
    with pytest.raises(M.ItuMapsError):
        M.ensure_member("fake", "A.TXT")


def test_sin_cache_y_sin_descarga_no_disponible(fake):
    with pytest.raises(M.ItuMapsUnavailable):
        M.ensure_member("fake", "A.TXT", download=False)


def test_error_de_red_es_no_disponible(fake, monkeypatch):
    def boom(d, target):
        raise OSError("sin red")
    monkeypatch.setattr(M, "_download", boom)
    with pytest.raises(M.ItuMapsUnavailable):
        M.ensure_member("fake", "A.TXT")


def test_desconocido():
    with pytest.raises(M.ItuMapsError):
        M.ensure_member("no-existe", "X.TXT", download=False)
    with pytest.raises(M.ItuMapsError):
        M.ensure_member("p1510-1", "otro.txt", download=False)


def test_descarga_real_verifica_la_huella(tmp_path, monkeypatch):
    """``_download`` con un ``urlopen`` sustituido: bytes que no casan con la huella → error y sin fichero."""
    class Resp(io.BytesIO):
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

    monkeypatch.setattr(M.urllib.request, "urlopen", lambda url, timeout: Resp(b"no es el zip"))
    ds = M.Dataset("x", "https://example.invalid/x.zip", "0" * 64, {})
    target = tmp_path / "x" / "source.zip"
    with pytest.raises(M.ItuMapsError):
        M._download(ds, target)
    assert not target.exists() and not list((tmp_path / "x").glob("*.part"))


def test_carpeta_dentro_de_zip_anidado(tmp_path, monkeypatch):
    """«a.zip/carpeta con espacios/b.zip/f.txt»: la carpeta no se toma como otro ZIP."""
    inner = _zip({"f.txt": b"5 6\n"})
    mid = _zip({"carpeta con espacios/b.zip": inner})
    payload = _zip({"a.zip": mid})
    member = "a.zip/carpeta con espacios/b.zip/f.txt"
    ds = M.Dataset("anidado", "https://example.invalid/x.zip", _sha(payload), {member: _sha(b"5 6\n")})
    monkeypatch.setitem(M.DATASETS, "anidado", ds)
    monkeypatch.setenv("ACADEMIC_CORE_ITU_MAPS", str(tmp_path))
    monkeypatch.setattr(M, "_download", lambda d, target: (target.parent.mkdir(parents=True, exist_ok=True),
                                                           target.write_bytes(payload)))
    assert M._split_member(member) == ["a.zip", "carpeta con espacios/b.zip", "f.txt"]
    assert M.read_member_text("anidado", member) == "5 6\n"


def test_lazygrids_no_lee_al_preguntar_si_contiene():
    calls = []
    lg = M.LazyGrids({"a": lambda: calls.append("a") or 1, "b": lambda: 2})
    assert "a" in lg and "z" not in lg and len(lg) == 2 and calls == []
    assert lg["a"] == 1 and lg["a"] == 1 and calls == ["a"]
