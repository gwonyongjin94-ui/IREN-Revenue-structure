#!/usr/bin/env python3
"""docs/index.html — GitHub Pages 대시보드.

차트는 assets/ 에서 복사해 쓴다 (update.sh가 먼저 복사한다). 숫자는
SNAPSHOT.md 와 같은 계산을 쓰되, 여기서는 읽기 편한 카드로 깐다.

사용 예:
  python build_site.py
"""

from __future__ import annotations

import argparse
import html
import shutil
from datetime import datetime, timezone
from pathlib import Path

import iren_data as idata
import disclosures as disc
import valuation as val

B = 1e9
M = 1e6

CHARTS = [
    ("progress.png", "지금 어디까지 왔나",
     "회사가 공개한 목표와 공시된 진척을 나란히 둔다. 가동 ARR은 목표의 25%, "
     "시한까지의 시간은 46%가 지났다."),
    ("segments.png", "매출 구성의 교체",
     "두 분기 만에 채굴이 사라지고 AI 클라우드가 매출의 88%가 됐다. "
     "아래 패널의 비트코인 가격과 비교하면, 채굴 매출 감소분의 대부분은 "
     "가격이 아니라 스스로 전력을 돌린 결과다."),
    ("sites.png", "데이터센터는 어디에 있나",
     "공시된 9개 사이트의 계획 총 전력은 5.6GW인데, 매출을 내고 있는 건 "
     "0.9GW(16%)뿐이다. 나머지는 짓는 중이거나 부지만 확보한 상태다."),
    ("scale.png", "'규모'라 불리는 여섯 개의 숫자",
     "35GW부터 0.3GW까지 전부 '용량'이라 불린다. 무엇이 후보지이고 무엇이 "
     "매출인지 갈라 두지 않으면 같은 회사가 5GW도 되고 0.9GW도 된다."),
    ("gpu.png", "GPU는 몇 대인가",
     "회사는 대수를 공시하지 않는다. 장부가액은 $76M에서 $5.82B로 77배가 됐고, "
     "대수는 가정을 밝힌 역산으로만 범위를 낸다."),
    ("power.png", "전기는 어떻게 사고 얼마나 드는가",
     "전력비가 매출의 57%였다가 9%가 됐다. 사업이 바뀌어서다. "
     "다만 계획 용량의 69%가 도매 가격에 연동돼 있고, AI 데이터센터는 끌 수 없다."),
    ("mining.png", "비트코인 가격이 채굴 매출을 얼마나 깎았나",
     "가격 하락이 43%, 스스로 줄인 몫이 57%다. 전기값 기준으로는 마지막 분기도 "
     "손익분기의 2배였으니, 접은 건 전기가 비싸서가 아니다."),
    ("backlog.png", "수주잔고 $20.3B 의 구성",
     "잔고의 60%는 아직 개시되지 않은 임대 계약이다. 계약은 됐지만 "
     "데이터센터를 지어야 매출이 된다."),
    ("arr_model.png", "ARR = MW(IT) x MW당 단가",
     "회사 목표가 함의하는 단가와 실제 체결 단가가 60% 수준으로 어긋난다. "
     "ARR 추정의 가장 큰 미지수다."),
    ("funding.png", "자금 — $15B 중 $6B 이 열려 있다",
     "차입 $10B 중 3분의 2가 전환사채다. 주가가 전환가에서 멀어지면 "
     "그냥 빚으로 남는다."),
    ("converts.png", "전환사채 $6.7B — 평균 전환가로 뭉개면 안 되는 것",
     "여섯 시리즈의 전환가가 $13.64 부터 $85.63 까지 흩어져 있고, 원금의 93%는 "
     "전환가가 현재가의 3배 이상이다. 희석 위험이 아니라 만기에 현금으로 갚아야 "
     "하는 빚이다. 2026 AGM이 승인한 자사주 취득 상한 1억 6,442만주도 법적 "
     "천장이지, 현재가에서 실제로 돌아올 주식은 그 9분의 1이다."),
    ("shares.png", "주식수는 어디서 늘었나 — 전환사채가 아니라 증자다",
     "FY2022 말 5,300만 주가 지금 4억 2,436만 주다. 늘어난 3억 5,400만 주의 92%가 "
     "ATM 증자이고, 전환사채는 아직 한 주도 들어오지 않았다. 다만 FY2026 에 판 "
     "1억 991만 주의 함의 발행단가가 $43 으로 지금 주가의 2.6배다 — 같은 돈을 "
     "오늘 조달하면 세 배 가까운 주식을 찍어야 한다."),
    ("customers.png", "매출의 70%가 고객 세 곳에서 나온다 — 1년 전에는 0% 였다",
     "Q1 FY2027 매출의 28% · 24% · 18% 가 고객 A · B · C 다. 한 해 전 같은 표의 "
     "그 해 칸은 전부 별표였다 — 10% 넘는 고객이 하나도 없었다는 뜻이다. 잔고 "
     "$20.3B 는 더 심해서 Microsoft 와 NVIDIA 두 계약이 65% 다. 기준 시나리오에서 "
     "가장 작은 고객 하나만 빠져도 주당가치가 $25.11 에서 $14.33 으로, 현재 주가 "
     "아래로 내려간다 — CAPEX 는 이미 약정돼 있어 매출만 사라지기 때문이다."),
    ("peers.png", "경쟁사 비교",
     "IREN은 매출 배수도 레버리지도 가운데다. 배수가 낮은 회사들은 대개 "
     "순차입이 거의 없어서, 액면 그대로 줄 세우면 안 된다."),
    ("valuation.png", "적정가격",
     "세 결말에 확률을 붙여 기댓값을 내고, 완공까지 1.5년을 15%로 할인한 값이다. "
     "레버리지가 높아 가정이 조금만 움직여도 결과가 크게 흔들린다."),
]

