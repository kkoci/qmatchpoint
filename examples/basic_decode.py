"""Worked example: run a distance-5 repetition-code guppy circuit on Selene,
inject bit-flip errors, decode the syndrome with PyMatching (a real,
published MWPM decoder -- not the hand-rolled majority-vote logic
guppy-registry/packages/repetition_code_v2 uses), and print the corrected
logical readout.

Run with: python examples/basic_decode.py  (package installed via
`pip install -e .` -- see ../README.md)
"""

import numpy as np

from qmatchpoint.circuit import run_shot
from qmatchpoint.matching_graph import repetition_code_matching


def decode_and_report(n: int, logical_bit: int, error_qubits: list[int]) -> None:
    matching = repetition_code_matching(n)
    syndrome, bits = run_shot(n=n, logical_bit=logical_bit, error_qubits=error_qubits)
    s = np.array([int(b) for b in syndrome[: n - 1]], dtype=np.uint8)
    correction = matching.decode(s)
    measured = np.array([int(b) for b in bits], dtype=np.uint8)
    corrected = (measured + correction) % 2

    ok = "OK " if set(corrected.tolist()) == {logical_bit} else "FAIL"
    errs_label = str(error_qubits) if error_qubits else "none"
    print(
        f"  [{ok}] errors={errs_label:<12} syndrome={syndrome}  "
        f"raw={bits}  correction={correction.tolist()}  corrected={corrected.tolist()}"
    )


def run() -> None:
    print("Distance-5 repetition code (corrects up to 2 simultaneous errors), logical |1>:")
    decode_and_report(5, 1, [])
    decode_and_report(5, 1, [2])
    decode_and_report(5, 1, [0])
    decode_and_report(5, 1, [4])
    decode_and_report(5, 1, [1, 3])  # 2 simultaneous errors -- within capacity

    print("\nBeyond the code's correction capacity (3 errors on a distance-5 code -- expected to fail honestly):")
    decode_and_report(5, 1, [0, 2, 4])

    print("\nDistance-7 (corrects up to 3 simultaneous errors):")
    decode_and_report(7, 1, [0, 3, 6])


if __name__ == "__main__":
    run()
