"""Classical decoder-graph correctness, independent of guppy/Selene entirely.
See CLAUDE.md's "Testing methodology" for why this is checked first, on its
own, before any guppy circuit is involved."""

import itertools

import numpy as np
import pytest

from qmatchpoint.matching_graph import repetition_check_matrix, repetition_code_matching, syndrome_from_errors


def test_check_matrix_hand_verified_n5():
    """Hand-derived: distance-5 repetition code, 4 chain checks over 5 qubits."""
    H = repetition_check_matrix(5)
    expected = np.array(
        [
            [1, 1, 0, 0, 0],
            [0, 1, 1, 0, 0],
            [0, 0, 1, 1, 0],
            [0, 0, 0, 1, 1],
        ],
        dtype=np.uint8,
    )
    assert np.array_equal(H, expected)


def test_rejects_invalid_n():
    with pytest.raises(ValueError):
        repetition_check_matrix(4)  # even
    with pytest.raises(ValueError):
        repetition_check_matrix(1)  # too small


@pytest.mark.parametrize("n", [3, 5, 7, 9])
def test_within_capacity_decodes_to_exact_correction(n):
    """Every syndrome producible by up to (n-1)//2 simultaneous errors decodes
    to exactly the injected error pattern -- the code's documented correction
    capacity (see matching_graph.py docstring)."""
    capacity = (n - 1) // 2
    matching = repetition_code_matching(n)
    for weight in range(capacity + 1):
        for errs in itertools.combinations(range(n), weight):
            s = syndrome_from_errors(n, list(errs))
            correction = matching.decode(s)
            expected = np.zeros(n, dtype=np.uint8)
            for q in errs:
                expected[q] = 1
            assert np.array_equal(correction, expected), f"n={n} errs={errs} syndrome={s} correction={correction}"


def test_beyond_capacity_still_syndrome_consistent_not_necessarily_correct():
    """A distance-5 code corrects up to 2 errors. 3 simultaneous errors is
    beyond capacity: PyMatching still returns *a* syndrome-consistent
    correction (H @ (error + correction) = 0 mod 2), but it need not match
    the originally-injected error -- this is correct decoder behavior at
    that error weight, not a bug. See CLAUDE.md."""
    n = 5
    H = repetition_check_matrix(n)
    matching = repetition_code_matching(n)
    errs = [0, 2, 4]  # weight 3, exceeds (n-1)//2 = 2
    s = syndrome_from_errors(n, errs)
    correction = matching.decode(s)
    e_true = np.zeros(n, dtype=np.uint8)
    for q in errs:
        e_true[q] = 1
    residual = (e_true + correction) % 2
    # residual is not all-zero (correction didn't match injected error)...
    assert not np.array_equal(residual, np.zeros(n, dtype=np.uint8))
    # ...but it IS a valid stabilizer of the code (syndrome-consistent: the
    # residual error is undetectable, i.e. produces zero syndrome).
    assert np.array_equal((H @ residual) % 2, np.zeros(n - 1, dtype=np.uint8))


def test_decode_matches_hand_verified_n5_double_error():
    """Hand check from CLAUDE.md's worked example: errors on qubits 1 and 3
    of a distance-5 code produce syndrome 1111 and decode to correction on
    exactly qubits 1 and 3."""
    n = 5
    matching = repetition_code_matching(n)
    s = syndrome_from_errors(n, [1, 3])
    assert s.tolist() == [1, 1, 1, 1]
    correction = matching.decode(s)
    assert correction.tolist() == [0, 1, 0, 1, 0]
