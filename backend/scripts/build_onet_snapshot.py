r"""Build the processed O*NET snapshot the engine loads (build time only, never at runtime).

Usage (from backend/):
    python scripts/build_onet_snapshot.py \
        --onet-dir <extracted db_xx_x_text> --out data/onet/onet_snapshot.json.gz \
        [--subset tests/fixtures/onet_small.json.gz --subset-codes <codes file>]

Source files (tab-separated, read with the stdlib csv module):
    Occupation Data, Essential Skills + Transferable Skills (kind "skill"), Knowledge,
    Career Interest Types (OI scale, 1-7), Job Zones, Work Styles, Software Skills,
    Task Statements.

Work Styles in O*NET 31.0 no longer carry an Importance (IM, 1-5) scale. They carry WI
("Work Styles Impact", -3..3). WI is rescaled linearly onto 1-5 (im = 3 + WI * 2/3) so that
`im` stays on the same 1-5 scale as the other elements. If a release still ships IM rows
for work styles, those are used as they are.

Inclusion rules: an occupation needs ratings in skills, interests and job zones. Skill and
knowledge elements are kept at IM >= 2.5, dropping every row flagged
"Recommend Suppress = Y" or "Not Relevant = Y" (a dropped Level row leaves `lv` null; a
dropped Importance row drops the element). At most 8 tasks (Core first) are kept.
The 8 work styles with the highest variance of importance across occupations are kept.
"""

import argparse
import csv
import gzip
import json
import statistics
import sys
from collections import defaultdict
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.engine.families import family_for  # noqa: E402

MIN_IM = 2.5
MAX_TASKS = 8
N_WORK_STYLES = 8
RIASEC = {"Realistic": "R", "Investigative": "I", "Artistic": "A",
          "Social": "S", "Enterprising": "E", "Conventional": "C"}
SKILL_FILES = [("Essential Skills.txt", "skill"), ("Transferable Skills.txt", "skill"),
               ("Knowledge.txt", "knowledge")]


def read_rows(path: Path):
    with open(path, encoding="utf-8", newline="") as fh:
        yield from csv.DictReader(fh, delimiter="\t", quoting=csv.QUOTE_NONE)


def _release(onet_dir: Path) -> str:
    readme = onet_dir / "Read Me.txt"
    if readme.exists():
        first = readme.read_text(encoding="utf-8").splitlines()[0].strip()
        return first.removeprefix("O*NET ").removesuffix(" Database")
    return onet_dir.name


def _scale_work_style(scale: str, value: float):
    if scale == "IM":
        return value
    if scale == "WI":
        return 3 + value * 2 / 3
    return None


