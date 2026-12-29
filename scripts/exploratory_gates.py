#!/usr/bin/env python3
"""EXPLORATORY, POST HOC. The constant on length against both call gates, not the internal one alone.

Written after every oracle of the study had been read, and after the paper's second version, on
a reader's question (30 December 2026); nothing it prints is confirmatory and it changes no
verdict. scripts/exploratory_livewidth.py pairs the constant on length (26 lines or more, the
cutoff chosen on the MLCQ explore half) against one form by the registered rule, length x
[internal call >= 1], which its docstring calls the best earlier form. That gate led the gate on
any call on the explore half by 0.0001 of pooled MCC (scripts/exploratory_ranking.py); on the
confirm half the any-call gate is the better of the two, so the constant's lead over "the best
per-repository form" is smaller than the one that script reports. This reads it:

  on each MLCQ half, against the human Long Method reviews, the pooled MCC of
      nloc >= <cutoff>                 the constant, one number for every repository
      nloc x [internal call >= 1]      by the registered rule (modified z >= 3.5 per repository)
      nloc x [any call >= 1]           by the registered rule
  and the paired bootstrap (2000 resamples over repositories, seed 12345, as every other read)
  of the constant minus each gate, and of the any-call gate minus the internal one.

The cutoff and the repositories of each half are taken from the latest
results/exploratory/livewidth.*.json (the repositories with live-width facts, in its order), so
the constant minus the internal gate on confirm must reproduce that file's own estimate; the
script checks it and fails if it does not. The cutoff was chosen on the explore half, so the
explore rows are in sample for the constant and are printed for the record only.

    .venv/bin/python scripts/exploratory_gates.py

Writes results/exploratory/gates.<utc>.json (with its sha256) and prints the table.
"""
from __future__ import annotations

import argparse
import datetime as dt
import glob
import hashlib
import json
import os
import re
import sys

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from concentration_divergence_study import boot, pins, records, rules, units  # noqa: E402
from complexity_concentration_study import study as p1  # noqa: E402
import exploratory_ranking as er  # noqa: E402

SET, LEVEL, ORACLE = "mlcq", "method", "human_method_long_method"
INTERNAL, ANY = "nloc x [internal call >= 1]", "nloc x [any call >= 1]"
HALVES = ("explore", "confirm")


def latest_livewidth() -> str | None:
    return (sorted(glob.glob(os.path.join(pins.RESULTS, "exploratory", "livewidth.*.json"))) or [None])[-1]


def pooled(C: np.ndarray) -> dict:
    s = C.sum(0)
    r = boot.rates(s)
    return {"mcc": float(boot.mcc_counts(s)), "precision": r["precision"], "recall": r["recall"],
            "flagged": int(s[1]), "hits": int(s[2])}


