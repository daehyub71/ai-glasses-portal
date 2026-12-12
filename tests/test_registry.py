"""pipeline.registry (sources/<id>/source.json 읽기) 단위 테스트."""

import json
import pathlib

import pytest

from pipeline.registry import load_sources


def _write_source(root: pathlib.Path, folder: str, data: dict[str, object]) -> None:
    """테스트용 source.json 을 만든다."""
    path = root / "sources" / folder
    path.mkdir(parents=True, exist_ok=True)
    (path / "source.json").write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")


def _chain(chain: str = "fake-mart") -> dict[str, object]:
    """필수 칸을 모두 갖춘 공식 매장 찾기 체인 정의를 새로 만든다."""
    return {
        "id": chain,
        "name": "가짜마트",
        "kind": "official_chain",
        "products": ["ray-ban-meta"],
        "raw_file": "fake-mart_stores",
        "basis_url": "https://example.com/a",
        "basis_note": "테스트",
        "locator_url": "https://example.com/stores",
    }


def _official(chain: str = "kyobo") -> dict[str, object]:
    """공식 매장 목록 정의(official_list)를 만든다."""
    return {
        "id": chain,
        "name": "교보문고",
        "kind": "official_list",
        "products": ["even-g2"],
        "basis_url": "https://example.com/a",
        "basis_note": "테스트",
    }


def test_registry_loads_official_chain_source(tmp_path: pathlib.Path) -> None:
    _write_source(tmp_path, "fake-mart", _chain())
    (source,) = load_sources(tmp_path)
    assert source.kind == "official_chain"
    assert source.raw_file == "fake-mart_stores"
    assert source.locator_url == "https://example.com/stores"
    assert source.products == ("ray-ban-meta",)


def test_registry_official_chain_requires_raw_file_and_locator(tmp_path: pathlib.Path) -> None:
    for key in ("raw_file", "locator_url"):
        data = _chain()
        del data[key]
        _write_source(tmp_path, "fake-mart", data)
        with pytest.raises(ValueError, match=key):
            load_sources(tmp_path)


def test_registry_missing_required_key_raises(tmp_path: pathlib.Path) -> None:
    data = _chain()
    del data["basis_url"]
    _write_source(tmp_path, "fake-mart", data)
    with pytest.raises(ValueError, match="basis_url"):
        load_sources(tmp_path)


def test_registry_id_must_match_folder_name(tmp_path: pathlib.Path) -> None:
    data = _chain(chain="other")
    _write_source(tmp_path, "fake-mart", data)
    with pytest.raises(ValueError, match="폴더"):
        load_sources(tmp_path)


def test_registry_accepts_official_list_without_chain_keys(tmp_path: pathlib.Path) -> None:
    _write_source(tmp_path, "kyobo", _official())
    (source,) = load_sources(tmp_path)
    assert source.kind == "official_list"
    assert source.raw_file == ""
    assert source.locator_url == ""


def test_registry_unknown_kind_raises(tmp_path: pathlib.Path) -> None:
    data = _official()
    data["kind"] = "naver_local"
    _write_source(tmp_path, "kyobo", data)
    with pytest.raises(ValueError, match="kind"):
        load_sources(tmp_path)


def test_registry_loads_repository_sources() -> None:
    root = pathlib.Path(__file__).resolve().parents[1]
    sources = {s.id: s for s in load_sources(root)}
    assert sources["lotte-himart"].kind == "official_chain"
    assert sources["gentle-monster"].kind == "official_chain"
    assert sources["gentle-monster"].status == "trial_confirmed"
    assert sources["samsung-store"].kind == "official_list"
    assert sources["papyrus"].kind == "official_list"
    assert sources["electro-mart"].kind == "official_list"


def test_registry_chain_status_is_optional(tmp_path: pathlib.Path) -> None:
    _write_source(tmp_path, "fake-mart", _chain())
    (source,) = load_sources(tmp_path)
    assert source.status == ""


def test_registry_chain_accepts_list_status(tmp_path: pathlib.Path) -> None:
    data = _chain()
    data["status"] = "trial_confirmed"
    _write_source(tmp_path, "fake-mart", data)
    (source,) = load_sources(tmp_path)
    assert source.status == "trial_confirmed"


def test_registry_chain_status_unknown_value_raises(tmp_path: pathlib.Path) -> None:
    data = _chain()
    data["status"] = "checking"
    _write_source(tmp_path, "fake-mart", data)
    with pytest.raises(ValueError, match="status"):
        load_sources(tmp_path)
