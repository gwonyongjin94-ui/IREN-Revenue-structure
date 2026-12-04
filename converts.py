#!/usr/bin/env python3
"""전환사채와 희석 — 평균 전환가 하나로 뭉개면 안 되는 이유.

차입 $10.2B 중 $6.7B 이 전환사채다. 원금을 희석 주식수로 나누면 평균 전환가
$53 이 나오고, 거기서 "주가가 $53 을 넘으면 희석된다"는 하나의 문턱이 생긴다.
그게 틀렸다.

여섯 시리즈의 전환가가 $13.64 부터 $85.63 까지 흩어져 있다. 2025년 하반기
주가가 가장 높았던 구간에 발행한 네 시리즈는 전환가가 현재가의 3~5배이고,
그 네 개가 원금의 93%다. 평균 하나로는 "전부 전환" 아니면 "전부 부채" 두
결말만 나오는데, 실제로는 주가가 올라갈수록 아래 시리즈부터 차례로 갈린다.

각 시리즈에는 캡드콜 — IREN이 사 둔 콜옵션 — 이 붙어 있다. 행사가가 그
시리즈의 전환가와 같고 상한까지만 보호한다. 순액결제라 받는 주식은 명목
주식수가 아니라 내가격 폭만큼이다.

    받는 주식 = 명목 주식수 x (min(주가, 상한) − 행사가) / 주가

2026-11-24 AGM에서 주주가 현금 대신 주식으로 받는 것을 승인했다. 호주
회사법 257D조가 요구하는 절차이고 12개월만 유효해 매년 돌아온다. 결의안
상한은 1억 6,442만주지만 그건 법적 천장이고, 현재가에서 실제로 돌아올
주식은 그보다 한참 적다. 아래 패널이 그 간격이다.

위     시리즈별 전환가와 캡드콜 상한 — 현재가는 어디 있나
가운데  원금을 '현재가에서 얼마나 먼가'로 가른 것
아래   AGM 결의안 상한 vs 현재가에서 실제로 돌아올 주식

데이터 출처: SEC EDGAR 10-Q 차입 주석 · 2026 AGM 위임장 · 8-K Item 5.07

사용 예:
  python converts.py
"""

from __future__ import annotations

import argparse

from matplotlib.ticker import FuncFormatter

import iren_data as idata
import disclosures as disc

B = 1e9
M = 1e6

NEAR = 1.5   # 전환가가 현재가의 이 배수 안이면 '사정권'으로 본다


def rows(price: float):
    """전환가 낮은 순으로, 현재가 대비 위치와 캡드콜 수령 주식을 붙인다."""
    out = []
    for c in sorted(disc.CONVERTS, key=lambda c: c.conv_price):
        out.append({
            "c": c,
            "in_money": price > c.conv_price,
            "ratio": c.conv_price / price if price else 0.0,
            "call": disc.capped_call_shares(c, price),
            "net": disc.net_new_shares(c, price),
        })
    return out


