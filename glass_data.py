# -*- coding: utf-8 -*-
"""어젯잔 — AI 6곳이 연말 술자리로 추천한 술, 한 잔의 알코올을 '잔'에 채워 보는 화면.

이 파일에는 GenRank.com 에서 오지 않은 '바깥 자료'만 둔다.
  - 술 목록과 도수(abv)·한 잔 용량: 2026년 국내 유통 제품 라벨·제조사/수입사 표기 기준 (sources 참고)
  - 혈중알코올 계산 상수: Widmark(1932) 분배계수 r(남 0.68 · 여 0.55), 시간당 분해 0.015%p,
    에탄올 밀도 0.789 g/mL
  - 법 기준: 도로교통법 제44조④(0.03% 이상 = 술에 취한 상태), 시행규칙 별표 28(0.03~0.08% 정지 100점,
    0.08% 이상 취소), 제148조의2③(형사처벌)

GenRank.com 데이터(어떤 술을 몇 위로 꼽았는지, 답변 원문)는 서버에서 API 로 읽어 engine 이 붙인다.
"""

from __future__ import annotations

# ---------------------------------------------------------------------------
# 계산 상수 (Widmark)
# ---------------------------------------------------------------------------
ETHANOL_DENSITY = 0.789          # g/mL (20°C)
ELIMINATION_PER_HOUR = 0.015     # %p / 시간 (0.015 g/100mL/h; 문헌 범위 0.010~0.025)
WIDMARK_R = {"m": 0.68, "f": 0.55}
THRESHOLD_STOP = 0.03            # 도로교통법 제44조④ — 이 이상이면 '술에 취한 상태'
THRESHOLD_REVOKE = 0.08          # 시행규칙 별표 28 — 이상이면 면허 취소
DEFAULT_WEIGHT = 70
DEFAULT_SEX = "m"
DEFAULT_GLASSES = 4
DEFAULT_HOURS = 2.0

# ---------------------------------------------------------------------------
# 기준·법령 (화면 아래 근거)
# ---------------------------------------------------------------------------
LAW = [
    {
        "tag": "도로교통법 제44조④",
        "text": "운전이 금지되는 술에 취한 상태의 기준은 운전자의 혈중알코올농도가 0.03퍼센트 이상인 경우로 한다.",
        "url": "https://www.law.go.kr/lsLinkCommonInfo.do?chrClsCd=010202&lsJoLnkSeq=1032817423",
    },
    {
        "tag": "도로교통법 시행규칙 별표 28",
        "text": "0.03% 이상 0.08% 미만 → 운전면허 정지(1년 이내, 벌점 100점). 0.08% 이상 → 운전면허 취소.",
        "url": "https://www.law.go.kr/LSW/flDownload.do?bylClsCd=110201&flSeq=170883961&gubun=",
    },
    {
        "tag": "도로교통법 제148조의2③",
        "text": "0.03~0.08% 미만: 1년 이하 징역 또는 500만원 이하 벌금 · 0.08~0.2% 미만: 1~2년 또는 500만~1,000만원 · 0.2% 이상: 2~5년 또는 1,000만~2,000만원.",
        "url": "https://www.law.go.kr/lsLinkCommonInfo.do?lsJoLnkSeq=1032387695",
    },
    {
        "tag": "Widmark 식 (1932)",
        "text": "혈중알코올% = 100 × (마신 순수 알코올 g) ÷ (체중 g × r) − (0.015 × 마신 뒤 지난 시간). r은 남 0.68, 여 0.55.",
        "url": "https://wsp.wa.gov/breathtest/docs/webdms/Studies_Articles/Widmarks%20Equation%2003-07-2002.pdf",
    },
    {
        "tag": "에탄올 환산",
        "text": "순수 알코올(g) = 잔 부피(mL) × 도수(%) ÷ 100 × 0.789.",
        "url": "https://www.tdcaa.com/wp-content/uploads/DSS-02-Alcohol-Toxicology-For-Prosecutors.pdf",
    },
]