def score(cutoff: int, keys: dict) -> dict:
    """{half: {form: [repo][4]}} over keys[half], in the records' order (the live-width script's)."""
    results = os.path.join(pins.RESULTS, SET)
    const = f"nloc >= {cutoff}"
    out = {h: {"keys": [], const: [], INTERNAL: [], ANY: []} for h in HALVES}
    for r in records.load_rows(results):
        h = r.get("half")
        if h not in out or r["key"] not in keys[h]:
            continue
        rec = records.read_json_gz(records.record_path(results, r["key"]))
        ml = units.joined(rec)["method"]
        pos, univ = ml.oracles[ORACLE]
        forms = er.method_forms(ml, er.method_calls(rec, ml))
        nloc = np.asarray(ml.values["nloc"], float)
        out[h]["keys"].append(r["key"])
        out[h][const].append(er.cells(nloc >= cutoff, pos, univ))
        for name in (INTERNAL, ANY):
            out[h][name].append(er.cells(rules.mad_z(np.asarray(forms[name], float)), pos, univ))
    for h in HALVES:
        for name in (const, INTERNAL, ANY):
            out[h][name] = np.array(out[h][name], dtype=np.int64)
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--livewidth", default=None, help="the live-width read (default: the latest results/exploratory/livewidth.*.json)")
    ap.add_argument("--out", default=None, help="output path (default results/exploratory/gates.<utc>.json)")
    a = ap.parse_args(argv)
    lwk = a.livewidth or latest_livewidth()
    if not lwk:
        print("ERROR: no results/exploratory/livewidth.*.json (./step13_explore_livewidth.sh)", file=sys.stderr)
        return 1
    LW = json.load(open(lwk))
    ho = LW["held_out"][f"{ORACLE}|{LEVEL}"]
    if ho["reference"] != INTERNAL:
        print(f"ERROR: {lwk} is paired against {ho['reference']!r}, not {INTERNAL!r}", file=sys.stderr)
        return 1
    length = next(r for r in ho["rows"] if r["form"] == ho["length"])
    cutoff = int(re.sub(r"[^0-9]", "", length["cutoff"]))
    const = f"nloc >= {cutoff}"
    keys = {}
    for h in HALVES:
        pop = next(q for q in LW["populations"]
                   if q["oracle"] == ORACLE and q["level"] == LEVEL and q["set_halves"] == [h])
        keys[h] = set(pop["keys"])
    scored = score(cutoff, keys)

    stamp = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out = {"kind": "exploratory", "made_utc": stamp, "harness_commit": pins.harness_commit(),
           "note": __doc__.splitlines()[0], "livewidth": os.path.basename(lwk),
           "livewidth_sha256": hashlib.sha256(open(lwk, "rb").read()).hexdigest(),
           "set": SET, "level": LEVEL, "oracle": ORACLE, "cutoff": cutoff, "constant": const,
           "internal": INTERNAL, "any": ANY, "halves": {}}
    for h in HALVES:
        S = scored[h]
        if set(S["keys"]) != keys[h]:
            print(f"ERROR: {h}: {len(keys[h] - set(S['keys']))} repositories of {lwk} have no record", file=sys.stderr)
            return 1
        m = boot.multiplicities(len(S["keys"]))
        first = S[const]
        row = {"n_repos": len(S["keys"]), "n_units": int(first[:, 0].sum()), "n_positives": int(first[:, 3].sum()),
               "in_sample_for_the_cutoff": h == "explore",
               "forms": {name: pooled(S[name]) for name in (const, INTERNAL, ANY)},
               "constant_vs_internal": boot.micro_diff(S[INTERNAL], S[const], m),
               "constant_vs_any": boot.micro_diff(S[ANY], S[const], m),
               "any_vs_internal": boot.micro_diff(S[INTERNAL], S[ANY], m)}
        out["halves"][h] = row
        print(f"\n=== {ORACLE} [{h}] {LEVEL}: {row['n_repos']} repositories, {row['n_units']} units in the "
              f"universe, {row['n_positives']} positives" + ("  (in sample for the cutoff)" if h == "explore" else ""))
        for name, p in row["forms"].items():
            print(f"  {name:30s} MCC {p['mcc']:.5f}  P {p['precision']:.2f}  R {p['recall']:.2f}  "
                  f"flagged {p['flagged']:4d}  hits {p['hits']:4d}")
        print(f"  constant minus internal gate: {er.f(row['constant_vs_internal'])}")
        print(f"  constant minus any-call gate: {er.f(row['constant_vs_any'])}")
        print(f"  any-call minus internal gate: {er.f(row['any_vs_internal'])}")

    # the check: the constant minus the internal gate on confirm is the live-width file's own estimate
    mine, theirs = out["halves"]["confirm"]["constant_vs_internal"], length["vs_reference_mad_z"]
    same = all(abs(mine[k] - theirs[k]) < 1e-12 for k in ("value", "lo", "hi")) \
        and abs(out["halves"]["confirm"]["forms"][const]["mcc"] - length["mcc"]) < 1e-12
    out["reproduces_livewidth"] = bool(same)
    if not same:
        print(f"ERROR: the constant minus the internal gate on confirm is {mine}, and {lwk} has {theirs}", file=sys.stderr)
        return 1
    print(f"\nthe constant minus the internal gate on confirm reproduces {os.path.basename(lwk)}")

    os.makedirs(os.path.join(pins.RESULTS, "exploratory"), exist_ok=True)
    path = a.out or os.path.join(pins.RESULTS, "exploratory", f"gates.{stamp}.json")
    with open(path, "w") as fh:
        json.dump(out, fh, indent=1, default=lambda o: o.tolist() if hasattr(o, "tolist") else str(o))
    digest = hashlib.sha256(open(path, "rb").read()).hexdigest()
    with open(path + ".sha256", "w") as fh:
        fh.write(f"{digest}  {os.path.basename(path)}\n")
    print(f"wrote {path}  (exploratory; not part of the plan)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
