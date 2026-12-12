"""하루 한 번 흐름: 읽기 → 파싱 → 최저가 → 기록 → 알림 → 추이 보고서.

실행: `python -m watch.run [--dry-run] [--text-file PATH] [--date YYYY-MM-DD]`
"""

import argparse
import datetime
import json
import sys
from pathlib import Path

from watch.alerts import (
    KIND_LABELS,
    due_alerts,
    format_message,
    load_settings,
    mark_sent,
)
from watch.danawa import Listing, parse_category_text
from watch.ego import DANAWA_URL, read_page
from watch.match import load_rules
from watch.notify import load_mail_env, mac_notify, send_mail
from watch.paths import private_dir
from watch.report import write_trend_html
from watch.select import dropped_offers, lowest_by_product
from watch.store import PriceStore

RULES_PATH = Path(__file__).with_name("match_rules.json")
DATA_DIR = Path(__file__).resolve().parents[1] / "data"
# 이상 가격 기준: 제품 KRW 정가 최솟값 × FLOOR_RATIO 보다 낮으면 버린다
FLOOR_RATIO = 0.5
KINDS: tuple[str, ...] = ("official", "overseas", "unlabeled")
FAIL_TITLE = "가격 읽기 실패"


def load_floors(products_path: Path) -> dict[str, int]:
    """products.json 에서 제품별 최저 허용가(KRW 정가 최솟값 × FLOOR_RATIO)를 만든다.

    Args:
        products_path: products.json 경로.

    Returns:
        제품 id → 허용가(원). KRW 정가가 없는 제품은 없다. 파일이 없으면 빈 dict.
    """
    if not products_path.exists():
        return {}
    rows = json.loads(products_path.read_text(encoding="utf-8"))
    floors: dict[str, int] = {}
    for row in rows:
        krw = [
            int(price["list_price"])
            for price in row.get("prices", [])
            if price.get("currency") == "KRW" and price.get("list_price") is not None
        ]
        if krw:
            floors[str(row["id"])] = int(min(krw) * FLOOR_RATIO)
    return floors


def _load_sent(path: Path) -> dict[str, int]:
    """alerts_sent.json 을 읽는다. 없으면 빈 dict."""
    if not path.exists():
        return {}
    data = json.loads(path.read_text(encoding="utf-8"))
    return {str(key): int(value) for key, value in data.items()}


def _parse_file(path: Path) -> list[Listing]:
    """파일을 읽어 상품 블록을 뽑는다. 없으면 빈 목록."""
    if not path.exists():
        return []
    return parse_category_text(path.read_text(encoding="utf-8"))


def _read_listings(text_file: str | None, folder: Path, date: str) -> list[Listing]:
    """상품 블록을 얻는다. 시험 파일 > 오늘 raw 캐시 > 브라우저 순.

    raw 캐시가 비었거나 블록이 0개면 지우고 브라우저로 한 번 다시 읽는다.
    그래도 0개면 raw 를 지워 다음 실행이 다시 읽게 하고 빈 목록을 돌려준다.

    Args:
        text_file: --text-file 값.
        folder: 개인 폴더.
        date: 날짜.

    Returns:
        상품 블록 목록(실패하면 빈 목록).
    """
    if text_file is not None:
        return _parse_file(Path(text_file).expanduser())
    raw = folder / "raw" / f"danawa_{date}_p1.txt"
    if raw.exists():
        listings = _parse_file(raw)
        if listings:
            return listings
        raw.unlink()
    if not read_page(DANAWA_URL, raw):
        return []
    listings = _parse_file(raw)
    if not listings:
        raw.unlink(missing_ok=True)
    return listings


def _settings_fail(message: str) -> int:
    """알림 설정 오류를 한 줄로 알리고 종료 코드 1 을 돌려준다(traceback 없음)."""
    mac_notify("가격 알림 설정 오류", message)
    print(message, file=sys.stderr)
    return 1


def _fail(message: str) -> int:
    """실패를 알리고 종료 코드 1 을 돌려준다. 어제 값은 그대로 둔다."""
    mac_notify(FAIL_TITLE, message)
    print(message, file=sys.stderr)
    return 1


def main(argv: list[str] | None = None) -> int:
    """하루 흐름을 실행한다.

    Args:
        argv: 명령행 인자(없으면 sys.argv).

    Returns:
        종료 코드(0 정상, 1 읽기 실패).
    """
    parser = argparse.ArgumentParser(description="다나와 AI 스마트안경 가격 지켜보기")
    parser.add_argument("--dry-run", action="store_true", help="알림을 보내지 않는다")
    parser.add_argument("--text-file", default=None, help="브라우저 대신 이 화면 글을 쓴다")
    parser.add_argument("--date", default=None, help="날짜 YYYY-MM-DD (기본 오늘)")
    parser.add_argument(
        "--data", default=None, help="products.json 이 있는 폴더 (기본 저장소 data)"
    )
    args = parser.parse_args(argv)
    dry_run: bool = bool(args.dry_run)
    date: str = args.date or datetime.date.today().isoformat()

    folder = private_dir()
    folder.mkdir(parents=True, exist_ok=True)
    try:
        settings = load_settings(folder / "alerts.json")
    except ValueError as error:
        return _settings_fail(str(error))
    listings = _read_listings(args.text_file, folder, date)
    if not listings:
        return _fail(f"{date} 화면에서 상품 블록을 찾지 못했습니다(화면이 바뀌었을 수 있음)")

    rules = load_rules(RULES_PATH)
    data_dir = Path(args.data).expanduser() if args.data else DATA_DIR
    floors = load_floors(data_dir / "products.json")
    lowest = lowest_by_product(listings, rules, floors)
    dropped = dropped_offers(listings, rules, floors)
    store = PriceStore(folder / "prices.jsonl")
    store.save(date, lowest)

    sent_path = folder / "alerts_sent.json"
    sent = _load_sent(sent_path)
    due = due_alerts(lowest, settings, sent)
    if due and not dry_run:
        title, body = format_message(due)
        sent_mac = mac_notify(title, body)
        sent_mail = send_mail(title, body, load_mail_env(folder / "mail.env"))
        if sent_mac or sent_mail:
            sent_path.write_text(
                json.dumps(mark_sent(sent, due), ensure_ascii=False, indent=2), encoding="utf-8"
            )

    histories = {
        product_id: {kind: store.history(product_id, kind) for kind in KINDS}
        for product_id in store.product_ids()
    }
    write_trend_html(histories, folder / "price_trend.html")

    for item in dropped:
        print(f"이상 가격 제외: {item.name} · {item.price:,}원 ({item.product_id} {item.kind})")
    print(f"{date} 파싱 {len(listings)}개 · 대응 제품 {len(lowest)}개 · 알림 대상 {len(due)}건")
    for rule in rules:
        picks = lowest.get(rule.product_id)
        if not picks:
            continue
        parts = [
            f"{KIND_LABELS[kind]} {picks[kind].price:,}원 ({picks[kind].malls}몰)"
            for kind in KINDS
            if kind in picks
        ]
        print(f"  {rule.product_id}: " + " / ".join(parts))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
