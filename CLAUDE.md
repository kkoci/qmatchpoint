# CLAUDE.md — qmatchpoint

## What this project is

A real-time-decoding integration layer for guppylang/HUGR/Selene: takes the
syndrome bits a guppy quantum-error-correction circuit produces on Selene,
and feeds them to [PyMatching](https://github.com/oscarhiggott/PyMatching)
(an established, published minimum-weight perfect matching decoder) to
compute the correction — instead of the hand-rolled majority-vote decoder
`guppy-registry/packages/repetition_code_v2` uses. This closes a real gap:
there is no decoder of any kind in the public guppylang/HUGR/Selene stack
today (confirmed below).

## Decision: integration layer to PyMatching, not a from-scratch decoder

**We do not implement a decoding algorithm.** We adapt guppy/Selene syndrome
output to feed PyMatching's already-published, already-tested MWPM decoder.
Same shape of decision as `guppy-estimand`'s "adapter to Qualtran, not
from-scratch resource-overhead math" — see that project's CLAUDE.md. Rationale
below, from actually reading the field first, not assuming.

### The existing field (researched 2026-08-30, before writing any decoding logic)

**Riverlane (Deltaflow)** — real, well-funded ($130M+ raised), production
company built specifically around real-time QEC decoding. Their current
flagship is the **Local Clustering Decoder (LCD)**, an FPGA-based hardware
decoder, published in Nature Communications
([nature.com/articles/s41467-025-66773-x](https://www.nature.com/articles/s41467-025-66773-x),
Dec 2025) and deployed on Infleqtion, Oxford Quantum Circuits, Oak Ridge
National Lab, and Rigetti hardware. Reports <1 microsecond per decoding
round, with adaptive noise-model updates and leakage handling — genuinely
real-time, closed-loop, running on custom hardware, not a Python library.
**This confirms the honest scope for this project**: Riverlane's differentiator
is real-time hardware feedback control (sub-microsecond FPGA decoding wired
into the control system so corrections apply within qubit coherence time) —
a control-systems/hardware-integration problem this project makes no attempt
to solve. What we build instead is the software-decoding step (syndrome →
correction), computed after the fact in Python, which is also the core
algorithmic content every decoder — including Riverlane's — has to get right,
just not the real-time hardware delivery of it.

**PyMatching** — mature, actively maintained, peer-reviewed open-source MWPM
decoder (`pip install pymatching`, [oscarhiggott/PyMatching](https://github.com/oscarhiggott/PyMatching)).
- Higgott & Gidney, "PyMatching: A Python package for decoding quantum codes
  with minimum-weight perfect matching," ACM Transactions on Quantum
  Computing (2023), [arXiv:2105.13082](https://arxiv.org/abs/2105.13082).
- Higgott & Gidney, "Sparse Blossom: correcting a million errors per core
  second with minimum-weight matching," Quantum 9, 1600 (2025),
  [arXiv:2303.15933](https://arxiv.org/abs/2303.15933) — PyMatching v2's
  current algorithm; reports decoding distance-17 surface code circuit-level
  syndrome data in <1 microsecond per round on a single CPU core, at 0.1%
  circuit noise. (Note: <1us *per-round throughput* on one core is not the
  same claim as Riverlane's <1us *per-round latency* on dedicated FPGA
  hardware wired into a control loop — both numbers are real, but they are
  answering different questions. Don't conflate them.)
- MWPM is the standard decoder for surface codes and other "graphlike" codes
  (each physical error triggers at most 2 syndrome bits) — this is a
  correctness precondition, not just a performance note: MWPM decodes
  optimally for graphlike error models. A plain repetition code (this
  project's first target) is graphlike by construction (chain topology, each
  bit-flip error triggers at most the 2 parity checks adjacent to it).

**Union-find decoders** — also real and well-established (Delfosse & Nickerson,
"Almost-linear time decoding algorithm for topological codes," Quantum 5, 595
(2021), [arXiv:1709.06218](https://arxiv.org/abs/1709.06218)) — near-linear
time vs. MWPM's slower-but-optimal matching, a real accuracy/speed tradeoff
for large codes. Open-source implementation: [qsurface](https://github.com/watermarkhu/qsurface).
**Not used here**: for a single repetition-code chain (this project's actual
circuit), MWPM is already fast enough to be a non-issue (sub-millisecond for
n in the tens), and PyMatching is the more mature, better-documented, more
widely-deployed library of the two for this problem size. Revisit union-find
only if/when this project targets 2D surface codes at a scale where MWPM's
higher-order complexity actually matters — see "Possible future work."

### Confirming the gap (searched 2026-08-30)

Searched Quantinuum/guppylang, Quantinuum/hugr, Quantinuum/selene,
Quantinuum/tket2 (GitHub issues + code search) for "decoder", "syndrome",
"DETECTOR": no shipped decoder integration anywhere. One directly relevant
history: `Quantinuum/guppylang#302`, "Create example program: QEC + decoder,"
opened as a planning issue, closed 2025-06-12 with **no implementation** —
it was blocked on `#571` (array-construction ergonomics), which itself
shipped in Dec 2024; #302 was apparently closed as stale/superseded rather
than completed. `Quantinuum/hugr-polyhedral` has a syndrome-*extraction*
example (`examples/syndrome_extraction.py`, 2D surface-code Z-stabilizers)
but no decoding step — it's a HUGR-polyhedral-analysis demo, not a QEC tool.
No `pymatching`/decoder references anywhere in the `Quantinuum` org's public
code. The gap this project targets is real and, as of this date, unfilled.

### The actual technical question this scope decision hinged on

**Does Selene's Stim backend expose Stim's detector-model machinery
(`DETECTOR`/`OBSERVABLE_INCLUDE` annotations, `stim.Circuit.detector_error_model()`),
which is PyMatching's most common, auto-graph-building entry point
(`Matching.from_detector_error_model(...)`)?**

**No — checked directly, not assumed.** Selene's Stim/stabilizer backend
(per [docs.quantinuum.com/selene/user_guide/simulation.html](https://docs.quantinuum.com/selene/user_guide/simulation.html)
and [.../runtime.html](https://docs.quantinuum.com/selene/user_guide/runtime.html),
cross-checked against `guppy-registry`'s own working `repetition_code_v2`
example, which already runs on `.stabilizer_sim()`) only ever returns **raw
per-shot measurement bitstrings** via `QsysResult`/`.register_bitstrings()` —
the exact same shape Selene's Quest backend returns. There is no exposed
`stim.Circuit` object, no `DETECTOR` concept, no detector error model. This
matters: it rules out the "cleanest-looking" integration (`Matching.from_detector_error_model`)
and means the real integration work is building the decoding graph by hand
to match the guppy circuit's own check structure, then decoding the raw
syndrome bits Selene already gives us.

**This turned out to not be a blocker, because PyMatching doesn't require the
Stim path.** `pymatching.Matching.from_check_matrix(H)` builds a matching
graph directly from a binary parity-check matrix — no Stim circuit needed —
and `Matching.decode(z)` takes a plain binary syndrome vector (`numpy.ndarray`
or `List[int]`) and returns a plain binary correction vector. Verified
directly against the installed package (pymatching 2.4.0), not assumed from
docs:
```python
>>> import numpy as np, pymatching
>>> H = np.array([[1,1,0,0,0],[0,1,1,0,0],[0,0,1,1,0],[0,0,0,1,1]], dtype=np.uint8)
>>> m = pymatching.Matching.from_check_matrix(H)
>>> m
<pymatching.Matching object with 4 detectors, 1 boundary node, and 5 edges>
>>> m.decode([1, 1, 1, 1])   # syndrome from errors on qubits 1 and 3
array([0, 1, 0, 1, 0], dtype=uint8)   # exact correction
```
Hand-verified against every syndrome producible by 0, 1, or 2 simultaneous
bit-flip errors on a distance-5 repetition code (`(n-1)//2 = 2` is this
code's correction capacity): every case within capacity decodes to the exact
correction; a 3-error case (`[0,2,4]`, beyond capacity) decodes to a *wrong*
but *syndrome-consistent* correction — this is expected, correct decoder
behavior at that error weight, not a bug (see `tests/test_matching_graph.py`).
`H` here is built to exactly match `guppy-registry/packages/repetition_code_v2`'s
own `extract_syndrome[n]` convention: row `j` checks `parity(qubit[j], qubit[j+1])`
for `j` in `0..n-2` — this project's `matching_graph.repetition_code_matching(n)`
constructs this `H` directly (see that module for why it uses only the first
`n-1` syndrome slots, matching `repetition_code_v2`'s documented padding
convention where slot `n-1` is always unused).

### What "real-time" honestly means here — a scope note, not a caveat to bury

Because Selene compiles a guppy program to a static HUGR graph ahead of time,
there is no public hook for calling out to an external Python process
(PyMatching or anything else) *mid-shot* and branching the circuit on the
result — guppy has classical control flow (the `if` on measured bits
`repetition_code_v2.correct` already uses), but that control flow has to be
compiled into the HUGR graph in advance, not supplied by a live external
decoder call. This is exactly the real, hard control-systems problem
Riverlane's FPGA hardware exists to solve, and it is out of scope here.

**What this project actually does, and it's the standard pattern the whole
Stim+PyMatching ecosystem uses**: run every round of syndrome extraction and
a final destructive data-qubit measurement in one guppy/Selene shot, collect
all of it in Python, decode the full syndrome history with PyMatching, and
XOR the resulting correction into the final measured bits to get the
corrected logical readout. This is not "fake" decoding — it computes exactly
the same correction a live, hardware-integrated decoder would have applied;
it's applied to the classical record after the shot rather than to physical
qubits during it. This is precisely how Stim + PyMatching workflows are used
throughout the QEC literature to evaluate decoders and estimate logical
error rates (see PyMatching's own docs/paper) — it is the field's normal
mode, not a shortcut invented for this project.

## Versions used (pinned 2026-08-30)

Installed into `.venv` via `pip install guppylang selene-sim pymatching numpy
pytest` (Python 3.14.5, Windows — no wheel-availability issues hit, unlike
`guppy-estimand`'s qualtran/Python-3.14 problem):

| package | version |
|---|---|
| `guppylang` | 1.0.2 |
| `guppylang-internals` | 1.0.2 |
| `hugr` (Python bindings) | 0.18.5 |
| `selene-sim` | 0.3.0 |
| `selene-hugr-qis-compiler` | 0.4.2 |
| `selene-core` | 0.3.0 |
| `pymatching` | 2.4.0 |
| `numpy` | 2.5.2 |
| `scipy` | 1.18.1 (pymatching dependency) |
| `networkx` | 3.6.1 (pymatching dependency) |
| `pytest` | 9.1.1 |

Matches `guppy-registry`'s pinned guppylang/hugr/selene versions exactly —
same dev machine, same day. **Do not assume any of the above from memory or
older docs**; re-verify against `pip show` before trusting a pattern here on
a future guppylang/selene/pymatching version.

## guppylang/Selene gotchas

This project's guppy circuits (`src/qmatchpoint/circuit.py`) are a deliberately
minimal, single-round subset of `guppy-registry/packages/repetition_code_v2`'s
pattern (`encode`/`extract_syndrome`, no in-circuit `correct` — correction
happens in Python via PyMatching instead). **Read `guppy-registry/CLAUDE.md`
first** — its 22 numbered gotchas (mid-circuit measurement, generic array
types, `array[bool, n-1]` being rejected outright, `None`-sentinel typing,
etc.) apply to any new guppy code in this repo too. Anything genuinely new
found while building this project will be numbered and added below, not
duplicated from that file.

- No new gotchas found yet — `encode`/`extract_syndrome` here are a direct,
  smaller subset of already-validated `repetition_code_v2` patterns.

## Testing methodology

- **Classical decoder-graph correctness is checked independently of guppy/Selene
  first** (`tests/test_matching_graph.py`): build `H` for several `n`, decode
  every syndrome reachable by 0..n-1 simultaneous errors, and confirm (a) every
  syndrome within the code's `(n-1)//2` correction capacity decodes to the
  exact injected error, and (b) beyond-capacity cases decode to *some*
  syndrome-consistent correction (residual error still satisfies `H @
  residual = 0 mod 2`) even when it's not the originally-injected one — this
  is the actual, correct meaning of "decoding" beyond a code's distance, not
  a bug to paper over.
- **End-to-end guppy+Selene+PyMatching integration** (`tests/test_integration.py`)
  follows `guppy-registry`'s established methodology: hand-verify at least one
  small case by hand (distance-3, single injected error) before trusting the
  automated sweep, then sweep code distance and injected-error patterns,
  comparing PyMatching's decoded correction against `repetition_code_v2`'s own
  majority-vote `correct()` logic re-derived independently in the test (not
  imported — this project has no dependency on `guppy-registry`) to confirm
  the two decoders agree exactly wherever majority-vote decoding is even
  well-defined (i.e., within code distance).
- This is a Clifford-only circuit (H/X/CX, Z-basis measurement) exactly like
  `repetition_code_v2`, so `.stabilizer_sim()` (Stim) is correct and is the
  only backend used — no need for Quest here (see `guppy-registry/CLAUDE.md`'s
  Stim-vs-Quest note for why that distinction matters in general).

## Possible future work (not started)

- **Repeated-round (spacetime) decoding**: `PyMatching`'s `repetitions=`
  parameter to `from_check_matrix` builds a full 3D (space + time) matching
  graph for handling noisy syndrome *measurements* themselves (not just data
  errors) — this project's v1 decodes a single perfect-measurement round only.
  Real hardware needs this; it's the natural next step.
- **2D surface codes**: would need a real 2D check-matrix construction (not
  the 1D chain used here) and is where union-find's near-linear scaling
  (vs. MWPM's slower-but-optimal matching) could start to matter — revisit
  the union-find-vs-MWPM tradeoff noted above at that point, with real
  numbers, rather than assuming.
- **Circuit-level noise** (errors on the two-qubit gates inside
  `extract_syndrome`, not just data-qubit bit-flips): would need Stim itself
  (not just Selene) to generate a proper detector error model with edge
  weights reflecting the real noise channel, since Selene doesn't expose one
  — likely means simulating the *same* logical circuit structure directly in
  Stim (bypassing Selene) for noise-model-aware decoding, and treating the
  Selene/guppy path as the "perfect measurement, real decoder" baseline this
  v1 already establishes.