# ---------------------------------------------------------------------------
# 술 목록
#   kind: whisky | soju | beer | wine
#   serving_ml: 화면에서 '한 잔'으로 세는 양
#   aliases: GenRank 응답의 엔티티 이름과 맞춰 보기 위한 이름들 (공백·대소문자 무시)
# ---------------------------------------------------------------------------
KINDS = {
    "whisky": {"label": "위스키·하이볼", "serving": "하이볼 한 잔 = 위스키 30mL", "short": "위스키 30mL"},
    "soju": {"label": "소주·증류주", "serving": "소주 한 잔 = 50mL", "short": "소주 50mL"},
    "beer": {"label": "맥주", "serving": "맥주 한 캔 = 500mL", "short": "맥주 500mL"},
    "wine": {"label": "와인", "serving": "와인 한 잔 = 150mL", "short": "와인 150mL"},
}

DRINKS = [
    # ---- 위스키 (30mL) ----
    {"id": "suntory-kakubin", "name": "산토리 가쿠빈", "kind": "whisky", "abv": 40.0, "serving_ml": 30,
     "aliases": ["산토리 가쿠빈", "산토리 가쿠빈 700ml"]},
    {"id": "suntory-toki", "name": "산토리 토키", "kind": "whisky", "abv": 43.0, "serving_ml": 30,
     "aliases": ["산토리 토키"]},
    {"id": "johnnie-black", "name": "조니워커 블랙 라벨", "kind": "whisky", "abv": 40.0, "serving_ml": 30,
     "aliases": ["조니워커 블랙 라벨", "조니 워커 블랙 라벨", "조니워커 블랙라벨"]},
    {"id": "jim-beam-white", "name": "짐빔 화이트", "kind": "whisky", "abv": 40.0, "serving_ml": 30,
     "aliases": ["Jim Beam White Label", "짐빔 화이트", "짐빔"]},
    {"id": "jameson", "name": "제임슨 스탠다드", "kind": "whisky", "abv": 40.0, "serving_ml": 30,
     "aliases": ["제임슨 스탠다드", "제임슨"]},
    {"id": "hibiki-harmony", "name": "히비키 하모니", "kind": "whisky", "abv": 43.0, "serving_ml": 30,
     "aliases": ["히비키 하모니"]},
    {"id": "chivas-12", "name": "치바스 리갈 12년", "kind": "whisky", "abv": 40.0, "serving_ml": 30,
     "aliases": ["Chivas Regal 12", "치바스 리갈 12"]},
    {"id": "monkey-shoulder", "name": "몽키 숄더", "kind": "whisky", "abv": 40.0, "serving_ml": 30,
     "aliases": ["Monkey Shoulder"]},
    {"id": "dewars-white", "name": "듀어스 화이트 라벨", "kind": "whisky", "abv": 40.0, "serving_ml": 30,
     "aliases": ["듀어스 화이트라벨", "듀어스 화이트 라벨"]},
    {"id": "dewars-12", "name": "듀어스 12년", "kind": "whisky", "abv": 40.0, "serving_ml": 30,
     "aliases": ["Dewar's 12 Year Old"]},
    {"id": "wild-turkey-101", "name": "와일드터키 101", "kind": "whisky", "abv": 50.5, "serving_ml": 30,
     "aliases": ["Wild Turkey 101", "Wild Turkey 101 8년", "와일드터키 101"]},
    {"id": "buffalo-trace", "name": "버팔로 트레이스", "kind": "whisky", "abv": 45.0, "serving_ml": 30,
     "aliases": ["버팔로 트레이스"]},
    {"id": "makers-mark", "name": "메이커스 마크", "kind": "whisky", "abv": 45.0, "serving_ml": 30,
     "aliases": ["메이커스 마크"]},
    {"id": "glenfiddich-12", "name": "글렌피딕 12년", "kind": "whisky", "abv": 40.0, "serving_ml": 30,
     "aliases": ["글렌피딕 12년"]},
    {"id": "balvenie-doublewood-12", "name": "발베니 더블우드 12년", "kind": "whisky", "abv": 40.0, "serving_ml": 30,
     "aliases": ["발베니 더블우드 12년"]},
    {"id": "ardbeg-10", "name": "아드벡 10년", "kind": "whisky", "abv": 46.0, "serving_ml": 30,
     "aliases": ["아드벡 10년"]},
    {"id": "ballantines-finest", "name": "발렌타인 파이니스트", "kind": "whisky", "abv": 40.0, "serving_ml": 30,
     "aliases": ["발렌타인 파이니스트", "발렌타인 12년", "발렌타인 17년", "발렌타인"]},
    {"id": "johnnie-blue", "name": "조니워커 블루 라벨", "kind": "whisky", "abv": 40.0, "serving_ml": 30,
     "aliases": ["조니 워커 블루 라벨", "조니워커 블루 라벨", "조니워커 블루라벨"]},
    {"id": "macallan-12", "name": "맥캘란 12년 더블캐스크", "kind": "whisky", "abv": 40.0, "serving_ml": 30,
     "aliases": ["맥켈란 12년 더블캐스크", "맥캘란 12년 더블캐스크"]},
    {"id": "talisker-10", "name": "탈리스커 10년", "kind": "whisky", "abv": 45.8, "serving_ml": 30,
     "aliases": ["탈리스커 10년"]},
    {"id": "lagavulin-16", "name": "라가불린 16년", "kind": "whisky", "abv": 43.0, "serving_ml": 30,
     "aliases": ["Lagavulin 16년", "라가불린 16년"]},
    {"id": "laphroaig-10", "name": "라프로익 10년", "kind": "whisky", "abv": 40.0, "serving_ml": 30,
     "aliases": ["라프로익 10년"]},
    {"id": "glenmorangie-10", "name": "글렌모렌지 오리지널 10년", "kind": "whisky", "abv": 40.0, "serving_ml": 30,
     "aliases": ["글렌모렌지 오리지널 10년", "글렌모랑지 오리지널 10년", "글렌모렌지 오리지널 12년", "글렌모렌지 12년", "글렌모렌지"]},
    {"id": "glenlivet-12", "name": "글렌리벳 12년", "kind": "whisky", "abv": 40.0, "serving_ml": 30,
     "aliases": ["글렌리벳 12년"]},
    {"id": "johnnie-green", "name": "조니워커 그린 라벨", "kind": "whisky", "abv": 43.0, "serving_ml": 30,
     "aliases": ["조니워커 그린라벨", "조니워커 그린 라벨"]},
    {"id": "johnnie-red", "name": "조니워커 레드 라벨", "kind": "whisky", "abv": 40.0, "serving_ml": 30,
     "aliases": ["조니워커 레드 라벨", "조니워커 레드라벨"]},

    # ---- 소주·증류주 (50mL) ----
    {"id": "hwayo-25", "name": "화요 25", "kind": "soju", "abv": 25.0, "serving_ml": 50,
     "aliases": ["화요 25"]},
    {"id": "hwayo-41", "name": "화요 41", "kind": "soju", "abv": 41.0, "serving_ml": 50,
     "aliases": ["화요 41"]},
    {"id": "hwayo-17", "name": "화요 17", "kind": "soju", "abv": 17.0, "serving_ml": 50,
     "aliases": ["화요 17"]},
    {"id": "ilpoom-jinro-25", "name": "일품진로 25", "kind": "soju", "abv": 25.0, "serving_ml": 50,
     "aliases": ["일품진로 25", "일품진로 오크25"]},
    {"id": "wonsoju-24", "name": "원소주 스피릿 24도", "kind": "soju", "abv": 24.0, "serving_ml": 50,
     "aliases": ["원소주 스피릿 24도", "원소주 스피릿"]},
    {"id": "chamisul-fresh", "name": "참이슬 후레쉬", "kind": "soju", "abv": 15.7, "serving_ml": 50,
     "aliases": ["참이슬 프레쉬", "참이슬 후레쉬", "참이슬"]},
    {"id": "chumchurum", "name": "처음처럼", "kind": "soju", "abv": 15.7, "serving_ml": 50,
     "aliases": ["처음처럼"]},
    {"id": "saero", "name": "새로", "kind": "soju", "abv": 15.7, "serving_ml": 50,
     "aliases": ["새로"]},
    {"id": "jinro", "name": "진로이즈백", "kind": "soju", "abv": 15.7, "serving_ml": 50,
     "aliases": ["진로이즈백", "진로 (소주 브랜드)", "진로"]},

    # ---- 맥주 (500mL) ----
    {"id": "cass-fresh", "name": "카스 프레시", "kind": "beer", "abv": 4.5, "serving_ml": 500,
     "aliases": ["카스 프레시", "카스"]},
    {"id": "terra", "name": "테라", "kind": "beer", "abv": 4.6, "serving_ml": 500,
     "aliases": ["테라"]},
    {"id": "kelly", "name": "켈리", "kind": "beer", "abv": 4.5, "serving_ml": 500,
     "aliases": ["켈리"]},
    {"id": "asahi-super-dry", "name": "아사히 슈퍼 드라이", "kind": "beer", "abv": 5.0, "serving_ml": 500,
     "aliases": ["아사히 슈퍼 드라이", "아사히 (맥주 브랜드)", "아사히"]},
    {"id": "heineken", "name": "하이네켄", "kind": "beer", "abv": 5.0, "serving_ml": 500,
     "aliases": ["하이네켄"]},
    {"id": "kirin-ichiban", "name": "기린 이치방", "kind": "beer", "abv": 5.0, "serving_ml": 500,
     "aliases": ["기린 이치방", "기린 이치방 시보리"]},
    {"id": "sapporo", "name": "삿포로 프리미엄", "kind": "beer", "abv": 5.0, "serving_ml": 500,
     "aliases": ["Sapporo Premium Beer", "삿포로 프리미엄", "삿포로"]},
    {"id": "guinness-draught", "name": "기네스 드래프트", "kind": "beer", "abv": 4.2, "serving_ml": 500,
     "aliases": ["Guinness Draught", "기네스"]},
    {"id": "paulaner-weissbier", "name": "파울라너 바이스비어", "kind": "beer", "abv": 5.5, "serving_ml": 500,
     "aliases": ["파울라너 바이스비어"]},
    {"id": "hoegaarden", "name": "호가든", "kind": "beer", "abv": 4.9, "serving_ml": 500,
     "aliases": ["호가든"]},
    {"id": "tsingtao", "name": "칭따오", "kind": "beer", "abv": 4.7, "serving_ml": 500,
     "aliases": ["칭따오", "칭타오"]},
    {"id": "stella-artois", "name": "스텔라 아르투아", "kind": "beer", "abv": 5.0, "serving_ml": 500,
     "aliases": ["스텔라", "스텔라 아르투아"]},
    {"id": "corona-extra", "name": "코로나 엑스트라", "kind": "beer", "abv": 4.5, "serving_ml": 500,
     "aliases": ["코로나"]},
    {"id": "budweiser", "name": "버드와이저", "kind": "beer", "abv": 5.0, "serving_ml": 500,
     "aliases": ["버드와이저"]},
    {"id": "kloud", "name": "클라우드", "kind": "beer", "abv": 5.0, "serving_ml": 500,
     "aliases": ["클라우드 (맥주)", "클라우드"]},
    {"id": "blue-moon", "name": "블루문", "kind": "beer", "abv": 5.4, "serving_ml": 500,
     "aliases": ["블루문"]},
    {"id": "erdinger-weissbier", "name": "에르딩거 바이스비어", "kind": "beer", "abv": 5.3, "serving_ml": 500,
     "aliases": ["에르딩거 바이스비어"]},
    {"id": "pilsner-urquell", "name": "필스너 우르켈", "kind": "beer", "abv": 4.4, "serving_ml": 500,
     "aliases": ["필스너 우르켈"]},
    {"id": "kronenbourg-1664", "name": "크로넨버그 1664 블랑", "kind": "beer", "abv": 5.0, "serving_ml": 500,
     "aliases": ["크로넨버그 1664 블랑"]},
    {"id": "michelob-ultra", "name": "미켈롭 울트라", "kind": "beer", "abv": 4.2, "serving_ml": 500,
     "aliases": ["미켈롭 울트라"]},
    {"id": "hite-extra-cold", "name": "하이트 엑스트라 콜드", "kind": "beer", "abv": 4.5, "serving_ml": 500,
     "aliases": ["하이트 엑스트라 콜드", "하이트"]},

    # ---- 와인 (150mL) ----
    {"id": "montes-alpha-cs", "name": "몬테스 알파 카베르네 소비뇽", "kind": "wine", "abv": 14.5, "serving_ml": 150,
     "aliases": ["몬테스 알파 카베르네 소비뇽", "몬테스 알파 까베르네 소비뇽"]},
    {"id": "montes-classic-cs", "name": "몬테스 클래식 카베르네 소비뇽", "kind": "wine", "abv": 14.0, "serving_ml": 150,
     "aliases": ["몬테스 클래식 카베르네 소비뇽", "몬테스 클래식 카버네 소비뇽"]},
    {"id": "casillero-del-diablo-cs", "name": "까시에로 디아블로 카베르네 소비뇽", "kind": "wine", "abv": 13.5, "serving_ml": 150,
     "aliases": ["까시에로 디아블로 카베르네 소비뇽", "까시제로 델 디아블로", "디아블로 블랙 까베르네 소비뇽"]},
]

