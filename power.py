#!/usr/bin/env python3
"""전력 — 비용 구조와 조달 구조.

채굴과 AI 클라우드는 전기를 쓰는 방식이 다르다. 채굴은 사실상 전기를
비트코인으로 바꿔 파는 사업이라 전력비가 매출의 절반을 먹는다. AI 클라우드는
전기가 비용의 한 항목일 뿐이다. 이 차이가 86% 매출총이익률의 출처다.

조달 구조도 하나가 아니다. 10-K는 지역 전력시장 구조에 맞춰 따로 산다고
적었다.

  규제 요금   BC Hydro(브리티시컬럼비아), Public Service Company of Oklahoma
  도매 연동   ERCOT(텍사스)·스페인·호주. 도매 가격에 연동된 시장 기반 계약

채굴은 비싸지면 끄면 됐다. AI 데이터센터는 끌 수 없다. 그래서 도매 연동
비중이 그대로 위험이 된다.

위     분기별 전력비와 매출 대비 비중
가운데  세그먼트별 전력비 / 해당 세그먼트 매출
아래   계획 용량을 전력 조달 방식으로 가른 것

데이터 출처: SEC EDGAR 10-Q/10-K 매출원가 주석 · FY2026 10-K Item 1

사용 예:
  python power.py
"""

from __future__ import annotations

import argparse

from matplotlib.ticker import FuncFormatter

import iren_data as idata
import disclosures as disc

M = 1e6

ROW = "Electricity"
# 세그먼트 맥락 이름이 공시마다 조금씩 다르다
# 이름이 공시마다 다르다. 합계 맥락을 먼저 보고, 없으면 하위 세그먼트로 떨어진다 —
# FY2027Q1 에는 'Total AI Cloud'(합계)와 'AI Cloud Services'(하위)가 같이 있어서
# 순서를 뒤집으면 임대 몫이 빠진다.
MINING_CTX = ("Bitcoin Mining",)
CLOUD_CTX = ("Total AI Cloud", "AI Cloud", "AI Cloud Services")


def _pick(t, col, contexts) -> float | None:
    for ctx in contexts:
        v = t.value(ROW, col, ctx)
        if v is not None:
            return v
    return None


def quarterly_electricity(refresh: bool = False) -> dict[idata.Quarter, dict[str, float]]:
    """분기별 전력비 (합계·채굴·AI). 4분기는 연간에서 1~3분기를 뺀다."""
    out: dict[idata.Quarter, dict[str, float]] = {}
    annual: dict[int, dict[str, float]] = {}

    for f in idata.filings(refresh):
        try:
            t = idata.rfile(f["acc"], r"Cost of revenue \(Details\)", refresh)
        except Exception:
            continue
        for name, dates in t.groups:
            months = {"3": 3, "12": 12}.get(name.split()[0])
            if months is None:
                continue
            offset = sum(len(ds) for n, ds in t.groups
                         if (n, ds) != (name, dates)
                         and t.groups.index((n, ds)) < t.groups.index((name, dates)))
            for i, d in enumerate(dates):
                col = offset + i
                total = t.value(ROW, col)
                if total is None:
                    continue
                row = {"total": total,
                       "mining": _pick(t, col, MINING_CTX) or 0.0,
                       "cloud": _pick(t, col, CLOUD_CTX) or 0.0}
                if months == 3:
                    q = idata.fiscal_quarter(d)
                    if q not in out or d == f["period"]:
                        out[q] = row
                else:
                    annual.setdefault(d.year, row)

    for fy, row in annual.items():
        q4 = (fy, 4)
        first3 = [out.get((fy, n)) for n in (1, 2, 3)]
        if q4 in out or any(r is None for r in first3):
            continue
        out[q4] = {k: row[k] - sum(r[k] for r in first3) for k in row}
    return dict(sorted(out.items()))


