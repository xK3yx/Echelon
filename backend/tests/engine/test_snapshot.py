import gzip
import json
import sys
from pathlib import Path

import pytest

from app.engine.families import FAMILIES, FAMILY_BY_SOC_MAJOR, family_for

BACKEND = Path(__file__).resolve().parents[2]
FIXTURE = BACKEND / "tests" / "fixtures" / "onet_small.json.gz"
CODES = BACKEND / "tests" / "fixtures" / "onet_small_codes.txt"
FULL = BACKEND / "data" / "onet" / "onet_snapshot.json.gz"

sys.path.insert(0, str(BACKEND / "scripts"))
import build_onet_snapshot as builder  # noqa: E402


def test_family_mapping_covers_every_major_group():
    for major in [
        "11",
        "13",
        "15",
        "17",
        "19",
        "21",
        "23",
        "25",
        "27",
        "29",
        "31",
        "33",
        "35",
        "37",
        "39",
        "41",
        "43",
        "45",
        "47",
        "49",
        "51",
        "53",
        "55",
    ]:
        assert FAMILY_BY_SOC_MAJOR[major] in FAMILIES


def test_families_are_the_eight_in_chart_order():
    assert FAMILIES == [
        "Computing and maths",
        "Engineering and science",
        "Health",
        "Education and social",
        "Arts, design and media",
        "Business and finance",
        "Trades, services and technical",
        "Public service and law",
    ]


def test_family_for_uses_major_group_and_rejects_unknown():
    assert family_for("15-2051.00") == "Computing and maths"
    assert family_for("19-1029.01") == "Engineering and science"
    with pytest.raises(KeyError):
        family_for("99-0000.00")


def test_fixture_snapshot_shape():
    snap = json.load(gzip.open(FIXTURE))
    occ = {o["code"]: o for o in snap["occupations"]}
    ds = occ["15-2051.00"]
    assert ds["family"] == "Computing and maths"
    assert set(ds["interests"]) == {"R", "I", "A", "S", "E", "C"}
    assert all(e["im"] >= 2.5 for e in ds["elements"])
    assert 6 <= len(snap["work_styles"]) <= 8


def test_fixture_holds_exactly_the_listed_codes():
    wanted = CODES.read_text().split()
    snap = json.load(gzip.open(FIXTURE))
    assert len(wanted) == 30
    assert sorted(o["code"] for o in snap["occupations"]) == sorted(wanted)


def test_fixture_records_are_complete_and_bounded():
    snap = json.load(gzip.open(FIXTURE))
    style_ids = {w["id"] for w in snap["work_styles"]}
    element_ids = {e["id"] for e in snap["elements"]}
    assert {e["kind"] for e in snap["elements"]} == {"skill", "knowledge"}
    for o in snap["occupations"]:
        assert o["family"] in FAMILIES
        assert 1 <= o["job_zone"] <= 5
        assert o["description"] and o["title"]
        assert 0 < len(o["tasks"]) <= 8
        assert {e["id"] for e in o["elements"]} <= element_ids
        assert {w["id"] for w in o["work_styles"]} <= style_ids
        assert all(1 <= w["im"] <= 5 for w in o["work_styles"])
    ds = next(o for o in snap["occupations"] if o["code"] == "15-2051.00")
    assert "2.B.3.e" in {e["id"] for e in ds["elements"]}
    assert ds["tech"] and {"example", "commodity", "hot"} == set(ds["tech"][0])


def test_full_snapshot_is_large_and_small_enough_to_commit():
    snap = json.load(gzip.open(FULL))
    assert len(snap["occupations"]) > 800
    assert FULL.stat().st_size < 15 * 1024 * 1024
    assert snap["release"]


def _write(path: Path, header: str, rows: list[str]):
    path.write_text("\n".join([header, *rows]) + "\n", encoding="utf-8")


