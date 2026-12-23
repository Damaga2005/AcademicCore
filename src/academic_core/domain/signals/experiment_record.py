"""Reproducible experiment records for SignalsLab (SIG-GAP-05, 2026-12-20).

The academic contract (SIGNALS_LAB.md §33) asks every data flow to keep its
acquisition and provenance: sample rate, duration, number of samples and
quantization; instrument/acquisition settings and calibration where they apply;
seed, engine version, parameters, raw and processed data; and the ability to
reproduce a run exactly.  This module provides that contract once, for every
flow:

* :class:`AcquisitionInfo`: f_s, N, duration (checked against N/f_s),
  quantization (bits, step, full scale), source, instrument settings and
  calibration.  Built from a :class:`~academic_core.domain.signals.model.Signal`
  with :func:`acquisition_for_signal` or from WAV metadata by
  ``audio_wav_io.load_wav_with_acquisition``.
* :func:`data_digest`: SHA-256 of a canonical, exact serialisation (floats by
  ``float.hex``), so two results are "the same" only if every bit agrees.
* :func:`run_recorded` / :func:`replay`: run a public engine function of
  ``academic_core.domain.signals`` with JSON-encodable parameters, keep an
  :class:`ExperimentRecord` (function, parameters, seed, engine version, a digest
  of the function's module source, input and output digests, optional
  acquisition and uncertainty), and re-run it later.  Replay fails closed: it
  reports ``reproduced`` only when the output digest matches bit for bit.

Only functions and types of ``academic_core.domain.signals`` can be named in a
record (no arbitrary imports from a JSON file).
"""

from __future__ import annotations

import dataclasses
import enum
import hashlib
import importlib
import inspect
import json
import math
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, Mapping, Optional, Tuple

from academic_core import __version__ as _APP_VERSION
from academic_core.domain.signals.errors import SignalsError, SignalsStatus
from .errors import fail_closed

PACKAGE = "academic_core.domain.signals"
ENGINE_VERSION = f"academic_core {_APP_VERSION}"
RECORD_SCHEMA = "signals-experiment-record/1"


def engine_provenance_lines() -> Tuple[str, ...]:
    """Lines every export carries (CSV comments, SVG/PNG metadata, WAV INFO)."""
    return (f"motor: {ENGINE_VERSION}", f"esquema de registro: {RECORD_SCHEMA}")


_DIGEST_LABEL = "digest de datos (SHA-256 de cabecera y filas): "
_RECORD_LABEL = "registro: "


def export_provenance_lines(data_text: str, record: Optional["ExperimentRecord"] = None) -> Tuple[str, ...]:
    """Comment lines of a data export: engine version, record schema, SHA-256 of the
    exported data text exactly as written and, when given, the one-line JSON record."""
    lines = engine_provenance_lines() + (_DIGEST_LABEL + hashlib.sha256(data_text.encode("utf-8")).hexdigest(),)
    if record is not None:
        lines += (_RECORD_LABEL + " ".join(record.to_json().split("\n")),)
    return lines


def export_description(record: Optional["ExperimentRecord"] = None) -> str:
    """Description of a figure export (SVG <desc>): engine version and record."""
    parts = [f"AcademicCore · SignalsLab · {ENGINE_VERSION}"]
    if record is not None:
        parts.append(_RECORD_LABEL + " ".join(record.to_json().split("\n")))
    return "\n".join(parts)


@dataclass(frozen=True)
class CsvProvenance:
    engine: str
    digest_declared: str
    digest_matches: bool
    record: Optional["ExperimentRecord"] = None


def csv_provenance(text: str) -> CsvProvenance:
    """Engine version, declared/actual data digest and embedded record of a CSV whose
    '#' comment lines come from :func:`export_provenance_lines` (fails closed: without
    a digest line there is no match)."""
    engine, declared, record = "", "", None
    data_lines = []
    for ln in text.splitlines(keepends=True):
        if not ln.startswith("#"):
            data_lines.append(ln)
            continue
        body = ln[1:].strip()
        if body.startswith("motor: "):
            engine = body[len("motor: "):]
        elif body.startswith(_DIGEST_LABEL):
            declared = body[len(_DIGEST_LABEL):]
        elif body.startswith(_RECORD_LABEL):
            record = ExperimentRecord.from_json(body[len(_RECORD_LABEL):])
    actual = hashlib.sha256("".join(data_lines).encode("utf-8")).hexdigest()
    return CsvProvenance(engine, declared, bool(declared) and declared == actual, record)