PAGE = """<!doctype html>
<html lang="ko">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>IREN 매출 구조와 적정가격</title>
<style>
  :root {{
    --ink: #0b0b0b; --ink-2: #52514e; --ink-3: #8a8985;
    --surface: #fcfcfb; --line: #e6e5e1; --accent: #2a78d6;
  }}
  * {{ box-sizing: border-box; }}
  body {{
    margin: 0; background: var(--surface); color: var(--ink);
    font: 16px/1.65 -apple-system, BlinkMacSystemFont, "Apple SD Gothic Neo",
          "Segoe UI", "Noto Sans KR", sans-serif;
  }}
  .wrap {{ max-width: 1040px; margin: 0 auto; padding: 56px 20px 80px; }}
  h1 {{ font-size: 30px; margin: 0 0 6px; letter-spacing: -0.02em; }}
  .sub {{ color: var(--ink-2); margin: 0 0 8px; }}
  .stamp {{ color: var(--ink-3); font-size: 13px; margin: 0 0 36px; }}
  .cards {{
    display: grid; gap: 12px; margin: 0 0 44px;
    grid-template-columns: repeat(auto-fit, minmax(168px, 1fr));
  }}
  .card {{
    border: 1px solid var(--line); border-radius: 10px; padding: 14px 16px;
    background: #fff;
  }}
  .card .k {{ color: var(--ink-3); font-size: 12px; margin-bottom: 4px; }}
  .card .v {{ font-size: 22px; font-weight: 650; letter-spacing: -0.01em; }}
  .card .n {{ color: var(--ink-2); font-size: 12px; margin-top: 2px; }}
  section {{ margin: 0 0 52px; }}
  h2 {{ font-size: 20px; margin: 0 0 6px; letter-spacing: -0.01em; }}
  section p {{ color: var(--ink-2); margin: 0 0 16px; max-width: 72ch; }}
  img {{ width: 100%; border: 1px solid var(--line); border-radius: 10px; }}
  footer {{
    border-top: 1px solid var(--line); padding-top: 20px; color: var(--ink-3);
    font-size: 13px;
  }}
  a {{ color: var(--accent); }}
</style>
<div class="wrap">
  <h1>IREN 매출 구조와 적정가격</h1>
  <p class="sub">비트코인 채굴에서 AI 데이터센터로 옮겨 가는 회사를, 공시된 숫자로만 뜯어본다.</p>
  <p class="stamp">{stamp} · 출처 SEC EDGAR · Yahoo Finance ·
     <a href="https://github.com/{repo}">저장소</a></p>

  <div class="cards">{cards}</div>

  {sections}

  <footer>
    모든 수치는 SEC 공시와 공개 시세에서 가져온다. 배수·마진·조달 구성은 가정이며
    이 페이지에 명시돼 있다. 투자 판단이나 권유가 아니다.
  </footer>
</div>
"""