def test_builder_applies_inclusion_rules(tmp_path):
    d = tmp_path
    _write(
        d / "Occupation Data.txt",
        "O*NET-SOC Code\tTitle\tDescription",
        ["15-0001.00\tA\tDesc A", "15-0002.00\tB\tDesc B", "15-0003.00\tNoJobZone\tD"],
    )
    skill_hdr = (
        "O*NET-SOC Code\tElement ID\tElement Name\tScale ID\tData Value\tN\t"
        "Standard Error\tLower CI Bound\tUpper CI Bound\tRecommend Suppress\t"
        "Not Relevant\tDate\tDomain Source"
    )

    def sk(code, eid, name, im, lv, sup="N", nr="N"):
        return [
            f"{code}\t{eid}\t{name}\tIM\t{im}\t1\t0\t0\t0\t{sup}\tn/a\td\ts",
            f"{code}\t{eid}\t{name}\tLV\t{lv}\t1\t0\t0\t0\tN\t{nr}\td\ts",
        ]

    _write(
        d / "Essential Skills.txt",
        skill_hdr,
        sk("15-0001.00", "2.A.1.a", "Reading", 4.0, 5.0)
        + sk("15-0001.00", "2.A.1.b", "Low", 2.4, 1.0)
        + sk("15-0001.00", "2.A.1.c", "Suppressed", 4.0, 5.0, sup="Y")
        + sk("15-0001.00", "2.A.1.d", "NotRelevant", 4.0, 5.0, nr="Y")
        + sk("15-0002.00", "2.A.1.a", "Reading", 3.0, 3.0)
        + sk("15-0003.00", "2.A.1.a", "Reading", 3.0, 3.0),
    )
    _write(
        d / "Transferable Skills.txt",
        skill_hdr,
        sk("15-0001.00", "2.B.3.e", "Programming", 4.5, 6.0),
    )
    _write(d / "Knowledge.txt", skill_hdr, sk("15-0001.00", "2.C.3.a", "Math", 3.0, 3.0))
    ihdr = "O*NET-SOC Code\tElement ID\tElement Name\tScale ID\tData Value\tDate\tDomain Source"
    names = ["Realistic", "Investigative", "Artistic", "Social", "Enterprising", "Conventional"]
    irows = [
        f"{c}\t1.B.1.{k}\t{n}\tOI\t{i + 1}.5\td\ts"
        for c in ("15-0001.00", "15-0002.00", "15-0003.00")
        for i, (k, n) in enumerate(zip("abcdef", names))
    ]
    irows.append("15-0001.00\t1.B.1.g\tFirst Interest High-Point\tIH\t2\td\ts")
    _write(d / "Career Interest Types.txt", ihdr, irows)
    _write(
        d / "Job Zones.txt",
        "O*NET-SOC Code\tJob Zone\tDate\tDomain Source",
        ["15-0001.00\t4\td\ts", "15-0002.00\t3\td\ts"],
    )
    ws = []
    for code, vals in (("15-0001.00", (3.0, 0.0)), ("15-0002.00", (-3.0, 0.0))):
        for eid, name, v in (("1.D.1.a", "Wide", vals[0]), ("1.D.1.b", "Flat", vals[1])):
            ws.append(f"{code}\t{eid}\t{name}\tWI\t{v}\td\ts")
            ws.append(f"{code}\t{eid}\t{name}\tDR\t5\td\ts")
    _write(d / "Work Styles.txt", ihdr, ws)
    _write(
        d / "Software Skills.txt",
        "O*NET-SOC Code\tWorkplace Example\tElement ID\tElement Name\tHot Technology\tIn Demand",
        ["15-0001.00\tPython\t2.E.1.a\tObject software\tY\tN"],
    )
    tasks = [f"15-0001.00\t{i}\tSupp {i}\tSupplemental\t1\td\ts" for i in range(5)]
    tasks += [f"15-0001.00\t{10 + i}\tCore {i}\tCore\t1\td\ts" for i in range(6)]
    _write(
        d / "Task Statements.txt",
        "	".join(
            [
                "O*NET-SOC Code",
                "Task ID",
                "Task",
                "Task Type",
                "Incumbents Responding",
                "Date",
                "Domain Source",
            ]
        ),
        tasks,
    )

    snap = builder.build_snapshot(d, "31.0", "2026-01-01", n_work_styles=1)
    assert [o["code"] for o in snap["occupations"]] == ["15-0001.00", "15-0002.00"]
    a = snap["occupations"][0]
    assert {e["id"] for e in a["elements"]} == {"2.A.1.a", "2.A.1.d", "2.B.3.e", "2.C.3.a"}
    # a flagged Level row is dropped without dropping the element: lv becomes null
    flagged = next(e for e in a["elements"] if e["id"] == "2.A.1.d")
    assert flagged == {"id": "2.A.1.d", "im": 4.0, "lv": None}
    assert {e["id"]: e["kind"] for e in snap["elements"]}["2.C.3.a"] == "knowledge"
    assert a["interests"] == {"R": 1.5, "I": 2.5, "A": 3.5, "S": 4.5, "E": 5.5, "C": 6.5}
    assert a["job_zone"] == 4
    assert [w["id"] for w in snap["work_styles"]] == ["1.D.1.a"]
    assert a["work_styles"] == [{"id": "1.D.1.a", "im": 5.0}]
    assert snap["occupations"][1]["work_styles"] == [{"id": "1.D.1.a", "im": 1.0}]
    assert len(a["tasks"]) == 8
    assert a["tasks"][0].startswith("Core") and a["tasks"][6].startswith("Supp")
    assert a["tech"] == [{"example": "Python", "commodity": "Object software", "hot": True}]
