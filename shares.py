#!/usr/bin/env python3
"""주식수는 어디서 늘었나 — 전환사채가 아니라 증자다.

희석을 전환사채에서 찾으면 이미 일어난 희석을 놓친다. 전환사채는 아직 한 주도
주식이 되지 않았고 원금의 93%는 전환가가 현재가의 3배 위다 (converts.py). 그
사이 주식수는 FY2023 말 6,475만 주에서 4억 2,436만 주가 됐다. **6.6배**다.

자본변동표가 그 증가를 원인별로 갈라 놓는다. 세 갈래뿐이다.

  ATM 증자    시장에 직접 내다 판 주식. 돈이 들어온다
  RSU·옵션    임직원 보상이 주식으로 정산된 것. 돈이 들어오지 않는다
  인수 대가    Nostrum·Mirantis 를 주식으로 샀다. 돈 대신 지분을 줬다

그런데 "희석됐으니 나쁘다"로 끝내면 절반만 본 것이다. 증자는 **얼마에 팔았는지**
가 같이 와야 한다. FY2026 에 판 1억 991만 주의 함의 발행단가가 $43 이고 지금
주가는 $16 이다. 같은 돈을 오늘 조달하려면 세 배 가까운 주식을 찍어야 한다.

위     기간별 주식수 증가를 원인별로
가운데  얼마에 팔았나 — 조달액과 함의 발행단가
아래   앞으로 남은 희석 — 완전희석까지

데이터 출처: SEC EDGAR 10-K/10-Q 자본변동표 · 현금흐름표 · 표지

사용 예:
  python shares.py
"""

from __future__ import annotations

import argparse
import re
from dataclasses import dataclass, field

from matplotlib.ticker import FuncFormatter

import iren_data as idata
import disclosures as disc

M = 1e6
B = 1e9

# 자본변동표 '(in shares)' 줄을 세 갈래로 가른다. 라벨이 공시마다 바뀐다 —
# 10-K는 'Issuance of ordinary shares', 10-Q는 'at-the-market offering, net'.
CATEGORIES = [
    ("인수 대가", r"acquisition", idata.PRICE_COLOR),
    ("RSU · 스톡옵션", r"restricted stock unit|stock options?", idata.BTC_COLOR),
    ("ATM 증자", r"issuance of ordinary shares|at-the-market", idata.CLOUD_COLOR),
]
# 현금흐름표의 증자 조달액. 역시 이름이 바뀌어 정규식으로 받는다.
PROCEEDS = r"Proceeds from.*(issuance of Ordinary shares|committed equity facility)"

_BEGIN = re.compile(r"beginning balance \(in shares\)", re.I)
_END = re.compile(r"ending balance \(in shares\)", re.I)


@dataclass
class Period:
    start: str                   # 기초 기간말 표기 (R파일의 'at ...' 그대로)
    end: str
    opening: float
    closing: float
    parts: dict = field(default_factory=dict)   # 갈래 → 주식수
    start_on: object = None      # 파싱된 기초일
    end_on: object = None        # 파싱된 기간말

    @property
    def quarter(self):
        """이 기간이 속한 회계분기. 연간이면 그 해 4분기가 된다."""
        return idata.fiscal_quarter(self.end_on) if self.end_on else None

    @property
    def months(self) -> int:
        if not (self.start_on and self.end_on):
            return 0
        return round((self.end_on - self.start_on).days / 30.44)

    @property
    def added(self) -> float:
        return self.closing - self.opening

    def check(self) -> float:
        """기초 + 갈래별 합 − 기말. 0이어야 한다."""
        return self.opening + sum(self.parts.values()) - self.closing


def _label_date(label: str) -> str:
    m = re.search(r"\bat\s+(.+)$", label.strip())
    return m.group(1).strip() if m else label.strip()


def period_label(p: Period) -> str:
    """FY2026 / FY27Q1 처럼 읽히게."""
    q = p.quarter
    if q is None:
        return p.end
    return f"FY{q[0]}" if p.months >= 11 else idata.label(q)