# ---------------------------------------------------------------------------
# Acquisition
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class AcquisitionInfo:
    """Acquisition conditions of a sampled data set.

    ``quantization_bits`` is None for floating-point (unquantized) data; when it is
    given, ``quantization_step_v`` = 2·full_scale/2^bits.  ``instrument`` and
    ``calibration`` are tuples of (key, value) string pairs, sorted (hashable and
    exactly serialisable)."""

    sample_rate_hz: float
    n_samples: int
    duration_s: float
    source: str
    quantization_bits: Optional[int] = None
    full_scale: Optional[float] = None
    quantization_step: Optional[float] = None
    channels: int = 1
    instrument: Tuple[Tuple[str, str], ...] = ()
    calibration: Tuple[Tuple[str, str], ...] = ()

    def __post_init__(self) -> None:
        fs = self.sample_rate_hz
        if isinstance(fs, bool) or not isinstance(fs, (int, float)) or not math.isfinite(fs) or fs <= 0:
            raise SignalsError(SignalsStatus.INVALID, "sample_rate_hz must be finite and > 0")
        if isinstance(self.n_samples, bool) or not isinstance(self.n_samples, int) or self.n_samples < 0:
            raise SignalsError(SignalsStatus.INVALID, "n_samples must be an integer >= 0")
        if not math.isclose(self.duration_s, self.n_samples / fs, rel_tol=1e-12, abs_tol=1e-15):
            raise SignalsError(SignalsStatus.INVALID, "duration_s must equal n_samples / sample_rate_hz")
        if not isinstance(self.source, str) or not self.source.strip():
            raise SignalsError(SignalsStatus.INVALID, "source is required")
        if not isinstance(self.channels, int) or isinstance(self.channels, bool) or self.channels < 1:
            raise SignalsError(SignalsStatus.INVALID, "channels must be an integer >= 1")
        b = self.quantization_bits
        if b is not None:
            if isinstance(b, bool) or not isinstance(b, int) or not 1 <= b <= 64:
                raise SignalsError(SignalsStatus.INVALID, "quantization_bits must be an integer in [1, 64]")
            if self.full_scale is None or not self.full_scale > 0:
                raise SignalsError(SignalsStatus.INVALID, "quantized data need full_scale > 0")
            step = 2.0 * self.full_scale / (2 ** b)
            if self.quantization_step is None or not math.isclose(self.quantization_step, step, rel_tol=1e-12):
                raise SignalsError(SignalsStatus.INVALID, "quantization_step must be 2·full_scale/2^bits")
        elif self.quantization_step is not None:
            raise SignalsError(SignalsStatus.INVALID, "quantization_step without quantization_bits")
        for name in ("instrument", "calibration"):
            pairs = tuple(getattr(self, name))
            if not all(isinstance(p, tuple) and len(p) == 2 and all(isinstance(e, str) for e in p) for p in pairs):
                raise SignalsError(SignalsStatus.INVALID, f"{name} must be (str, str) pairs")
            object.__setattr__(self, name, tuple(sorted(pairs)))


def make_acquisition(
    sample_rate_hz: float,
    n_samples: int,
    source: str,
    quantization_bits: Optional[int] = None,
    full_scale: Optional[float] = None,
    channels: int = 1,
    instrument: Optional[Mapping[str, Any]] = None,
    calibration: Optional[Mapping[str, Any]] = None,
) -> AcquisitionInfo:
    """Build an :class:`AcquisitionInfo` deriving duration and step (no hand arithmetic)."""
    if isinstance(sample_rate_hz, bool) or not isinstance(sample_rate_hz, (int, float)) or not sample_rate_hz > 0:
        raise SignalsError(SignalsStatus.INVALID, "sample_rate_hz must be > 0")
    step = None
    if quantization_bits is not None:
        if not 1 <= int(quantization_bits) <= 64:
            raise SignalsError(SignalsStatus.INVALID, f"quantization_bits must be in 1..64, got {quantization_bits!r}")
        if full_scale is None:
            raise SignalsError(SignalsStatus.INVALID, "quantized data need full_scale")
        step = 2.0 * float(full_scale) / (2 ** int(quantization_bits))
    return AcquisitionInfo(
        sample_rate_hz=float(sample_rate_hz),
        n_samples=n_samples,
        duration_s=n_samples / float(sample_rate_hz),
        source=source,
        quantization_bits=quantization_bits,
        full_scale=None if full_scale is None else float(full_scale),
        quantization_step=step,
        channels=channels,
        instrument=tuple((str(k), str(v)) for k, v in (instrument or {}).items()),
        calibration=tuple((str(k), str(v)) for k, v in (calibration or {}).items()),
    )