def card(key: str, value: str, note: str = "") -> str:
    return (f'<div class="card"><div class="k">{html.escape(key)}</div>'
            f'<div class="v">{html.escape(value)}</div>'
            + (f'<div class="n">{html.escape(note)}</div>' if note else "")
            + "</div>")


def build(repo: str, refresh: bool = False) -> str:
    revenue = idata.quarterly_revenue(refresh)
    bl = idata.backlog(refresh)
    bs = idata.balance_sheet(refresh)
    price_date, price = idata.latest(idata.price(refresh))
    _, shares = idata.shares_outstanding(refresh)[-1]
    dil = idata.dilution(refresh)
    _, debts = idata.debt_stack(refresh)

    results = [val.evaluate(s, bs["net_debt"], shares, price, bs["ppe"])
               for s in val.scenarios()]
    band = sorted(max(r.per_share, 0) for r in results)
    fair = val.fair_value(results)

    q = revenue[-1]
    ev = price * shares + bs["net_debt"]
    # 전환가가 현재가 사정권(1.5배) 밖이라 만기에 현금으로 갚아야 하는 원금
    far = sum(c.principal for c in disc.CONVERTS if c.conv_price > price * 1.5)
    cards = "".join([
        card("주가", f"${price:,.2f}", str(price_date)),
        card("시가총액", f"${price*shares/B:,.2f}B", f"{shares/M:,.0f}M주"),
        card("EV", f"${ev/B:,.1f}B", f"순차입 ${bs['net_debt']/B:,.1f}B 포함"),
        card(f"{idata.label(q.quarter)} 매출", f"${q.total/M:,.0f}M",
             f"AI 클라우드 {(q.ai_cloud or 0)/q.total*100:,.0f}%"),
        card("수주잔고", f"${bl.total/B:,.1f}B", f"{bl.as_of}"),
        card("가동 ARR", f"약 ${disc.ARR_OPERATING.value/B:,.0f}B",
             f"목표 ${disc.ARR_TARGET.value/B:,.0f}B"),
        card("EV / 목표 ARR", f"{ev/disc.ARR_TARGET.value:,.1f}x",
             "목표 달성을 전제한 값"),
        card("남은 CAPEX", f"${disc.CAPEX_REMAINING_FY27.value/B:,.0f}B",
             f"미확보 ${disc.FUNDING_TARGET.value/B:,.0f}B"),
        card("전환사채 현금상환", f"${far/B:,.1f}B",
             f"원금의 {far/disc.conv_principal()*100:,.0f}% · 전환가가 현재가의 3배 이상"),
        card("적정가격", f"${fair:,.2f}",
             f"현재가 대비 {fair/price - 1:+.0%} · 범위 "
             f"${band[0]:,.0f}~${band[-1]:,.0f}"),
    ])

    sections = "".join(
        f'<section><h2>{html.escape(title)}</h2><p>{html.escape(note)}</p>'
        f'<img src="assets/{name}" alt="{html.escape(title)}" loading="lazy">'
        f"</section>"
        for name, title, note in CHARTS
        if (idata.ROOT / "assets" / name).exists()
    )
    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    return PAGE.format(stamp=stamp, repo=repo, cards=cards, sections=sections)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--refresh", action="store_true")
    ap.add_argument("--repo", default="gwonyongjin94-ui/IREN-Revenue-structure")
    ap.add_argument("--out", default=str(idata.ROOT / "docs" / "index.html"))
    args = ap.parse_args()

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    (out.parent / "assets").mkdir(exist_ok=True)
    for name, _, _ in CHARTS:
        src = idata.ROOT / "assets" / name
        if src.exists():
            shutil.copy2(src, out.parent / "assets" / name)
    out.write_text(build(args.repo, args.refresh))
    print(f"저장 {out}")


if __name__ == "__main__":
    main()
