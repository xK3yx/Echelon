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
    ReserveRow,
    SkillRow,
    build_parser,
    evaluate,
    expect_pass,
    load_personas,
    main,
    nonsense_hits,
    render_report,
    run_persona,
    sparse_conditions,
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
        load_personas(_write(tmp_path, GOOD.replace('    expect_strong_any: ["15-2051.00"]\n', "")))


# ---- sparse expectation


SPARSE_GOOD = GOOD.replace('    expect_strong_any: ["15-2051.00"]\n', "    expect: sparse\n")


def test_expect_defaults_to_strong(tmp_path):
    [p] = load_personas(_write(tmp_path, GOOD))
    assert p.expect == "strong"


def test_sparse_may_omit_or_empty_expect_strong_any(tmp_path):
    [p] = load_personas(_write(tmp_path, SPARSE_GOOD))
    assert p.expect == "sparse" and p.expect_strong_any == []
    empty = SPARSE_GOOD.replace("expect: sparse\n", "expect: sparse\n    expect_strong_any: []\n")
    assert load_personas(_write(tmp_path, empty))[0].expect_strong_any == []


def test_strong_still_needs_expect_strong_any(tmp_path):
    bad = GOOD.replace('["15-2051.00"]', "[]")
    with pytest.raises(PersonaError, match="expect_strong_any is empty"):
        load_personas(_write(tmp_path, bad))


def test_unknown_expect_mode_is_rejected(tmp_path):
    bad = GOOD.replace("    nonsense:", "    expect: weak\n    nonsense:")
    with pytest.raises(PersonaError, match="weak"):
        load_personas(_write(tmp_path, bad))


def test_sparse_pass_needs_all_three_conditions(tmp_path):
    [p] = load_personas(_write(tmp_path, SPARSE_GOOD))
    stretch = [row("43-4051.00", "stretch", "Business and management")]
    hints = ["few_skills"]
    assert expect_pass(p, stretch, hints)
    assert expect_pass(p, [row("43-4051.00", "wildcard", "Business and management")], hints)
    # no stretch or wildcard (strong alone does not count)
    assert not expect_pass(p, [row("43-4051.00", "strong", "Business and management")], hints)
    # no hint
    assert not expect_pass(p, stretch, [])
    # a nonsense career in any tier
    assert not expect_pass(
        p, [*stretch, row("35-2014.00", "strong", "Business and management")], hints
    )


def test_sparse_conditions_name_which_held(tmp_path):
    [p] = load_personas(_write(tmp_path, SPARSE_GOOD))
    stretch = [row("43-4051.00", "stretch", "Business and management")]
    assert sparse_conditions(p, stretch, []) == [
        ("no nonsense", True),
        ("a Stretch or Wildcard career", True),
        ("a profile hint", False),
    ]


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


def test_reserve_nonsense_counts_cards_and_index_by_code_and_family(tmp_path):
    [p] = load_personas(_write(tmp_path, GOOD))
    reserve = [
        ReserveRow("35-2014.00", "Cooks", "Trades, services and technical", "stretch"),
        ReserveRow("29-1141.00", "Nurses", "Health", "wildcard"),
        ReserveRow("15-1252.00", "Developers", "Computing and maths", "stretch"),
    ]
    ev = evaluate(p, [], [row("15-2051.00", "strong", "Computing and maths")], reserve=reserve)
    assert [r.code for r in ev.reserve_hits] == ["35-2014.00", "29-1141.00"]
    assert summarise([ev]).reserve_nonsense == 2
    # Reserve careers never touch the shown-tier metrics or verdicts.
    assert ev.hits == [] and summarise([ev]).nonsense_hits == 0
    md = render_report([ev], ReportMeta(date="d", release="r", git_sha="g"))
    assert "Nonsense in reserves" in md and "| p1 | PASS | 0 | 0 | 1 / 0 / 0 | no | 2 |" in md
    assert "Nonsense in reserves: 2" in md
    assert "35-2014.00 Cooks" in md
    assert "reserve" not in verdicts(summarise([ev])).line.lower()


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
    assert "expectations met 1/2" in md and "expect_strong_any 12/12" not in md
    assert "presence check" in md and "empty-basis" in md


