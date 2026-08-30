"""The guppy side: encode a logical qubit into a distance-n bit-flip
repetition code, extract one round of syndrome (non-destructively), and
destructively measure every data qubit -- all in one Selene shot. No
in-circuit correction: that's this project's whole point (see CLAUDE.md) --
correction is computed in Python, after the shot, by matching_graph.py's
PyMatching-backed decoder, not by guppy control flow.

`encode`/`extract_syndrome` are a deliberately smaller subset of
guppy-registry/packages/repetition_code_v2's functions of the same name
(same algorithm, same syndrome-array padding convention) -- see that
package's module docstring for the full derivation. This project has no
dependency on guppy-registry; these are re-derived here, not imported.
"""

from guppylang import guppy
from guppylang.std.builtins import array, nat, output
from guppylang.std.quantum import collect_measurements, cx, measure, measure_array, qubit, x


@guppy
def encode[n: nat](qs: array[qubit, n]) -> None:
    """qs[0] carries the logical state; qs[1:] are fresh |0> ancillas.
    alpha|0>|0>^(n-1) + beta|1>|0>^(n-1) -> alpha|0>^n + beta|1>^n."""
    for i in range(1, n):
        cx(qs[0], qs[i])


@guppy
def extract_syndrome[n: nat](qs: array[qubit, n]) -> array[bool, n]:
    """n-1 chain parity checks parity(qs[j], qs[j+1]) for j=0..n-2, padded
    to length n (slot n-1 is always False, unused -- see module docstring).
    Uses a fresh ancilla per check and never measures qs directly, so any
    logical superposition on qs is not collapsed."""
    syndrome = array(False for _ in range(n))
    for j in range(n - 1):
        a = qubit()
        cx(qs[j], a)
        cx(qs[j + 1], a)
        syndrome[j] = measure(a).read()
    return syndrome


def run_shot(n: int, logical_bit: int, error_qubits: list[int], seed: int = 0) -> tuple[list[bool], list[bool]]:
    """Runs one Selene shot: prepare logical_bit (0 or 1) on qs[0], encode,
    inject an X error on each qubit index in error_qubits, extract one round
    of syndrome, then destructively measure every data qubit. Returns
    (syndrome[0:n], measured_bits[0:n]) -- syndrome's slot n-1 is unused
    padding per extract_syndrome's convention; callers decode syndrome[:n-1].

    Clifford-only circuit (H/X/CX, Z measurement) -- uses Selene's Stim
    (stabilizer_sim) backend, matching repetition_code_v2's own choice
    (see CLAUDE.md's Testing methodology)."""
    if logical_bit not in (0, 1):
        raise ValueError(f"logical_bit must be 0 or 1, got {logical_bit}")

    @guppy.comptime
    def main() -> None:
        qs = array(qubit() for _ in range(n))
        if logical_bit == 1:
            x(qs[0])
        encode(qs)
        for eq in error_qubits:
            x(qs[eq])
        syndrome = extract_syndrome(qs)
        output("syndrome", syndrome)
        bits = collect_measurements(measure_array(qs))
        output("bits", bits)

    main.check()
    shots = (
        main.with_minimal_opt()
        .emulator(n_qubits=2 * n)
        .stabilizer_sim()
        .with_seed(seed)
        .with_shots(1)
        .run()
    )
    reg = shots.register_bitstrings()
    return reg["syndrome"][0], reg["bits"][0]
