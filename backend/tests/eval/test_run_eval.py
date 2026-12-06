from pathlib import Path
from types import SimpleNamespace

import pytest

from app.engine.interests import riasec_from_direct
from app.engine.pipeline import run_pipeline
from eval.run_eval import (
    BACKEND_DIR,
    DEFAULT_OUT,
    CareerRow,
    PersonaError,
    ReportMeta,
    SkillRow,
    build_parser,
    evaluate,
    expect_pass,
    load_personas,
    main,
    nonsense_hits,
    render_report,
    run_persona,
    summarise,
    verdicts,
    wildcard_check,
)

REAL_PERSONAS = Path(__file__).resolve().parents[2] / "eval" / "personas.yaml"

GOOD = """
personas:
  - id: p1
    summary: A person.
    profile:
      skills: [Python]
      riasec_direct: {R: 2, I: 7, A: 6, S: 3, E: 2, C: 4}
      work_styles: {"1.D.1.a": 5}
      education_level: diploma
    expect_strong_any: ["15-2051.00"]
    nonsense: ["35-2014.00", "Health"]
"""


def _write(tmp_path, text):
    p = tmp_path / "personas.yaml"
    p.write_text(text, encoding="utf-8")
    return p


def row(code, tier, family, fit=0.5, i=0.6, s=0.4, w=0.7, title=None):
    return CareerRow(code, title or f"T {code}", family, tier, fit, i, s, w)


# ---- loading and validation


def test_loads_valid_persona(tmp_path):
    [p] = load_personas(_write(tmp_path, GOOD))
    assert p.id == "p1" and p.profile.skills == ["Python"]
    assert p.expect_strong_any == ["15-2051.00"] and p.nonsense == ["35-2014.00", "Health"]


def test_real_personas_file_validates():
    assert len(load_personas(REAL_PERSONAS)) == 12


def test_bad_profile_names_the_persona(tmp_path):
    bad = GOOD.replace("education_level: diploma", "education_level: wizard")
    with pytest.raises(PersonaError, match="p1"):
        load_personas(_write(tmp_path, bad))


def test_unknown_family_in_nonsense_is_rejected(tmp_path):
    bad = GOOD.replace('"Health"', '"Healthcare"')
    with pytest.raises(PersonaError, match="Healthcare"):
        load_personas(_write(tmp_path, bad))


def test_unknown_code_against_known_codes(tmp_path):
    path = _write(tmp_path, GOOD)
    with pytest.raises(PersonaError, match=r"15-2051\.00"):
        load_personas(path, known_codes={"35-2014.00"})


def test_duplicate_id_and_missing_key(tmp_path):
    dup = GOOD + GOOD.split("personas:\n")[1]
    with pytest.raises(PersonaError, match="duplicate"):
        load_personas(_write(tmp_path, dup))
    with pytest.raises(PersonaError, match="expect_strong_any"):
        load_personas(_write(tmp_path, GOOD.replace("expect_strong_any", "expect")))


# ---- pass/fail, nonsense, wildcard


def test_expect_pass_needs_a_strong_match(tmp_path):
    [p] = load_personas(_write(tmp_path, GOOD))
    assert expect_pass(p, [row("15-2051.00", "strong", "Computing and maths")])
    assert not expect_pass(p, [row("15-2051.00", "stretch", "Computing and maths")])
    assert not expect_pass(p, [row("99-9999.00", "strong", "Computing and maths")])


def test_nonsense_hits_by_code_and_family_in_any_tier(tmp_path):
    [p] = load_personas(_write(tmp_path, GOOD))
    careers = [
        row("35-2014.00", "wildcard", "Trades, services and technical"),
        row("29-1141.00", "stretch", "Health"),
        row("15-2051.00", "strong", "Computing and maths"),
    ]
    assert [h.code for h in nonsense_hits(p, careers)] == ["35-2014.00", "29-1141.00"]


def test_wildcard_check_against_strong_families():
    careers = [
        row("a", "strong", "Computing and maths"),
        row("b", "wildcard", "Health"),
    ]
    w = wildcard_check(careers)
    assert w.basis == "strong" and w.cross_family and w.wildcard_families == ["Health"]
    same = wildcard_check([row("a", "strong", "Health"), row("b", "wildcard", "Health")])
    assert not same.cross_family
    assert not wildcard_check([row("a", "strong", "Health")]).cross_family


def test_wildcard_check_falls_back_to_stretch_when_no_strong():
    w = wildcard_check([row("a", "stretch", "Health"), row("b", "wildcard", "Computing and maths")])
    assert w.basis == "stretch" and w.cross_family
    assert w.strong_families == ["Health"]


def test_wildcard_check_with_no_strong_or_stretch_is_not_cross_family():
    w = wildcard_check([row("b", "wildcard", "Computing and maths")])
    assert w.basis == "none" and w.strong_families == [] and not w.cross_family
    assert w.wildcard_families == ["Computing and maths"]


# ---- report