def test_report_shows_rule_hints_and_sparse_conditions(tmp_path):
    [p] = load_personas(_write(tmp_path, SPARSE_GOOD))
    ev = evaluate(p, [], [row("43-4051.00", "stretch", "Business and management")], ["few_skills"])
    assert ev.passed and ev.hints == ["few_skills"]
    meta = ReportMeta(date="d", release="r", git_sha="g")
    md = render_report([ev], meta)
    assert "Rule: sparse" in md and "Hints: few_skills" in md
    assert "no nonsense MET" in md and "a profile hint MET" in md
    strong_md = render_report(_evals(tmp_path), meta)
    assert "Rule: strong" in strong_md and "Hints: none" in strong_md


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


async def test_run_persona_carries_profile_hints(db_with_fixture, tmp_path):
    # GOOD already has one skill (Python); flatten the interests so both hints apply.
    sparse = GOOD.replace(
        "{R: 2, I: 7, A: 6, S: 3, E: 2, C: 4}", "{R: 4, I: 4, A: 4, S: 4, E: 4, C: 4}"
    )
    [p] = load_personas(_write(tmp_path, sparse))
    ev = await run_persona(p, db_with_fixture)
    assert ev.hints == ["few_skills", "flat_interests"]


def test_held_out_personas_default_to_the_held_out_frozen_file():
    from eval.freeze_skills import DEFAULT_FROZEN
    from eval.run_eval import DEFAULT_PERSONAS, HOLDOUT_FROZEN, HOLDOUT_PERSONAS, default_frozen

    assert default_frozen(DEFAULT_PERSONAS) == DEFAULT_FROZEN
    assert default_frozen(HOLDOUT_PERSONAS) == HOLDOUT_FROZEN
    assert HOLDOUT_FROZEN.name == "normalised_skills_holdout.json"
    assert build_parser().parse_args([]).frozen is None


def test_cli_has_frozen_and_freeze_options():
    args = build_parser().parse_args(["--freeze"])
    assert args.freeze is True and args.frozen is None  # resolved from --personas in main


async def test_run_all_fails_on_a_missing_frozen_file_before_the_database(tmp_path, monkeypatch):
    from eval import run_eval

    def boom(*a, **k):
        raise AssertionError("database touched")

    monkeypatch.setattr("app.database.AsyncSessionLocal", boom)
    with pytest.raises(run_eval.FrozenError, match="--freeze|freeze"):
        await run_eval.run_all(_write(tmp_path, GOOD), None, tmp_path / "missing.json")


# ---- the "shown" rule (mixed personas)

SHOWN = GOOD.replace(
    'expect_strong_any: ["15-2051.00"]',
    'expect: shown\n    expect_shown_any: ["15-2051.00"]\n'
    '    expect_reachable_any: ["25-4022.00"]',
)


def test_shown_passes_on_strong_or_stretch_only(tmp_path):
    [p] = load_personas(_write(tmp_path, SHOWN))
    for tier in ("strong", "stretch"):
        assert expect_pass(p, [row("15-2051.00", tier, "Technology")])
    assert not expect_pass(p, [row("15-2051.00", "wildcard", "Technology")])
    assert not expect_pass(p, [row("15-2041.00", "strong", "Technology")])


def test_shown_needs_expect_shown_any(tmp_path):
    with pytest.raises(PersonaError, match="expect_shown_any"):
        load_personas(_write(tmp_path, SHOWN.replace('expect_shown_any: ["15-2051.00"]', "")))


def test_reachable_counts_shown_and_reserve_careers(tmp_path):
    [p] = load_personas(_write(tmp_path, SHOWN))
    cut = ReserveRow("25-4022.00", "Librarians", "Education", "stretch")
    assert evaluate(p, [], [], reserve=[cut]).reachable is True
    assert evaluate(p, [], [row("25-4022.00", "wildcard", "Education")]).reachable is True
    assert evaluate(p, [], []).reachable is False
    [plain] = load_personas(_write(tmp_path, GOOD))
    assert evaluate(plain, [], []).reachable is None


def test_mixed_personas_default_to_the_mixed_frozen_file():
    from eval.run_eval import MIXED_FROZEN, MIXED_PERSONAS, default_frozen

    assert default_frozen(MIXED_PERSONAS) == MIXED_FROZEN
    assert load_personas(MIXED_PERSONAS)[0].expect == "shown"
