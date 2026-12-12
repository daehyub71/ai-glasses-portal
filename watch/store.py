"""개인 폴더의 가격 기록(prices.jsonl)을 읽고 쓴다."""

import json
import os
from pathlib import Path
from typing import Any

from watch.select import Pick


class PriceStore:
    """가격 기록 파일 하나를 다룬다.

    Args:
        path: prices.jsonl 경로(개인 폴더 안).
    """

    def __init__(self, path: Path) -> None:
        """저장소 경로를 기억한다."""
        self._path = path

    def _read(self) -> list[dict[str, Any]]:
        """기록 전체를 읽는다. 파일이 없으면 빈 목록."""
        if not self._path.exists():
            return []
        records: list[dict[str, Any]] = []
        for line in self._path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                records.append(json.loads(line))
        return records

    def save(self, date: str, lowest: dict[str, dict[str, Pick]]) -> None:
        """하루치 최저가를 저장한다. 같은 날짜의 기존 줄은 전부 지우고 이번 결과만 쓴다.

        Args:
            date: 날짜(YYYY-MM-DD).
            lowest: lowest_by_product 결과.
        """
        new = [
            {
                "date": date,
                "product_id": product_id,
                "kind": kind,
                "price": pick.price,
                "name": pick.name,
                "option": pick.option,
                "malls": pick.malls,
            }
            for product_id, kinds in lowest.items()
            for kind, pick in kinds.items()
        ]
        kept = [rec for rec in self._read() if rec["date"] != date]
        self._path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self._path.with_suffix(".jsonl.tmp")
        body = "".join(json.dumps(rec, ensure_ascii=False) + "\n" for rec in kept + new)
        tmp.write_text(body, encoding="utf-8")
        os.replace(tmp, self._path)

    def history(self, product_id: str, kind: str) -> list[tuple[str, int]]:
        """제품 · kind 의 날짜별 가격을 날짜순으로 돌려준다.

        Args:
            product_id: 제품 id.
            kind: official · overseas · unlabeled.

        Returns:
            (날짜, 가격) 목록.
        """
        points = [
            (str(rec["date"]), int(rec["price"]))
            for rec in self._read()
            if rec["product_id"] == product_id and rec["kind"] == kind
        ]
        return sorted(points)

    def product_ids(self) -> list[str]:
        """기록에 있는 제품 id 를 정렬해서 준다."""
        return sorted({str(rec["product_id"]) for rec in self._read()})
