// 제보 카드 한 장: 상태 표식 · 매장 이름 · 주소 · 제품 · 행동 · 다녀온 날 · 한마디.
// 제보 글은 전부 글자 노드로 그린다(링크 · HTML 로 만들지 않는다).
import { Badge, Card } from "@/components/ui";
import { ACTION_LABEL, type Report } from "@/lib/reports";

export interface ReportCardProps {
  report: Report;
  /** 제품 id → 이름을 찾는 목록. 없는 id 는 id 글자를 그대로 쓴다. */
  products: readonly { id: string; name_ko: string }[];
}

export function ReportCard({ report, products }: ReportCardProps) {
  const names = report.product_ids.map((id) => products.find((p) => p.id === id)?.name_ko ?? id);
  const confirmed = report.status === "confirmed";
  return (
    <Card>
      <div className="flex flex-wrap items-center gap-2">
        <Badge tone={confirmed ? "ok" : "report"}>{confirmed ? "제보 · 확인됨" : "제보 · 미확인"}</Badge>
      </div>
      <h3 className="text-lg font-black leading-snug">{report.store_name}</h3>
      <span className="text-sm text-muted">{report.address}</span>
      <span className="text-sm font-bold">{names.join(" · ")}</span>
      <span className="text-sm">
        {ACTION_LABEL[report.action]} · {report.visited_on} 다녀옴
      </span>
      {report.memo !== "" && <p className="text-sm leading-relaxed">{report.memo}</p>}
    </Card>
  );
}
