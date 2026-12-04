#!/usr/bin/env python3
"""표에서 읽을 수 없는 공시 수치 — 출처를 한 줄씩 적어 둔다.

iren_data.py 는 전부 API에서 가져온다. 그런데 이 사업을 재는 데 꼭 필요한 몇
가지는 재무제표 표에 숫자로 찍히지 않는다. MW당 계약 단가, ARR, 남은 CAPEX
같은 것들이다. 그것들만 여기 모아 둔다. 분기마다 손으로 갱신해야 하므로,
갱신이 필요한 수치와 자동으로 갱신되는 수치가 섞이지 않게 파일을 나눴다.

원칙 두 가지.

  1. 회사가 말한 숫자만 적는다. 애널리스트 추정이나 언론의 해석은 넣지 않는다.
  2. 모든 항목에 `src`를 단다. 출처를 못 적겠으면 그 숫자는 쓰지 않는다.

출처 약칭
  PR-Q1FY27   2026-11-05 Q1 FY27 실적 보도자료 (8-K, EX-99.1,
              accession 0001878848-26-000065)
  10Q-Q1FY27  2026-11-05 10-Q, 2026년 9월 30일 분기
              (accession 0001878848-26-000066)
  10K-FY26    2026-08-27 FY2026 10-K (accession 0001878848-26-000052)
  DEF14A-26   2026-10-13 2026 AGM 위임장 (accession 0001140361-26-039451)
  8K-AGM26    2026-12-01 8-K Item 5.07, 2026-11-24 AGM 투표 결과
              (accession 0001140361-26-046374)
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date


@dataclass(frozen=True)
class Figure:
    value: float
    unit: str
    src: str
    note: str = ""


AS_OF = date(2026, 11, 5)      # 아래 수치들이 말해진 날
PERIOD_END = date(2026, 9, 30)  # 그 수치들의 기준 분기말

# ----------------------------------------------------------------- 운영 규모

# 매출로 가는 체인의 분모. 'IT MW'는 랙에 실제로 들어가는 전력이고, 확보 전력
# (>5GW)이나 파이프라인(>35GW)과는 자리수가 다르다. 섞어 쓰면 밸류에이션이
# 10배 틀린다.
ARR_OPERATING = Figure(1.0e9, "USD/년", "PR-Q1FY27",
                       "CEO 발언 'operating ARR doubled to a billion'. "
                       "정확한 숫자는 공시되지 않았다")
ARR_TARGET = Figure(4.0e9, "USD/년", "PR-Q1FY27",
                    "'fully contracted and fully funded'. 0.3GW(IT) 프로그램에 대응. "
                    "달성 시점은 2027-01-31, 2027년 2월 말까지 밀릴 수 있다고 명시")
ARR_TARGET_DATE = date(2027, 1, 31)
ARR_TARGET_SLIP_DATE = date(2027, 2, 28)

IT_MW_FOR_TARGET = Figure(300, "MW(IT)", "PR-Q1FY27",
                          "$4B ARR 목표가 대응하는 용량 (각주 5)")
IT_MW_TARGET_CY2027 = Figure(800, "MW(IT)", "PR-Q1FY27",
                             "2027 역년 말 목표 (각주 12). 추가 CAPEX가 필요할 수 있다고 명시")
# '용량'이라 불리는 숫자가 여섯 개다. 정의와 출처가 제각각이라 섞으면 안 된다.
POWER_SECURED = Figure(5.0, "GW", "10K-FY26",
                       "2026-06-30 기준 '계통연계 계약, 합의서(letters of agreement) "
                       "또는 그에 준하는 것'이 걸린 총 전력. 전부 확정 계약은 아니다")
PIPELINE = Figure(35.0, "GW", "PR-Q1FY27",
                  "개발 파이프라인. 회사가 투기적 총량이라고 명시했다. "
                  "같은 것을 FY2026 10-K는 'multi-GW'라고만 적는다")
NVIDIA_PARTNERSHIP = Figure(5.0, "GW", "10K-FY26",
                            "NVIDIA와의 전략적 제휴로 '시간을 두고' 배치할 수 있는 "
                            "DSX 정렬 AI 인프라 상한. 비구속적이라고 명시")
NVIDIA_GPU_RIGHT = Figure(600_000, "대", "10K-FY26",
                          "NVIDIA 투자권리가 걸린 GPU 인도 상한. 최대 $2.1B 주식 투자권")

# ----------------------------------------------------------------- 계약 단가

# 분기 후 체결된 두 계약의 MW(IT)당 연매출. 밸류에이션의 핵심 가정이 이 범위다.
REVENUE_PER_MW_SHORT = Figure(40e6, "USD/MW(IT)/년", "PR-Q1FY27",
                              "분기 후 체결한 단기 계약")
REVENUE_PER_MW_5Y = Figure(22e6, "USD/MW(IT)/년", "PR-Q1FY27",
                           "분기 후 체결한 5년 계약. 고객 선급금이 관련 GPU CAPEX의 "
                           "90%를 덮는다")
PRICING_CHANGE_3Y = Figure(0.11, "비율", "PR-Q1FY27", "3년 계약 단가, ARR 가중 (각주 6)")
PRICING_CHANGE_5Y = Figure(0.12, "비율", "PR-Q1FY27", "5년 계약 단가, ARR 가중 (각주 6)")

# ----------------------------------------------------------------- 수익성

AI_CLOUD_GROSS_MARGIN = Figure(0.86, "비율", "PR-Q1FY27", "Q1 FY27 AI 클라우드 매출총이익률")
ADJ_EBITDA = {              # 회계연도·분기 → (조정 EBITDA, 마진)
    (2027, 1): (66e6, 0.29),
    (2026, 4): (19e6, 0.14),
}
ADJ_EBITDA_SRC = "PR-Q1FY27"
CASH_OPEX = {               # SG&A + R&D − 주식보상
    (2027, 1): 118e6,
    (2026, 4): 85e6,
}
CASH_OPEX_GUIDE_NEXT = (50e6, 60e6)   # Q2 FY27 증가폭 가이던스
CASH_OPEX_SRC = "PR-Q1FY27"

DC_ASSET_LIFE_YEARS = Figure(20, "년", "PR-Q1FY27",
                             "$6B 데이터센터 자산의 내용연수 (각주 10)")
DC_ASSETS = Figure(6.0e9, "USD", "PR-Q1FY27", "건물·건설중자산·토지 순액")

# ----------------------------------------------------------------- 자금

# FY27 남은 CAPEX와 그 조달 계획. '$9B 확보 / $6B 미확보'의 간격이 이 회사
# 주가의 변동성을 설명하는 가장 큰 변수다.
CAPEX_REMAINING_FY27 = Figure(15.0e9, "USD", "PR-Q1FY27",
                              "2026-09-30 기준 FY27 남은 CAPEX, 데이터센터와 GPU 합계 (각주 11)")
FUNDING_COMMITTED = Figure(9.0e9, "USD", "PR-Q1FY27",
                           "현금 + 약정된 GPU 금융 + 고객 선급금 (각주 12)")
FUNDING_TARGET = Figure(6.0e9, "USD", "PR-Q1FY27",
                        "GPU 금융·선급금·데이터센터 금융 등으로 '목표'하는 금액. "
                        "'subject to market conditions' 라고 명시 (각주 12)")

BACKLOG_INVESTMENT_GRADE = Figure(2 / 3, "비율", "PR-Q1FY27",
                                  "수주잔고 중 투자적격 등급 거래상대 비중, 약 2/3")

# ----------------------------------------------------------------- 사업 전환

# Microsoft 계약($9.7B)이 걸린 Childress 내 네 개 동. 인도 진척이 이 회사
# 실행력을 재는 가장 구체적인 눈금이다.
HORIZON_TOTAL = 4
HORIZON_DELIVERED = 1
HORIZON_SRC = "10K-FY26"
HORIZON_NOTE = ("Horizon 1은 2026년 8월 Microsoft 인도·검수 완료. "
                "Horizon 2~4는 2026년 4분기 단계 인도 목표이고, "
                "유예기간은 2027년 2분기 초까지다")
MICROSOFT_CONTRACT = Figure(9.7e9, "USD", "10K-FY26",
                            "2025년 11월 체결, 5년 평균 기간. Horizon 1~4")
NVIDIA_CONTRACT = Figure(3.4e9, "USD", "10K-FY26",
                         "2026년 5월 체결, 5년 클라우드 서비스 계약")

MINING_IMPAIRMENT_FY26 = Figure(638.8e6, "USD", "10K-FY26",
                                "FY2026 자산손상. 채굴기 폐기가 대부분")
CUSTOMER_COUNT = Figure(15, "개", "PR-Q1FY27",
                        "NVIDIA, Microsoft 외 13개사와 계약")

# ---------------------------------------------- 전환사채와 희석방지 장치

# 차입 $10.2B 중 $6.7B 이 전환사채다. 그런데 "전환사채 $6.7B, 희석 1.27억주"
# 로 묶어 놓으면 평균 전환가 $53 이 나오고, 거기서 "주가가 $53 을 넘으면
# 희석된다"는 하나의 문턱이 생긴다. 그게 틀렸다.
#
# 여섯 시리즈의 전환가가 $13.64 부터 $85.63 까지 흩어져 있다. 2025년 하반기
# 주가 급등 구간에 발행한 네 시리즈는 전환가가 현재가의 3~5배이고, 이들이
# 원금의 93%다. 평균 하나로 뭉개면 "전부 전환" 아니면 "전부 부채" 두 가지
# 결말만 남는데, 실제로는 시리즈별로 따로 갈린다.
#
# 각 시리즈에는 캡드콜(IREN이 사 둔 콜옵션)이 붙어 있어 전환 시 희석을
# 일부 되돌린다. 캡드콜 행사가는 그 시리즈의 전환가와 같고, 상한까지만
# 보호한다. 2026-11-24 AGM에서 주주가 승인해 이제 현금 대신 주식으로
# 받을 수 있다 — 그 승인이 희석에 실제로 의미를 갖는 지점이다.

@dataclass(frozen=True)
class Convert:
    """전환사채 한 시리즈와 거기 붙은 캡드콜."""
    name: str           # 표기용
    coupon: float       # 표면금리
    maturity: date
    issued: date
    principal: float    # 2026-09-30 기준 잔액 [10Q-Q1FY27]
    shares: float       # 전환 시 발행 주식수 [DEF14A-26]
    conv_price: float   # 전환가 = 캡드콜 행사가 [DEF14A-26]
    cap_price: float    # 캡드콜 상한 [DEF14A-26]
    call_shares: float  # 캡드콜 명목 주식수 [DEF14A-26]
    call_expiry: str    # 캡드콜 자동행사 시점
    note: str = ""


# 원금은 10-Q 차입 주석, 나머지는 위임장 Proposal 3 본문이다. 전환가 x 기초
# 주식수가 원금과 0.2% 안에서 맞는다 — check()가 매번 확인한다.
CONVERTS = [
    Convert("3.50% / 2029", 0.0350, date(2029, 12, 1), date(2025, 6, 10),
            233e6, 17_114_392, 13.6370, 20.9800, 26_243_572,
            "2029년 11~12월",
            "원금 대부분이 이미 전환·재매입으로 빠졌다. 캡드콜 명목이 "
            "남은 기초주식보다 큰 것도 그 때문이다"),
    Convert("3.25% / 2030", 0.0325, date(2030, 6, 15), date(2024, 12, 3),
            212e6, 12_630_725, 16.8090, 25.8600, 26_176_436,
            "2030년 5~6월",
            "최초 전환사채. 역시 원금 대부분이 빠졌다"),
    Convert("0.00% / 2031", 0.0000, date(2031, 6, 1), date(2025, 10, 1),
            1_000e6, 11_678_400, 85.6282, 120.1800, 11_678_400,
            "2031년 5~6월",
            "무이자. 주가가 가장 높았던 구간에 발행해 전환가도 가장 높다"),
    Convert("0.25% / 2032", 0.0025, date(2032, 6, 1), date(2025, 12, 1),
            1_150e6, 22_373_595, 51.3999, 82.2400, 22_373_595,
            "2032년 4~5월"),
    Convert("1.00% / 2033 (6월)", 0.0100, date(2033, 6, 1), date(2025, 12, 1),
            1_150e6, 22_373_595, 51.3999, 82.2400, 22_373_595,
            "2033년 4~5월",
            "같은 날 발행한 0.25%/2032 와 전환가가 같고 만기만 1년 길다"),
    Convert("1.00% / 2033 (12월)", 0.0100, date(2033, 12, 1), date(2026, 5, 1),
            3_000e6, 41_054_400, 73.0738, 110.3000, 41_054_400,
            "2033년 10~11월",
            "가장 큰 시리즈. 원금의 44% 가 여기 있다"),
]
CONVERTS_SRC = "10Q-Q1FY27 (원금) · DEF14A-26 Proposal 3 (전환가·상한·주식수)"

# 선불선도 — 전환사채 발행 때 투자자 헤지를 돕기 위해 Citi 와 체결했고,
# 매입대금은 전액 선불이 끝났다. 2030년 정산 때 현금이 아니라 주식으로
# 받을 수 있게 된 것이 AGM 승인의 내용이다.
PREPAID_FORWARD = [
    ("3.25% / 2030 과 함께", date(2024, 12, 3), 5_701_203),
    ("3.50% / 2029 과 함께", date(2025, 6, 10), 8_817_900),
]
PREPAID_FORWARD_SRC = "DEF14A-26 Proposal 2"
PREPAID_FORWARD_SETTLE = "2030년 (Citi 선택으로 조기 정산 가능)"

# 2026 AGM. 호주 회사법 257D조는 특정 주주로부터의 선택적 자사주 취득에
# 주주 승인을 요구하고, 그 승인은 12개월만 유효하다. 2025 AGM 에서도 같은
# 결의를 받았고 만료돼 다시 물은 것이다 — 매년 돌아오는 절차다.
AGM_DATE = date(2026, 11, 24)
AGM_FILED = date(2026, 12, 1)
AGM_SRC = "8K-AGM26"
# (찬성, 반대, 기권) · 특별결의로 찬성 75% 필요 · 상대 은행은 투표 불가
AGM_VOTES = {
    "선불선도 (Proposal 2)": (293_779_457, 305_120, 76_335),
    "캡드콜 (Proposal 3)": (289_018_510, 4_509_003, 94_174),
}
AGM_BROKER_NONVOTES = 110_749_263
BUYBACK_CAP_FORWARD = 14_519_103    # 결의안 상한, Citi 로부터
BUYBACK_CAP_CALLS = 149_899_998     # 결의안 상한, 11개 은행으로부터
SHARES_AT_PROXY = 398_564_854       # 2026-09-18 기준 [DEF14A-26]


# ----------------------------------------------------------------- 사이트

# 용량은 FY2026 10-K Item 2 Properties 표 그대로다. **gross MW**, 즉 사이트의
# 계획 총 전력이고 랙에 들어가는 IT MW가 아니다. 둘을 섞으면 안 된다 —
# $4B ARR 이 대응하는 0.3GW 는 IT 기준이고, 아래 합계 5.6GW 는 gross 기준이다.
#
# 단계는 10-K 표에 열로 들어 있지 않아 Q1 FY27 보도자료의 서술에서 옮겼다.
# 좌표는 사이트가 속한 지명의 대략적 위치다. 필지 좌표가 아니라 지도에서
# 어느 지역인지 보이게 하는 용도다.
#
#   가동    이미 매출을 내고 있는 사이트
#   건설    착공해 짓는 중
#   개발    부지·전력은 확보했고 아직 짓지 않았다

@dataclass(frozen=True)
class Site:
    name: str          # 표기용 이름
    region: str        # 지도 패널 구분
    lat: float
    lon: float
    mw: float          # 계획 총 전력 (gross)
    stage: str         # 가동 | 건설 | 개발
    market: str        # 전력을 어떻게 사는가 — 규제 요금 | 도매 연동
    note: str = ""


SITES = [
    Site("Canal Flats", "북미", 50.15, -115.85, 30, "가동", "규제 요금",
         "최초 사이트. BC Hydro 수력"),
    Site("Prince George", "북미", 53.92, -122.75, 50, "가동", "규제 요금",
         "AI 클라우드 GPU 가동"),
    Site("Mackenzie", "북미", 55.34, -123.09, 80, "가동", "규제 요금",
         "공랭 개조 + 액랭 신규 착공"),
    Site("Childress", "북미", 34.43, -100.20, 750, "가동", "도매 연동",
         "Horizon 1 Microsoft 인도 완료, Horizon 2~4 건설 후반"),
    Site("Sweetwater 1", "북미", 32.47, -100.41, 1400, "건설", "도매 연동",
         "액랭 건설 진행"),
    Site("Sweetwater 2", "북미", 32.30, -100.70, 600, "개발", "도매 연동"),
    Site("Kiowa", "북미", 34.72, -95.90, 1600, "개발", "규제 요금",
         "최대 부지. 오클라호마"),
    Site("Badajoz", "유럽", 38.88, -6.97, 300, "개발", "도매 연동",
         "300MW 토목 인허가"),
    Site("Bundey", "오세아니아", -33.95, 139.45, 800, "개발", "도매 연동",
         "애들레이드 북동 약 125km. 2028년 전력 투입 목표"),
]
SITES_SRC = "10K-FY26 Item 2 (용량) · PR-Q1FY27 (단계)"

STAGE_ORDER = ["가동", "건설", "개발"]

# 전력을 사는 방식. 10-K가 지역별로 나눠 적은 그대로다.
#   규제 요금   BC Hydro(브리티시컬럼비아), Public Service Company of Oklahoma.
#               규제 시장이라 요금제로 산다
#   도매 연동   ERCOT(텍사스)는 경쟁 도매시장이고 회사는 "도매 가격에 연동된
#               시장 기반 계약"으로 산다. 스페인·호주도 도매시장이다
MARKET_ORDER = ["규제 요금", "도매 연동"]
MARKET_SRC = "10K-FY26 Item 1 (전력 조달)"

# 텍사스 SB 6 — 단일 사이트 75MW 초과 부하에 송전 접속비용 분담, 중복 접속 신청
# 공개, 그리드 비상시 백업발전 또는 부하차단 능력 유지를 요구한다. 2025-12-31
# 이후 접속 시설은 ERCOT 지시에 따른 부하 차단용 원격 차단 장비를 달아야 한다.
SB6_THRESHOLD_MW = 75
SB6_SRC = "10K-FY26"


def capacity_by_market() -> dict[str, float]:
    out = {k: 0.0 for k in MARKET_ORDER}
    for s in SITES:
        out[s.market] += s.mw
    return out


def capacity_by_stage() -> dict[str, float]:
    out = {k: 0.0 for k in STAGE_ORDER}
    for s in SITES:
        out[s.stage] += s.mw
    return out


def conv_principal() -> float:
    """전환사채 원금 합계."""
    return sum(c.principal for c in CONVERTS)


def conv_shares() -> float:
    """전환 시 발행될 주식수 합계."""
    return sum(c.shares for c in CONVERTS)


def conv_avg_price() -> float:
    """가중평균 전환가. 이 저장소가 쓰지 않으려는 숫자다 — 비교용으로만 둔다."""
    return conv_principal() / conv_shares()


def capped_call_shares(c: Convert, price: float) -> float:
    """현재가에서 캡드콜 순액결제로 받게 될 주식수.

    캡드콜은 순액결제다. 받는 가치는 명목주식수 x (min(주가, 상한) − 행사가)
    이고, 그걸 주가로 나누면 주식수가 된다. 외가격이면 0이다.
    """
    if price <= 0:
        return 0.0
    payoff = max(0.0, min(price, c.cap_price) - c.conv_price)
    return c.call_shares * payoff / price


def net_new_shares(c: Convert, price: float) -> float:
    """그 시리즈가 전환될 때 늘어나는 순 주식수 — 캡드콜 상계 후.

    상계는 그 시리즈의 기초주식수를 넘지 않게 자른다. 2029·2030 시리즈는
    원금이 재매입으로 줄었는데 캡드콜은 그만큼 해지되지 않아 명목이 기초
    주식보다 크다. 액면대로 쓰면 전환이 주식수를 줄이는 결과가 나오므로
    보수적으로 자른다.
    """
    return max(0.0, c.shares - min(capped_call_shares(c, price), c.shares))


def moneyness(price: float) -> list[tuple[Convert, bool, float]]:
    """(시리즈, 내가격 여부, 현재가 대비 전환가 배수)."""
    return [(c, price > c.conv_price, c.conv_price / price if price else 0.0)
            for c in CONVERTS]


def prepaid_forward_shares() -> float:
    return sum(n for _, _, n in PREPAID_FORWARD)


def buyback_cap() -> float:
    """AGM 결의안이 허용한 자사주 취득 상한 — 법적 천장이고 예상치가 아니다."""
    return BUYBACK_CAP_FORWARD + BUYBACK_CAP_CALLS


def deliverable_shares(price: float) -> tuple[float, float]:
    """현재가에서 실제로 돌아올 주식 (캡드콜 순액결제, 선불선도)."""
    return (sum(capped_call_shares(c, price) for c in CONVERTS),
            prepaid_forward_shares())


def check() -> list[str]:
    """공시 수치끼리 어긋나는 데가 없는지 본다. 손으로 옮긴 값이라 필요하다."""
    problems = []
    implied = ARR_TARGET.value / IT_MW_FOR_TARGET.value / 1e6
    if not 5 <= implied <= 60:
        problems.append(f"$4B ARR / 300MW = MW당 ${implied:.1f}M — 계약 단가 범위를 벗어난다")
    if FUNDING_COMMITTED.value + FUNDING_TARGET.value != CAPEX_REMAINING_FY27.value:
        problems.append("확보 + 목표 조달액이 남은 CAPEX와 맞지 않는다")
    # 전환가 x 기초주식수 = 원금. 둘을 다른 공시에서 옮겨 적었으니 매번 맞춰 본다
    for c in CONVERTS:
        implied = c.conv_price * c.shares
        if abs(implied / c.principal - 1) > 0.01:
            problems.append(
                f"{c.name}: 전환가 x 주식수 = ${implied/1e6:,.0f}M 인데 "
                f"원금은 ${c.principal/1e6:,.0f}M 이다")
    if abs(conv_shares() - 127_225_107) > 1:
        problems.append(
            f"전환 주식수 합계 {conv_shares():,.0f} 가 10-Q 반희석 주석의 "
            "127,225,107 과 다르다")
    if BUYBACK_CAP_CALLS > sum(c.call_shares for c in CONVERTS):
        problems.append("캡드콜 결의안 상한이 명목 주식수 합계보다 크다")
    return problems


if __name__ == "__main__":
    print(f"기준: {PERIOD_END} 분기, {AS_OF} 공시\n")
    rows = [
        ("가동 ARR", ARR_OPERATING), ("목표 ARR", ARR_TARGET),
        ("목표 대응 용량", IT_MW_FOR_TARGET), ("CY2027 용량 목표", IT_MW_TARGET_CY2027),
        ("MW당 단가 (5년)", REVENUE_PER_MW_5Y), ("MW당 단가 (단기)", REVENUE_PER_MW_SHORT),
        ("남은 FY27 CAPEX", CAPEX_REMAINING_FY27), ("확보 자금", FUNDING_COMMITTED),
        ("미확보 자금", FUNDING_TARGET),
    ]
    for name, f in rows:
        v = f"{f.value/1e9:,.2f}B" if f.value > 1e8 else f"{f.value:,.0f}"
        print(f"  {name:18} {v:>10} {f.unit:16} [{f.src}]")
    issues = check()
    print("\n정합성:", "이상 없음" if not issues else "")
    for p in issues:
        print("  ·", p)
