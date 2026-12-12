"""제보 관리(pipeline.reports · scripts.reports_admin) 단위 테스트.

wrangler 는 실제로 부르지 않는다. 가짜 실행기로 명령 인자와 결과만 확인한다.
"""

import json
import pathlib
import subprocess

import pytest

from pipeline.reports import build_sql, to_store_candidate
from scripts.reports_admin import main, run_sql

TODAY = "2026-12-11"


def _report(**overrides: object) -> dict[str, object]:
    row: dict[str, object] = {
        "id": 7,
        "store_name": "  테스트 안경점  ",
        "address": "서울 강남구 테헤란로 152 3층",
        "product_ids": '["ray-ban-meta", "even-g2"]',
        "action": "tried",
        "visited_on": "2026-12-10",
        "memo": "",
        "status": "unverified",
        "created_at": "2026-12-10T10:00:00.000Z",
    }
    row.update(overrides)
    return row


class FakeRunner:
    """호출 인자를 남기고 미리 정한 출력을 돌려주는 가짜 실행기."""

    def __init__(self, stdout: str = "[]", returncode: int = 0) -> None:
        self.calls: list[tuple[list[str], pathlib.Path]] = []
        self.stdout = stdout
        self.returncode = returncode

    def __call__(self, args: list[str], cwd: pathlib.Path) -> subprocess.CompletedProcess[str]:
        self.calls.append((list(args), cwd))
        return subprocess.CompletedProcess(args, self.returncode, self.stdout, "")


def test_reports_build_sql_list_has_limit_and_no_input() -> None:
    sql = build_sql("list")
    assert "LIMIT 100" in sql
    assert "ip_hash" not in sql


def test_reports_build_sql_hide_and_confirm_set_status() -> None:
    assert build_sql("hide", 5) == "UPDATE reports SET status = 'hidden' WHERE id = 5"
    assert build_sql("confirm", 5) == (
        "UPDATE reports SET status = 'confirmed' WHERE id = 5 "
        "AND status IN ('unverified','pending')"
    )


@pytest.mark.parametrize("bad", [0, -1, "3", "1 OR 1=1", 1.5, True, None])
def test_reports_build_sql_rejects_bad_ids(bad: object) -> None:
    with pytest.raises(ValueError):
        build_sql("hide", bad)  # type: ignore[arg-type]


def test_reports_build_sql_rejects_unknown_action() -> None:
    with pytest.raises(ValueError):
        build_sql("drop", 1)


def test_reports_candidate_for_tried_maps_status_and_drops_geo() -> None:
    cand = to_store_candidate(_report(), TODAY)
    assert cand["chain"] == "report"
    assert cand["origin"] == "report_confirmed"
    assert cand["geo"] is None
    assert cand["name"] == "테스트 안경점"
    assert cand["sido"] == "서울특별시"
    assert cand["sgg"] == "강남구"
    assert cand["address_road"] == "서울특별시 강남구 테헤란로 152"
    assert str(cand["id"]).startswith("report-")
    products = cand["products"]
    assert isinstance(products, list)
    assert [p["product_id"] for p in products] == ["ray-ban-meta", "even-g2"]
    assert all(p["status"] == "trial_confirmed" for p in products)
    assert all(p["evidence_url"] is None for p in products)


def test_reports_candidate_for_bought_maps_purchase_status() -> None:
    cand = to_store_candidate(_report(action="bought", product_ids=["even-g2"]), TODAY)
    products = cand["products"]
    assert isinstance(products, list)
    assert products[0]["status"] == "purchase_confirmed"


def test_reports_candidate_accepts_list_product_ids_and_bundang() -> None:
    cand = to_store_candidate(
        _report(address="경기 성남시 분당구 판교역로 146번길 20", product_ids=["ray-ban-meta"]),
        TODAY,
    )
    assert cand["sido"] == "경기도"
    assert cand["sgg"] == "성남시 분당구"
    assert cand["address_road"] == "경기도 성남시 분당구 판교역로 146번길 20"


def test_reports_candidate_id_is_stable_for_same_address() -> None:
    a = to_store_candidate(_report(store_name="가"), TODAY)
    b = to_store_candidate(_report(store_name="나"), TODAY)
    assert a["id"] == b["id"]


def test_reports_candidate_displayed_and_gone_are_refused() -> None:
    with pytest.raises(ValueError):
        to_store_candidate(_report(action="displayed"), TODAY)
    with pytest.raises(ValueError):
        to_store_candidate(_report(action="gone"), TODAY)


def test_reports_candidate_refuses_non_metro_address() -> None:
    with pytest.raises(ValueError):
        to_store_candidate(_report(address="부산 해운대구 해변로 1"), TODAY)


def test_reports_candidate_refuses_address_without_building_number() -> None:
    with pytest.raises(ValueError):
        to_store_candidate(_report(address="서울 강남구 테헤란로"), TODAY)


def test_reports_run_sql_passes_list_args_and_web_cwd() -> None:
    runner = FakeRunner(stdout=json.dumps([{"results": [{"id": 1}], "success": True}]))
    rows = run_sql("SELECT 1", runner)
    assert rows == [{"id": 1}]
    args, cwd = runner.calls[0]
    assert isinstance(args, list)
    assert args[:3] == ["npx", "wrangler", "d1"]
    assert args[-2:] == ["--command", "SELECT 1"]
    assert cwd.name == "web"


