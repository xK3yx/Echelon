from types import SimpleNamespace

from app.engine import config
from app.engine.families import FAMILIES
from app.engine.score import Components, Scored
from eval.grid_search import evaluate
from eval.run_eval import CareerRow, expect_pass, nonsense_hits, wildcard_check

A, B, C = FAMILIES[0], FAMILIES[1], FAMILIES[2]


def _scored(code, family, kind):
    """A row that clears exactly one tier under the live config."""
    st, w = config.STRETCH, config.WILDCARD
    comp = {
        "strong": Components(1.0, 1.0, 0.0),
        "stretch": Components(1.0, (st["skills_min"] + config.STRONG["skills_min"]) / 2, 0.0),
        "wildcard": Components(1.0, 0.0, 1.0),
    }[kind]
    assert w["skills_max"] >= 0.0
    return Scored(code, family, 0.5, comp, None, 1.0)


def _career(s):
    return CareerRow(
        s.code,
        s.code,
        s.family,
        s.tier,
        s.fit,
        s.components.interest,
        s.components.skills,
        s.components.work_style,
    )


def test_evaluate_agrees_with_run_eval_judging():
    from app.engine.score import assign_tiers

    personas = [
        # passes; a nonsense family in the tiers; wildcard from a different family
        SimpleNamespace(id="p1", expect="strong", expect_strong_any=["s1"], nonsense=[C]),
        # misses its expected code; nonsense by code; wildcard in the strong family
        SimpleNamespace(id="p2", expect="strong", expect_strong_any=["nope"], nonsense=["t2"]),
        # sparse: no nonsense, has a stretch, and a hint
        SimpleNamespace(id="p3", expect="sparse", expect_strong_any=[], nonsense=[C]),
        # sparse without any hint
        SimpleNamespace(id="p4", expect="sparse", expect_strong_any=[], nonsense=[]),
    ]
    scored = {
        "p1": [_scored("s1", A, "strong"), _scored("w1", C, "wildcard")],
        "p2": [
            _scored("s2", A, "strong"),
            _scored("t2", B, "stretch"),
            _scored("w2", A, "wildcard"),
        ],
        "p3": [_scored("s3", A, "strong"), _scored("t3", B, "stretch")],
        "p4": [_scored("s4", A, "strong"), _scored("t4", B, "stretch")],
    }
    hints = {"p3": ["few_skills"]}
    out = evaluate(personas, scored, hints)

    passes = nonsense = cross = 0
    for p in personas:
        careers = [_career(s) for s in assign_tiers(scored[p.id]) if s.tier]
        passes += expect_pass(p, careers, hints.get(p.id, []))
        nonsense += len(nonsense_hits(p, careers))
        cross += wildcard_check(careers).cross_family
    assert (out.passes, out.nonsense, out.cross) == (passes, nonsense, cross)
    # Hand-checked: p1 passes with a cross-family wildcard that is also nonsense; p2 fails
    # with one nonsense career and its wildcard dropped (it shares the strong family).
    # p3 passes the sparse rule (it has a hint); p4 fails it (the same careers, no hint).
    # Cross-family wildcards: only p1 has one (p2's is dropped; p3 and p4 have no wildcard).
    assert (out.passes, out.nonsense, out.cross) == (2, 2, 1)
    assert out.failed == ["p2", "p4"] and out.strong_sizes == [1, 1, 1, 1]
