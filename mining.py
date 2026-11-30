#!/usr/bin/env python3
"""비트코인 가격이 채굴 매출을 얼마나 깎았나 — 가격 효과와 물량 효과를 가른다.

"비트코인이 빠져서 채굴 매출이 무너졌다"는 설명은 절반만 맞다. 채굴 매출은
곱셈이다.

    채굴 매출 = 채굴량(BTC) x 비트코인 가격

둘 다 줄었으니 어느 쪽이 얼마나 깎았는지 갈라야 한다. 채굴량은 공시되지
않지만 역산할 수 있다 — 채굴 매출을 그 분기 평균 가격으로 나누면 된다.
그러면 수량이 나오고, 거기서 가격 효과와 물량 효과가 분리된다.

    가격 효과 = (새 가격 − 옛 가격) x 옛 수량
    물량 효과 = (새 수량 − 옛 수량) x 새 가격

추정 채굴량은 근사다. 회사는 채굴한 비트코인을 획득 시점 공정가치로 인식
하는데 여기서는 분기 평균가를 썼고, 거래 수수료 몫과 인식 시점 차이는
무시했다. 분기 단위로 보면 방향과 자리수는 맞는다.

위     가격 효과 vs 물량 효과 — 무엇이 더 깎았나
가운데  평균 비트코인 가격과 전력비 손익분기 가격
아래   전력 1달러가 만드는 매출 — 왜 접었는지

데이터 출처: SEC EDGAR 10-Q/10-K · Yahoo Finance (BTC-USD)

사용 예:
  python mining.py
"""

from __future__ import annotations

import argparse
import statistics
from datetime import date, timedelta

from matplotlib.ticker import FuncFormatter

import iren_data as idata
import power

M = 1e6


def quarter_average(btc: idata.Series, q: idata.Quarter) -> float | None:
    """그 분기 동안의 비트코인 평균 종가."""
    end = idata.quarter_end(q)
    start = (end.replace(day=1) - timedelta(days=62)).replace(day=1)
    values = [v for day, v in btc if start <= day <= end]
    return statistics.mean(values) if values else None


def build(refresh: bool = False):
    revenue = idata.quarterly_revenue(refresh)
    btc = idata.btc_price(refresh)
    electricity = power.quarterly_electricity(refresh)

    rows = []
    for r in revenue:
        if not r.mining:
            continue
        avg = quarter_average(btc, r.quarter)
        if not avg:
            continue
        qty = r.mining / avg
        el = electricity.get(r.quarter, {}).get("mining")
        rows.append({"quarter": r.quarter, "revenue": r.mining, "price": avg,
                     "qty": qty, "electricity": el,
                     "breakeven": el / qty if el and qty else None,
                     "ai_revenue": r.ai_cloud,
                     "ai_electricity": electricity.get(r.quarter, {}).get("cloud")})
    return rows


def decompose(rows, start=None, end=None):
    """두 분기 사이 매출 변화를 가격 효과와 물량 효과로 나눈다."""
    first = start or max(rows, key=lambda r: r["revenue"])
    last = end or rows[-1]
    price_effect = (last["price"] - first["price"]) * first["qty"]
    volume_effect = (last["qty"] - first["qty"]) * last["price"]
    return first, last, price_effect, volume_effect