def test_reports_run_sql_failure_raises() -> None:
    with pytest.raises(RuntimeError):
        run_sql("SELECT 1", FakeRunner(returncode=1))


def test_reports_cli_hide_runs_update_and_reports_done(
    capsys: pytest.CaptureFixture[str],
) -> None:
    runner = FakeRunner(stdout="[]")
    code = main(["hide", "9"], runner=runner, today=TODAY, cache_dir=pathlib.Path("/unused"))
    assert code == 0
    assert "UPDATE reports SET status = 'hidden' WHERE id = 9" in runner.calls[0][0]
    assert "hide 완료" in capsys.readouterr().out


def test_reports_cli_rejects_string_id_without_running(tmp_path: pathlib.Path) -> None:
    runner = FakeRunner()
    with pytest.raises(SystemExit):
        main(["hide", "1; DROP"], runner=runner, today=TODAY, cache_dir=tmp_path)
    assert runner.calls == []


def test_reports_cli_promote_writes_candidate_outside_repo(tmp_path: pathlib.Path) -> None:
    stdout = json.dumps([{"results": [_report()], "success": True}])
    runner = SequenceRunner([stdout, _changed(1)])
    code = main(["promote", "7"], runner=runner, today=TODAY, cache_dir=tmp_path)
    assert code == 0
    out = tmp_path / "promote_7.json"
    data = json.loads(out.read_text(encoding="utf-8"))
    assert data["geo"] is None
    # 실행 순서: 조회 → 확인 처리 (후보 검사가 먼저)
    sqls = [c[0][-1] for c in runner.calls]
    assert sqls[0].startswith("SELECT")
    assert sqls[1] == build_sql("promote", 7)
    assert "pin_lat = NULL" in sqls[1]


def test_reports_cli_promote_refused_candidate_does_not_confirm(tmp_path: pathlib.Path) -> None:
    stdout = json.dumps([{"results": [_report(action="gone")], "success": True}])
    runner = FakeRunner(stdout=stdout)
    code = main(["promote", "7"], runner=runner, today=TODAY, cache_dir=tmp_path)
    assert code == 1
    assert len(runner.calls) == 1
    assert not (tmp_path / "promote_7.json").exists()


class SequenceRunner:
    """호출마다 미리 정한 출력을 차례로 돌려주는 가짜 실행기."""

    def __init__(self, outputs: list[str]) -> None:
        self.outputs = outputs
        self.calls: list[tuple[list[str], pathlib.Path]] = []

    def __call__(self, args: list[str], cwd: pathlib.Path) -> subprocess.CompletedProcess[str]:
        self.calls.append((list(args), cwd))
        return subprocess.CompletedProcess(args, 0, self.outputs[len(self.calls) - 1], "")


def _changed(n: int) -> str:
    return json.dumps([{"results": [], "success": True, "meta": {"changes": n}}])


def test_reports_build_sql_confirm_only_from_unverified_or_pending() -> None:
    sql = build_sql("confirm", 5)
    assert sql == build_sql("confirm", 5)
    assert "hidden" not in sql


def test_reports_build_sql_promote_confirms_and_drops_pin() -> None:
    sql = build_sql("promote", 5)
    assert "status = 'confirmed'" in sql
    assert "pin_lat = NULL, pin_lng = NULL" in sql
    assert "AND status IN ('unverified','pending')" in sql


def test_reports_cli_promote_zero_changed_writes_nothing(
    tmp_path: pathlib.Path, capsys: pytest.CaptureFixture[str]
) -> None:
    get_out = json.dumps([{"results": [_report()], "success": True}])
    runner = SequenceRunner([get_out, _changed(0)])
    code = main(["promote", "7"], runner=runner, today=TODAY, cache_dir=tmp_path)
    assert code == 1
    assert not (tmp_path / "promote_7.json").exists()
    assert "실패" in capsys.readouterr().err


def test_reports_cli_confirm_zero_changed_exits_1(capsys: pytest.CaptureFixture[str]) -> None:
    runner = SequenceRunner([_changed(0)])
    code = main(["confirm", "3"], runner=runner, today=TODAY, cache_dir=pathlib.Path("/unused"))
    assert code == 1
    assert "확인 완료" not in capsys.readouterr().out


def test_reports_cli_promote_changed_one_writes_candidate(tmp_path: pathlib.Path) -> None:
    get_out = json.dumps([{"results": [_report()], "success": True}])
    runner = SequenceRunner([get_out, _changed(1)])
    code = main(["promote", "7"], runner=runner, today=TODAY, cache_dir=tmp_path)
    assert code == 0
    assert (tmp_path / "promote_7.json").exists()


def test_reports_candidate_strips_format_chars_from_name_and_address() -> None:
    row = _report(
        store_name="테\u200b스트\u202e 안경점",
        address="서울 강남구 테헤란로\u200b 152 3층",
    )
    candidate = to_store_candidate(row, TODAY)
    assert candidate["name"] == "테스트 안경점"
    assert candidate["address_road"] == "서울특별시 강남구 테헤란로 152"


def test_reports_candidate_turns_line_breaks_into_spaces() -> None:
    candidate = to_store_candidate(_report(store_name="테스트\n안경점"), TODAY)
    assert candidate["name"] == "테스트 안경점"
