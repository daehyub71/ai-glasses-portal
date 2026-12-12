"""pipeline.summarize — 요약 프롬프트 · 응답 읽기 · 검사 · 백엔드 순서."""

from pipeline.summarize import build_prompt, check_summary, parse_reply, summarize

ITEMS = [
    {
        "id": "news-aaaaaaaaaa",
        "title": "레이밴 메타 AI 안경 2종 출시",
        "description": "가격 299달러부터",
    },
    {"id": "news-bbbbbbbbbb", "title": "이븐 G2 국내 판매", "description": "Even Realities 신제품"},
]
KNOWN = {"레이밴", "메타", "이븐", "로키드", "even", "meta", "rokid"}


def test_build_prompt_numbers_items_and_states_rules() -> None:
    prompt = build_prompt(ITEMS)
    assert "1." in prompt and "2." in prompt
    assert "레이밴 메타 AI 안경 2종 출시" in prompt
    assert "JSON 배열" in prompt
    assert "90자" in prompt


def test_parse_reply_reads_fenced_json_with_prose() -> None:
    text = '요약입니다.\n```json\n[{"n":1,"summary":"가"},{"n":2,"summary":"나"}]\n```'
    assert parse_reply(text, 2) == {1: "가", 2: "나"}


def test_parse_reply_returns_empty_on_garbage() -> None:
    assert parse_reply("모르겠습니다", 2) == {}
    assert parse_reply("[not json]", 2) == {}


def test_parse_reply_ignores_out_of_range_numbers() -> None:
    assert parse_reply('[{"n":9,"summary":"x"}]', 2) == {}


def test_check_summary_passes_grounded_text() -> None:
    reasons = check_summary(
        "레이밴 메타 AI 안경, 299달러부터", ITEMS[0]["title"], ITEMS[0]["description"], KNOWN
    )
    assert reasons == []


def test_check_summary_rejects_long_or_multiline_or_tags() -> None:
    assert check_summary("가" * 91, "가", "", KNOWN)
    assert check_summary("첫 줄\n둘째 줄", "첫 줄", "", KNOWN)
    assert check_summary("<b>x</b>", "x", "", KNOWN)


def test_check_summary_rejects_numbers_not_in_source() -> None:
    reasons = check_summary("가격 399달러", "가격 299달러 발표", "", KNOWN)
    assert reasons


def test_check_summary_accepts_comma_formatted_number() -> None:
    assert check_summary("가격 1,200달러", "가격 1200달러 발표", "", KNOWN) == []


def test_check_summary_rejects_latin_word_not_in_source() -> None:
    assert check_summary("Gemini 기능 추가", "안경 기능 추가", "", KNOWN)
    assert check_summary("AI 안경 출시", "AI 안경 출시", "", KNOWN) == []


def test_check_summary_rejects_known_name_not_in_source() -> None:
    reasons = check_summary("로키드 신제품 발표", "안경 신제품 발표", "", KNOWN)
    assert reasons


def test_check_summary_rejects_banned_phrases() -> None:
    assert check_summary("이 안경을 사야 합니다", "이 안경 출시", "", KNOWN)
    assert check_summary("최고의 안경 출시", "안경 출시", "", KNOWN)


def test_summarize_falls_back_to_next_backend_on_error() -> None:
    def broken(prompt: str) -> str:
        raise RuntimeError("quota")

    def haiku(prompt: str) -> str:
        return (
            '[{"n":1,"summary":"레이밴 메타 AI 안경 출시"},{"n":2,"summary":"이븐 G2 국내 판매"}]'
        )

    log: list[str] = []
    result = summarize(ITEMS, [("gemini", broken), ("haiku", haiku)], known_names=KNOWN, log=log)
    assert result == {
        "news-aaaaaaaaaa": ("레이밴 메타 AI 안경 출시", "haiku"),
        "news-bbbbbbbbbb": ("이븐 G2 국내 판매", "haiku"),
    }
    assert any("gemini" in line for line in log)


def test_summarize_drops_items_failing_check_and_keeps_others() -> None:
    def gemini(prompt: str) -> str:
        return '[{"n":1,"summary":"399달러 신제품"},{"n":2,"summary":"이븐 G2 국내 판매"}]'

    log: list[str] = []
    result = summarize(ITEMS, [("gemini", gemini)], known_names=KNOWN, log=log)
    assert result == {"news-bbbbbbbbbb": ("이븐 G2 국내 판매", "gemini")}
    assert any("news-aaaaaaaaaa" in line for line in log)


def test_summarize_batches_by_twenty() -> None:
    many = [
        {"id": f"news-{i:010d}", "title": f"AI 안경 {i}번", "description": ""} for i in range(25)
    ]
    calls: list[int] = []

    def fake(prompt: str) -> str:
        calls.append(1)
        return "[]"

    summarize(many, [("gemini", fake)])
    assert len(calls) == 2