def draw(price: float, price_date, shares_now: float, out_path):
    fig, (top, mid, bottom) = idata.figure([1.55, 0.6, 0.85], height=11.6,
                                           width=12.4)
    data = rows(price)

    # --- 위: 전환가 사다리 ------------------------------------------------
    ys = list(range(len(data)))[::-1]
    for y, r in zip(ys, data):
        c = r["c"]
        color = idata.LEASE_COLOR if r["in_money"] else idata.INK_MUTED
        alpha = 1.0 if r["in_money"] else 0.38
        top.barh([y], [c.cap_price - c.conv_price], left=[c.conv_price],
                 height=0.46, color=color, alpha=alpha, zorder=3)
        top.annotate(idata.tex_safe(f"${c.conv_price:,.2f}"),
                     (c.conv_price, y), xytext=(-7, 0),
                     textcoords="offset points", ha="right", va="center",
                     fontsize=10.5, fontweight="bold",
                     color=idata.INK_PRIMARY if r["in_money"]
                     else idata.INK_SECONDARY)
        tag = (f"상한 ${c.cap_price:,.0f}    원금 ${c.principal/M:,.0f}M"
               f"    현재가의 {r['ratio']:,.1f}배")
        top.annotate(idata.tex_safe(tag), (c.cap_price, y), xytext=(8, 0),
                     textcoords="offset points", va="center", fontsize=9.5,
                     color=idata.INK_SECONDARY)
    top.axvline(price, color=idata.PRICE_COLOR, linewidth=1.8,
                linestyle=(0, (5, 3)), zorder=5)
    top.annotate(idata.tex_safe(f"현재 주가 ${price:,.2f}"), (price, 1.0),
                 xycoords=("data", "axes fraction"), xytext=(6, -14),
                 textcoords="offset points", fontsize=10.5,
                 color=idata.PRICE_COLOR, fontweight="bold")
    avg = disc.conv_avg_price()
    top.axvline(avg, color=idata.BTC_COLOR, linewidth=1.2, linestyle=":",
                zorder=4)
    top.annotate(idata.tex_safe(f"가중평균 ${avg:,.0f}\n(쓰지 않는 숫자)"),
                 (avg, 0.0), xycoords=("data", "axes fraction"),
                 xytext=(6, 10), textcoords="offset points", fontsize=9,
                 color=idata.BTC_COLOR, linespacing=1.4)
    top.set_yticks(ys)
    top.set_yticklabels([r["c"].name for r in data], fontsize=11)
    top.set_ylim(-0.7, len(data) - 0.3)
    top.set_xlim(0, max(c.cap_price for c in disc.CONVERTS) * 1.46)
    top.grid(axis="y", visible=False)
    top.grid(axis="x", color=idata.GRID, linewidth=0.8, zorder=0)
    top.xaxis.set_major_formatter(FuncFormatter(lambda v, _: f"${v:,.0f}"))
    near = [r for r in data if r["ratio"] <= NEAR]
    idata.titles(top, "시리즈별 전환가와 캡드콜 상한",
                 f"막대는 캡드콜이 보호하는 구간이다 — 행사가(=전환가)에서 "
                 f"상한까지만 막아 준다. 여섯 중 {len(near)}개만 현재가 "
                 f"사정권({NEAR:,.1f}배 안)에 있고, 나머지는 "
                 f"{min(r['ratio'] for r in data if r['ratio'] > NEAR):,.1f}배 "
                 "이상 떨어져 있다")

    # --- 가운데: 원금을 거리로 가른 것 ------------------------------------
    close = sum(r["c"].principal for r in data if r["ratio"] <= NEAR)
    far = sum(r["c"].principal for r in data if r["ratio"] > NEAR)
    total = close + far
    left = 0.0
    for value, color, name in ((close, idata.LEASE_COLOR, "현재가 사정권"),
                               (far, idata.DEBT_COLOR, "현재가의 3~5배")):
        mid.barh([0], [value / B], left=[left / B], height=0.42, color=color,
                 zorder=3)
        mid.annotate(idata.tex_safe(f"${value/B:,.2f}B"),
                     ((left + value / 2) / B, 0), ha="center", va="center",
                     fontsize=12.5, fontweight="bold", color="white", zorder=4)
        names = " · ".join(r["c"].name for r in data
                           if (r["ratio"] <= NEAR) == (name == "현재가 사정권"))
        mid.annotate(idata.tex_safe(
            f"{name} · 원금의 {value/total*100:,.0f}%\n{names}"),
            ((left + value / 2) / B, -0.28), ha="center", va="top",
            fontsize=9.5, color=idata.INK_SECONDARY, linespacing=1.5)
        left += value
    mid.set_xlim(0, total / B)
    mid.set_ylim(-1.15, 0.38)
    mid.set_yticks([])
    mid.grid(axis="y", visible=False)
    mid.grid(axis="x", color=idata.GRID, linewidth=0.8, zorder=0)
    mid.xaxis.set_major_formatter(FuncFormatter(lambda v, _: f"${v:,.0f}B"))
    idata.titles(mid, f"전환사채 원금 ${total/B:,.2f}B 을 현재가와의 거리로 가르면",
                 f"원금의 {far/total*100:,.0f}% 는 전환가가 현재가의 3배 이상이다. "
                 "이들은 희석 위험이 아니라 만기에 현금으로 갚아야 하는 "
                 "순수 차입금이다", size=13)

    # --- 아래: 상한 vs 실제 ----------------------------------------------
    call_shares, fwd_shares = disc.deliverable_shares(price)
    bars = [
        ("AGM 결의안 상한", disc.buyback_cap(), idata.GRID,
         f"캡드콜 {disc.BUYBACK_CAP_CALLS/M:,.0f}M + "
         f"선불선도 {disc.BUYBACK_CAP_FORWARD/M:,.1f}M · 법적 천장이고 예상치가 아니다"),
        ("현재가에서 실제", call_shares + fwd_shares, idata.CLOUD_COLOR,
         f"캡드콜 순액결제 {call_shares/M:,.1f}M (6개 중 "
         f"{sum(1 for r in data if r['call'] > 0)}개만 내가격) + "
         f"선불선도 {fwd_shares/M:,.1f}M (전액 선불 완료, {disc.PREPAID_FORWARD_SETTLE})"),
    ]
    ys_b = list(range(len(bars)))[::-1]
    for y, (name, value, color, note) in zip(ys_b, bars):
        bottom.barh([y], [value / M], height=0.40, color=color, zorder=3)
        bottom.annotate(idata.tex_safe(
            f"{value/M:,.1f}M주   발행주식의 {value/shares_now*100:,.1f}%"),
            (value / M, y), xytext=(9, 1), textcoords="offset points",
            va="center", fontsize=12.5, fontweight="bold",
            color=idata.INK_PRIMARY)
        bottom.annotate(idata.tex_safe(note), (0, y), xytext=(4, -20),
                        textcoords="offset points", va="center", fontsize=9,
                        color=idata.INK_SECONDARY)
    bottom.set_yticks(ys_b)
    bottom.set_yticklabels([b[0] for b in bars], fontsize=11.5)
    bottom.set_ylim(-0.75, len(bars) - 0.3)
    bottom.set_xlim(0, disc.buyback_cap() / M * 1.42)
    bottom.grid(axis="y", visible=False)
    bottom.grid(axis="x", color=idata.GRID, linewidth=0.8, zorder=0)
    bottom.xaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:,.0f}M주"))
    gap = disc.buyback_cap() / (call_shares + fwd_shares)
    idata.titles(bottom, "AGM이 승인한 상한과 실제로 돌아올 주식",
                 f"상한이 실제의 {gap:,.0f}배다. 캡드콜은 순액결제라 "
                 "명목 주식수가 아니라 내가격 폭만큼만 돌아오고, "
                 f"지금은 그 폭이 좁다 — 외가격 {sum(1 for r in data if r['call'] == 0)}개는 "
                 "0주다", size=13)

    idata.footer(fig, "출처: SEC EDGAR 10-Q 차입 주석 (원금) · 2026 AGM 위임장 "
                      "Proposal 2·3 (전환가·상한·주식수) · 8-K Item 5.07 (투표)    "
                      "캡드콜 수령 주식은 현재가 기준 순액결제 계산값이다")
    fig.savefig(out_path, facecolor=idata.SURFACE)
    print(f"저장 {out_path}")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--refresh", action="store_true")
    ap.add_argument("--out", default=str(idata.OUT_DIR / "converts.png"))
    args = ap.parse_args()

    price_date, price = idata.latest(idata.price(args.refresh))
    _, shares_now = idata.shares_outstanding(args.refresh)[-1]
    draw(price, price_date, shares_now, args.out)

    data = rows(price)
    print(f"\n현재 주가 ${price:,.2f} ({price_date}) · "
          f"발행주식 {shares_now/M:,.1f}M주")
    print(f"\n{'시리즈':20} {'원금':>8} {'전환가':>8} {'상한':>8} "
          f"{'배수':>6} {'상태':>6} {'캡드콜':>9} {'순희석':>9}")
    for r in data:
        c = r["c"]
        print(f"{c.name:20} {c.principal/M:7,.0f}M {c.conv_price:8,.2f} "
              f"{c.cap_price:8,.2f} {r['ratio']:5,.1f}x "
              f"{'내가격' if r['in_money'] else '외가격':>6} "
              f"{r['call']/M:8,.2f}M {r['net']/M:8,.2f}M")
    print(f"{'합계':20} {disc.conv_principal()/M:7,.0f}M "
          f"{disc.conv_avg_price():8,.2f} {'':8} {'':6} {'':6} "
          f"{sum(r['call'] for r in data)/M:8,.2f}M "
          f"{sum(r['net'] for r in data)/M:8,.2f}M")
    print(f"  (합계 행의 전환가는 가중평균이다 — 이 저장소가 쓰지 않는 숫자)")

    close = sum(r["c"].principal for r in data if r["ratio"] <= NEAR)
    far = disc.conv_principal() - close
    print(f"\n원금 분포")
    print(f"  현재가 사정권 ({NEAR:,.1f}배 안)  ${close/M:7,.0f}M  "
          f"{close/disc.conv_principal()*100:4,.1f}%")
    print(f"  현재가의 3~5배              ${far/M:7,.0f}M  "
          f"{far/disc.conv_principal()*100:4,.1f}%  → 만기에 현금 상환")

    call_shares, fwd = disc.deliverable_shares(price)
    print(f"\nAGM 결의안 (2026-11-24 통과, {disc.AGM_FILED} 8-K 제출) "
          f"[{disc.AGM_SRC}]")
    for name, (yes, no, abstain) in disc.AGM_VOTES.items():
        print(f"  {name:22} 찬성 {yes:>12,}  반대 {no:>9,}  "
              f"기권 {abstain:>7,}  ({yes/(yes+no)*100:.1f}%)")
    print(f"  의결권 미행사            {disc.AGM_BROKER_NONVOTES:>12,}")
    print(f"\n  결의안 상한   {disc.buyback_cap()/M:7,.1f}M주  "
          f"발행주식의 {disc.buyback_cap()/shares_now*100:4,.1f}%")
    print(f"  현재가에서 실제  {(call_shares+fwd)/M:7,.1f}M주  "
          f"발행주식의 {(call_shares+fwd)/shares_now*100:4,.1f}%  "
          f"(캡드콜 {call_shares/M:,.1f}M + 선불선도 {fwd/M:,.1f}M)")
    print(f"\n호주 회사법 257D조는 특정 주주로부터의 선택적 자사주 취득에 "
          f"주주 승인을 요구하고,\n그 승인은 12개월만 유효하다 — 2025 AGM "
          f"에서도 같은 결의를 받았고 만료돼 다시 물은 것이다.")


if __name__ == "__main__":
    idata.use_korean_font()
    main()