def acquisition_for_signal(
    signal: Any,
    source: str = "simulación",
    quantization_bits: Optional[int] = None,
    full_scale: Optional[float] = None,
    instrument: Optional[Mapping[str, Any]] = None,
    calibration: Optional[Mapping[str, Any]] = None,
) -> AcquisitionInfo:
    """Acquisition of a sampled :class:`Signal`: f_s from ``signal.fm`` or, failing that,
    from the axis step in seconds.  A signal without a time base is rejected."""
    fs = getattr(signal, "fm", None)
    axis = getattr(signal, "axis", None)
    if fs is None and axis is not None and getattr(axis, "unit", "") == "s" and axis.step > 0:
        fs = 1.0 / axis.step
    if fs is None or not fs > 0:
        raise SignalsError(SignalsStatus.INVALID, "the signal has no sampling rate (fm or an axis in seconds)")
    return make_acquisition(fs, len(signal.values), source, quantization_bits, full_scale,
                            instrument=instrument, calibration=calibration)


# ---------------------------------------------------------------------------
# Exact encoding and digests
# ---------------------------------------------------------------------------

def _in_package(module: str) -> bool:
    return module == PACKAGE or module.startswith(PACKAGE + ".")


def encode(value: Any) -> Any:
    """Exact, JSON-safe, reversible encoding (see :func:`decode`)."""
    exact = type(value)  # shortcut for the samples of a signal; subclasses take the checks below
    if exact is float:
        return {"__float__": value.hex()}
    if exact is list:
        return [{"__float__": v.hex()} if type(v) is float else encode(v) for v in value]
    if isinstance(value, enum.Enum):  # before str/int: str- and int-valued enums are subclasses
        cls = type(value)
        return {"__enum__": f"{cls.__module__}:{cls.__qualname__}", "value": encode(value.value)}
    if value is None or isinstance(value, (bool, str)):
        return value
    if isinstance(value, int):
        return value
    if isinstance(value, float):
        return {"__float__": value.hex()}
    if isinstance(value, complex):
        return {"__complex__": [value.real.hex(), value.imag.hex()]}
    if dataclasses.is_dataclass(value) and not isinstance(value, type):
        cls = type(value)
        return {"__dataclass__": f"{cls.__module__}:{cls.__qualname__}",
                "fields": {f.name: encode(getattr(value, f.name)) for f in dataclasses.fields(value)}}
    if isinstance(value, tuple):
        return {"__tuple__": [encode(v) for v in value]}
    if isinstance(value, list):
        return [encode(v) for v in value]
    if isinstance(value, dict):
        if not all(isinstance(k, str) for k in value):
            raise SignalsError(SignalsStatus.INVALID, "only str keys can be recorded")
        return {"__dict__": {k: encode(v) for k, v in sorted(value.items())}}
    if callable(value) and not isinstance(value, type):
        # only public SignalsLab engine callables are recordable by name; a lambda or
        # a user function cannot be reproduced from a JSON file, so it is refused
        return {"__callable__": _function_ref(value)}
    tolist = getattr(value, "tolist", None)  # numpy arrays and scalars
    if callable(tolist):
        return encode(tolist())
    raise SignalsError(SignalsStatus.INVALID, f"value of type {type(value).__name__} cannot be recorded")


def _resolve(ref: str) -> Any:
    module, _, qual = ref.partition(":")
    if not _in_package(module) or not qual:
        raise SignalsError(SignalsStatus.INVALID, f"{ref!r} is not a SignalsLab engine name")
    try:
        obj: Any = importlib.import_module(module)
    except ImportError as exc:
        raise SignalsError(SignalsStatus.NOT_FOUND, f"{ref!r}: no such engine module") from exc
    for part in qual.split("."):
        if part.startswith("_"):
            raise SignalsError(SignalsStatus.INVALID, f"{ref!r} is private")
        if not hasattr(obj, part):
            raise SignalsError(SignalsStatus.NOT_FOUND, f"{ref!r}: no such engine name")
        obj = getattr(obj, part)
    return obj


