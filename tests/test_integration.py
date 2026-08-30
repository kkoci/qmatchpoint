"""End-to-end: guppy circuit on Selene -> PyMatching decode -> corrected
logical readout. See CLAUDE.md's Testing methodology for why the classical
graph is checked separately first (test_matching_graph.py) and why this
file re-derives a majority-vote reference decoder independently rather than
importing guppy-registry/packages/repetition_code_v2 (this project has no
dependency on that repo)."""

import itertools

import numpy as np
import pytest

from qmatchpoint.circuit import run_shot
from qmatchpoint.matching_graph import repetition_code_matching


def majority_vote_correction(n: int, syndrome: str) -> list[int]:
    """Independently re-derived reference decoder (not imported from
    guppy-registry): the same minimum-weight logic repetition_code_v2.correct
    uses -- candidate = cumulative XOR of syndrome[0:n-1], starting from
    e[0]=False; if its weight exceeds n/2, use the bitwise complement
    instead (both explain the same syndrome; lower weight is the more
    likely error pattern for sparse independent bit flips)."""
    candidate = [False] * n
    for i in range(1, n):
        candidate[i] = candidate[i - 1] != (syndrome[i - 1] == "1")
    weight = sum(candidate)
    use_complement = weight * 2 > n
    return [int(c != use_complement) for c in candidate]


def decode_and_correct(n: int, logical_bit: int, error_qubits: list[int], seed: int = 0):
    matching = repetition_code_matching(n)
    syndrome, bits = run_shot(n=n, logical_bit=logical_bit, error_qubits=error_qubits, seed=seed)
    s = np.array([int(b) for b in syndrome[: n - 1]], dtype=np.uint8)
    correction = matching.decode(s)
    measured = np.array([int(b) for b in bits], dtype=np.uint8)
    corrected = (measured + correction) % 2
    return syndrome, bits, correction, corrected


def test_hand_verified_n3_single_error():
    """Smallest case, checked by hand: distance-3 code, logical |1>, error on
    the middle qubit. Encoded = 111, error on qubit 1 -> measured = 101,
    syndrome = parity(1,0)=1, parity(0,1)=1 -> '11' (+ padding '0' = '110').
    PyMatching must flip qubit 1 to recover the logical value everywhere."""
    syndrome, bits, correction, corrected = decode_and_correct(n=3, logical_bit=1, error_qubits=[1])
    assert syndrome == "110"
    assert bits == "101"
    assert correction.tolist() == [0, 1, 0]
    assert corrected.tolist() == [1, 1, 1]


@pytest.mark.parametrize("n", [3, 5])
@pytest.mark.parametrize("logical_bit", [0, 1])
def test_no_error_recovers_logical_value(n, logical_bit):
    _, _, _, corrected = decode_and_correct(n=n, logical_bit=logical_bit, error_qubits=[])
    assert set(corrected.tolist()) == {logical_bit}


@pytest.mark.parametrize("n", [3, 5, 7])
def test_single_error_always_corrected(n):
    """A single bit-flip error is always within any repetition code's
    correction capacity (min distance 3 corrects >=1). Sweep every qubit."""
    for eq in range(n):
        _, _, _, corrected = decode_and_correct(n=n, logical_bit=1, error_qubits=[eq])
        assert set(corrected.tolist()) == {1}, f"n={n} error on qubit {eq} not corrected: {corrected}"


def test_pymatching_agrees_with_majority_vote_within_capacity():
    """PyMatching's MWPM decoder and an independently re-derived majority-vote
    decoder must agree exactly on every error pattern within the distance-5
    code's correction capacity ((n-1)//2 = 2) -- both are, in principle,
    the same minimum-weight decoding for this graphlike code."""
    n = 5
    capacity = (n - 1) // 2
    for weight in range(capacity + 1):
        for errs in itertools.combinations(range(n), weight):
            syndrome, _, correction, _ = decode_and_correct(n=n, logical_bit=1, error_qubits=list(errs))
            mv_correction = majority_vote_correction(n, syndrome)
            assert correction.tolist() == mv_correction, f"errs={errs} syndrome={syndrome}: pymatching={correction.tolist()} majority_vote={mv_correction}"


def test_double_error_corrected_at_distance5():
    """2 simultaneous errors -- within distance-5's capacity of 2."""
    _, _, _, corrected = decode_and_correct(n=5, logical_bit=1, error_qubits=[1, 3])
    assert set(corrected.tolist()) == {1}


def test_beyond_capacity_may_fail_honestly():
    """3 simultaneous errors on a distance-5 code exceeds its capacity of 2.
    This is expected to potentially produce a wrong logical readout -- not a
    bug in the decoder, a fundamental limit of the code (see CLAUDE.md and
    test_matching_graph.py::test_beyond_capacity_still_syndrome_consistent_not_necessarily_correct).
    We assert the failure mode itself here (residual error is a nontrivial
    stabilizer), not that decoding magically succeeds."""
    _, _, correction, corrected = decode_and_correct(n=5, logical_bit=1, error_qubits=[0, 2, 4])
    assert set(corrected.tolist()) != {1}  # confirms this case genuinely exceeds code capacity