def build_snapshot(onet_dir: Path, release: str, built_at: str,
                   n_work_styles: int = N_WORK_STYLES) -> dict:
    onet_dir = Path(onet_dir)
    base = {r["O*NET-SOC Code"]: r for r in read_rows(onet_dir / "Occupation Data.txt")}

    elements: dict[str, dict] = {}
    skills: dict[str, dict[str, dict]] = defaultdict(lambda: defaultdict(dict))
    for fname, kind in SKILL_FILES:
        for r in read_rows(onet_dir / fname):
            code, eid = r["O*NET-SOC Code"], r["Element ID"]
            flagged = "Y" in (r["Recommend Suppress"], r["Not Relevant"])
            if r["Scale ID"] not in ("IM", "LV") or flagged:
                continue  # flagged rows are dropped, not the whole element
            skills[code][eid][r["Scale ID"]] = float(r["Data Value"])
            elements.setdefault(eid, {"id": eid, "name": r["Element Name"], "kind": kind})

    interests: dict[str, dict[str, float]] = defaultdict(dict)
    for r in read_rows(onet_dir / "Career Interest Types.txt"):
        if r["Scale ID"] == "OI" and r["Element Name"] in RIASEC:
            area = RIASEC[r["Element Name"]]
            interests[r["O*NET-SOC Code"]][area] = round(float(r["Data Value"]), 2)

    zones = {r["O*NET-SOC Code"]: int(r["Job Zone"]) for r in read_rows(onet_dir / "Job Zones.txt")}

    style_names: dict[str, str] = {}
    styles: dict[str, dict[str, float]] = defaultdict(dict)
    for r in read_rows(onet_dir / "Work Styles.txt"):
        im = _scale_work_style(r["Scale ID"], float(r["Data Value"]))
        if im is not None:
            styles[r["O*NET-SOC Code"]][r["Element ID"]] = im
            style_names[r["Element ID"]] = r["Element Name"]

    tech: dict[str, list] = defaultdict(list)
    for r in read_rows(onet_dir / "Software Skills.txt"):
        tech[r["O*NET-SOC Code"]].append({"example": r["Workplace Example"],
                                          "commodity": r["Element Name"],
                                          "hot": r["Hot Technology"] == "Y"})

    tasks: dict[str, list] = defaultdict(list)
    for r in read_rows(onet_dir / "Task Statements.txt"):
        tasks[r["O*NET-SOC Code"]].append((r["Task Type"] != "Core", r["Task"]))

    codes = sorted(c for c in base
                   if skills.get(c) and len(interests.get(c, {})) == 6 and c in zones)

    variance = {}
    for eid in style_names:
        vals = [styles[c][eid] for c in codes if eid in styles[c]]
        if len(vals) > 1:
            variance[eid] = statistics.pvariance(vals)
    chosen = sorted(variance, key=lambda e: (-variance[e], e))[:n_work_styles]
    chosen.sort()

    occupations, used = [], set()
    for code in codes:
        els = []
        for eid, v in sorted(skills[code].items()):
            if "IM" not in v or v["IM"] < MIN_IM:
                continue
            lv = v.get("LV")  # None when the Level row was suppressed or not relevant
            els.append({"id": eid, "im": round(v["IM"], 2),
                        "lv": None if lv is None else round(lv, 2)})
            used.add(eid)
        ordered = [t for _, t in sorted(tasks[code], key=lambda x: x[0])]  # stable: Core first
        occupations.append({
            "code": code,
            "title": base[code]["Title"],
            "description": base[code]["Description"],
            "family": family_for(code),
            "job_zone": zones[code],
            "interests": {k: interests[code][k] for k in "RIASEC"},
            "elements": els,
            "work_styles": [{"id": e, "im": round(styles[code][e], 2)}
                            for e in chosen if e in styles[code]],
            "tech": tech.get(code, []),
            "tasks": ordered[:MAX_TASKS],
        })

    return {
        "release": release,
        "built_at": built_at,
        "work_styles": [{"id": e, "name": style_names[e]} for e in chosen],
        "elements": sorted((elements[e] for e in used), key=lambda e: e["id"]),
        "occupations": occupations,
    }


def subset_snapshot(snap: dict, codes: list[str]) -> dict:
    wanted = set(codes)
    occs = [o for o in snap["occupations"] if o["code"] in wanted]
    missing = wanted - {o["code"] for o in occs}
    if missing:
        raise SystemExit(f"subset codes not in snapshot: {sorted(missing)}")
    used = {e["id"] for o in occs for e in o["elements"]}
    return {**snap, "occupations": occs,
            "elements": [e for e in snap["elements"] if e["id"] in used]}


def write_gz(path: Path, snap: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "wb") as raw, gzip.GzipFile(fileobj=raw, mode="wb", mtime=0) as gz:
        gz.write(json.dumps(snap, separators=(",", ":"), ensure_ascii=False).encode("utf-8"))


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--onet-dir", required=True, type=Path)
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--subset", type=Path)
    ap.add_argument("--subset-codes", type=Path)
    args = ap.parse_args()
    if bool(args.subset) != bool(args.subset_codes):
        ap.error("--subset and --subset-codes go together")

    snap = build_snapshot(args.onet_dir, _release(args.onet_dir), date.today().isoformat())
    write_gz(args.out, snap)
    print(f"wrote {len(snap['occupations'])} occupations (release {snap['release']}) to {args.out}")
    if args.subset:
        codes = args.subset_codes.read_text().split()
        sub = subset_snapshot(snap, codes)
        write_gz(args.subset, sub)
        print(f"wrote subset of {len(sub['occupations'])} occupations to {args.subset}")


if __name__ == "__main__":
    main()
