# SPDX-License-Identifier: MIT
"""Laboratorio de audio (shim de compatibilidad).

El motor vive en `audio_wav_io`, `audio_synthesis`, `audio_dither`,
`audio_filtering`, `dtmf_sequences` y `audio_playback`.
"""

from __future__ import annotations

from academic_core.domain.circuits.signals.audio_wav_io import (
    write_wav_bytes,
    save_wav_file,
    load_wav_bytes,
    load_wav_file,
)
from academic_core.domain.circuits.signals.audio_synthesis import (
    AudioSynthesizer,
    AliasingResult,
    AcousticAliasingEngine,
)
from academic_core.domain.circuits.signals.audio_dither import (
    DitherKind,
    DitherResult,
    AudioDitherQuantizer,
)
from academic_core.domain.circuits.signals.audio_filtering import (
    AudioFilterEngine,
)
from academic_core.domain.circuits.signals.dtmf_sequences import (
    DTMFBurst,
    DTMFSequenceDialer,
    DTMFStreamDecoder,
)
from academic_core.domain.circuits.signals.audio_playback import (
    AudioPlaybackService,
)

__all__ = [
    "write_wav_bytes",
    "save_wav_file",
    "load_wav_bytes",
    "load_wav_file",
    "AudioSynthesizer",
    "AliasingResult",
    "AcousticAliasingEngine",
    "DitherKind",
    "DitherResult",
    "AudioDitherQuantizer",
    "AudioFilterEngine",
    "DTMFBurst",
    "DTMFSequenceDialer",
    "DTMFStreamDecoder",
    "AudioPlaybackService",
]