def _classify(label: str) -> str | None:
    for name, pattern, _ in CATEGORIES:
        if re.search(pattern, label, re.I):
            return name
    return None


def _read(table) -> list[Period]:
    """자본변동표 한 장에서 기간들을 읽는다.

    표는 '기초 잔액 → 증감 줄들 → 기말 잔액' 이 순서대로 쌓인 구조다. 10-Q는
    전년 동기 묶음과 당기 묶음을 이어 붙이고, 중간에 연간 잔액이 끼기도 한다.
    그래서 마지막으로 본 잔액을 기초로 삼고 다음 잔액에서 끊는다.
    """
    out: list[Period] = []
    opening, start, parts = None, None, {}
    for _, label, vals in table.rows:
        # 주식수는 자본 구성요소별로 여러 열에 흩어진다. 다른 클래스나 하위 열에
        # 담기는 해가 있어 전부 더해야 롤포워드가 닫힌다.
        total = sum(v for v in vals if v is not None)
        if _BEGIN.search(label) or _END.search(label):
            if opening is not None and parts and total != opening:
                out.append(Period(start, _label_date(label), opening, total,
                                  dict(parts),
                                  idata._parse_date(start),
                                  idata._parse_date(_label_date(label))))
            opening, start, parts = total, _label_date(label), {}
            continue
        if "(in shares" not in label.lower() or not total:
            continue
        name = _classify(label)
        if name:
            parts[name] = parts.get(name, 0.0) + total
    return out


def _chain(periods: list[Period]) -> list[Period]:
    """겹치지 않는 기간만 골라 사슬로 잇는다.

    공시에는 연간 묶음(Jun→Jun)과 그 안의 분기 묶음이 같이 들어 있다. 그냥
    더하면 같은 주식을 두 번 센다. 그래서 가장 이른 기초에서 출발해, 기초가
    현재 잔액과 맞는 기간 중 **가장 멀리 가는 것**을 고르며 전진한다. 연간이
    분기를 이기므로 결과는 회계연도 사슬이 되고, 마지막에만 아직 연간으로
    닫히지 않은 분기가 붙는다.
    """
    if not periods:
        return []
    by_opening: dict[float, list[Period]] = {}
    for p in periods:
        by_opening.setdefault(p.opening, []).append(p)
    out: list[Period] = []
    balance = min(p.opening for p in periods)
    while by_opening.get(balance):
        step = max(by_opening.pop(balance), key=lambda p: p.closing)
        out.append(step)
        balance = step.closing
    return out


def history(refresh: bool = False) -> list[Period]:
    """10-K와 10-Q의 자본변동표를 합쳐, 겹치지 않는 기간 사슬로 돌려준다."""
    seen: dict[str, Period] = {}
    for f in sorted(idata.filings(refresh), key=lambda f: f["period"]):
        try:
            t = idata.rfile(f["acc"], r"Stockholders.{0,3} Equity", refresh)
        except Exception:
            continue
        for p in _read(t):
            # 같은 기간을 여러 공시가 들고 있다. 뒤에 나온 공시가 이긴다.
            seen[f"{p.start}->{p.end}"] = p
    return _chain(sorted(seen.values(), key=lambda p: p.opening))


def proceeds(periods: list[Period], refresh: bool = False) -> dict:
    """기간 → 그 기간의 증자 조달액.

    연간 묶음은 10-K의 12개월 값을, 아직 연간으로 닫히지 않은 분기는
    현금흐름표 누적을 차분한 값을 쓴다. 기간을 회계연도 문자열로 맞추면
    'Jun. 30, 2026'(FY2026)과 'Sep. 30, 2026'(FY2027Q1)이 같은 해로 묶여
    이중계상된다 — 그래서 파싱된 날짜로 분기를 받아 쓴다.
    """
    annual = idata.cashflow_annual(PROCEEDS, refresh)
    quarterly = idata.cashflow_quarterly(PROCEEDS, refresh)
    out = {}
    for p in periods:
        q = p.quarter
        if q is None:
            continue
        out[id(p)] = annual.get(q[0]) if p.months >= 11 else quarterly.get(q)
    return out


