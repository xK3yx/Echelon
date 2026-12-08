"""Find openings: the curated job-site list, openings_for, the endpoint and the link checker."""

import importlib.util
from pathlib import Path
from urllib.parse import quote

import httpx
import pytest
import yaml
from httpx import AsyncClient

from app.engine import openings
from app.engine.families import FAMILIES
from app.engine.openings import SCOPE_ORDER, SiteList, load_sites, openings_for

BACKEND = Path(__file__).resolve().parents[2]
YAML_PATH = BACKEND / "data" / "job_sites.yaml"
SCRIPT = BACKEND / "scripts" / "check_job_sites.py"


@pytest.fixture(autouse=True)
def _fresh_cache():
    openings.reset_cache()
    yield
    openings.reset_cache()


def _load_script():
    spec = importlib.util.spec_from_file_location("check_job_sites", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


# --- the YAML ---------------------------------------------------------------------------


def test_the_yaml_validates_against_the_schema():
    raw = yaml.safe_load(YAML_PATH.read_text(encoding="utf-8"))
    parsed = SiteList.model_validate(raw)
    assert parsed.sites
    for site in parsed.sites:
        assert site.url.startswith("https://")
        assert site.checked.isoformat() == "2026-12-07"
        if site.search_url_template is not None:
            assert "{q}" in site.search_url_template
        assert site.families == ["*"] or set(site.families) <= set(FAMILIES)


def test_a_site_with_an_unknown_family_or_scope_is_rejected():
    base = {"name": "X", "url": "https://x.example", "checked": "2026-12-07"}
    with pytest.raises(ValueError):
        SiteList.model_validate({"sites": [base | {"scope": "regional", "families": ["Nope"]}]})
    with pytest.raises(ValueError):
        SiteList.model_validate({"sites": [base | {"scope": "galactic", "families": ["*"]}]})
    with pytest.raises(ValueError):
        SiteList.model_validate(
            {
                "sites": [
                    base
                    | {
                        "scope": "regional",
                        "families": ["*"],
                        "search_url_template": "https://x.example/?q=",
                    }
                ]
            }
        )


@pytest.mark.parametrize("family", FAMILIES)
def test_every_family_has_at_least_two_sites(family):
    sites = [s for s in load_sites() if "*" in s.families or family in s.families]
    assert len(sites) >= 2


# --- openings_for -----------------------------------------------------------------------


async def test_data_scientists_get_a_linkedin_search_for_their_first_reported_title(
    db_with_fixture,
):
    result = await openings_for("15-2051.00", "Computing and maths", db_with_fixture)
    # the fixture's first Sample of Reported Titles entry for Data Scientists
    assert "Data" in result.titles[0] and "Scientist" in result.titles[0]
    assert len(result.titles) == 3
    linkedin = next(s for s in result.sites if s.name == "LinkedIn Jobs")
    assert linkedin.search_url is not None
    assert linkedin.search_url.endswith("keywords=" + quote(result.titles[0], safe=""))
    assert "Data%20" in linkedin.search_url


async def test_a_site_without_a_template_has_no_search_url(db_with_fixture):
    result = await openings_for("15-2051.00", "Computing and maths", db_with_fixture)
    without = [s for s in result.sites if s.search_url is None]
    assert without  # most sites have no stable search URL, so they link home only
    assert all(s.url for s in without)


async def test_sites_are_the_family_plus_general_ordered_international_remote_regional(
    db_with_fixture,
):
    result = await openings_for("15-2051.00", "Computing and maths", db_with_fixture)
    general = {s.name for s in load_sites() if s.general}
    specific = [s for s in result.sites if s.name not in general]
    ranks = [SCOPE_ORDER[s.scope] for s in specific]
    assert ranks == sorted(ranks)
    names = {s.name for s in result.sites}
    expected = {
        s.name for s in load_sites() if "*" in s.families or "Computing and maths" in s.families
    }
    assert names == expected
    # a design-only site is not offered for a computing career
    assert "Dribbble Jobs" not in names


async def test_a_career_with_no_reported_titles_still_lists_sites(db_with_fixture):
    from sqlalchemy import delete

    from app.models.onet import OnetTitle

    await db_with_fixture.execute(delete(OnetTitle).where(OnetTitle.code == "15-2051.00"))
    result = await openings_for("15-2051.00", "Computing and maths", db_with_fixture)
    assert result.titles == []
    assert result.sites
    assert all(s.search_url is None for s in result.sites)


def test_the_big_general_boards_are_flagged():
    flagged = {s.name for s in load_sites() if s.general}
    assert flagged == {"LinkedIn Jobs", "Indeed"}


async def test_general_boards_come_last_after_the_non_general_sites_by_scope(db_with_fixture):
    result = await openings_for("15-2051.00", "Computing and maths", db_with_fixture)
    names = [s.name for s in result.sites]
    general = [s.name for s in load_sites() if s.general]
    assert names[-len(general) :] == general  # file order within the general group
    head = [s for s in result.sites if s.name not in general]
    assert [s.scope for s in head] == sorted((s.scope for s in head), key=SCOPE_ORDER.get)
    assert [s.scope for s in head][0] == "remote"  # Himalayas leads for computing


# --- the endpoint -----------------------------------------------------------------------


async def test_openings_endpoint_returns_titles_and_sites(client: AsyncClient, db_with_fixture):
    resp = await client.get("/api/careers/15-2051.00/openings")
    assert resp.status_code == 200
    body = resp.json()
    assert set(body) == {"titles", "sites"}
    assert body["titles"]
    assert set(body["sites"][0]) == {"name", "url", "search_url", "scope", "general"}
    again = await client.get("/api/careers/15-2051.00/openings")
    assert again.json() == body


async def test_openings_endpoint_unknown_code_is_404(client: AsyncClient, db_with_fixture):
    resp = await client.get("/api/careers/00-0000.00/openings")
    assert resp.status_code == 404
    assert resp.json()["error"]["code"] == "NOT_FOUND"


# --- the link checker -------------------------------------------------------------------


def _client(handler):
    return httpx.Client(transport=httpx.MockTransport(handler), follow_redirects=True)


def _write_sites(tmp_path, *urls):
    path = tmp_path / "sites.yaml"
    sites = [
        {
            "name": f"Site {i}",
            "url": url,
            "scope": "international",
            "families": ["*"],
            "checked": "2026-12-07",
        }
        for i, url in enumerate(urls)
    ]
    path.write_text(yaml.safe_dump({"sites": sites}), encoding="utf-8")
    return path


def test_check_script_exits_1_on_a_404(tmp_path, capsys):
    script = _load_script()
    path = _write_sites(tmp_path, "https://gone.example/")
    code = script.main([str(path)], client=_client(lambda r: httpx.Response(404)))
    assert code == 1
    assert "FAIL" in capsys.readouterr().out


def test_check_script_exits_0_with_a_warning_on_a_403(tmp_path, capsys):
    script = _load_script()
    path = _write_sites(tmp_path, "https://blocks-bots.example/")
    code = script.main([str(path)], client=_client(lambda r: httpx.Response(403)))
    out = capsys.readouterr().out
    assert code == 0
    assert "WARN" in out and "FAIL" not in out


def test_check_script_falls_back_to_get_when_head_is_not_allowed(tmp_path):
    script = _load_script()
    path = _write_sites(tmp_path, "https://head-refused.example/")
    seen = []

    def handler(request):
        seen.append(request.method)
        return httpx.Response(405 if request.method == "HEAD" else 200)

    assert script.main([str(path)], client=_client(handler)) == 0
    assert seen == ["HEAD", "GET"]


def test_check_script_falls_back_to_get_when_head_raises(tmp_path, capsys):
    script = _load_script()
    path = _write_sites(tmp_path, "https://resets-head.example/")
    seen = []

    def handler(request):
        seen.append(request.method)
        if request.method == "HEAD":
            raise httpx.ReadTimeout("head hung", request=request)
        return httpx.Response(200)

    assert script.main([str(path)], client=_client(handler)) == 0
    assert seen == ["HEAD", "GET"]
    assert "OK" in capsys.readouterr().out


@pytest.mark.parametrize("status", [410, 500, 503])
def test_check_script_fails_on_410_and_5xx(tmp_path, status):
    script = _load_script()
    path = _write_sites(tmp_path, "https://broken.example/")
    assert script.main([str(path)], client=_client(lambda r: httpx.Response(status))) == 1


@pytest.mark.parametrize("status", [401, 429, 999])
def test_check_script_only_warns_on_401_429_999(tmp_path, status):
    script = _load_script()
    path = _write_sites(tmp_path, "https://careful.example/")
    assert script.main([str(path)], client=_client(lambda r: httpx.Response(status))) == 0


def test_check_script_fails_on_a_connection_error_and_a_timeout(tmp_path):
    script = _load_script()
    path = _write_sites(tmp_path, "https://nowhere.example/")

    def refuse(request):
        raise httpx.ConnectError("no route", request=request)

    def slow(request):
        raise httpx.ReadTimeout("too slow", request=request)

    assert script.main([str(path)], client=_client(refuse)) == 1
    assert script.main([str(path)], client=_client(slow)) == 1


def test_check_script_sends_a_generic_user_agent_and_a_10_second_timeout(tmp_path):
    script = _load_script()
    assert script.TIMEOUT_SECONDS == 10
    assert script.USER_AGENT.startswith("Mozilla/5.0")
    assert "@" not in script.USER_AGENT
    path = _write_sites(tmp_path, "https://ok.example/")
    agents = []

    def handler(request):
        agents.append(request.headers["user-agent"])
        return httpx.Response(200)

    assert script.main([str(path)], client=_client(handler)) == 0
    assert agents == [script.USER_AGENT]


async def test_each_opening_site_says_whether_it_is_a_general_board(db_with_fixture):
    result = await openings_for("15-2051.00", "Computing and maths", db_with_fixture)
    general = {s.name for s in load_sites() if s.general}
    assert {s.name for s in result.sites if s.general} == general == {"LinkedIn Jobs", "Indeed"}
    assert all(s.general is (s.name in general) for s in result.sites)
