"""Builds a pymatching.Matching decoding graph for the bit-flip repetition
code, matching guppy-registry/packages/repetition_code_v2's extract_syndrome
convention exactly (see that package's module docstring and this project's
CLAUDE.md "The actual technical question..." section for why this is built
by hand rather than via Stim's detector_error_model).

A distance-n repetition code (n odd) has n physical qubits and n-1 chain
parity checks: check[j] = parity(qubit[j], qubit[j+1]) for j = 0..n-2. This
is a graphlike check structure (each single-qubit bit-flip error triggers at
most 2 checks -- the ones on either side of it, or 1 check if it's an
endpoint qubit), which is the correctness precondition for MWPM decoding to
be optimal (see CLAUDE.md's PyMatching section).

repetition_code_v2.extract_syndrome returns an array of length n (not n-1),
because guppylang 1.0.2 rejects `array[bool, n - 1]` as a generic array
length (see guppy-registry/CLAUDE.md gotcha #21) -- slot n-1 is always
unused padding. Callers of this module must pass only syndrome[0:n-1] to
`decode`.
"""

import numpy as np
import pymatching


def repetition_check_matrix(n: int) -> np.ndarray:
    """The (n-1) x n binary parity-check matrix for a distance-n bit-flip
    repetition code: H[j, j] = H[j, j+1] = 1, else 0. Row j is the parity
    check on qubit[j] and qubit[j+1]."""
    if n < 3 or n % 2 == 0:
        raise ValueError(f"repetition code distance n must be odd and >= 3, got {n}")
    H = np.zeros((n - 1, n), dtype=np.uint8)
    for j in range(n - 1):
        H[j, j] = 1
        H[j, j + 1] = 1
    return H


def repetition_code_matching(n: int) -> pymatching.Matching:
    """A pymatching.Matching decoding graph for a distance-n repetition
    code. Correction capacity: (n - 1) // 2 simultaneous bit-flip errors
    (standard minimum-distance result for a length-n repetition code)."""
    return pymatching.Matching.from_check_matrix(repetition_check_matrix(n))


def syndrome_from_errors(n: int, error_qubits: list[int]) -> np.ndarray:
    """Classical helper (no guppy/Selene involved): the syndrome a set of
    bit-flip errors on `error_qubits` would produce, per repetition_check_matrix.
    Used by tests to hand-construct known cases independent of any circuit."""
    H = repetition_check_matrix(n)
    e = np.zeros(n, dtype=np.uint8)
    for q in error_qubits:
        e[q] = 1
    return (H @ e) % 2
