"""Mapas digitales oficiales de la UIT: descarga bajo demanda, verificación y caché.

Los mapas no van en el repositorio. Se descargan de itu.int la primera vez que se piden, se
comprueba la huella SHA-256 del ZIP y la de cada fichero extraído, y se guardan en
``<user_data_dir>/itu_maps/<conjunto>/`` (o en el directorio de ``ACADEMIC_CORE_ITU_MAPS``).
Si una huella no coincide, falla cerrado (``ItuMapsError``) y no usa el fichero.

Sin red, o con ``download=False``, solo se usa lo que ya esté en la caché; si falta algo se
lanza ``ItuMapsUnavailable`` (los tests que lo necesitan lo informan como no verificado).

La interpolación y los cálculos están en el dominio (``satcom.itu_grid`` y los motores que lo
usan); este módulo solo entrega texto verificado.
"""

from __future__ import annotations

import hashlib
import io
import os
import shutil
import tempfile
import urllib.request
import zipfile
from dataclasses import dataclass
from pathlib import Path

from academic_core.runtime import user_data_dir


class ItuMapsError(RuntimeError):
    """Huella que no coincide, ZIP corrupto o fichero inesperado: no se usa."""


class ItuMapsUnavailable(ItuMapsError):
    """El mapa no está en la caché y no se ha permitido (o no se ha podido) descargarlo."""


@dataclass(frozen=True)
class Dataset:
    name: str
    url: str
    zip_sha256: str
    members: dict              # ruta dentro del ZIP (``interior.zip/fichero`` si va anidado) → SHA-256


DATASETS = {
    "p1510-1": Dataset(
        name="p1510-1",
        url="https://www.itu.int/dms_pubrec/itu-r/rec/p/R-REC-P.1510-1-201706-I!!ZIP-E.zip",
        zip_sha256="3363eafc8e15969136c1e491e26819b5c2c027a64df7cdcdd3ff97fee481c4a5",
        members={
            "T_Annual.TXT": "f6bffe4b18a2627078ebcfda5a73201a50086b418ee34a708f092827d64ed6c4",
            "T_Month01.TXT": "6fea86f65ff479f269f918d131ea7e396795595cf4556bb9e0cf557aac7887b2",
            "T_Month02.TXT": "a41caf454ba58cb4a5c533302b58a55e51e229464884adcb2806582b290ea27c",
            "T_Month03.TXT": "c2fe59b4e9b7ca6f224d5ed485dff3b22de25e41c784249aa1875b961b648e93",
            "T_Month04.TXT": "fce0452a4dd06a797e7e2c8399118e2cb189a8f297a8a0c6d46073d795ce288e",
            "T_Month05.TXT": "1578f17e95fd9503bebd1fdbc442bbd3a959c607dc0c5db9156956c726c5b3b2",
            "T_Month06.TXT": "62bcfe7bf3c395535dcab8f5f3dbd34d0fa6be255b4f8e9c4a1ed2f913394f88",
            "T_Month07.TXT": "d8fa4b0546efffe8fa732854e9421c37b9313b471e636562c943ccc2b7a71550",
            "T_Month08.TXT": "0db18e32d0503bf2138547911731c98cc2d2a236abb21f0b225abfb15009af61",
            "T_Month09.TXT": "ae52c0152c0665a805871bfac8c9694a794a7beb6fe57e36d24f2c4cc9113265",
            "T_Month10.TXT": "58a7d65d4f449d9cd790e538e894fe7504e5d08b56f2cc64d1147343e6d5fee6",
            "T_Month11.TXT": "5f1fc213ef893f31120621025d05af707f7c415c9dbd6d428b080a5a749aa191",
            "T_Month12.TXT": "5198ac84b278383df585b40c30c68e3edf56d214f8c95d5f5a0c152c88f42103",
        },
    ),
}

_TIMEOUT_S = 60
_CHUNK = 1 << 20


def cache_root() -> Path:
    env = os.environ.get("ACADEMIC_CORE_ITU_MAPS")
    return Path(env) if env else user_data_dir() / "itu_maps"


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(_CHUNK), b""):
            h.update(chunk)
    return h.hexdigest()


def _local_name(member: str) -> str:
    return member.replace("/", "__")


def _download(ds: Dataset, target: Path) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=target.parent, suffix=".part")
    try:
        with os.fdopen(fd, "wb") as out, urllib.request.urlopen(ds.url, timeout=_TIMEOUT_S) as resp:
            shutil.copyfileobj(resp, out, _CHUNK)
        got = _sha256_file(Path(tmp))
        if got != ds.zip_sha256:
            raise ItuMapsError(f"{ds.name}: SHA-256 del ZIP descargado {got} ≠ {ds.zip_sha256}")
        os.replace(tmp, target)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


def _read_member(zf: zipfile.ZipFile, member: str) -> bytes:
    parts = member.split("/")
    data = None
    current = zf
    for k, part in enumerate(parts):
        try:
            data = current.read(part)
        except KeyError:
            raise ItuMapsError(f"falta {part!r} en el ZIP")
        if k < len(parts) - 1:
            current = zipfile.ZipFile(io.BytesIO(data))
    return data


def ensure_member(dataset: str, member: str, *, download: bool = True) -> Path:
    """Ruta local verificada de ``member`` del conjunto ``dataset``."""
    ds = DATASETS.get(dataset)
    if ds is None or member not in ds.members:
        raise ItuMapsError(f"conjunto o fichero desconocido: {dataset}/{member}")
    folder = cache_root() / ds.name
    path = folder / _local_name(member)
    want = ds.members[member]
    if path.exists():
        if _sha256_file(path) == want:
            return path
        path.unlink()                       # corrupto o cambiado: se rehace
    zpath = folder / "source.zip"
    if not (zpath.exists() and _sha256_file(zpath) == ds.zip_sha256):
        if not download:
            raise ItuMapsUnavailable(f"{ds.name}/{member} no está en la caché ({folder})")
        try:
            _download(ds, zpath)
        except OSError as exc:              # sin red, proxy, disco…
            raise ItuMapsUnavailable(f"{ds.name}: no se pudo descargar ({exc})") from exc
    with zipfile.ZipFile(zpath) as zf:
        data = _read_member(zf, member)
    if hashlib.sha256(data).hexdigest() != want:
        raise ItuMapsError(f"{ds.name}/{member}: SHA-256 extraído no coincide")
    folder.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=folder, suffix=".part")
    with os.fdopen(fd, "wb") as out:
        out.write(data)
    os.replace(tmp, path)
    return path


def read_member_text(dataset: str, member: str, *, download: bool = True) -> str:
    return ensure_member(dataset, member, download=download).read_text(encoding="ascii")


# --- Cargadores de cada Recomendación (devuelven rejillas del dominio) ---------------------

def load_p1510(*, download: bool = True):
    """(mapa anual, doce mensuales) de P.1510-1 como ``ItuGrid``."""
    from academic_core.domain.circuits.satcom.surface_temperature import p1510_grid
    annual = p1510_grid(read_member_text("p1510-1", "T_Annual.TXT", download=download), "P.1510 anual")
    monthly = tuple(p1510_grid(read_member_text("p1510-1", f"T_Month{m:02d}.TXT", download=download),
                               f"P.1510 mes {m}") for m in range(1, 13))
    return annual, monthly