def _evals(tmp_path):
    [p] = load_personas(_write(tmp_path, GOOD))
    p2 = type(p)(**{**p.__dict__, "id": "p2", "expect_strong_any": ["99-9999.00"]})
    skills = [
        SkillRow("Python", True, ["Programming"], ["Python"]),
        SkillRow("Basket weaving", False, [], []),
    ]
    c1 = [
        row("15-2051.00", "strong", "Computing and maths", fit=0.81234, i=0.9, s=0.7, w=0.8),
        row("29-1141.00", "stretch", "Health"),
        row("27-1024.00", "wildcard", "Arts, design and media"),
    ]
    c2 = [row("35-2014.00", "stretch", "Trades, services and technical")]
    return [evaluate(p, skills, c1), evaluate(p2, [], c2)]


def test_summarise_counts(tmp_path):
    s = summarise(_evals(tmp_path))
    # p1: PASS, nonsense hit on Health family (29-1141.00); p2: FAIL, hit on 35-2014.00
    assert (s.total, s.passes, s.nonsense_hits, s.cross_family) == (2, 1, 2, 1)


def test_render_report(tmp_path):
    meta = ReportMeta(
        date="2026-12-06",
        release="30.1",
        git_sha="abc1234",
        config={"WEIGHTS": {"interest": 0.4}, "CAPS": {"strong": 3}},
        skills_provenance=(
            "Skills normalised once with the AI matcher (m1, frozen 2026-12-05, release 30.1) "
            "from eval/normalised_skills.json"
        ),
    )
    md = render_report(_evals(tmp_path), meta)
    assert "2026-12-06" in md and "30.1" in md and "abc1234" in md
    assert "WEIGHTS" in md and "CAPS" in md
    assert "| p1 | PASS |" in md and "| p2 | FAIL |" in md
    assert "1/2" in md  # passes
    assert "0.81" in md and "0.8123" not in md
    assert "Basket weaving" in md and "Programming" in md
    assert "15-2051.00" in md and "Nonsense hits" in md
    assert "## Config changes" in md
    # provenance line, unmatched column, verdict and metric note
    assert "normalised once with the AI matcher (m1, frozen 2026-12-05, release 30.1)" in md
    assert "language-model fallback" not in md
    assert "| Unmatched skills |" in md and "| p1 | PASS | 1 | 1 |" in md
    assert "| p2 | FAIL | 1 | 0 |" in md
    assert "Targets:" in md and "NOT MET" in md
    assert "presence check" in md and "empty-basis" in md


def test_verdicts_met_and_not_met():
    from eval.run_eval import Summary

    ok = verdicts(Summary(12, 12, 0, 10))
    assert all(v.met for v in ok.items) and ok.met
    bad = verdicts(Summary(12, 11, 0, 9))
    assert [v.met for v in bad.items] == [False, True, False] and not bad.met
    assert "MET" in ok.line and "NOT MET" in bad.line


def test_default_out_is_under_eval_reports():
    assert DEFAULT_OUT == BACKEND_DIR / "eval" / "reports" / "echelon-phase2-report.md"
    assert build_parser().parse_args([]).out == DEFAULT_OUT


def test_cli_unknown_only_id_exits_nonzero(capsys, tmp_path):
    code = main(["--only", "no-such-persona", "--out", str(tmp_path / "x.md")])
    assert code != 0
    assert "no-such-persona" in capsys.readouterr().err
    assert not (tmp_path / "x.md").exists()


# ---- end to end


async def test_run_persona_end_to_end(db_with_fixture, tmp_path):
    [p] = load_personas(_write(tmp_path, GOOD))
    ev = await run_persona(p, db_with_fixture)
    assert ev.careers and all(c.tier in ("strong", "stretch", "wildcard") for c in ev.careers)
    py = next(s for s in ev.skills if s.raw == "Python")
    assert py.matched and py.element_names
    assert ev.persona.id == "p1" and isinstance(ev.passed, bool)

    p = [pp for pp in [p]][0].profile
    row = SimpleNamespace(
        skills=list(p.skills),
        riasec=riasec_from_direct(p.riasec_direct or {}),
        work_styles=dict(p.work_styles),
        education_level=p.education_level,
    )
    direct = await run_pipeline(row, db_with_fixture, None, [])
    expected = {c.code: (c.tier, c.fit) for c in direct.careers if c.tier}
    assert {c.code: (c.tier, c.fit) for c in ev.careers} == expected


def test_cli_has_frozen_and_freeze_options():
    args = build_parser().parse_args(["--freeze"])
    assert args.freeze is True and args.frozen.name == "normalised_skills.json"


async def test_run_all_fails_on_a_missing_frozen_file_before_the_database(tmp_path, monkeypatch):
    from eval import run_eval

    def boom(*a, **k):
        raise AssertionError("database touched")

    monkeypatch.setattr("app.database.AsyncSessionLocal", boom)
    with pytest.raises(run_eval.FrozenError, match="--freeze|freeze"):
        await run_eval.run_all(_write(tmp_path, GOOD), None, tmp_path / "missing.json")