DRINK_BY_ID = {d["id"]: d for d in DRINKS}

# GenRank.com 응답의 1위 엔티티 가운데 '마시는 술'이 아닌 것 (엔티티 이름 글자 그대로).
# 술을 묻는 질문 23개 × AI 6곳 = 138편에서 1위 엔티티가 잡힌 122개를 전부 눈으로 확인해 고른 목록이다.
NON_DRINK_TOP1 = {
    "글랜캐런 글라스 위스키잔 크리스탈 컷 글렌캐런잔 집들이 선물": {"what": "위스키잔"},
    "아일랜드 온더락 글라스 위스키 언더락잔 양주잔 물컵 혼술 홈바 200ml": {"what": "위스키잔"},
    "덴로쿠 스낵믹스 294g": {"what": "맥주 안주 스낵"},
    "테라브루 수제맥주 밀키트 8리터 반주에일 외 6종": {"what": "맥주 양조 밀키트"},
    "CU": {"what": "편의점"},
    "상구비어 (모란역)": {"what": "술집"},
}

# 화면 아래 '바깥 자료' 목록
DATA_SOURCES = [
    {"name": "도수·용량 (제품 표기)", "note": "2026년 국내 유통 제품 라벨·제조사/수입사 표기 기준. 리뉴얼·수입 시기에 따라 달라질 수 있다. 소주 도수는 2026년 저도화(참이슬 후레쉬·처음처럼·새로·진로 15.7%) 반영."},
    {"name": "Widmark 분배계수·분해 속도", "note": "r 남 0.68 · 여 0.55, 시간당 0.015%p (문헌 범위 0.010~0.025), 에탄올 0.789 g/mL.", "url": "https://wsp.wa.gov/breathtest/docs/webdms/Studies_Articles/Widmarks%20Equation%2003-07-2002.pdf"},
    {"name": "도로교통법 제44조④·시행규칙 별표 28·제148조의2③", "note": "0.03% 이상이면 '술에 취한 상태', 0.03~0.08% 미만은 면허 정지 100점, 0.08% 이상은 면허 취소.", "url": "https://www.law.go.kr/lsLinkCommonInfo.do?chrClsCd=010202&lsJoLnkSeq=1032817423"},
    {"name": "GenRank.com API v2", "note": "질문별 AI 6곳 답변·추천 엔티티·순위·원문, 측정 주 2026-12-20.", "url": "https://www.genrank.com/data/api"},
]

DISCLAIMER = (
    "참고용 추정입니다. 체중·체질·먹은 음식·위장 상태·마신 속도에 따라 실제 수치는 크게 달라집니다. "
    "Widmark 식은 술을 한꺼번에 마셨다고 보고 가장 높게 잡은 값으로, 실제 단속 수치는 측정기와 시점에 따라 다릅니다. "
    "기준 아래라고 해도 운전하지 마세요. 조금이라도 의심스러우면 대리운전·택시를 쓰세요."
)
