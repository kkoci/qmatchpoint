# qmatchpoint

A real-time-decoding integration layer for
[guppylang](https://github.com/Quantinuum/guppylang)/[HUGR](https://github.com/Quantinuum/hugr)/[Selene](https://github.com/Quantinuum/selene):
wires an established, published decoder ([PyMatching](https://github.com/oscarhiggott/PyMatching),
minimum-weight perfect matching) to the syndrome bits a guppy quantum-error-correction
circuit produces, instead of a hand-rolled decoder.

## Why this exists

Every fault-tolerant quantum computer needs a decoder: something that takes
error-correction syndrome measurements and determines what correction to
apply. As of 2026-08-30, nothing in Quantinuum's public guppylang/HUGR/Selene
stack performs decoding — see `CLAUDE.md` for how that gap was confirmed
(searched all four core repos for existing work) and why the realistic scope
here is an *integration layer* to an established decoder library, not a
from-scratch decoding algorithm. Real, well-funded companies (Riverlane)
build hardware-based real-time decoders as their core product — see
`CLAUDE.md`'s research notes on Riverlane's Local Clustering Decoder, and on
why real-time hardware feedback is explicitly out of scope here.

## What's here

- `src/qmatchpoint/matching_graph.py` — builds a `pymatching.Matching`
  decoding graph for a distance-n bit-flip repetition code, matching
  [`guppy-registry/packages/repetition_code_v2`](../guppy-registry)'s own
  `extract_syndrome` check convention.
- `src/qmatchpoint/circuit.py` — the guppy side: encode a logical qubit into
  the code, extract one round of syndrome, measure. No in-circuit correction
  — that's computed in Python by PyMatching after the shot.
- `tests/` — classical decoder-graph correctness (independent of guppy/Selene),
  then full guppy+Selene+PyMatching integration tests.
- `examples/basic_decode.py` — a worked example: inject errors, decode with
  PyMatching, print the corrected logical readout.

## Quickstart

```
python -m venv .venv
.venv\Scripts\pip install -e ".[dev]"
.venv\Scripts\pytest
.venv\Scripts\python examples\basic_decode.py
```

## Known limitations

- Single round of syndrome extraction, perfect (noiseless) measurement —
  see `CLAUDE.md`'s "Possible future work" for repeated-round/spacetime
  decoding, which is what real hardware actually needs.
- 1D bit-flip repetition code only, not a 2D surface code.
- Correction is applied classically to the measurement record after the
  shot, not fed back into the circuit mid-shot — see `CLAUDE.md`'s "What
  'real-time' honestly means here" for why, and why this is still a
  standard, meaningful decoding result rather than a shortcut.
