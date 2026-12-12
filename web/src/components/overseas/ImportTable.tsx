// 직구 예상 비용 표 · 계산에 쓴 규칙 목록. 값은 자료에서 온 글자만 보인다(다시 계산하지 않는다).
import { Badge, Card } from "@/components/ui";
import type { ImportLine } from "@/lib/importView";
import type { ImportRule } from "@/lib/types";

export function ImportTable({ lines, rules }: { lines: readonly ImportLine[]; rules: readonly ImportRule[] }) {
  return (
    <div className="flex flex-col gap-6">
      <div className="flex flex-col gap-2">
        <p className="font-bold">예상 비용입니다. 실제 세액은 통관 때 정해집니다.</p>
        <p className="text-sm text-muted">
          관세율은 품목분류에 따라 달라집니다. 스마트 안경의 분류를 확인하지 못해 0% · 8% 두 경우를 모두 예상으로 보여 줍니다.
        </p>
      </div>

      <div className="overflow-x-auto rounded-[22px] bg-surface p-4 shadow-[0_6px_24px_rgba(8,20,45,0.08)]">
        <table className="w-full min-w-[760px] text-left text-[15px]">
          <thead>
            <tr className="border-b border-line text-muted">
              <th className="py-2 pr-3">제품 · 모델</th>
              <th className="py-2 pr-3">현지 가격</th>
              <th className="py-2 pr-3">적용 환율</th>
              <th className="py-2 pr-3">경우</th>
              <th className="py-2 pr-3">관세</th>
              <th className="py-2 pr-3">부가세</th>
              <th className="py-2 pr-3">예상 합계</th>
            </tr>
          </thead>
          <tbody>
            {lines.map((line) => (
              <tr key={line.key} className="border-b border-line align-top">
                <td className="py-3 pr-3">
                  <div className="font-bold">{line.productName}</div>
                  <div className="text-sm text-muted">{line.model}</div>
                </td>
                <td className="py-3 pr-3">{line.localPrice}</td>
                <td className="py-3 pr-3">{line.fxText}</td>
                <td className="py-3 pr-3">
                  {line.skipped ? "—" : line.scenarioLabel}
                  {line.exempt && (
                    <span className="ml-2">
                      <Badge tone="ok">면세</Badge>
                    </span>
                  )}
                  {!line.skipped && <div className="text-sm text-muted">운임 · {line.shippingText}</div>}
                </td>
                <td className="py-3 pr-3">{line.duty}</td>
                <td className="py-3 pr-3">{line.vat}</td>
                <td className="py-3 pr-3 font-black">{line.total}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <div className="flex flex-col gap-3">
        <h3 className="text-xl font-black">계산에 쓴 규칙</h3>
        <ul className="flex flex-col gap-3">
          {rules.map((rule) => (
            <li key={rule.id}>
              <Card>
                <div className="flex flex-wrap items-center gap-2">
                  {rule.grade === "verified" ? <Badge tone="official">확인됨</Badge> : <Badge tone="unknown">추정</Badge>}
                  <span className="text-sm text-muted">시행 {rule.effective}</span>
                </div>
                <p className="text-[15px]">{rule.text}</p>
                <p className="text-sm text-muted">{rule.article}</p>
                <a
                  href={rule.source_url}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="w-fit border-b border-ink text-sm font-bold"
                >
                  조문 보기 ↗
                </a>
              </Card>
            </li>
          ))}
        </ul>
      </div>
    </div>
  );
}