def decode(value: Any) -> Any:
    """Inverse of :func:`encode`; only SignalsLab dataclasses and enums are rebuilt."""
    if isinstance(value, list):
        return [decode(v) for v in value]
    if not isinstance(value, dict):
        return value
    if "__float__" in value:
        return float.fromhex(value["__float__"])
    if "__complex__" in value:
        re_, im_ = value["__complex__"]
        return complex(float.fromhex(re_), float.fromhex(im_))
    if "__tuple__" in value:
        return tuple(decode(v) for v in value["__tuple__"])
    if "__dict__" in value:
        return {k: decode(v) for k, v in value["__dict__"].items()}
    if "__callable__" in value:
        return _resolve(value["__callable__"])
    if "__enum__" in value:
        return _resolve(value["__enum__"])(decode(value["value"]))
    if "__dataclass__" in value:
        cls = _resolve(value["__dataclass__"])
        if not dataclasses.is_dataclass(cls):
            raise SignalsError(SignalsStatus.INVALID, "not a dataclass")
        return cls(**{k: decode(v) for k, v in value["fields"].items()})
    raise SignalsError(SignalsStatus.INVALID, "unknown encoded object")


def _canonical_json(value: Any) -> str:
    return json.dumps(encode(value), sort_keys=True, separators=(",", ":"), ensure_ascii=False)


@fail_closed
def data_digest(value: Any) -> str:
    """SHA-256 of the exact canonical encoding: equal digests mean bit-identical data."""
    return hashlib.sha256(_canonical_json(value).encode("utf-8")).hexdigest()


def _module_digest(func: Callable) -> str:
    try:
        src = inspect.getsource(inspect.getmodule(func))
    except (OSError, TypeError):  # pragma: no cover - source always available in the package
        return "unavailable"
    return hashlib.sha256(src.encode("utf-8")).hexdigest()


# ---------------------------------------------------------------------------
# Records
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class ExperimentRecord:
    """Everything needed to reproduce and audit one run (no timestamp: it would make
    two identical runs differ)."""

    function: str                      # "academic_core.domain.signals.module:qualname"
    parameters: Dict[str, Any]         # encoded with :func:`encode`
    seed: Optional[int]
    engine_version: str
    code_digest: str                   # SHA-256 of the function's module source
    input_digest: str                  # digest of the (decoded) parameters: raw data
    output_digest: str                 # digest of the result: processed data
    acquisition: Optional[AcquisitionInfo] = None
    uncertainty: Optional[Any] = None  # measurement_uncertainty.UncertaintyBudget
    note: str = ""
    schema: str = RECORD_SCHEMA

    def to_json(self) -> str:
        body = {
            "schema": self.schema, "function": self.function, "parameters": self.parameters,
            "seed": self.seed, "engine_version": self.engine_version, "code_digest": self.code_digest,
            "input_digest": self.input_digest, "output_digest": self.output_digest,
            "acquisition": encode(self.acquisition), "uncertainty": encode(self.uncertainty), "note": self.note,
        }
        return json.dumps(body, sort_keys=True, ensure_ascii=False, indent=1)

    @staticmethod
    def from_json(text: str) -> "ExperimentRecord":
        try:
            body = json.loads(text)
        except json.JSONDecodeError as exc:
            raise SignalsError(SignalsStatus.INVALID, f"record is not JSON: {exc}") from exc
        if body.get("schema") != RECORD_SCHEMA:
            raise SignalsError(SignalsStatus.INVALID, f"unknown record schema {body.get('schema')!r}")
        return ExperimentRecord(
            function=body["function"], parameters=body["parameters"], seed=body["seed"],
            engine_version=body["engine_version"], code_digest=body["code_digest"],
            input_digest=body["input_digest"], output_digest=body["output_digest"],
            acquisition=decode(body["acquisition"]), uncertainty=decode(body["uncertainty"]),
            note=body.get("note", ""),
        )


def _function_ref(func: Callable) -> str:
    module = getattr(func, "__module__", "")
    qual = getattr(func, "__qualname__", "")
    if not _in_package(module) or "<" in qual or any(p.startswith("_") for p in qual.split(".")):
        raise SignalsError(SignalsStatus.INVALID, "only public SignalsLab engine functions can be recorded")
    return f"{module}:{qual}"


