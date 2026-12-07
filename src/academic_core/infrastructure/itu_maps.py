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
    "p837-7": Dataset(
        name="p837-7",
        # suplemento de 361 MB (incluye los datos del Anexo 2); solo se extraen los mapas del Anexo 1
        url="https://www.itu.int/dms_pubrec/itu-r/rec/p/R-REC-P.837-7-201706-S!!ZIP-E.zip",
        zip_sha256="e1d9f09f69432550ac3f7b71632753cd3ec338825c0de0e34ca7076a00791321",
        members={
            "R-REC-P.837-7-Maps.zip/P.837_MT_Maps.zip/MT_Month01.TXT": "934a8d000375ee7b8ec546642f79e855a584246eaa32aa0166d4e8aef28fe4d7",
            "R-REC-P.837-7-Maps.zip/P.837_MT_Maps.zip/MT_Month02.TXT": "4fcd6be6c0456d4b12af0e6b82f202e4f5259586ac1ab7e317210ecb310cfc6f",
            "R-REC-P.837-7-Maps.zip/P.837_MT_Maps.zip/MT_Month03.TXT": "cd5de1da77833f7ce1e6ad152b7f20dafc78d9779b21f691b43c5c9a80f2973c",
            "R-REC-P.837-7-Maps.zip/P.837_MT_Maps.zip/MT_Month04.TXT": "0e904a7ac0a7ebc2a87ab730d97f44c5711b200c92f169f1708c7be180dd0ccb",
            "R-REC-P.837-7-Maps.zip/P.837_MT_Maps.zip/MT_Month05.TXT": "1b8e4dc67734ef9fbb41ceb0eb7df6038c58ce73fc24d35b92cb0577d8e8a46e",
            "R-REC-P.837-7-Maps.zip/P.837_MT_Maps.zip/MT_Month06.TXT": "3c8018d3b8b57d89e55ab7106c6a84e7282ad913e06d0647716c4f4b2669071c",
            "R-REC-P.837-7-Maps.zip/P.837_MT_Maps.zip/MT_Month07.TXT": "57c437c2b2a5047336dd7fbbb23c456996b5a6003437caca28abc2adc06c8c39",
            "R-REC-P.837-7-Maps.zip/P.837_MT_Maps.zip/MT_Month08.TXT": "c6a48413e78cda87e296bce0ccbf58c7981a5f772075c0ebfd84e55e7a999192",
            "R-REC-P.837-7-Maps.zip/P.837_MT_Maps.zip/MT_Month09.TXT": "8866ecafe1b68a9cd8c5019b63b64f260d411f63eaf958d09c80f391a46bf075",
            "R-REC-P.837-7-Maps.zip/P.837_MT_Maps.zip/MT_Month10.TXT": "cef10e2f4d89ea38206876ab00e0999c4ff58f9bf4d2294a4c669a196e59cd57",
            "R-REC-P.837-7-Maps.zip/P.837_MT_Maps.zip/MT_Month11.TXT": "707318043f4cd8f288e0ba938244892da1177db8b15ff7201f309925c8598f46",
            "R-REC-P.837-7-Maps.zip/P.837_MT_Maps.zip/MT_Month12.TXT": "0afc8613177c669a7c1b79850f84bb01af0920fcf67d44aedf8ae91d00bd9f61",
            "R-REC-P.837-7-Maps.zip/P.837_R001_Maps.zip/R001.TXT": "360cc6fa81df0403ba00a881cc2e0d58cd67123187dd3244f79273bdb330e553",
        },
    ),
    "p1511-3": Dataset(
        name="p1511-3",
        url="https://www.itu.int/dms_pubrec/itu-r/rec/p/R-REC-P.1511-3-202408-I!!ZIP-E.zip",
        zip_sha256="ba4eb8e06ae2c5056661a1aeae0eab059d2891c4a8eec21f8241a4760c9d6679",
        members={
            "R-REC-P1511-3-1.zip/TOPO.dat": "cbdb8a98405da39f81e3265b218d4816d1215a2fcdba23d623259c39c43397d9",
            "R-REC-P1511-3-2.zip/EGM2008.txt": "47c4d7a45e171a50bb49cdc85f0444bbfbcfbda39d17951e86e9272f645b1baf",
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
    if all((folder / _local_name(m)).exists() for m in ds.members):
        zpath.unlink()                      # todo extraído: el ZIP de origen sobra (se rehace si falta algo)
    return path


def read_member_text(dataset: str, member: str, *, download: bool = True) -> str:
    return ensure_member(dataset, member, download=download).read_text(encoding="ascii")


# --- Cargadores de cada Recomendación (devuelven rejillas del dominio) ---------------------

def load_p837(*, download: bool = True):
    """(doce mapas MT_ii, mapa R0,01) de P.837-7 como ``ItuGrid``."""
    from academic_core.domain.circuits.satcom.rain_rate import p837_mt_grid, p837_r001_grid
    base = "R-REC-P.837-7-Maps.zip/"
    mt = tuple(p837_mt_grid(read_member_text("p837-7", f"{base}P.837_MT_Maps.zip/MT_Month{m:02d}.TXT",
                                             download=download), m) for m in range(1, 13))
    r001 = p837_r001_grid(read_member_text("p837-7", f"{base}P.837_R001_Maps.zip/R001.TXT", download=download))
    return mt, r001


def load_p1510(*, download: bool = True):
    """(mapa anual, doce mensuales) de P.1510-1 como ``ItuGrid``."""
    from academic_core.domain.circuits.satcom.surface_temperature import p1510_grid
    annual = p1510_grid(read_member_text("p1510-1", "T_Annual.TXT", download=download), "P.1510 anual")
    monthly = tuple(p1510_grid(read_member_text("p1510-1", f"T_Month{m:02d}.TXT", download=download),
                               f"P.1510 mes {m}") for m in range(1, 13))
    return annual, monthly


def load_p1511(*, download: bool = True):
    """(mapa TOPO, mapa EGM2008) de P.1511-3 como ``ItuGrid``."""
    from academic_core.domain.circuits.satcom.topography import p1511_egm_grid, p1511_topo_grid
    topo = p1511_topo_grid(read_member_text("p1511-3", "R-REC-P1511-3-1.zip/TOPO.dat", download=download))
    egm = p1511_egm_grid(read_member_text("p1511-3", "R-REC-P1511-3-2.zip/EGM2008.txt", download=download))
    return topo, egm
