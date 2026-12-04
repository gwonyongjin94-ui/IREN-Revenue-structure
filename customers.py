#!/usr/bin/env python3
"""고객 집중도 — 세 곳이 매출의 70%다.

자본이 가장 큰 제약처럼 보이지만, $4B ARR 구간은 회사가 "계약됐고 자금도
됐다"고 못박은 구간이다. 그 구간에서 남는 위험은 돈이 아니라 **계약 상대**다.

이 집중도는 1년 만에 생겼다. Q1 FY2026 에는 매출의 10%를 넘는 고객이 **하나도
없었다**. 10-Q 표의 그 해 칸이 전부 별표(*)인 이유다. 한 해 뒤 세 곳이 70%를
가져간다. 채굴은 비트코인 네트워크에 팔았으니 고객이랄 게 없었고, AI 클라우드는
소수의 대형 계약으로 판다 — 사업을 바꾸면서 같이 따라온 성질이다.

잔고는 매출보다 더 집중돼 있다. Microsoft $9.7B 와 NVIDIA $3.4B 둘이 잔고
$20.3B 의 65%다.

아래 민감도는 **CAPEX를 줄이지 않는다.** 설비는 이미 약정돼 있어 고객이
빠져도 돈은 그대로 나간다. 그게 이 구조의 핵심이다 — 매출만 사라진다.

위     고객 집중도가 1년 만에 생겼다
가운데  잔고는 매출보다 더 집중돼 있다
아래   고객 하나가 빠지면 주당가치가 어떻게 되나

데이터 출처: SEC EDGAR 10-Q 매출 주석 (집중도·지역) · FY2026 10-K (계약 금액)

사용 예:
  python customers.py
"""

from __future__ import annotations

import argparse
from dataclasses import replace

from matplotlib.ticker import FuncFormatter, MultipleLocator

import iren_data as idata
import disclosures as disc
import valuation as val

B = 1e9
M = 1e6

# 10-Q 표의 전년 칸은 숫자가 아니라 별표다 — "10% 미만이라 표시하지 않음".
# 값이 없는 것과 0인 것은 다르므로 주석으로 남긴다.
PRIOR_NOTE = "10% 넘는 고객 없음"


def concentration(refresh: bool = False) -> list[tuple[str, float]]:
    """(고객 표기, 매출 비중 %). 공시는 알파벳으로만 가린다."""
    f = next(x for x in idata.filings(refresh) if x["form"] in ("10-Q", "10-K"))
    t = idata.rfile(f["acc"], r"Concentration of Risk", refresh)
    out = []
    for ctx, lab, vals in t.rows:
        if "concentration risk" in lab.lower() and vals and vals[0]:
            out.append((ctx.strip(), vals[0]))
    return sorted(out, key=lambda r: -r[1])


def geography(refresh: bool = False) -> dict[str, tuple[float, float]]:
    """지역 → (이번 분기, 전년 동기). 집중도가 왜 생겼는지 보여주는 방증."""
    f = next(x for x in idata.filings(refresh) if x["form"] == "10-Q")
    t = idata.rfile(f["acc"], r"Disaggregation of Revenue by Geographical", refresh)
    out = {}
    for ctx, lab, vals in t.rows:
        if ctx and len(vals) >= 2 and vals[0] is not None:
            out[ctx.strip()] = (vals[0], vals[1] or 0.0)
    return out


def sensitivity(loss_shares, net_debt, shares_now, price, assets):
    """기준 시나리오에서 매출의 일부가 사라지면 주당가치가 어떻게 되나.

    CAPEX 는 그대로 둔다. 설비 투자는 이미 약정돼 있어 고객이 빠진다고 환불
    되지 않는다. 돈은 다 쓰고 매출만 줄어드는 상태가 이 구조의 위험이다.
    """
    base = next(s for s in val.scenarios() if s.name.startswith("기준"))
    out = []
    for loss in loss_shares:
        s = replace(base, arr=base.arr * (1 - loss))
        r = val.evaluate(s, net_debt, shares_now, price, assets)
        out.append((loss, s.arr, r))
    return out


