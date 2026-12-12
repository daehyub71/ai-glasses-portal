"""watch.run (하루 한 번 흐름) 단위 테스트 — 브라우저 · 알림은 monkeypatch."""

import json
from pathlib import Path
from typing import Any

import pytest

from watch import run

FIXTURE = Path(__file__).parent / "fixtures" / "watch" / "danawa_sample.txt"
DATE = "2026-12-11"


@pytest.fixture
def private_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """개인 폴더를 tmp_path 로 돌리고, 기본 데이터 폴더도 빈 products.json 으로 바꾼다."""
    folder = tmp_path / "private"
    folder.mkdir()
    monkeypatch.setenv("AGP_PRIVATE_DIR", str(folder))
    data = tmp_path / "data"
    data.mkdir()
    (data / "products.json").write_text("[]", encoding="utf-8")
    monkeypatch.setattr(run, "DATA_DIR", data)
    return folder


@pytest.fixture
def calls(monkeypatch: pytest.MonkeyPatch) -> dict[str, list[Any]]:
    """mac_notify · send_mail · read_page 호출을 모은다."""
    record: dict[str, list[Any]] = {"mac": [], "mail": [], "read": []}

    def fake_mac(title: str, text: str) -> bool:
        record["mac"].append((title, text))
        return True

    def fake_mail(subject: str, body: str, env: dict[str, str]) -> bool:
        record["mail"].append((subject, body))
        return True

    def fake_read(url: str, out: Path, timeout: int = 120) -> bool:
        record["read"].append(url)
        return False

    monkeypatch.setattr(run, "mac_notify", fake_mac)
    monkeypatch.setattr(run, "send_mail", fake_mail)
    monkeypatch.setattr(run, "read_page", fake_read)
    return record


def test_run_text_file_dry_run_writes_store_and_report(
    private_dir: Path, calls: dict[str, list[Any]], capsys: pytest.CaptureFixture[str]
) -> None:
    """시험 파일 + dry-run 이면 저장 · 보고서는 되고 알림은 안 간다."""
    code = run.main(["--dry-run", "--text-file", str(FIXTURE), "--date", DATE])
    assert code == 0
    assert (private_dir / "prices.jsonl").exists()
    assert (private_dir / "price_trend.html").exists()
    assert calls["mac"] == [] and calls["mail"] == []
    assert calls["read"] == []
    out = capsys.readouterr().out
    assert "파싱 3" in out


def test_run_no_alerts_file_is_quiet(private_dir: Path, calls: dict[str, list[Any]]) -> None:
    """alerts.json 이 없으면 알림 없이 끝난다."""
    code = run.main(["--text-file", str(FIXTURE), "--date", DATE])
    assert code == 0
    assert calls["mac"] == [] and calls["mail"] == []


def test_run_sends_alert_and_records_sent(private_dir: Path, calls: dict[str, list[Any]]) -> None:
    """목표가 이하이면 알림을 보내고 alerts_sent.json 에 기록한다."""
    (private_dir / "alerts.json").write_text(
        json.dumps([{"product_id": "even-g2", "kind": "official", "target_price": 600000}]),
        encoding="utf-8",
    )
    code = run.main(["--text-file", str(FIXTURE), "--date", DATE])
    assert code == 0
    assert len(calls["mac"]) == 1
    assert len(calls["mail"]) == 1
    sent = json.loads((private_dir / "alerts_sent.json").read_text(encoding="utf-8"))
    assert sent == {"even-g2|official": 523700}


def test_run_dry_run_sends_nothing_even_when_due(
    private_dir: Path, calls: dict[str, list[Any]]
) -> None:
    """dry-run 에서는 목표가에 걸려도 알림과 sent 기록을 하지 않는다."""
    (private_dir / "alerts.json").write_text(
        json.dumps([{"product_id": "even-g2", "kind": "official", "target_price": 600000}]),
        encoding="utf-8",
    )
    code = run.main(["--dry-run", "--text-file", str(FIXTURE), "--date", DATE])
    assert code == 0
    assert calls["mac"] == [] and calls["mail"] == []
    assert not (private_dir / "alerts_sent.json").exists()


def test_run_uses_raw_cache_without_browser(private_dir: Path, calls: dict[str, list[Any]]) -> None:
    """오늘 raw 파일이 있으면 브라우저를 열지 않는다."""
    raw_dir = private_dir / "raw"
    raw_dir.mkdir()
    (raw_dir / f"danawa_{DATE}_p1.txt").write_text(FIXTURE.read_text(encoding="utf-8"))
    code = run.main(["--dry-run", "--date", DATE])
    assert code == 0
    assert calls["read"] == []


def test_run_browser_failure_notifies_and_exits_one(
    private_dir: Path, calls: dict[str, list[Any]]
) -> None:
    """브라우저 읽기가 실패하면 알림을 보내고 종료 코드 1 이다."""
    code = run.main(["--date", DATE])
    assert code == 1
    assert len(calls["read"]) == 1
    assert calls["mac"][0][0] == "가격 읽기 실패"
    assert not (private_dir / "prices.jsonl").exists()


