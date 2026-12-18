# Historical benchmark audit: Logical Fallacies seed

This reader checks one question from *Auditing Historical LLM Results After Scoring Changes*: does the apparent lead between two archived runs survive when the denominator changes from all joined annotations to the sound subset? It also checks which denominator reproduces the scores printed in the earlier correction table. This is a replay of aggregate records, not a regrade of responses.

## Run it offline

Use a clean Linux extraction. The reader root and its two workflow directories must have mode `0755`; the nine regular files must have mode `0644`. The reader uses only the Python standard library. There are no packages to install, credentials to set up or records to fetch. From the extracted directory, set `PIN` to the lowercase SHA-256 for `MANIFEST.json` in the trusted receipt for this exact archive; do not derive a new pin from an untrusted extraction.

```sh
unshare -Urn -- python3 -IBS replay.py verify --manifest-sha256 "$PIN"
unshare -Urn -- python3 -IBS replay.py replay --manifest-sha256 "$PIN"
unshare -Urn -- python3 -IBS replay.py verify --manifest-sha256 "$PIN"
```

`unshare` requires Linux user namespaces. If your host does not allow them, use an approved offline environment instead. `verify` checks the complete inventory, directory and file modes, file types, link counts, sizes and hashes against the trusted manifest pin. `replay` returns 0 and prints JSON only after matching the full independent comparison; it returns nonzero with a diagnostic if a prerequisite or comparison fails. It writes nothing. Keep redirected output outside the reader directory. The manifest protects the extraction from changes relative to a trusted pin; it is not a signature and cannot authenticate a replacement pin or an untrusted interpreter.

The draft GitHub Actions workflow exercises the same verify/replay sequence on a Git archive. It targets CPython 3.12 and fails if a private network namespace cannot be created. Its pin comes from the checked-out commit for a consistency test, not from an independent receipt. Use the receipt pin when verifying an archive you received separately.

## What is recomputed

`counts.json` contains two printed decimals and three disjoint hit counts per run: 74 sound joined questions, 26 other joined questions and 63 outside the annotated join. The reader sums the strata for each view, rounds once to two decimals (half-even; no exact midpoint in these views), and compares the printed old score on the full and joined views and the printed corrected score on the sound-only view. The four runs have ordinal identifiers only. `verifier.json`, projected from a separate reconstruction, supplies the expected exact hit count, denominator, rounded decimal and match flag for each of the twelve views, plus the summary. The calculation receives only the count and printed-decimal input; it does not read the verifier. There is no mismatch allowance.

| View (in output order) | Questions per run | Run 1 hits | Run 2 hits | Printed score matches |
|---|---:|---:|---:|---:|
| Full subject | 163 | 146 | 144 | 4 of 4 old scores |
| Joined annotations | 100 | 90 | 89 | 1 of 4 old scores |
| Sound-only joined subset | 74 | 71 | 73 | 2 of 4 corrected scores |

The observed Run 1 minus Run 2 margin goes from +1 on the joined 100 to −2 on the retained 74. This is a change in the ordering of the recorded tallies, not statistical evidence of a supported reversal or an underlying capability change. The study's low-power null tests cannot establish equivalence, and this reader does not recompute them: marginal counts do not give paired discordance. The printed-score agreement favors the full denominator on these archived counts. It does not establish the earlier authors' denominator, code or exact bytes. The paper's broader row-shift attribution remains conditional on the archived bytes and is outside this seed replay.

## Frozen inputs and limits

- `counts.json` projects only the stratum `n` and `hits` and the two printed cells from the frozen four-run extension receipt (original SHA-256 `dd491400975c39375082d6d31d90ea2ac6651ec3751f7d0994359381c20acf25`).
- `verifier.json` projects the independent seed's three count/denominator pairs, rounded decimals and flags from the frozen first-gate verifier (original SHA-256 `75765daf6d91d16b9053346ab7e553f9eb0fef66b869d0e81e149a91f09bc6c3`). Totals are the lengths of its match lists. The focal margins and their direction are derived from its own counts during projection, not from the replay output.

This covers the archived historical seed's four Logical Fallacies runs and twelve view checks. It does not re-verify the 652 archived verdicts, the question joins, key replacement, the expanded 50-cell audit, other cohorts, parser effects, or whole-paper results. No item text, responses, per-item identifiers, model identity mapping, scorer or original archives are included. The original records are not needed to run this reader. The reader software and documentation are provided under the [MIT License](LICENSE). This is a private review candidate; per-file attribution, public distribution (including data) and anonymous reviewer access remain on hold.