def draw(custs, geo, rows, backlog_total, price, out_path):
    fig, (top, mid, bottom) = idata.figure([0.95, 0.62, 1.15], height=11.6,
                                           width=12.4)
    colors = [idata.CLOUD_COLOR, idata.LEASE_COLOR, idata.PRICE_COLOR]

    # --- 위: 집중도가 1년 만에 생겼다 ------------------------------------
    labels = ["Q1 FY2026", "Q1 FY2027"]
    top.barh([1], [100], height=0.42, color=idata.GRID, zorder=3)
    top.annotate(idata.tex_safe(PRIOR_NOTE), (50, 1), ha="center", va="center",
                 fontsize=12, fontweight="bold", color=idata.INK_SECONDARY,
                 zorder=4)
    left = 0.0
    for (name, pct), color in zip(custs, colors):
        top.barh([0], [pct], left=[left], height=0.42, color=color, zorder=3)
        top.annotate(idata.tex_safe(f"{pct:,.0f}%"), (left + pct / 2, 0),
                     ha="center", va="center", fontsize=13, fontweight="bold",
                     color="white", zorder=4)
        top.annotate(idata.tex_safe(name), (left + pct / 2, -0.30),
                     ha="center", va="top", fontsize=10,
                     color=idata.INK_SECONDARY)
        left += pct
    rest = 100 - left
    top.barh([0], [rest], left=[left], height=0.42, color=idata.GRID, zorder=3)
    top.annotate(idata.tex_safe(f"기타 {rest:,.0f}%"), (left + rest / 2, 0),
                 ha="center", va="center", fontsize=11,
                 color=idata.INK_SECONDARY, zorder=4)
    top.set_yticks([0, 1])
    top.set_yticklabels(labels[::-1], fontsize=11.5)
    top.set_xlim(0, 100)
    top.set_ylim(-0.95, 1.4)
    top.grid(axis="y", visible=False)
    top.grid(axis="x", color=idata.GRID, linewidth=0.8, zorder=0)
    top.xaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:,.0f}%"))
    au, ca = geo.get("Australia", (0, 0)), geo.get("Canada", (0, 0))
    idata.titles(top, "고객 집중도는 1년 만에 생겼다",
                 f"한 해 전에는 매출의 10%를 넘는 고객이 하나도 없었다. "
                 f"지금은 세 곳이 {sum(p for _, p in custs):,.0f}% 다 — "
                 "채굴은 네트워크에 팔아 고객이랄 게 없었고, "
                 "AI 클라우드는 소수의 대형 계약으로 판다")
    top.annotate(idata.tex_safe(
        f"같은 이동이 지역별로도 보인다   "
        f"호주 ${au[1]/M:,.0f}M → ${au[0]/M:,.0f}M (채굴)   ·   "
        f"캐나다 ${ca[1]/M:,.0f}M → ${ca[0]/M:,.0f}M (AI)"),
        (0.0, -0.30), xycoords="axes fraction", xytext=(0, 0),
        textcoords="offset points", fontsize=9.5,
        color=idata.INK_SECONDARY, annotation_clip=False)

    # --- 가운데: 잔고 집중도 ----------------------------------------------
    deals = [("Microsoft", disc.MICROSOFT_CONTRACT.value, idata.CLOUD_COLOR),
             ("NVIDIA", disc.NVIDIA_CONTRACT.value, idata.LEASE_COLOR)]
    named = sum(v for _, v, _ in deals)
    left = 0.0
    for name, value, color in deals + [("나머지 고객 전부",
                                        backlog_total - named, idata.GRID)]:
        mid.barh([0], [value / B], left=[left / B], height=0.42, color=color,
                 zorder=3)
        mid.annotate(idata.tex_safe(f"${value/B:,.1f}B"),
                     ((left + value / 2) / B, 0), ha="center", va="center",
                     fontsize=12.5, fontweight="bold",
                     color="white" if name != "나머지 고객 전부"
                     else idata.INK_SECONDARY, zorder=4)
        mid.annotate(idata.tex_safe(
            f"{name}\n잔고의 {value/backlog_total*100:,.0f}%"),
            ((left + value / 2) / B, -0.30), ha="center", va="top",
            fontsize=9.5, color=idata.INK_SECONDARY, linespacing=1.5)
        left += value
    mid.set_xlim(0, backlog_total / B)
    mid.set_ylim(-1.15, 0.38)
    mid.set_yticks([])
    mid.grid(axis="y", visible=False)
    mid.grid(axis="x", color=idata.GRID, linewidth=0.8, zorder=0)
    mid.xaxis.set_major_locator(MultipleLocator(5))
    mid.xaxis.set_major_formatter(FuncFormatter(lambda v, _: f"${v:,.0f}B"))
    idata.titles(mid, f"잔고 ${backlog_total/B:,.1f}B 는 매출보다 더 집중돼 있다",
                 f"두 계약이 {named/backlog_total*100:,.0f}% 다. "
                 "'투자적격 등급 거래상대 2/3' 는 신용등급 얘기이지 "
                 "집중도 얘기가 아니다", size=13)

    # --- 아래: 민감도 -----------------------------------------------------
    xs = list(range(len(rows)))
    names = ([f"잃지 않음\nARR ${rows[0][1]/B:,.2f}B"]
             + [f"{n} ({p:,.0f}%)\nARR ${arr/B:,.2f}B"
                for (n, p), (_, arr, _) in zip(custs[::-1], rows[1:])])
    values = [max(r.per_share, 0) for _, _, r in rows]
    bar_colors = [idata.LEASE_COLOR] + [idata.DEBT_COLOR] * (len(rows) - 1)
    bottom.bar(xs, values, width=0.5, color=bar_colors, zorder=3)
    ceiling = max(values) * 1.32
    for x, (loss, arr, r), v in zip(xs, rows, values):
        bottom.annotate(idata.tex_safe(f"${v:,.2f}"), (x, v), xytext=(0, 8),
                        textcoords="offset points", ha="center", fontsize=14,
                        fontweight="bold", color=idata.INK_PRIMARY, zorder=6,
                        bbox=dict(boxstyle="round,pad=0.18", fc=idata.SURFACE,
                                  ec="none"))
        if r.floor_bound:
            bottom.annotate(idata.tex_safe("자산 하한이 값을 정한다"), (x, 0),
                            xycoords=("data", "axes fraction"),
                            xytext=(0, -52), textcoords="offset points",
                            ha="center", fontsize=9,
                            color=idata.INK_SECONDARY, annotation_clip=False)
    bottom.axhline(price, color=idata.PRICE_COLOR, linewidth=1.8,
                   linestyle=(0, (5, 3)), zorder=5)
    bottom.annotate(idata.tex_safe(f"현재 주가 ${price:,.2f}"), (1.0, price),
                    xycoords=("axes fraction", "data"), xytext=(-6, 7),
                    textcoords="offset points", ha="right", fontsize=10.5,
                    color=idata.PRICE_COLOR, fontweight="bold")
    bottom.set_xticks(xs)
    bottom.set_xticklabels(names, fontsize=10.5, linespacing=1.5)
    bottom.tick_params(axis="x", pad=8)
    bottom.set_ylim(0, ceiling)
    bottom.set_xlim(-0.6, len(rows) - 0.4)
    bottom.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"${v:,.0f}"))
    smallest = rows[1]
    idata.titles(bottom, "기준 시나리오에서 고객 하나가 빠지면",
                 f"가장 작은 고객({custs[-1][1]:,.0f}%)만 빠져도 주당 "
                 f"${rows[0][2].per_share:,.2f} 에서 "
                 f"${smallest[2].per_share:,.2f} 로 내려와 현재 주가 아래가 된다. "
                 "CAPEX 는 이미 약정돼 줄지 않는다 — 돈은 다 쓰고 매출만 사라진다",
                 size=13)

    idata.footer(fig, "출처: SEC EDGAR Q1 FY27 10-Q 매출 주석 (집중도·지역별) · "
                      "FY2026 10-K (Microsoft·NVIDIA 계약 금액)    "
                      "민감도는 기준 시나리오의 ARR만 줄이고 CAPEX는 그대로 둔 값")
    fig.savefig(out_path, facecolor=idata.SURFACE)
    print(f"저장 {out_path}")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--refresh", action="store_true")
    ap.add_argument("--out", default=str(idata.OUT_DIR / "customers.png"))
    args = ap.parse_args()

    custs = concentration(args.refresh)
    geo = geography(args.refresh)
    bl = idata.backlog(args.refresh)
    bs = idata.balance_sheet(args.refresh)
    _, price = idata.latest(idata.price(args.refresh))
    _, shares_now = idata.shares_outstanding(args.refresh)[-1]

    losses = [0.0] + [p / 100 for _, p in custs[::-1]]
    rows = sensitivity(losses, bs["net_debt"], shares_now, price, bs["ppe"])
    draw(custs, geo, rows, bl.total, price, args.out)

    print(f"\n고객 집중도 (Q1 FY2027 매출 기준)")
    for name, pct in custs:
        print(f"  {name:12} {pct:5,.0f}%")
    print(f"  {'세 곳 합계':12} {sum(p for _, p in custs):5,.0f}%")
    print(f"  전년 동기: {PRIOR_NOTE} (10-Q 표의 그 해 칸이 전부 별표)")

    print(f"\n지역별 매출 — 같은 이동이 보인다")
    for name, (now, before) in sorted(geo.items(), key=lambda kv: -kv[1][0]):
        print(f"  {name:20} ${before/M:6,.0f}M → ${now/M:6,.0f}M")

    named = disc.MICROSOFT_CONTRACT.value + disc.NVIDIA_CONTRACT.value
    print(f"\n잔고 ${bl.total/B:,.2f}B 의 집중도")
    print(f"  Microsoft  ${disc.MICROSOFT_CONTRACT.value/B:5,.2f}B  "
          f"{disc.MICROSOFT_CONTRACT.value/bl.total*100:4,.0f}%  "
          f"[{disc.MICROSOFT_CONTRACT.src}]")
    print(f"  NVIDIA     ${disc.NVIDIA_CONTRACT.value/B:5,.2f}B  "
          f"{disc.NVIDIA_CONTRACT.value/bl.total*100:4,.0f}%  "
          f"[{disc.NVIDIA_CONTRACT.src}]")
    print(f"  두 계약 합  ${named/B:5,.2f}B  {named/bl.total*100:4,.0f}%")

    print(f"\n기준 시나리오 민감도 (CAPEX 고정, 현재 주가 ${price:,.2f})")
    for (loss, arr, r), label in zip(rows, ["잃지 않음"] +
                                     [n for n, _ in custs[::-1]]):
        flag = "  [자산 하한]" if r.floor_bound else ""
        print(f"  {label:12} 매출 -{loss*100:4,.0f}%  ARR ${arr/B:5,.2f}B  "
              f"EBITDA ${r.ebitda/B:5,.2f}B  주당 ${r.per_share:6,.2f}  "
              f"({r.per_share/price - 1:+4.0%}){flag}")
    print("\n투자 판단이나 권유가 아니다.")


if __name__ == "__main__":
    idata.use_korean_font()
    main()