def test_run_zero_parsed_is_failure(
    private_dir: Path, calls: dict[str, list[Any]], tmp_path: Path
) -> None:
    """파싱 결과가 0개면 실패로 처리한다."""
    bad = tmp_path / "bad.txt"
    bad.write_text("화면이 바뀌었습니다\n", encoding="utf-8")
    code = run.main(["--text-file", str(bad), "--date", DATE])
    assert code == 1
    assert calls["mac"][0][0] == "가격 읽기 실패"


def _write_products(path: Path, rows: list[dict[str, Any]]) -> None:
    """테스트용 products.json 을 쓴다."""
    path.write_text(json.dumps(rows, ensure_ascii=False), encoding="utf-8")


def test_load_floors_half_of_min_krw_list_price(tmp_path: Path) -> None:
    """제품별 KRW 정가 최솟값 × 0.5 가 floor 이고, KRW 가 없으면 floor 가 없다."""
    products = tmp_path / "products.json"
    _write_products(
        products,
        [
            {
                "id": "alpha",
                "prices": [
                    {"currency": "KRW", "list_price": 400000},
                    {"currency": "KRW", "list_price": 300000},
                    {"currency": "USD", "list_price": 10},
                ],
            },
            {"id": "usd-only", "prices": [{"currency": "USD", "list_price": 199}]},
        ],
    )
    assert run.load_floors(products) == {"alpha": 150000}


def test_run_drops_outlier_prints_and_clears_same_day(
    private_dir: Path,
    calls: dict[str, list[Any]],
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """이상 값은 저장 · 알림에서 빠지고 한 줄 남는다. 같은 날 정상 값 줄은 지운다."""
    data = tmp_path / "data"
    _write_products(
        data / "products.json",
        [{"id": "meta-glasses", "prices": [{"currency": "KRW", "list_price": 400000}]}],
    )
    normal = tmp_path / "normal.txt"
    normal.write_text("1메타 어드밴처러 클래식 블랙\n정품\n520,000\n원\n3몰\n", encoding="utf-8")
    outlier = tmp_path / "outlier.txt"
    outlier.write_text("1메타 노바 가상 안경 그린\n정품\n12,340\n원\n5몰\n", encoding="utf-8")
    args = ["--dry-run", "--date", DATE, "--data", str(data)]
    assert run.main([*args, "--text-file", str(normal)]) == 0
    assert run.PriceStore(private_dir / "prices.jsonl").history("meta-glasses", "official") == [
        (DATE, 520000)
    ]
    capsys.readouterr()
    assert run.main([*args, "--text-file", str(outlier)]) == 0
    out = capsys.readouterr().out
    assert "이상 가격 제외" in out
    assert "12,340" in out
    assert run.PriceStore(private_dir / "prices.jsonl").history("meta-glasses", "official") == []


def test_run_data_arg_changes_floor_folder(
    private_dir: Path,
    calls: dict[str, list[Any]],
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """--data 로 준 폴더의 products.json 을 floor 계산에 쓴다(기본 폴더 무시)."""
    other = tmp_path / "other"
    other.mkdir()
    _write_products(
        other / "products.json",
        [{"id": "meta-glasses", "prices": [{"currency": "KRW", "list_price": 2000000}]}],
    )
    text = tmp_path / "t.txt"
    text.write_text("1메타 어드밴처러 클래식 블랙\n정품\n520,000\n원\n3몰\n", encoding="utf-8")
    args = ["--dry-run", "--text-file", str(text), "--date", DATE, "--data", str(other)]
    assert run.main(args) == 0
    assert "이상 가격 제외" in capsys.readouterr().out


def test_run_empty_raw_is_deleted_and_reread(
    private_dir: Path, calls: dict[str, list[Any]]
) -> None:
    """raw 파일이 비었거나 파싱 0개면 지우고 브라우저로 한 번 다시 읽는다."""
    raw_dir = private_dir / "raw"
    raw_dir.mkdir()
    raw = raw_dir / f"danawa_{DATE}_p1.txt"
    raw.write_text("화면이 바뀌었습니다\n", encoding="utf-8")
    code = run.main(["--date", DATE])
    assert code == 1
    assert len(calls["read"]) == 1
    assert not raw.exists()


def test_run_bad_alerts_file_exits_one_with_one_line(
    private_dir: Path,
    calls: dict[str, list[Any]],
    capsys: pytest.CaptureFixture[str],
) -> None:
    """알림 설정이 잘못되면 한 줄 오류 · 맥 알림 · 종료 코드 1 이고 traceback 은 없다."""
    bad = '[{"product_id": "x", "kind": "any"}]'
    (private_dir / "alerts.json").write_text(bad, encoding="utf-8")
    code = run.main(["--dry-run", "--text-file", str(FIXTURE), "--date", DATE])
    assert code == 1
    err = capsys.readouterr().err
    assert "alerts.json 1번째 줄" in err
    assert "Traceback" not in err
    assert calls["mac"][0][0] == "가격 알림 설정 오류"
