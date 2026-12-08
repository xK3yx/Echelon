r"""Build the processed O*NET snapshot the engine loads (build time only, never at runtime).

Usage (from backend/):
    python scripts/build_onet_snapshot.py \
        --onet-dir <extracted db_xx_x_text> --out data/onet/onet_snapshot.json.gz \
        [--subset tests/fixtures/onet_small.json.gz --subset-codes <codes file>]

Source files (tab-separated, read with the stdlib csv module):
    Occupation Data, Essential Skills + Transferable Skills (kind "skill"), Knowledge,
    Career Interest Types (OI scale, 1-7), Job Zones, Work Styles, Software Skills,
    Task Statements.

Routes data (Phase 3), also from the text database:
    Education.txt            scale RL (Required Level of Education), categories 1-12; columns
                             O*NET-SOC Code, Element ID, Element Name, Scale ID, Category,
                             Data Value, N, Standard Error, Lower CI Bound, Upper CI Bound,
                             Recommend Suppress, Date, Domain Source. Data Value is the share
                             of workers (percent). Rows flagged "Recommend Suppress = Y" are
                             dropped, and so is the whole distribution of that occupation and scale (a partial one
                             would not sum to 100); zero shares are not stored.
    Training and Experience.txt   scales RW (related work experience), PT (on-site training),
                             OJ (on-the-job training); same columns as Education.txt, same rules.
    Sample of Reported Titles.txt  O*NET-SOC Code, Reported Job Title, Shown in My Next Move.
                             The file is alphabetical, so rank (the order the app shows) is:
                             titles with "Shown in My Next Move" = Y first, in file order, then
                             the other Sample titles in file order. For an occupation with
                             none, Job Titles.txt (O*NET-SOC Code, Job Title, Short Title,
                             Source(s); this is what older releases called Alternate Titles) is
                             the fallback, also alphabetical, so it is ordered by (1) the number
                             of words shared with the occupation's O*NET title, compared
                             case-insensitively with a trailing "s" stripped from each word,
                             most shared first, (2) fewer words, (3) file order; then capped at
                             MAX_FALLBACK_TITLES.
Crosswalks (xlsx, read with the stdlib: zipfile + xml.etree; pass with --cip-xlsx and
--rapids-xlsx). They are not versioned to a database release; O*NET publishes only the
latest, so these are the latest published as fetched on 2026-12-07, both keyed on
O*NET-SOC 2019 codes like release 31.0:
    https://www.onetcenter.org/crosswalks/cip/Education_CIP_to_ONET_SOC.xlsx
        (187,053 bytes, "updated July 2024", from NCES). Columns: 2020 CIP Code, 2020 CIP
        Title, O*NET-SOC 2019 Code, O*NET-SOC 2019 Title.
    https://www.onetcenter.org/crosswalks/rapids/Apprenticeship_RAPIDS_to_ONET-SOC.xlsx
        (58,585 bytes, "updated March 2026", from US DOL Apprenticeship.gov). Columns: RAPIDS
        Code, RAPIDS Title, O*NET-SOC 2019 Code, O*NET-SOC 2019 Title.
The RAPIDS crosswalk carries no programme term, so `term_hours` is null for every
apprenticeship. No hours are sourced elsewhere or invented.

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
import zipfile
import xml.etree.ElementTree as ET
from collections import defaultdict
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.engine.families import family_for  # noqa: E402

MIN_IM = 2.5
MAX_TASKS = 8
N_WORK_STYLES = 8
MAX_FALLBACK_TITLES = 10
TRAINING_SCALES = ("RW", "PT", "OJ")
_SS = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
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


def read_xlsx(path: Path) -> list[list[str]]:
    """Rows of the first sheet of an .xlsx as strings (stdlib only; blank cells are "")."""
    with zipfile.ZipFile(path) as z:
        strings = []
        if "xl/sharedStrings.xml" in z.namelist():
            for si in ET.fromstring(z.read("xl/sharedStrings.xml")).findall(f"{_SS}si"):
                strings.append("".join(t.text or "" for t in si.iter(f"{_SS}t")))
        sheet = ET.fromstring(z.read("xl/worksheets/sheet1.xml"))
    rows = []
    for row in sheet.iter(f"{_SS}row"):
        cells: list[str] = []
        for c in row.findall(f"{_SS}c"):
            col = 0
            for ch in c.get("r", "A"):
                if not ch.isalpha():
                    break
                col = col * 26 + ord(ch.upper()) - 64
            while len(cells) < col - 1:
                cells.append("")
            v = c.find(f"{_SS}v")
            text = "" if v is None or v.text is None else v.text
            cells.append(strings[int(text)] if c.get("t") == "s" and text else text)
        rows.append(cells)
    return rows


def _crosswalk_rows(path: Path, header: list[str]) -> list[list[str]]:
    """Data rows under the header row whose first cells equal `header`."""
    rows = read_xlsx(path)
    start = next((i for i, r in enumerate(rows) if r[: len(header)] == header), None)
    if start is None:
        raise SystemExit(f"{path.name}: header row {header} not found")
    return [r + [""] * (4 - len(r)) for r in rows[start + 1 :] if r and r[0]]


def _shares(onet_dir: Path, fname: str, scales: tuple[str, ...], codes: set[str]) -> dict:
    out: dict[str, dict[str, list]] = defaultdict(lambda: defaultdict(list))
    path = onet_dir / fname
    if not path.exists():
        return {}
    suppressed: set[tuple[str, str]] = set()
    for r in read_rows(path):
        code, scale = r["O*NET-SOC Code"], r["Scale ID"]
        if scale not in scales or code not in codes:
            continue
        if r["Recommend Suppress"] == "Y":
            suppressed.add((code, scale))  # a partial distribution would mislead: drop it all
            continue
        share = round(float(r["Data Value"]), 2)
        if share > 0:
            out[code][scale].append([int(r["Category"]), share])
    for code, scale in suppressed:
        out[code].pop(scale, None)
        if code in out and not out[code]:
            del out[code]
    return out


def _words(text: str) -> set[str]:
    return {w.lower().removesuffix("s") for w in text.split()}


def _titles(
    onet_dir: Path, codes: set[str], occ_titles: dict[str, str]
) -> dict[str, list[str]]:
    out: dict[str, list[str]] = defaultdict(list)
    sample = onet_dir / "Sample of Reported Titles.txt"
    if sample.exists():
        shown: dict[str, list[str]] = defaultdict(list)
        rest: dict[str, list[str]] = defaultdict(list)
        for r in read_rows(sample):
            code, t = r["O*NET-SOC Code"], r["Reported Job Title"].strip()
            if code in codes and t and t not in shown[code] and t not in rest[code]:
                (shown if r["Shown in My Next Move"].strip() == "Y" else rest)[code].append(t)
        for code in codes:
            if shown[code] or rest[code]:
                out[code] = shown[code] + rest[code]
    alt = onet_dir / "Job Titles.txt"
    if alt.exists():
        extra: dict[str, list[str]] = defaultdict(list)
        for r in read_rows(alt):
            code, t = r["O*NET-SOC Code"], r["Job Title"].strip()
            if code in codes and code not in out and t and t not in extra[code]:
                extra[code].append(t)
        for code, ts in extra.items():
            mine = _words(occ_titles.get(code, ""))
            ranked = sorted(
                enumerate(ts),
                key=lambda it: (-len(mine & _words(it[1])), len(it[1].split()), it[0]),
            )
            out[code] = [t for _, t in ranked][:MAX_FALLBACK_TITLES]
    return dict(out)


def routes_data(onet_dir: Path, codes: list[str], cip_xlsx: Path | None,
                rapids_xlsx: Path | None, occ_titles: dict[str, str]) -> dict:
    wanted = set(codes)
    education = {c: v["RL"] for c, v in _shares(onet_dir, "Education.txt", ("RL",), wanted).items()}
    training = {c: dict(v) for c, v in _shares(
        onet_dir, "Training and Experience.txt", TRAINING_SCALES, wanted).items()}

    programs: dict[str, str] = {}
    links: dict[str, list[str]] = defaultdict(list)
    if cip_xlsx:
        for cip, title, soc, _ in _crosswalk_rows(
                cip_xlsx, ["2020 CIP Code", "2020 CIP Title", "O*NET-SOC 2019 Code"]):
            if soc in wanted and cip not in links[soc]:
                links[soc].append(cip)
                programs[cip] = title.strip()

    apprenticeships: dict[str, list] = defaultdict(list)
    if rapids_xlsx:
        for rcode, title, soc, _ in _crosswalk_rows(
                rapids_xlsx, ["RAPIDS Code", "RAPIDS Title", "O*NET-SOC 2019 Code"]):
            row = [rcode.strip(), title.strip(), None]  # no hours in the crosswalk
            if soc in wanted and row not in apprenticeships[soc]:
                apprenticeships[soc].append(row)

    return {
        "education": education,
        "training": training,
        "cip_programs": sorted([k, v] for k, v in programs.items()),
        "cip_links": dict(links),
        "apprenticeships": dict(apprenticeships),
        "titles": _titles(onet_dir, wanted, occ_titles),
    }


def build_snapshot(onet_dir: Path, release: str, built_at: str,
                   n_work_styles: int = N_WORK_STYLES, cip_xlsx: Path | None = None,
                   rapids_xlsx: Path | None = None) -> dict:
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
        **routes_data(onet_dir, codes, cip_xlsx, rapids_xlsx, {c: base[c]["Title"] for c in codes}),
    }


def subset_snapshot(snap: dict, codes: list[str]) -> dict:
    wanted = set(codes)
    occs = [o for o in snap["occupations"] if o["code"] in wanted]
    missing = wanted - {o["code"] for o in occs}
    if missing:
        raise SystemExit(f"subset codes not in snapshot: {sorted(missing)}")
    used = {e["id"] for o in occs for e in o["elements"]}
    out = {**snap, "occupations": occs,
           "elements": [e for e in snap["elements"] if e["id"] in used]}
    for key in ("education", "training", "cip_links", "apprenticeships", "titles"):
        if key in snap:
            out[key] = {c: v for c, v in snap[key].items() if c in wanted}
    if "cip_programs" in snap:
        linked = {cip for v in out["cip_links"].values() for cip in v}
        out["cip_programs"] = [p for p in snap["cip_programs"] if p[0] in linked]
    return out


def write_gz(path: Path, snap: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "wb") as raw, gzip.GzipFile(fileobj=raw, mode="wb", mtime=0) as gz:
        gz.write(json.dumps(snap, separators=(",", ":"), ensure_ascii=False).encode("utf-8"))


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--onet-dir", required=True, type=Path)
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--cip-xlsx", type=Path)
    ap.add_argument("--rapids-xlsx", type=Path)
    ap.add_argument("--subset", type=Path)
    ap.add_argument("--subset-codes", type=Path)
    args = ap.parse_args()
    if bool(args.subset) != bool(args.subset_codes):
        ap.error("--subset and --subset-codes go together")

    snap = build_snapshot(args.onet_dir, _release(args.onet_dir), date.today().isoformat(),
                          cip_xlsx=args.cip_xlsx, rapids_xlsx=args.rapids_xlsx)
    write_gz(args.out, snap)
    print(f"wrote {len(snap['occupations'])} occupations (release {snap['release']}) to {args.out}")
    if args.subset:
        codes = args.subset_codes.read_text().split()
        sub = subset_snapshot(snap, codes)
        write_gz(args.subset, sub)
        print(f"wrote subset of {len(sub['occupations'])} occupations to {args.subset}")


if __name__ == "__main__":
    main()
