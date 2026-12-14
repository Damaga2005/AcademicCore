# SPDX-License-Identifier: MIT
"""Codificacion de canal (shim de compatibilidad).

El motor vive en modulos por tema: `convolutional_codes`, `block_codes`,
`ldpc_codes`, `polar_codes` y `turbo_codes`. Este modulo reexporta la
API historica completa para no romper imports existentes.
"""

from __future__ import annotations

from academic_core.domain.circuits.signals.convolutional_codes import (
    _check_bits,
    _parity,
    convolutional_encode,
    ViterbiResult,
    viterbi_decode,
)
from academic_core.domain.circuits.signals.block_codes import (
    HammingCode,
    hamming_encode,
    hamming_decode,
    block_interleave,
    block_deinterleave,
)
from academic_core.domain.circuits.signals.ldpc_codes import (
    LdpcCode,
    _gf2_solve_system,
    _gf2_rref,
    construct_ldpc_code,
    ldpc_encode,
    ldpc_syndrome,
    _boxplus,
    ldpc_decode_bp,
)
from academic_core.domain.circuits.signals.polar_codes import (
    _polar_z_parameters,
    polar_frozen_set,
    _polar_encode_recursive,
    polar_encode,
    _f_llr,
    _g_llr,
    _sc_decode,
    polar_sc_decode,
)
from academic_core.domain.circuits.signals.turbo_codes import (
    _TURBO_FB,
    _TURBO_FF,
    _rsc_step,
    _rsc_transitions,
    _TURBO_STATES,
    _TURBO_TRANS,
    _rsc_encode,
    turbo_interleaver,
    turbo_encode,
    _logsumexp,
    _bcjr_logmap,
    turbo_decode,
    llr_bpsk,
)

__all__ = [
    "_check_bits",
    "_parity",
    "convolutional_encode",
    "ViterbiResult",
    "viterbi_decode",
    "HammingCode",
    "hamming_encode",
    "hamming_decode",
    "block_interleave",
    "block_deinterleave",
    "LdpcCode",
    "_gf2_solve_system",
    "_gf2_rref",
    "construct_ldpc_code",
    "ldpc_encode",
    "ldpc_syndrome",
    "_boxplus",
    "ldpc_decode_bp",
    "_polar_z_parameters",
    "polar_frozen_set",
    "_polar_encode_recursive",
    "polar_encode",
    "_f_llr",
    "_g_llr",
    "_sc_decode",
    "polar_sc_decode",
    "_TURBO_FB",
    "_TURBO_FF",
    "_rsc_step",
    "_rsc_transitions",
    "_TURBO_STATES",
    "_TURBO_TRANS",
    "_rsc_encode",
    "turbo_interleaver",
    "turbo_encode",
    "_logsumexp",
    "_bcjr_logmap",
    "turbo_decode",
    "llr_bpsk",
]