def _seed_of(func: Callable, parameters: Mapping[str, Any]) -> Optional[int]:
    sig = inspect.signature(func)
    seed_name = "seed" if "seed" in sig.parameters else ("rng" if "rng" in sig.parameters else None)
    seed = None
    if seed_name is not None:
        if seed_name in parameters:
            seed = parameters[seed_name]
        else:
            seed = sig.parameters[seed_name].default
            if seed is inspect.Parameter.empty:
                seed = None
        if seed is None:  # an explicit or default None draws fresh entropy: not reproducible
            raise SignalsError(SignalsStatus.INVALID, "a seeded function needs an explicit seed to be reproducible")
    if seed is not None and (isinstance(seed, bool) or not isinstance(seed, int)):
        raise SignalsError(SignalsStatus.INVALID, "the seed must be an integer")
    return seed


@fail_closed
def record_result(
    func: Callable,
    result: Any,
    acquisition: Optional[AcquisitionInfo] = None,
    note: str = "",
    **parameters: Any,
) -> ExperimentRecord:
    """Record of a result already computed as ``func(**parameters)`` (the UI uses it to
    avoid running a simulation twice).  The claim is checked, not trusted:
    :func:`replay` re-runs the function and reports a mismatch."""
    ref = _function_ref(func)
    seed = _seed_of(func, parameters)
    encoded = {k: encode(v) for k, v in parameters.items()}
    return ExperimentRecord(
        function=ref, parameters=encoded, seed=seed, engine_version=ENGINE_VERSION,
        code_digest=_module_digest(func), input_digest=data_digest(parameters),
        output_digest=data_digest(result), acquisition=acquisition, note=note,
    )


def run_recorded(
    func: Callable,
    acquisition: Optional[AcquisitionInfo] = None,
    note: str = "",
    **parameters: Any,
) -> Tuple[Any, ExperimentRecord]:
    """Run ``func(**parameters)`` and return ``(result, record)``.

    The seed is taken from ``parameters['seed']`` (or ``rng``) or the signature
    default; a seeded function whose seed would be None is rejected, because its
    run could not be reproduced."""
    _function_ref(func)
    _seed_of(func, parameters)
    {k: encode(v) for k, v in parameters.items()}  # refuse unrecordable inputs before running
    result = func(**parameters)
    return result, record_result(func, result, acquisition, note, **parameters)


def resolve_engine_name(name: str) -> Callable:
    """``"module.qualname"`` inside ``academic_core.domain.signals`` → the callable."""
    module, _, qual = name.partition(".")
    return _resolve(f"{PACKAGE}.{module}:{qual}")


def with_uncertainty(record: ExperimentRecord, budget: Any) -> ExperimentRecord:
    """Copy of ``record`` carrying an uncertainty budget."""
    return dataclasses.replace(record, uncertainty=budget)


@dataclass(frozen=True)
class ReplayReport:
    reproduced: bool
    output_digest_expected: str
    output_digest_actual: str
    input_digest_matches: bool
    engine_version_matches: bool
    code_matches: bool
    result: Any = field(default=None, compare=False)
    reasons: Tuple[str, ...] = ()


def replay(record: ExperimentRecord) -> ReplayReport:
    """Re-run a record.  ``reproduced`` is True only if the parameters decode to the
    recorded input digest and the new output digest equals the recorded one; a
    different engine version or module source is reported (it does not by itself
    fail a bit-identical replay, but it is listed among the reasons)."""
    func = _resolve(record.function)
    params = {k: decode(v) for k, v in record.parameters.items()}
    reasons = []
    in_ok = data_digest(params) == record.input_digest
    if not in_ok:
        reasons.append("los parámetros no reproducen el digest de entrada registrado")
    ver_ok = record.engine_version == ENGINE_VERSION
    if not ver_ok:
        reasons.append(f"versión del motor distinta: registrada {record.engine_version}, actual {ENGINE_VERSION}")
    code_ok = record.code_digest == _module_digest(func)
    if not code_ok:
        reasons.append("el código del módulo ha cambiado desde el registro")
    result = func(**params)
    actual = data_digest(result)
    out_ok = actual == record.output_digest
    if not out_ok:
        reasons.append("la salida difiere de la registrada")
    return ReplayReport(
        reproduced=in_ok and out_ok, output_digest_expected=record.output_digest, output_digest_actual=actual,
        input_digest_matches=in_ok, engine_version_matches=ver_ok, code_matches=code_ok,
        result=result, reasons=tuple(reasons),
    )
