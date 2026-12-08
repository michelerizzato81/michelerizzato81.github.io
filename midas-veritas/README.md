# MIDAS VERITAS v0.1.0

**Reproducible reliability benchmark for five read-only Solana/CoinGecko analysis projects.** Supplemental research dated 8 December 2026; not a sixth Long Tail entry or a replacement for any submitted application.

## Results

The same 48 test groups and 1,261 deterministic synthetic samples were evaluated on the five pinned candidate commits and disposable review copies. Baseline: **1,237/1,261** samples, 34/48 groups. Review patches: **1,261/1,261**, 48/48 groups, and 237 existing regression tests passed (Pocket Scan: backend only). Pocket Scan needed no patch for this scope. Cases use seeded input generation, independent numeric oracles, metamorphic relations and protocol/identity boundary checks. Counts are not statistically independent and should not be read as a general security score.

| Project | Original | Review copy | Existing regressions |
|---|---:|---:|---:|
| Observatory | 242/248 | 248/248 | 22 |
| Treasury Sentinel | 280/288 | 288/288 | 85 |
| Receipt Lens | 266/271 | 271/271 | 67 |
| RangeLab | 354/359 | 359/359 | 51 |
| Pocket Scan backend | 95/95 | 95/95 | 12 |

## Reproduce

Requirements: Python 3.12+ and Git on Linux or macOS; no third-party Python packages. Tested on Linux ARM64, Python 3.13.5, Git 2.47.3. Download this directory or obtain it from the public GitHub Pages repository. In this directory:

```sh
python3 runner.py --fetch --output reproduction.json
```

This retrieves the five exact public source commits, with Git credential prompts and helpers disabled, and uses temporary directories. It checks commit identity, executes the synthetic suite, applies the included patches to temporary copies and runs the existing regression suite. It refuses to overwrite an existing report. For an entirely local run, use `--sources /path/to/parent` instead of `--fetch`, with the five named Git repositories present and their pinned commit objects available. No original repository files are modified.

The report records outcomes for both versions, regression results and whether counts and individual case outcomes match the recorded evidence. Runtime durations and report timestamps are expected to vary. Seed: `20261208`. Use a disposable environment for independently obtained code; the Python socket guard is a test control, not an operating-system sandbox.

## Files

- `suite.py`: deterministic test groups and independent oracles.
- `runner.py`: exact Git archive reproduction and temporary patch evaluation.
- `patches/`: four review-only source diffs, including mock-schema adjustments where necessary.
- `evidence/PATCH_REVIEW_REPORT.json`: recorded baseline and patched results.
- `evidence/PUBLIC_REPRODUCTION.json`: rerun from fresh public source retrieval; all counts and case outcomes reproduced.
- `evidence/INDEPENDENT_BENCHMARK.json`: initial 37-group, 1,248-sample experiment, preserved separately.
- `evidence/PATCH_INTEGRITY.json`: local applicability and source preservation checks.
- `BUNDLE_SHA256SUMS.txt`: checksums inside the reproduction archive.
- `SHA256SUMS.txt`: checksums for the public site, including the archive itself (excluding this outer manifest).

## Scope and limits

The benchmark checks monetary arithmetic and LP invariants, uncertainty preservation, request/response validation and exact identity matching on synthetic data. The integer JSON-RPC response identifier requirement is a deliberately strict application policy; it is not a claim that every equivalent JSON numeric representation violates the specification. Review patches are not incorporated into the submitted branches; they affect only measured code paths and are not an exhaustive audit. No new live data, independent security certification, penetration test, physical Android test or direct wallet/signing test is claimed. No comparison against executed competitor code is claimed. The original Pocket Scan identity warning and separate 0.1.2 limitations remain disclosed in the [reviewer launchpad](https://michelerizzato81.github.io/midas-reviewer/).

All original application source remains subject to its own repository terms. No new redistribution license is asserted for this supplemental package. Data used by the original authorized live applications: CoinGecko API and Solana RPC. This benchmark uses synthetic data only.