def draw(power, revenue, out_path):
    fig, (top, mid, bottom) = idata.figure([1.25, 0.95, 0.8], height=10.6,
                                           width=12.2)
    by_q = {r.quarter: r for r in revenue}
    quarters = [q for q in power if q in by_q]

    # --- 위: 분기별 전력비 ------------------------------------------------
    xs = list(range(len(quarters)))
    mining = [power[q]["mining"] / M for q in quarters]
    cloud = [power[q]["cloud"] / M for q in quarters]
    top.bar(xs, mining, width=0.6, color=idata.MINING_COLOR, zorder=3,
            label="채굴 전력비")
    top.bar(xs, cloud, width=0.6, bottom=mining, color=idata.CLOUD_COLOR,
            zorder=3, label="AI 클라우드 전력비")
    for x, q, m, c in zip(xs, quarters, mining, cloud):
        share = power[q]["total"] / by_q[q].total * 100
        top.annotate(idata.tex_safe(f"${m + c:,.0f}M\n매출의 {share:,.0f}%"),
                     (x, m + c), xytext=(0, 6), textcoords="offset points",
                     ha="center", fontsize=9.5, color=idata.INK_SECONDARY,
                     linespacing=1.4)
    top.set_xticks(xs)
    top.set_xticklabels([idata.label(q) for q in quarters], fontsize=10)
    top.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"${v:,.0f}M"))
    top.legend(loc="upper right", frameon=False, fontsize=10)
    first, last = quarters[0], quarters[-1]
    idata.titles(top, "분기별 전력비",
                 f"{idata.label(first)} 매출의 "
                 f"{power[first]['total']/by_q[first].total*100:,.0f}% 였던 전력비가 "
                 f"{idata.label(last)}에는 "
                 f"{power[last]['total']/by_q[last].total*100:,.0f}% 다. "
                 "쓰는 전기가 준 게 아니라 사업이 바뀌었다")

    # --- 가운데: 세그먼트별 비중 -----------------------------------------
    q = quarters[-1]
    rev = by_q[q]
    rows = [("비트코인 채굴", power[q]["mining"], rev.mining or 0, idata.MINING_COLOR),
            ("AI 클라우드", power[q]["cloud"], rev.ai_cloud or 0, idata.CLOUD_COLOR)]
    ys = list(range(len(rows)))[::-1]
    for y, (name, cost, sales, color) in zip(ys, rows):
        share = cost / sales * 100 if sales else 0
        mid.barh([y], [share], height=0.45, color=color, zorder=3)
        mid.annotate(idata.tex_safe(f"{share:,.0f}%"), (share, y), xytext=(8, 0),
                     textcoords="offset points", va="center", fontsize=13,
                     fontweight="bold", color=idata.INK_PRIMARY)
        mid.annotate(idata.tex_safe(
            f"전력비 ${cost/M:,.0f}M / 매출 ${sales/M:,.0f}M"),
            (share, y), xytext=(8, -17), textcoords="offset points",
            va="center", fontsize=9.5, color=idata.INK_SECONDARY)
    mid.set_yticks(ys)
    mid.set_yticklabels([r[0] for r in rows], fontsize=11.5)
    mid.set_xlim(0, max(c / s * 100 for _, c, s, _ in rows if s) * 1.55)
    mid.set_ylim(-0.7, len(rows) - 0.35)
    mid.grid(axis="y", visible=False)
    mid.grid(axis="x", color=idata.GRID, linewidth=0.8, zorder=0)
    mid.xaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:,.0f}%"))
    idata.titles(mid, f"세그먼트별 전력비 비중 — {idata.label(q)}",
                 "채굴은 전기를 비트코인으로 바꿔 파는 사업이고, "
                 "AI 클라우드는 전기가 비용의 한 항목이다. "
                 "86% 매출총이익률의 출처가 여기다", size=13)

    # --- 아래: 조달 구조 --------------------------------------------------
    by_market = disc.capacity_by_market()
    total_mw = sum(by_market.values())
    left = 0.0
    colors = {"규제 요금": idata.LEASE_COLOR, "도매 연동": idata.DEBT_COLOR}
    for market in disc.MARKET_ORDER:
        value = by_market[market]
        bottom.barh([0], [value], left=left, height=0.46,
                    color=colors[market], zorder=3)
        bottom.annotate(idata.tex_safe(f"{value:,.0f}MW"), (left + value / 2, 0),
                        ha="center", va="center", fontsize=13,
                        fontweight="bold", color="white", zorder=4)
        names = " · ".join(s.name for s in disc.SITES if s.market == market)
        bottom.annotate(idata.tex_safe(
            f"{market} ({value/total_mw*100:,.0f}%)\n{names}"),
            (left + value / 2, -0.30), ha="center", va="top", fontsize=9.5,
            color=idata.INK_SECONDARY, linespacing=1.5)
        left += value
    bottom.set_xlim(0, total_mw)
    bottom.set_ylim(-1.15, 0.4)
    bottom.set_yticks([])
    bottom.grid(axis="y", visible=False)
    bottom.grid(axis="x", color=idata.GRID, linewidth=0.8, zorder=0)
    bottom.xaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:,.0f}MW"))
    idata.titles(bottom, "계획 용량을 전력 조달 방식으로 가르면",
                 f"도매 연동이 {by_market['도매 연동']/total_mw*100:,.0f}%다. "
                 "채굴은 전기가 비싸지면 껐지만 AI 데이터센터는 끌 수 없어서, "
                 "이 비중이 그대로 위험이 된다", size=13)

    idata.footer(fig, "출처: SEC EDGAR 10-Q/10-K 매출원가 주석 · "
                      "FY2026 10-K Item 1 (전력 조달)    "
                      "4분기 전력비는 연간에서 1~3분기를 뺀 값")
    fig.savefig(out_path, facecolor=idata.SURFACE)
    print(f"저장 {out_path}")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--refresh", action="store_true")
    ap.add_argument("--out", default=str(idata.OUT_DIR / "power.png"))
    args = ap.parse_args()

    power = quarterly_electricity(args.refresh)
    revenue = idata.quarterly_revenue(args.refresh)
    draw(power, revenue, args.out)

    by_q = {r.quarter: r for r in revenue}
    print(f"\n{'분기':>8} {'전력비':>8} {'채굴':>8} {'AI':>7} {'매출 대비':>9}")
    for q, row in power.items():
        if q not in by_q:
            continue
        print(f"{idata.label(q):>8} {row['total']/M:8.1f} {row['mining']/M:8.1f} "
              f"{row['cloud']/M:7.1f} {row['total']/by_q[q].total*100:8.1f}%")

    q = max(power)
    rev = by_q[q]
    print(f"\n{idata.label(q)} 세그먼트별 전력비 비중")
    print(f"  채굴        {power[q]['mining']/(rev.mining or 1)*100:5.1f}%  "
          f"(${power[q]['mining']/M:,.0f}M / ${(rev.mining or 0)/M:,.0f}M)")
    print(f"  AI 클라우드  {power[q]['cloud']/(rev.ai_cloud or 1)*100:5.1f}%  "
          f"(${power[q]['cloud']/M:,.0f}M / ${(rev.ai_cloud or 0)/M:,.0f}M)")

    print(f"\n전력 조달 구조 [{disc.MARKET_SRC}]")
    by_market = disc.capacity_by_market()
    total_mw = sum(by_market.values())
    for market in disc.MARKET_ORDER:
        names = ", ".join(s.name for s in disc.SITES if s.market == market)
        print(f"  {market}  {by_market[market]:,.0f}MW "
              f"({by_market[market]/total_mw*100:.0f}%)  {names}")
    print(f"\n텍사스 SB 6: 단일 사이트 {disc.SB6_THRESHOLD_MW}MW 초과 부하에 "
          f"접속비용 분담·부하차단 능력 의무 [{disc.SB6_SRC}]")


if __name__ == "__main__":
    idata.use_korean_font()
    main()