def draw(rows, out_path):
    fig, (top, mid, bottom) = idata.figure([1.1, 1.0, 0.75], height=10.8,
                                           width=12.2)
    first, last, price_eff, vol_eff = decompose(rows)
    total = last["revenue"] - first["revenue"]

    # --- 위: 워터폴 ------------------------------------------------------
    steps = [
        (idata.label(first["quarter"]), first["revenue"], 0.0, idata.MINING_COLOR),
        ("가격 효과", price_eff, first["revenue"], idata.BTC_COLOR),
        ("물량 효과", vol_eff, first["revenue"] + price_eff, idata.DEBT_COLOR),
        (idata.label(last["quarter"]), last["revenue"], 0.0, idata.MINING_COLOR),
    ]
    for x, (name, value, base, color) in enumerate(steps):
        height = value if base == 0 else abs(value)
        bottom_y = base + value if (base and value < 0) else base
        top.bar([x], [height / M], bottom=[bottom_y / M], width=0.55,
                color=color, zorder=3)
        label = (f"${value/M:,.0f}M" if base == 0
                 else f"{value/M:+,.0f}M  ({value/total*100:,.0f}%)")
        top.annotate(idata.tex_safe(label),
                     (x, (bottom_y + height) / M), xytext=(0, 6),
                     textcoords="offset points", ha="center", fontsize=11,
                     fontweight="bold", color=idata.INK_PRIMARY)
    top.set_xticks(range(len(steps)))
    top.set_xticklabels([s[0] for s in steps], fontsize=11)
    top.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"${v:,.0f}M"))
    idata.titles(top, "채굴 매출이 왜 무너졌나 — 가격과 물량을 가르면",
                 f"평균 가격 ${first['price']:,.0f} → ${last['price']:,.0f} "
                 f"({last['price']/first['price'] - 1:+.0%}), "
                 f"추정 채굴량 {first['qty']:,.0f} → {last['qty']:,.0f} BTC "
                 f"({last['qty']/first['qty'] - 1:+.0%})")

    # --- 가운데: 손익분기 ------------------------------------------------
    have = [r for r in rows if r["breakeven"]]
    xs = list(range(len(have)))
    prices = [r["price"] / 1000 for r in have]
    breakeven = [r["breakeven"] / 1000 for r in have]
    mid.fill_between(xs, breakeven, prices, color=idata.LEASE_COLOR, alpha=0.16,
                     zorder=2, linewidth=0)
    mid.plot(xs, prices, color=idata.BTC_COLOR, linewidth=2.2, zorder=4,
             marker="o", markersize=4)
    mid.plot(xs, breakeven, color=idata.DEBT_COLOR, linewidth=2.0, zorder=4,
             linestyle=(0, (5, 3)))
    mid.annotate(idata.tex_safe(f"평균 BTC ${prices[-1]:,.0f}k"),
                 (xs[-1], prices[-1]), xytext=(-10, 10),
                 textcoords="offset points", ha="right", fontsize=10,
                 color=idata.BTC_COLOR, fontweight="bold")
    mid.annotate(idata.tex_safe(f"전력 손익분기 ${breakeven[-1]:,.0f}k"),
                 (xs[-1], breakeven[-1]), xytext=(-10, -20),
                 textcoords="offset points", ha="right", fontsize=10,
                 color=idata.DEBT_COLOR, fontweight="bold")
    mid.set_xticks(xs)
    mid.set_xticklabels([idata.label(r["quarter"]) for r in have], fontsize=10)
    mid.set_ylim(0, max(prices) * 1.18)
    mid.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"${v:,.0f}k"))
    cushion = [r["price"] / r["breakeven"] for r in have]
    idata.titles(mid, "평균 비트코인 가격과 전력비 손익분기 가격",
                 f"손익분기는 '그 분기 채굴 전력비 ÷ 추정 채굴량'이다. "
                 f"여유가 가장 좁았을 때가 {min(cushion):,.1f}배, "
                 f"마지막 분기도 {cushion[-1]:,.1f}배다 — "
                 "전기값 때문에 접은 게 아니다", size=13)

    # --- 아래: 전력 1달러가 만드는 매출 ----------------------------------
    q = have[-1]
    pairs = [("비트코인 채굴", q["revenue"] / q["electricity"], idata.MINING_COLOR,
              f"매출 ${q['revenue']/M:,.0f}M / 전력비 ${q['electricity']/M:,.0f}M")]
    if q["ai_revenue"] and q["ai_electricity"]:
        pairs.append(("AI 클라우드", q["ai_revenue"] / q["ai_electricity"],
                      idata.CLOUD_COLOR,
                      f"매출 ${q['ai_revenue']/M:,.0f}M / "
                      f"전력비 ${q['ai_electricity']/M:,.0f}M"))
    ys = list(range(len(pairs)))[::-1]
    for y, (name, ratio, color, note) in zip(ys, pairs):
        bottom.barh([y], [ratio], height=0.42, color=color, zorder=3)
        bottom.annotate(idata.tex_safe(f"{ratio:,.1f}배"), (ratio, y),
                        xytext=(9, 0), textcoords="offset points", va="center",
                        fontsize=13, fontweight="bold", color=idata.INK_PRIMARY)
        bottom.annotate(idata.tex_safe(note), (ratio, y), xytext=(9, -17),
                        textcoords="offset points", va="center", fontsize=9.5,
                        color=idata.INK_SECONDARY)
    bottom.set_yticks(ys)
    bottom.set_yticklabels([p[0] for p in pairs], fontsize=11.5)
    bottom.set_ylim(-0.7, len(pairs) - 0.35)
    bottom.set_xlim(0, max(p[1] for p in pairs) * 1.45)
    bottom.grid(axis="y", visible=False)
    bottom.grid(axis="x", color=idata.GRID, linewidth=0.8, zorder=0)
    bottom.xaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:,.0f}배"))
    if len(pairs) == 2:
        gap = pairs[1][1] / pairs[0][1]
        idata.titles(bottom, f"전력 1달러가 만드는 매출 — {idata.label(q['quarter'])}",
                     f"같은 전기로 AI가 {gap:,.0f}배를 번다. "
                     "채굴을 접은 건 전기가 비싸서가 아니라 "
                     "그 전기를 AI에 쓰는 게 더 비싸게 팔려서다", size=13)

    idata.footer(fig, "출처: SEC EDGAR 10-Q/10-K · Yahoo Finance (BTC-USD)    "
                      "추정 채굴량은 '채굴 매출 ÷ 분기 평균가'로 역산한 근사치다")
    fig.savefig(out_path, facecolor=idata.SURFACE)
    print(f"저장 {out_path}")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--refresh", action="store_true")
    ap.add_argument("--out", default=str(idata.OUT_DIR / "mining.png"))
    args = ap.parse_args()

    rows = build(args.refresh)
    draw(rows, args.out)

    print(f"\n{'분기':>8} {'채굴매출':>9} {'평균BTC':>9} {'추정채굴량':>10} "
          f"{'전력손익분기':>12} {'여유':>7}")
    for r in rows:
        be = f"{r['breakeven']:12,.0f}" if r["breakeven"] else " " * 12
        cu = f"{r['price']/r['breakeven']:6.1f}x" if r["breakeven"] else " " * 7
        print(f"{idata.label(r['quarter']):>8} {r['revenue']/M:9.1f} "
              f"{r['price']:9,.0f} {r['qty']:10,.0f} {be} {cu}")

    first, last, price_eff, vol_eff = decompose(rows)
    total = last["revenue"] - first["revenue"]
    print(f"\n{idata.label(first['quarter'])} ${first['revenue']/M:,.0f}M → "
          f"{idata.label(last['quarter'])} ${last['revenue']/M:,.0f}M "
          f"(${total/M:,.0f}M)")
    print(f"  가격 효과  ${price_eff/M:9,.0f}M  ({price_eff/total*100:3.0f}%)")
    print(f"  물량 효과  ${vol_eff/M:9,.0f}M  ({vol_eff/total*100:3.0f}%)")
    print("  → 가격 하락보다 스스로 줄인 몫이 크다" if abs(vol_eff) > abs(price_eff)
          else "  → 가격 하락이 더 크다")


if __name__ == "__main__":
    idata.use_korean_font()
    main()
