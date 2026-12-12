"""watch.store (개인 폴더 가격 기록) 단위 테스트."""

import json
from pathlib import Path

from watch.select import Pick
from watch.store import PriceStore


def _pick(price: int, name: str = "알파 A", malls: int = 1) -> Pick:
    """테스트용 Pick 을 만든다."""
    return Pick(price=price, name=name, option="", malls=malls)


def test_store_appends_records(tmp_path: Path) -> None:
    """저장하면 prices.jsonl 에 한 줄씩 덧붙는다."""
    store = PriceStore(tmp_path / "prices.jsonl")
    store.save("2026-12-10", {"p1": {"official": _pick(500)}})
    store.save("2026-12-11", {"p1": {"official": _pick(450)}})
    lines = (tmp_path / "prices.jsonl").read_text(encoding="utf-8").splitlines()
    assert len(lines) == 2
    record = json.loads(lines[1])
    assert record == {
        "date": "2026-12-11",
        "product_id": "p1",
        "kind": "official",
        "price": 450,
        "name": "알파 A",
        "option": "",
        "malls": 1,
    }


def test_store_overwrites_same_date_product_kind(tmp_path: Path) -> None:
    """같은 date · product · kind 는 덮어쓴다."""
    store = PriceStore(tmp_path / "prices.jsonl")
    store.save("2026-12-11", {"p1": {"official": _pick(500)}})
    store.save("2026-12-11", {"p1": {"official": _pick(400)}, "p2": {"overseas": _pick(90)}})
    lines = (tmp_path / "prices.jsonl").read_text(encoding="utf-8").splitlines()
    assert len(lines) == 2
    assert store.history("p1", "official") == [("2026-12-11", 400)]


def test_store_history_sorted_by_date(tmp_path: Path) -> None:
    """history 는 날짜순 (날짜, 가격) 목록이다."""
    store = PriceStore(tmp_path / "prices.jsonl")
    store.save("2026-12-12", {"p1": {"official": _pick(300)}})
    store.save("2026-12-10", {"p1": {"official": _pick(500)}})
    assert store.history("p1", "official") == [("2026-12-10", 500), ("2026-12-12", 300)]
    assert store.history("p1", "overseas") == []


def test_store_product_ids(tmp_path: Path) -> None:
    """저장된 제품 id 목록을 정렬해서 준다."""
    store = PriceStore(tmp_path / "prices.jsonl")
    assert store.product_ids() == []
    store.save("2026-12-11", {"b": {"official": _pick(1)}, "a": {"official": _pick(2)}})
    assert store.product_ids() == ["a", "b"]


def test_store_save_replaces_whole_day(tmp_path: Path) -> None:
    """같은 날짜로 다시 저장하면 그날 기존 줄을 전부 지우고 이번 결과만 남긴다."""
    store = PriceStore(tmp_path / "prices.jsonl")
    store.save("2026-12-11", {"p1": {"official": _pick(12340)}})
    store.save("2026-12-11", {"p2": {"overseas": _pick(90)}})
    assert store.history("p1", "official") == []
    assert store.history("p2", "overseas") == [("2026-12-11", 90)]


def test_store_save_keeps_other_dates(tmp_path: Path) -> None:
    """다시 저장해도 다른 날짜 줄은 남는다."""
    store = PriceStore(tmp_path / "prices.jsonl")
    store.save("2026-12-10", {"p1": {"official": _pick(500)}})
    store.save("2026-12-11", {"p1": {"official": _pick(12340)}})
    store.save("2026-12-11", {})
    assert store.history("p1", "official") == [("2026-12-10", 500)]