def draw(periods, money, price, shares_now, out_path):
    fig, (top, mid, bottom) = idata.figure([1.3, 1.0, 0.72], height=11.4,
                                           width=12.4)
    xs = list(range(len(periods)))
    names = [period_label(p) for p in periods]

    # --- 위: 원인별 증가 --------------------------------------------------
    floor = [0.0] * len(periods)
    for name, _, color in CATEGORIES:
        vals = [p.parts.get(name, 0.0) / M for p in periods]
        if not any(vals):
            continue
        top.bar(xs, vals, bottom=floor, width=0.56, color=color, zorder=3,
                label=name)
        floor = [f + v for f, v in zip(floor, vals)]
    for x, p, f in zip(xs, periods, floor):
        top.annotate(idata.tex_safe(
            f"+{p.added/M:,.1f}M\n→ {p.closing/M:,.1f}M"),
            (x, f), xytext=(0, 7), textcoords="offset points", ha="center",
            fontsize=10, fontweight="bold", color=idata.INK_PRIMARY,
            linespacing=1.45)
    top.set_xticks(xs)
    top.set_xticklabels(names, fontsize=11)
    top.set_ylim(0, max(floor) * 1.34)
    stub = shares_now - periods[-1].closing
    if stub > 0:
        top.annotate(idata.tex_safe(
            f"+ 표지 기준 {stub/M:,.1f}M 주가 더 있다 → {shares_now/M:,.1f}M\n"
            "(Sep. 30 이후, 아직 자본변동표로 공시되지 않은 구간)"),
            (1.0, 1.0), xycoords="axes fraction", xytext=(-4, -12),
            textcoords="offset points", ha="right", va="top", fontsize=9.5,
            color=idata.INK_SECONDARY, linespacing=1.5)
    top.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:,.0f}M주"))
    top.legend(loc="upper left", frameon=False, fontsize=10.5, ncol=3)
    first, last = periods[0], periods[-1]
    atm = sum(p.parts.get("ATM 증자", 0.0) for p in periods)
    idata.titles(top, "주식수는 어디서 늘었나",
                 f"FY{first.quarter[0] - 1} 말 {first.opening/M:,.1f}M → "
                 f"지금 {shares_now/M:,.1f}M 로 "
                 f"{shares_now/first.opening:,.1f}배가 됐다. "
                 f"늘어난 {(last.closing-first.opening)/M:,.0f}M 주 가운데 "
                 f"{atm/(last.closing-first.opening)*100:,.0f}% 가 ATM 증자다 — "
                 "전환사채는 아직 한 주도 들어오지 않았다")

    # --- 가운데: 얼마에 팔았나 --------------------------------------------
    pairs = [(period_label(p), money.get(id(p)), p.parts["ATM 증자"])
             for p in periods
             if p.parts.get("ATM 증자") and money.get(id(p))]
    xs_m = list(range(len(pairs)))
    mid.bar(xs_m, [v / B for _, v, _ in pairs], width=0.5,
            color=idata.LEASE_COLOR, zorder=3)
    twin = mid.twinx()
    implied = [v / n for _, v, n in pairs]
    twin.plot(xs_m, implied, color=idata.PRICE_COLOR, linewidth=2.2, zorder=5,
              marker="o", markersize=6)
    twin.axhline(price, color=idata.MINING_COLOR, linewidth=1.6,
                 linestyle=(0, (5, 3)), zorder=4)
    twin.annotate(idata.tex_safe(f"현재 주가 ${price:,.2f}"), (1.0, price),
                  xycoords=("axes fraction", "data"), xytext=(-6, 7),
                  textcoords="offset points", ha="right", fontsize=10,
                  color=idata.MINING_COLOR, fontweight="bold")
    # 막대 수치는 축 라벨로 내린다. 막대 위에 두면 단가 선과 겹친다 —
    # FY2023 처럼 막대가 거의 0인 해에서 특히 심하다.
    for x, ip in zip(xs_m, implied):
        twin.annotate(idata.tex_safe(f"${ip:,.2f}"), (x, ip), xytext=(0, 11),
                      textcoords="offset points", ha="center", fontsize=11.5,
                      fontweight="bold", color=idata.PRICE_COLOR)
    mid.set_xticks(xs_m)
    mid.set_xticklabels(
        [idata.tex_safe(f"{name}\n${v/B:,.2f}B · {n/M:,.1f}M주")
         for name, v, n in pairs], fontsize=10, linespacing=1.6)
    mid.set_ylim(0, max(v for _, v, _ in pairs) / B * 1.34)
    twin.set_ylim(0, max(max(implied), price) * 1.42)
    mid.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"${v:,.0f}B"))
    twin.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"${v:,.0f}"))
    twin.grid(False)
    for side in ("top", "right", "left", "bottom"):
        twin.spines[side].set_visible(False)
    best = max(pairs, key=lambda r: r[1])
    idata.titles(mid, "얼마에 팔았나 — 조달액(막대)과 함의 발행단가(선)",
                 f"{best[0]} 에 ${best[1]/B:,.1f}B 을 주당 "
                 f"${best[1]/best[2]:,.0f} 에 팔았다. 지금 주가 ${price:,.2f} 의 "
                 f"{best[1]/best[2]/price:,.1f}배다 — 같은 돈을 오늘 조달하면 "
                 f"{best[2]*(best[1]/best[2]/price)/M:,.0f}M 주를 찍어야 한다",
                 size=13)

    # --- 아래: 앞으로 남은 희석 -------------------------------------------
    dil = idata.dilution()
    steps = [
        ("현재 발행주식", shares_now, idata.CLOUD_COLOR, "2026-10-30 표지"),
        ("RSU · 스톡옵션", dil.get("Restricted stock units", 0)
         + dil.get("Stock options", 0), idata.BTC_COLOR, "베스팅 예정"),
        ("NVIDIA 투자권리", dil.get("Investment Rights", 0), idata.PRICE_COLOR,
         f"GPU {disc.NVIDIA_GPU_RIGHT.value/1e4:,.0f}만 대 조건"),
        ("전환사채", dil.get("Convertible notes", 0), idata.DEBT_COLOR,
         "6개 중 5개가 외가격"),
    ]
    left = 0.0
    # 가운데 두 토막이 좁아 라벨이 서로 밟는다. 위아래로 엇갈려 앉힌다.
    drops = [-0.30, -0.78, -0.30, -0.78]
    for (name, value, color, note), drop in zip(steps, drops):
        bottom.barh([0], [value / M], left=[left / M], height=0.44,
                    color=color, zorder=3,
                    alpha=0.42 if name == "전환사채" else 1.0)
        bottom.annotate(idata.tex_safe(f"{value/M:,.0f}M"),
                        ((left + value / 2) / M, 0), ha="center", va="center",
                        fontsize=11.5, fontweight="bold", color="white",
                        zorder=4)
        bottom.annotate(idata.tex_safe(f"{name}\n{note}"),
                        ((left + value / 2) / M, drop), ha="center", va="top",
                        fontsize=9.5, color=idata.INK_SECONDARY,
                        linespacing=1.5,
                        bbox=dict(boxstyle="round,pad=0.25", fc=idata.SURFACE,
                                  ec="none"))
        left += value
    bottom.set_xlim(0, left / M)
    bottom.set_ylim(-1.5, 0.4)
    bottom.set_yticks([])
    bottom.grid(axis="y", visible=False)
    bottom.grid(axis="x", color=idata.GRID, linewidth=0.8, zorder=0)
    bottom.xaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:,.0f}M주"))
    idata.titles(bottom, "앞으로 남은 희석 — 완전희석까지",
                 f"전부 주식이 되면 {left/M:,.0f}M 주로 현재의 "
                 f"{left/shares_now:,.2f}배가 된다. 다만 맨 오른쪽 "
                 f"{dil.get('Convertible notes', 0)/M:,.0f}M 은 주가가 3배 넘게 "
                 "올라야 들어오고, 그때는 주가가 올라서 들어오는 것이다", size=13)

    idata.footer(fig, "출처: SEC EDGAR 10-K/10-Q 자본변동표 (원인별 주식수) · "
                      "현금흐름표 (조달액) · 표지 (현재 주식수)    "
                      "함의 발행단가는 '조달액 ÷ ATM 발행 주식수'다")
    fig.savefig(out_path, facecolor=idata.SURFACE)
    print(f"저장 {out_path}")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--refresh", action="store_true")
    ap.add_argument("--out", default=str(idata.OUT_DIR / "shares.png"))
    args = ap.parse_args()

    periods = history(args.refresh)
    money = proceeds(periods, args.refresh)
    _, price = idata.latest(idata.price(args.refresh))
    shares_date, shares_now = idata.shares_outstanding(args.refresh)[-1]
    draw(periods, money, price, shares_now, args.out)

    print(f"\n{'기간':>22} {'기초':>13} {'ATM 증자':>12} {'RSU·옵션':>11} "
          f"{'인수':>11} {'기말':>13} {'검산':>6}")
    for p in periods:
        print(f"{p.start + ' → ' + p.end:>22} {p.opening:13,.0f} "
              f"{p.parts.get('ATM 증자', 0):12,.0f} "
              f"{p.parts.get('RSU · 스톡옵션', 0):11,.0f} "
              f"{p.parts.get('인수 대가', 0):11,.0f} {p.closing:13,.0f} "
              f"{p.check():6,.0f}")
    print(f"{'표지 (' + str(shares_date) + ')':>22} {'':13} {'':12} {'':11} "
          f"{'':11} {shares_now:13,.0f}")
    breaks = [(a.end, b.start) for a, b in zip(periods, periods[1:])
              if a.closing != b.opening]
    print("  사슬 검산:", "끊긴 데 없음" if not breaks else breaks)
    print(f"  마지막 공시 기간말 이후 표지까지 "
          f"+{(shares_now - periods[-1].closing)/M:,.1f}M주 "
          "(아직 자본변동표로 공시되지 않은 구간)")

    first, last = periods[0], periods[-1]
    grew = last.closing - first.opening
    print(f"\n{first.start} {first.opening/M:,.1f}M → "
          f"{shares_date} {shares_now/M:,.1f}M  "
          f"({shares_now/first.opening:,.1f}배)")
    for name, _, _ in CATEGORIES:
        v = sum(p.parts.get(name, 0.0) for p in periods)
        if v:
            print(f"  {name:14} {v/M:8,.1f}M  {v/grew*100:4,.0f}%")

    print(f"\n증자 조달액과 함의 발행단가 (현재 주가 ${price:,.2f})")
    raised = atm = 0.0
    for p in periods:
        v, n = money.get(id(p)), p.parts.get("ATM 증자", 0.0)
        if not (v and n):
            continue
        raised += v
        atm += n
        print(f"  {period_label(p):>7}  ${v/B:5,.2f}B / {n/M:6,.1f}M주 = "
              f"${v/n:6,.2f}  (현재가의 {v/n/price:,.1f}배)")
    print(f"  {'합계':>7}  ${raised/B:5,.2f}B / {atm/M:6,.1f}M주 = "
          f"${raised/atm:6,.2f}")

    dil = idata.dilution(args.refresh)
    fully = shares_now + sum(dil.get(k, 0) for k in
                             ("Restricted stock units", "Stock options",
                              "Investment Rights", "Convertible notes"))
    print(f"\n완전희석 {fully/M:,.0f}M주 (현재의 {fully/shares_now:,.2f}배)")
    print(f"  전환사채 {dil.get('Convertible notes', 0)/M:,.0f}M 은 6개 중 "
          "5개가 외가격이라 지금 주가로는 들어오지 않는다 (converts.py)")


if __name__ == "__main__":
    idata.use_korean_font()
    main()
