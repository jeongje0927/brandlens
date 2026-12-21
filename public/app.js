/* ==========================================================================
   BrandLens — AI 검색 브랜드 진단 (GenRank.com API v2 기반)
   바닐라 JS, 외부 라이브러리 없음. 모든 데이터는 우리 서버(/api/*)를 거쳐 온다.
   ========================================================================== */
(function () {
  'use strict';

  // ------------------------------------------------------------------ utils
  const $ = (s, r = document) => r.querySelector(s);
  const $$ = (s, r = document) => Array.from(r.querySelectorAll(s));
  const esc = (v) => String(v == null ? '' : v).replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const safeUrl = (u) => (/^https?:\/\//i.test(String(u || '')) ? String(u) : '#');
  const safeHref = (u) => { const s = String(u || ''); return /^(https?:\/\/|\/)/i.test(s) ? s : '#'; };
  const nfmt = (n) => (n == null || isNaN(n) ? '—' : Number(n).toLocaleString(state.lang === 'ko' ? 'ko-KR' : 'en-US'));
  const pct = (v, d = 1) => (v == null || isNaN(v) ? '—' : (Number(v) * 100).toFixed(d) + '%');
  const pctp = (v, d = 1) => (v == null || isNaN(v) ? '—' : Number(v).toFixed(d) + '%');
  const weekFmt = (iso) => (iso ? String(iso).slice(0, 10).replace(/-/g, '.') : '—');
  const shortWeek = (iso) => (iso ? String(iso).slice(5, 10).replace('-', '.') : '—');
  const clamp = (v, a, b) => Math.max(a, Math.min(b, v));
  const initials = (name) => { const s = String(name || '?').trim(); return s ? s.slice(0, 1).toUpperCase() : '?'; };
  const stripTags = (s) => String(s || '').replace(/<[^>]+>/g, '');
  const BRAND_COLOR = '#f59e0b';
  const COMP_COLORS = ['#4f46e5', '#db2777', '#0d9488'];
  const OTHER_COLOR = '#94a3b8';
  const TYPE_COLORS = { portal: '#6366f1', social: '#ec4899', community: '#f59e0b', directory: '#14b8a6', shopping: '#22c55e', media: '#8b5cf6', reference: '#0ea5e9', public: '#64748b', other: '#94a3b8' };

  // ------------------------------------------------------------------ icons
  const ICON_PATHS = {
    search: '<circle cx="11" cy="11" r="7"/><path d="M20 20l-3.5-3.5"/>',
    close: '<path d="M6 6l12 12M18 6L6 18"/>',
    plus: '<path d="M12 5v14M5 12h14"/>',
    arrowRight: '<path d="M5 12h14M13 6l6 6-6 6"/>',
    arrowUp: '<path d="M12 19V5M6 11l6-6 6 6"/>',
    arrowDown: '<path d="M12 5v14M6 13l6 6 6-6"/>',
    spark: '<path d="M12 3l1.8 5.2L19 10l-5.2 1.8L12 17l-1.8-5.2L5 10l5.2-1.8z"/>',
    target: '<circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="5"/><circle cx="12" cy="12" r="1.5"/>',
    trophy: '<path d="M8 4h8v5a4 4 0 01-8 0V4zM5 6H3v2a3 3 0 003 3M19 6h2v2a3 3 0 01-3 3M12 13v4M8 21h8M9 17h6"/>',
    chart: '<path d="M4 20V10M10 20V4M16 20v-7M22 20H2"/>',
    link: '<path d="M10 14a5 5 0 007 0l2-2a5 5 0 00-7-7l-1 1M14 10a5 5 0 00-7 0l-2 2a5 5 0 007 7l1-1"/>',
    copy: '<rect x="9" y="9" width="11" height="11" rx="2"/><path d="M5 15V6a2 2 0 012-2h9"/>',
    print: '<path d="M6 9V3h12v6M6 18H4a2 2 0 01-2-2v-5a2 2 0 012-2h16a2 2 0 012 2v5a2 2 0 01-2 2h-2M6 14h12v7H6z"/>',
    doc: '<path d="M14 3H7a2 2 0 00-2 2v14a2 2 0 002 2h10a2 2 0 002-2V8z"/><path d="M14 3v5h5M9 13h6M9 17h6"/>',
    alert: '<path d="M12 9v4M12 17h.01M10.3 3.9L2.7 17a2 2 0 001.7 3h15.2a2 2 0 001.7-3L13.7 3.9a2 2 0 00-3.4 0z"/>',
    check: '<path d="M4 12l5 5L20 6"/>',
    globe: '<circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3a15 15 0 010 18M12 3a15 15 0 000 18"/>',
    clock: '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
    users: '<circle cx="9" cy="8" r="3.5"/><path d="M2.5 20a6.5 6.5 0 0113 0M16 4.5a3.5 3.5 0 010 7M21.5 20a6.5 6.5 0 00-4.5-6.2"/>',
    radar: '<circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="5"/><path d="M12 12l6-6"/>',
    bolt: '<path d="M13 2L4 14h7l-1 8 9-12h-7z"/>',
    book: '<path d="M4 5a2 2 0 012-2h14v18H6a2 2 0 01-2-2V5zM4 17a2 2 0 012-2h14"/>',
    quote: '<path d="M7 7h4v4c0 3-1.5 5-4 6M15 7h4v4c0 3-1.5 5-4 6"/>',
    external: '<path d="M14 4h6v6M20 4l-9 9M10 5H6a2 2 0 00-2 2v11a2 2 0 002 2h11a2 2 0 002-2v-4"/>',
    layers: '<path d="M12 3l9 5-9 5-9-5zM3 13l9 5 9-5M3 17l9 5 9-5"/>',
    compass: '<circle cx="12" cy="12" r="9"/><path d="M15.5 8.5l-2 5-5 2 2-5z"/>'
  };
  const icon = (name, cls = '') => `<svg class="ic ${cls}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${ICON_PATHS[name] || ''}</svg>`;

  // ------------------------------------------------------------------ i18n
  const I18N = {};
  I18N.ko = {
    langName: '한국어',
    brandSub: 'AI 검색 브랜드 진단',
    source: '출처: GenRank.com',
    footerTagline: 'AI 검색 시대의 브랜드 진단 · 경쟁 인텔리전스 대시보드',
    footerSourcePre: '출처: GenRank.com',
    footerSourceText: ' — 모든 AI 검색 지수·인용 데이터는 ',
    footerSourceLink: 'GenRank.com',
    footerSourceAfter: ' API v2에서 제공됩니다.',
    footerNote: 'BrandLens의 지수·처방은 GenRank.com 공식 지표가 아닌 자체 분석이며, AI 추천 순위는 품질·판매 순위를 의미하지 않습니다. 데이터 라이선스: GenRank.com Data (출처 표시).',
    footerMeta: 'GenRank.com API v2 · API 키는 서버 환경변수에서만 사용합니다.',
    // home
    homeTitle: 'BrandLens — AI 검색 브랜드 진단 (출처: GenRank.com)',
    heroEyebrow: 'GenRank.com API v2 · 매주 갱신되는 AI 검색 인덱스',
    heroTitle: 'AI가 추천하는 브랜드는,<br>왜 늘 <em>그 브랜드</em>일까요?',
    heroSub: 'ChatGPT · Gemini · Claude · 네이버 AI · 구글 AI가 실제로 내놓은 답을 분석해, 우리 브랜드가 이기는 질문과 지는 질문, 그리고 인용해야 할 출처를 처방합니다.',
    searchPlaceholder: '브랜드 이름을 입력하세요 (예: 스타벅스, LG전자, 젝시믹스)',
    searchBtn: '진단하기',
    searchEmpty: '일치하는 브랜드가 없습니다. 다른 이름으로 검색해 보세요.',
    searchHint: '2글자 이상 입력하면 브랜드 후보를 보여드립니다.',
    heroMeta1: 'AI 서비스 6개 분석', heroMeta2: 'GenRank.com 공식 데이터', heroMeta3: '로그인 없이 무료',
    presetsTitle: '인기 카테고리로 바로 진단해 보기',
    presetsSub: '각 카테고리 1위 브랜드를 실제 데이터로 진단합니다. 카테고리 인사이트도 볼 수 있어요.',
    presetDiagnose: '{brand} 진단하기',
    presetCategory: '카테고리 인사이트',
    presetBrands: '브랜드 {n}개 · 질문 {q}개',
    presetsLoading: '예시 카테고리를 불러오는 중…',
    presetsFail: '예시 카테고리를 불러오지 못했습니다.',
    stepsTitle: 'BrandLens는 이렇게 작동합니다',
    step1Title: '1. 브랜드 검색',
    step1Desc: '내 브랜드(또는 관심 브랜드)를 찾습니다. GenRank.com 인덱스의 카테고리와 함께 검색됩니다.',
    step2Title: '2. AI 답변 해부',
    step2Desc: '6개 AI 서비스의 실제 답변·언급·인용 데이터를 카테고리 전체와 비교해 질문별 승패, 서비스별 점유, 출처 공백을 계산합니다.',
    step3Title: '3. 맞춤 처방전',
    step3Desc: '어떤 질문에, 어떤 AI에서, 왜 지고 있는지를 근거 수치와 함께 압축한 개선 액션 플랜을 받아 공유·출력할 수 있습니다.',
    homeCtaTitle: '우리 브랜드가 AI에게 추천받지 못하는 이유, 데이터로 확인하세요',
    homeCtaSub: 'GenRank.com 공식 API 데이터 · 출처: GenRank.com',
    homeCtaBtn: '브랜드 진단 시작하기',
    // loading / error
    loadingTitle: 'GenRank.com에서 브랜드 데이터를 불러오고 있어요',
    loadingHint: '처음 조회하는 브랜드는 1~3초 정도 걸립니다.',
    loading1: '브랜드 개요·카테고리 순위 확인',
    loading2: '경쟁 브랜드와 질문별 승패 비교',
    loading3: 'AI 서비스별 점유·인용 출처 분석',
    loading4: '맞춤 처방전 작성',
    errorTitle: '진단을 불러오지 못했습니다',
    retry: '다시 시도',
    backHome: '홈으로',
    // diagnosis
    bcHome: '홈',
    bcHere: '진단',
    weekOf: '{date} 주 기준',
    methodology: '방법론 {v}',
    dataBy: '데이터: GenRank.com API {ver}',
    scoreTitle: 'BrandLens 지수',
    scoreNote: 'GenRank.com 공식 지수가 아닌 BrandLens 자체 합성 진단 지표입니다. (산출식: 업계 순위 50% + 점유율 30% + 질문 커버리지 20%)',
    bd_standing: '업계 순위', bd_presence: '점유율', bd_coverage: '질문 커버리지',
    kpiInclusion: 'AI 답변 노출률 (4주)',
    kpiInclusionSub: '{mentions}회 언급 / {trials}회 시도',
    kpiRank: '카테고리 순위',
    kpiRankSub: '{total}개 브랜드 중 · 점수 {score}',
    kpiQuestions: '등장한 질문 수',
    kpiQuestionsSub: '주요 카테고리에서 {n}개',
    kpiMentions: '카테고리 내 언급 점유 (4주)',
    kpiMentionsSub: '{mentions} / {trials}회 ({rate})',
    kpiUp: '{n}계단 상승', kpiDown: '{n}계단 하락', kpiSame: '전주와 동일', kpiPrev: '전주 {p}위',
    partialNote: '일부 데이터를 불러오지 못해 해당 섹션을 간략히 표시합니다: {parts}',
    // competitors
    compTitle: '경쟁 구도 한눈에 보기',
    compSub: '누구와 어떤 지표에서 앞서고 뒤처지는지 비교합니다. 경쟁 브랜드를 추가하면 모든 분석이 즉시 다시 계산됩니다.',
    compAddPlaceholder: '경쟁 브랜드 추가 검색 (예: 모모스커피)',
    compSuggested: '추천 경쟁사',
    compRemove: '비교에서 빼기',
    compLimit: '최대 3개까지 비교할 수 있습니다.',
    compNone: '선택된 경쟁 브랜드가 없습니다. 추천 경쟁사를 추가해 보세요.',
    cmpColBrand: '브랜드',
    cmpColRank: '카테고리 내 순위',
    cmpColInclusion: 'AI 노출률 (4주)',
    cmpColMentions: '4주 언급 / 시도',
    cmpColQuestions: '등장 질문',
    cmpColScore: 'BrandLens 지수',
    cmpOurs: '우리 브랜드',
    cmpRankOf: '{r}위 / {t}',
    cmpOutOf100: '100위 밖',
    cmpNoData: '—',
    reasonPeer: '카테고리 {r}위', reasonCo: '공언급 {n}회',
    addCompError: '경쟁 브랜드를 추가하지 못했습니다.',
    // battlefield
    battleTitle: '질문별 승패 지도',
    battleSub: '고객이 AI에게 묻는 질문마다 우리 브랜드와 경쟁사가 어떻게 다르게 등장하는지 보여줍니다. 행을 누르면 실제 AI 답변과 인용 출처를 볼 수 있어요.',
    filterAll: '전체',
    verdict_gap: '공백', verdict_behind: '열세', verdict_parity: '경합', verdict_lead: '우위', verdict_dominant: '독점 우위', verdict_open: '선점 기회',
    colQuestion: '질문', colOurs: '우리 브랜드 노출', colRival: '가장 강한 경쟁사', colDetail: '',
    detailBtn: '질문 상세',
    battleEmpty: '해당 조건의 질문이 없습니다.',
    meanRank: '평균 {r}위',
    neverMentioned: '언급 없음',
    intent_best: '추천', intent_compare: '비교', intent_choose: '선택', intent_transactional: '거래',
    weeksN: '측정 {n}주',
    statusActive: '활성', statusRetired: '종료됨',
    battleFootnote: '판정 기준: 4주 노출률 차이가 8%p 이상이면 우위/열세, 그보다 작으면 평균 순위 차이(1.5위 이상)로 판정합니다. ‘공백’은 경쟁사는 등장하지만 우리 브랜드는 0회인 질문, ‘선점 기회’는 아직 어느 브랜드도 등장하지 않은 질문입니다.',
    // heatmap
    heatTitle: 'AI 서비스별 점유 히트맵',
    heatSub: '최근 4주간 AI 서비스별 답변 시도(trials) 대비 브랜드 언급(mentions) 비율입니다. 셀에 마우스를 올리면 횟수가 보입니다.',
    weightN: '가중치 {w}%',
    heatModel: 'AI 서비스 (가중치)',
    heatTotal: '4주 합계',
    heatWeak: '취약 서비스',
    heatStrong: '강점 서비스',
    heatWeakDesc: '{surface}: 우리 {ours} ({om}/{ot}) vs {rival} {rr} ({rm}/{rt}) — 격차 {gap}%p',
    heatStrongDesc: '{surface}: 우리 {ours} ({om}/{ot}) vs {rival} {rr} — {gap}%p 앞서 있습니다',
    heatStrongAlone: '{surface}: 우리 {ours} ({om}/{ot}) — 경쟁사 언급 0회',
    heatFailed: '점유 매트릭스를 불러오지 못했습니다.',
    heatRankN: '카테고리 {r}위',
    heatNoRivals: '비교할 경쟁 브랜드가 없습니다.',
    heatLegendLow: '낮음', heatLegendHigh: '높음',
    heatCellTitle: '{brand} · {model}: {m}회 언급 / {t}회 시도 ({rate})',
    // sources
    srcTitle: '출처 도메인 인텔리전스',
    srcSub: 'AI가 이 카테고리에서 어떤 사이트를 인용했는지, 그중 우리 브랜드 답변에는 어떤 출처가 빠져 있는지 보여줍니다.',
    srcTypeTitle: '인용 출처 유형',
    srcDomainsTitle: '카테고리 상위 인용 도메인',
    srcWeek: '{week} 주',
    srcOursCited: '우리 브랜드 답변 인용 {n}회',
    srcNoOurs: '우리 브랜드 답변엔 없음',
    srcRivalCited: '{name} {n}회',
    srcResponses: '응답 {n}',
    srcQuestions: '질문 {n}',
    srcModels: '모델 {n}',
    srcAnswersLine: '이번 주 카테고리 답변 {answers}건 중 {cited}건({p}%)이 출처를 인용했습니다.',
    srcGapTitle: '출처 공백 — 카테고리에서 인용되지만 우리 브랜드 답변엔 없는 도메인',
    srcGapSub: '이 도메인에 우리 브랜드를 인용할 수 있는 콘텐츠를 확보하면 AI 답변에 등장할 확률이 높아집니다.',
    srcNoGap: '카테고리 상위 인용 도메인 대부분에서 우리 브랜드가 이미 인용되고 있습니다.',
    srcFail: '이 카테고리의 인용 데이터를 불러오지 못했습니다.',
    tportal: '포털·블로그', tsocial: '소셜·영상', tcommunity: '커뮤니티', tdirectory: '디렉터리', tshopping: '쇼핑', tmedia: '미디어', treference: '레퍼런스', tpublic: '공공', tother: '기타',
    // network
    netTitle: '공언급 네트워크',
    netSub: '같은 AI 답변에서 함께 언급되는 브랜드 연결망입니다. 선이 굵을수록 더 자주 함께 추천됩니다.',
    netLoading: '공언급 네트워크를 불러오는 중…',
    netFail: '네트워크 데이터를 불러오지 못했습니다.',
    netLegendBrand: '우리 브랜드', netLegendComp: '경쟁 브랜드', netLegendOther: '기타 브랜드',
    netFlows: '도메인 → 브랜드 인용 흐름 (최근 4주)',
    netFlowsSub: '어떤 사이트가 어떤 브랜드를 함께 인용했는지 보여줍니다.',
    netClick: '노드를 클릭하면 브랜드 정보가 여기에 표시됩니다.',
    netShared: '우리 브랜드와 함께 언급 {n}회 (질문 {q}개 · 서비스 {s}개)',
    netAnswers: '언급 {n}회',
    netRank: '카테고리 {r}위',
    netNone: '공언급 네트워크 데이터가 없습니다.',
    netInWindow: '{from} ~ {to} · 최근 4주',
    netCta: '이 브랜드 진단하기',
    netOutOfTop: '상위 {n}개 브랜드 기준 그래프입니다. 우리 브랜드는 이 범위 밖에 있습니다.',
    // trend
    trendTitle: '주간 순위 추이',
    trendSub: '카테고리 내 주간 순위 변화입니다. 선이 위에 있을수록 순위가 높고(숫자가 작고), 최근 12주 흐름을 보여줍니다.',
    trendLoading: '주간 추이를 불러오는 중…',
    trendFail: '주간 추이를 불러오지 못해 최근 4주 요약으로 대신합니다.',
    trendTopN: '카테고리 상위 {n}개 + 우리 브랜드',
    trendRecent: '최근 4주 순위',
    trendNoData: '이 카테고리의 이력 데이터가 부족합니다.',
    trendLegend: '범례',
    trendWeekLabel: '주',
    trendNote: '출처: GenRank.com · 방법론 버전이 바뀐 구간이 있으면 선이 끊길 수 있습니다.',
    // prescription
    rxTitle: '맞춤 처방전',
    rxSub: '진단 결과에서 자동으로 도출한 우선순위 액션 플랜입니다. 모든 문장에 근거 수치가 붙어 있습니다.',
    rxEmpty: '처방을 만들 수 있을 만큼의 데이터가 없습니다.',
    pri1: '최우선', pri2: '권장', pri3: '참고',
    rxEvidence: '근거',
    rxViewQuestion: '질문 상세 보기',
    // export
    exportTitle: '이 진단을 공유하세요',
    exportSub: '보고용 요약 복사, 인쇄/PDF 저장, 공유 링크 복사까지 한 번에.',
    exportCopySummary: '요약 복사',
    exportPrint: '인쇄 / PDF',
    exportLink: '진단 링크 복사',
    exportJson: '데이터 JSON',
    copied: '복사되었습니다',
    copyFail: '복사하지 못했습니다. 직접 선택해 복사해 주세요.',
    // modal
    modalClose: '닫기',
    modalModels: 'AI 서비스별 답변과 인용 출처',
    modalModelsTable: '모델별 등장 순위 (이번 주)',
    modalRaw: '답변 전문 보기',
    modalCitations: '인용 출처',
    modalNoCitations: '인용 없음',
    modalStatusOk: '정상', modalStatusEmpty: '빈 답변', modalStatusFailed: '수집 실패',
    modalSummaryOurs: '우리 브랜드 노출',
    modalSummaryRival: '경쟁사 최고',
    modalSummaryVerdict: '판정',
    modalSummaryMentions: '언급된 브랜드',
    modalSummaryModels: '측정 서비스',
    modalSummaryWeek: '측정 주',
    modalLoading: '질문 데이터를 불러오는 중…',
    modalFail: '질문 데이터를 불러오지 못했습니다.',
    modalNotMentioned: '—',
    modalOursLegend: '우리 브랜드', modalCompLegend: '경쟁 브랜드', modalNone: '이 질문의 답변 데이터가 없습니다.',
    modalRankLabel: '순위',
    modalModelLabel: '서비스',
    // category view
    catTitleSuffix: '카테고리 인사이트',
    catQuestions: '질문 {n}개', catBrands: '브랜드 {n}개', catWeeks: '측정 {n}주', catLatest: '최신 주 {week}',
    catLeaders: '현재 1~3위 브랜드',
    catMovers: '이번 주 순위 변동',
    catRisers: '상승', catFallers: '하락',
    catNoMovers: '순위 변동이 있는 브랜드가 없습니다.',
    catDiagnose: '진단하기',
    catMatrixTitle: 'AI 서비스별 점유 히트맵 (상위 10개 브랜드)',
    catQuestionsTitle: '이 카테고리의 AI 질문',
    catQuestionsSub: '고객이 AI에게 실제로 묻는 질문과 질문 인기도 점수입니다. 행을 누르면 질문별 상세 답변을 봅니다.',
    catQText: '질문', catQStatus: '상태', catQIntent: '의도', catQScore: '질문 점수',
    catRisersDesc: '전주 대비 순위가 가장 많이 오른 브랜드', catFallersDesc: '전주 대비 순위가 가장 많이 내린 브랜드',
    catFromTo: '전주 {p}위 → {r}위',
    catExplore: '카테고리 살펴보기',
    catNotFound: '카테고리를 찾을 수 없습니다.',
    catRankCol: '순위', catScoreCol: '점수',
    // summary
    sumHeading: '[BrandLens AI 브랜드 진단 요약]',
    sumBrand: '브랜드',
    sumCat: '주요 카테고리',
    sumWeek: '기준 주',
    sumScore: 'BrandLens 지수',
    sumVisibility: 'AI 노출률(4주)',
    sumComps: '비교 브랜드',
    sumBattle: '질문 승패',
    sumRx: '핵심 처방',
    sumSource: '출처: GenRank.com · BrandLens 자체 분석(공식 지수 아님)',
    // --- 월요 마케팅 실행 워크플로우 / SSR · 검색 노출 ---
    weekChipPrefix: '측정 주',
    weekDone: '완료',
    personaTitle: '이 브랜드가 여는 순간',
    personaWho: '누가', personaWhen: '언제', personaBefore: '기존', personaAfter: '개선',
    briefingTitle: '이번 주 실제 진단 결과',
    briefingSub: 'GenRank.com API v2 실제 데이터로 만든 주간 브리핑입니다. 브랜드를 검색하면 경쟁사 비교·질문 상세·주간 캘린더까지 이어집니다.',
    briefingOpen: '{brand} 전체 진단 대시보드 열기',
    briefingRefresh: '새로고침',
    genrankBrand: 'GenRank.com 브랜드 페이지',
    genrankCat: 'GenRank.com 카테고리 페이지',
    genrankQ: 'GenRank.com 질문 페이지',
    genrankSee: 'GenRank.com에서 보기',
    wfTitle: '월요 마케팅 실행 워크플로우',
    wfSub: '진단에서 끝나지 않고, 이번 주 화~금 실행 일정(.ics)과 매체별 PR·콘텐츠 브리프, 지역 상권 공략 우선순위까지 바로 내보냅니다.',
    calTitle: '주간 실행 캘린더 (.ics)',
    calSub: 'P1·P2·P3 처방전을 이번 주 화~금 실행 일정으로 캘린더 앱에 바로 등록합니다.',
    calBtn: '주간 실행 캘린더(.ics) 다운로드',
    planDay: '{day} {date} {time}',
    briefTitle2: '매체별 PR·콘텐츠 브리프',
    briefSub: '빠진 출처 도메인과 열세 질문의 실제 수치로 만든 실행 브리프입니다.',
    briefCopy: '브리프 복사',
    briefDownload: '브리프 .md 다운로드',
    briefHeadline: '헤드라인 예시',
    briefMust: '반드시 포함',
    briefWhy: '왜',
    briefFormat: '형식',
    briefWhat: '무엇을',
    briefChecklist: '체크리스트',
    briefRivals: '경쟁사 인용',
    briefLosing: '열세·공백 질문 대응 메시지',
    regionTitle: '지역 상권별 AI 추천 온도차',
    regionSub: 'GenRank.com 지역(Regions) 인덱스와 지역 질문을 엮어, 서울·경기·부산 등 상권별 AI 추천 격차와 로컬 마케팅 우선 지역을 보여줍니다.',
    regionCol: '지역', regionOurRate: '우리 4주 노출률', regionDelta: '전국 대비', regionWeek: '이번 주', regionRank: '지역 순위', regionTop: '지역 1위',
    regionPriority: '우선 공략 지역',
    regionStrong: '강세 지역',
    regionUnavailable: '지역 상권 데이터를 표시할 수 없습니다.',
    regionOpen: '지역 상권 전체 보기',
    regionPageTitle: '지역 상권별 AI 추천 온도차',
    regionPageSub: '서울·경기·부산 등 상권별 AI 추천 격차와 로컬 마케팅 우선 지역',
    rankOf: '{r}위 / {t}개',
    searchSuggestTitle: '이런 브랜드를 찾아보세요',
    searchEmpty2: '일치하는 브랜드가 없습니다. 추천 브랜드를 눌러 바로 진단해 보세요.',
    searchFail: '검색 중 문제가 발생했습니다.',
    retry2: '다시 시도',
    err429: '요청 한도를 초과했습니다. {s}초 후 다시 시도해 주세요.',
    err429b: '요청 한도를 초과했습니다. 잠시 후 다시 시도해 주세요.',
    errTimeout: 'GenRank.com 응답이 지연되고 있습니다(25초 초과). 잠시 후 다시 시도해 주세요.',
    errNetwork: '네트워크에 연결하지 못했습니다. 연결을 확인한 뒤 다시 시도해 주세요.',
    errServerKey: '서버에 GenRank API 키가 설정되지 않았습니다. 관리자에게 알려 주세요.',
    errUpstream: 'GenRank.com API가 일시적으로 응답하지 않습니다. 잠시 후 다시 시도해 주세요.',
    errGeneric: '데이터를 불러오지 못했습니다.',
    errHint: '같은 문제가 계속되면 GenRank.com API 한도(분당 30건)에 걸렸을 수 있습니다. 잠시 후 다시 시도해 주세요.',
    loaderSlow: '예상보다 오래 걸리고 있습니다. GenRank.com API가 지연되고 있을 수 있어요.',
    qPageTitle: 'AI 질문 상세',
    qTopBrands: '이 질문에 등장한 브랜드 (최근 4주)',
    qResponses: 'AI 서비스별 답변과 인용 출처',
    qBackHome: '홈으로',
    genrankSourceLine: '출처: GenRank.com · 모든 AI 검색 지수·언급·인용 데이터는 GenRank.com API v2에서 제공됩니다.',
    // rx
    rx: {
      gap_question: (p, ctx) => ({
        title: `‘${p.question}’ 질문에서 완전한 공백`,
        desc: `${esc(ctx.brandName)}은(는) 이 질문의 AI 답변에 한 번도 언급되지 않았지만, ${p.rivals.slice(0, 3).map((r) => `<b>${esc(r.name)}</b>(${pct(r.inclusion)})`).join(', ')}은(는) 등장하고 있습니다.`,
        action: '이 질문을 정면으로 다루는 비교·가이드 콘텐츠를 만들어 AI가 인용할 수 있는 출처(블로그·커뮤니티·미디어)에 배치하세요.',
        chips: p.rivals.map((r) => `${r.name} ${pct(r.inclusion)}`),
        questionSlug: p.slug
      }),
      behind_questions: (p, ctx) => ({
        title: `${p.count}개 질문에서 경쟁사에 열세`,
        desc: p.items.map((it) => `<b>${esc(it.question)}</b> — 우리 ${pct(it.ours)} vs ${esc(it.rival_name)} ${pct(it.rival)}`).join('<br>'),
        action: '열세 질문에서 역전하려면 해당 질문에 답하는 근거 있는 비교 콘텐츠와 제3자 인용(리뷰·커뮤니티·미디어)을 늘려 노출률 차이를 뒤집어야 합니다.',
        chips: [`열세 질문 ${p.count}개`],
        questionSlug: p.items[0] ? p.items[0].slug : null
      }),
      weak_surface: (p, ctx) => ({
        title: `${p.surface}에서 점유가 약합니다`,
        desc: `이 AI 서비스(가중치 ${p.weight}%)에서 ${esc(ctx.brandName)}은(는) ${p.ours.trials}회 중 ${p.ours.mentions}회(${pct(p.ours.rate)}) 언급됐고, <b>${esc(p.rival.name)}</b>은(는) ${p.rival.mentions}/${p.rival.trials}회(${pct(p.rival.rate)})로 앞서 있습니다.`,
        action: '이 서비스가 자주 인용하는 출처 유형과 매체를 우선 공략하고, 서비스의 답변 스타일(표·랭킹·비교)에 맞는 콘텐츠를 준비하세요.',
        chips: [`격차 ${(Math.abs(p.gap) * 100).toFixed(1)}%p`, `가중치 ${p.weight}%`, `${p.rival.name} ${pct(p.rival.rate)}`]
      }),
      strong_surface: (p, ctx) => ({
        title: `${p.surface}에서는 앞서고 있습니다`,
        desc: `${p.rival && p.rival.rate > 0 ? `경쟁사 ${esc(p.rival.name)} 대비 +${(p.gap * 100).toFixed(1)}%p 우위` : `언급률 ${pct(p.ours.rate)} (${p.ours.mentions}/${p.ours.trials}회)`} — 이 서비스에서의 강점을 다른 서비스로 확장해 보세요.`,
        action: '강세인 서비스의 답변에 자주 등장하는 메시지·근거를 다른 서비스용 콘텐츠로 재가공하세요.',
        chips: [`우리 ${pct(p.ours.rate)}`, `가중치 ${p.weight}%`]
      }),
      source_gap: (p, ctx) => ({
        title: p.rivals && p.rivals.length ? `${p.domain}은(는) 경쟁사는 인용하는데 우리는 아닙니다` : `${p.domain}에서 우리 브랜드는 인용되지 않았습니다`,
        desc: p.rivals && p.rivals.length
          ? `이번 주 이 카테고리 답변에서 <b>${esc(p.domain)}</b>(${ctx.typeLabel})은(는) ${p.responses}개 답변·${p.questions}개 질문에 인용됐고, 경쟁사 ${p.rivals.map((r) => `${esc(r.name)} ${r.answers}회`).join(', ')} 답변에 함께 등장했습니다.`
          : `이번 주 이 카테고리 답변에서 <b>${esc(p.domain)}</b>(${ctx.typeLabel})은(는) ${p.responses}개 답변·${p.questions}개 질문에 인용됐지만, 우리 브랜드를 언급한 답변에서는 인용되지 않았습니다.`,
        action: '이 도메인에 우리 브랜드가 등장할 수 있는 콘텐츠(리뷰·기사·커뮤니티 글·판매 페이지)를 확보하세요.',
        chips: [`인용 응답 ${p.responses}`, `질문 ${p.questions}`, ...(p.top_title ? [p.top_title.slice(0, 28)] : [])]
      }),
      source_mix: (p, ctx) => ({
        title: `카테고리 인용은 ${ctx.typeLabel}에 집중됩니다`,
        desc: `이번 주 인용 응답의 ${p.share_pct}%가 ${ctx.typeLabel} 유형에서 나왔고, 가장 많이 인용된 도메인은 <b>${esc(p.top_domain)}</b>(${p.top_responses}회)입니다.`,
        action: '출처 유형 비중에 맞춰 우리 브랜드의 콘텐츠 자산을 배치하고, 상위 도메인과의 접점을 먼저 만드세요.',
        chips: [`${ctx.typeLabel} ${p.share_pct}%`, `${p.top_domain} ${p.top_responses}회`]
      }),
      rank_slip: (p) => ({
        title: `카테고리 순위 ${p.prev_rank}위 → ${p.rank}위 (▼${p.delta})`,
        desc: `전주보다 ${p.delta}계단 하락했습니다. 어떤 질문에서 밀렸는지 위 ‘질문별 승패 지도’에서 확인하세요.`,
        action: '하락이 시작된 질문의 답변을 우선 점검하고, 경쟁사가 새로 인용된 출처를 확인하세요.',
        chips: [`현재 ${p.rank}위`, `전주 ${p.prev_rank}위`]
      }),
      rank_up: (p) => ({
        title: `카테고리 순위 ${p.prev_rank}위 → ${p.rank}위 (▲${p.delta})`,
        desc: `전주보다 ${p.delta}계단 상승했습니다. 상승을 이끈 질문과 서비스를 확인해 콘텐츠를 더 강화하세요.`,
        action: '상승 요인을 찾아 유사한 질문·서비스로 확장하세요.',
        chips: [`현재 ${p.rank}위`, `전주 ${p.prev_rank}위`]
      }),
      strength_question: (p) => ({
        title: `‘${p.question}’ 질문에서 강세입니다`,
        desc: `4주 노출률 ${pct(p.inclusion)}, 평균 ${p.mean_rank == null ? '—' : p.mean_rank + '위'}로 경쟁사보다 앞서 있습니다.`,
        action: '이 질문에서의 성공 메시지(차별점·근거·표현)를 다른 질문 콘텐츠와 홍보 문구에 재활용하세요.',
        chips: [`노출률 ${pct(p.inclusion)}`, `평균 ${p.mean_rank == null ? '—' : p.mean_rank + '위'}`],
        questionSlug: p.slug
      }),
      co_mention: (p, ctx) => ({
        title: `가장 자주 함께 언급되는 브랜드는 ‘${p.name}’`,
        desc: `최근 4주 동안 ${p.answers}개 답변·${p.questions}개 질문·${p.surfaces}개 서비스에서 함께 언급됐습니다.`,
        action: `‘${p.name} vs ${ctx.brandName}’ 비교 콘텐츠를 만들면 함께 추천될 가능성이 높습니다.`,
        chips: [`공언급 ${p.answers}회`, `질문 ${p.questions}개`]
      })
    }
  };

  I18N.en = {
    langName: 'English',
    brandSub: 'AI search brand diagnostics',
    source: 'Source: GenRank.com',
    footerTagline: 'Brand diagnostics & competitive intelligence for the AI search era',
    footerSourcePre: 'Source: GenRank.com',
    footerSourceText: ' — All AI search index and citation data is provided by the ',
    footerSourceLink: 'GenRank.com',
    footerSourceAfter: ' API v2.',
    footerNote: 'BrandLens scores and prescriptions are our own analysis, not official GenRank.com metrics; AI recommendation ranks do not imply quality or sales rank. Data licence: GenRank.com Data (with attribution).',
    footerMeta: 'GenRank.com API v2 · The API key is used only in server environment variables.',
    homeTitle: 'BrandLens — AI Search Brand Diagnostics (Source: GenRank.com)',
    heroEyebrow: 'GenRank.com API v2 · Weekly AI search index',
    heroTitle: 'Why does AI keep recommending<br><em>the same brand</em>?',
    heroSub: 'We read the actual answers from ChatGPT · Gemini · Claude · Naver AI · Google AI and prescribe the questions you win, the questions you lose, and the sources you must get cited by.',
    searchPlaceholder: 'Enter a brand name (e.g. Starbucks, LG Electronics)',
    searchBtn: 'Diagnose',
    searchEmpty: 'No matching brand. Try another name.',
    searchHint: 'Type at least 2 characters to see brand suggestions.',
    heroMeta1: '6 AI services analysed', heroMeta2: 'Official GenRank.com data', heroMeta3: 'Free, no login',
    presetsTitle: 'Try an instant diagnosis by category',
    presetsSub: 'We diagnose the #1 brand in each category with real data. You can also explore category insights.',
    presetDiagnose: 'Diagnose {brand}',
    presetCategory: 'Category insights',
    presetBrands: '{n} brands · {q} questions',
    presetsLoading: 'Loading example categories…',
    presetsFail: 'Could not load example categories.',
    stepsTitle: 'How BrandLens works',
    step1Title: '1. Search a brand',
    step1Desc: 'Find your brand in the GenRank.com index along with its categories.',
    step2Title: '2. Dissect AI answers',
    step2Desc: 'We compare mentions and citations across 6 AI services against the whole category: question wins/losses, share by service, and citation gaps.',
    step3Title: '3. Get a prescription',
    step3Desc: 'A prioritized action plan grounded in numbers — which question, which AI, and why you lose — ready to share or print.',
    homeCtaTitle: 'See why AI does not recommend your brand yet',
    homeCtaSub: 'Official GenRank.com API data · Source: GenRank.com',
    homeCtaBtn: 'Start a brand diagnosis',
    loadingTitle: 'Loading brand data from GenRank.com',
    loadingHint: 'A brand seen for the first time usually takes 1–3 seconds.',
    loading1: 'Brand overview & category ranks',
    loading2: 'Question-by-question comparison with rivals',
    loading3: 'Share by AI service & citation sources',
    loading4: 'Writing your prescription',
    errorTitle: 'Could not load the diagnosis',
    retry: 'Try again',
    backHome: 'Back to home',
    bcHome: 'Home',
    bcHere: 'Diagnosis',
    weekOf: 'Week of {date}',
    methodology: 'Methodology {v}',
    dataBy: 'Data: GenRank.com API {ver}',
    scoreTitle: 'BrandLens Score',
    scoreNote: 'BrandLens composite diagnostic metric, not an official GenRank.com score. (Formula: category standing 50% + share 30% + question coverage 20%)',
    bd_standing: 'Standing', bd_presence: 'Share', bd_coverage: 'Coverage',
    kpiInclusion: 'AI answer visibility (4w)',
    kpiInclusionSub: '{mentions} mentions / {trials} trials',
    kpiRank: 'Category rank',
    kpiRankSub: 'of {total} brands · score {score}',
    kpiQuestions: 'Questions appeared in',
    kpiQuestionsSub: '{n} in the primary category',
    kpiMentions: 'Category mention share (4w)',
    kpiMentionsSub: '{mentions} / {trials} ({rate})',
    kpiUp: 'up {n}', kpiDown: 'down {n}', kpiSame: 'unchanged', kpiPrev: 'prev. {p}',
    partialNote: 'Some data could not be loaded; those sections are shown in brief: {parts}',
    compTitle: 'Competitive landscape at a glance',
    compSub: 'See who leads on which metric. Add competitors and every analysis is recalculated instantly.',
    compAddPlaceholder: 'Search a competitor to add (e.g. Starbucks)',
    compSuggested: 'Suggested rivals',
    compRemove: 'Remove from comparison',
    compLimit: 'You can compare up to 3 competitors.',
    compNone: 'No competitors selected. Add one from the suggestions.',
    cmpColBrand: 'Brand',
    cmpColRank: 'Category rank',
    cmpColInclusion: 'AI visibility (4w)',
    cmpColMentions: '4w mentions / trials',
    cmpColQuestions: 'Questions',
    cmpColScore: 'BrandLens score',
    cmpOurs: 'Your brand',
    cmpRankOf: '#{r} of {t}',
    cmpOutOf100: 'outside top 100',
    cmpNoData: '—',
    reasonPeer: 'category #{r}', reasonCo: '{n} co-mentions',
    addCompError: 'Could not add the competitor.',
    battleTitle: 'Question win / loss map',
    battleSub: 'For every question customers ask AI, see how your brand and rivals appear. Click a row to read the actual AI answers and citations.',
    filterAll: 'All',
    verdict_gap: 'Gap', verdict_behind: 'Behind', verdict_parity: 'Close', verdict_lead: 'Leading', verdict_dominant: 'Dominant', verdict_open: 'Open field',
    colQuestion: 'Question', colOurs: 'Your brand visibility', colRival: 'Strongest rival', colDetail: '',
    detailBtn: 'Question detail',
    battleEmpty: 'No questions match this filter.',
    meanRank: 'mean #{r}',
    neverMentioned: 'not mentioned',
    intent_best: 'best', intent_compare: 'compare', intent_choose: 'choose', intent_transactional: 'transactional',
    weeksN: '{n}w measured',
    statusActive: 'active', statusRetired: 'retired',
    battleFootnote: 'Verdict rule: a 4-week inclusion gap of 8%p or more is leading/behind; smaller gaps are settled by mean rank (1.5+ places). “Gap” means rivals appear but your brand never does; “Open field” means no brand appears yet.',
    heatTitle: 'Share heatmap by AI service',
    heatSub: 'Brand mentions as a share of answer trials per AI service over the last 4 weeks. Hover a cell for counts.',
    weightN: 'weight {w}%',
    heatModel: 'AI service (weight)',
    heatTotal: '4w total',
    heatWeak: 'Weakest service',
    heatStrong: 'Strongest service',
    heatWeakDesc: '{surface}: us {ours} ({om}/{ot}) vs {rival} {rr} ({rm}/{rt}) — gap {gap}%p',
    heatStrongDesc: '{surface}: us {ours} ({om}/{ot}) vs {rival} {rr} — ahead by {gap}%p',
    heatStrongAlone: '{surface}: us {ours} ({om}/{ot}) — rivals mentioned 0 times',
    heatFailed: 'Could not load the share matrix.',
    heatRankN: 'category #{r}',
    heatNoRivals: 'No competitor selected to compare.',
    heatLegendLow: 'Low', heatLegendHigh: 'High',
    heatCellTitle: '{brand} · {model}: {m} mentions / {t} trials ({rate})',
    srcTitle: 'Source domain intelligence',
    srcSub: 'Which sites AI cites in this category — and which of those sources are missing from answers that name your brand.',
    srcTypeTitle: 'Citation source types',
    srcDomainsTitle: 'Top cited domains in the category',
    srcWeek: 'week {week}',
    srcOursCited: 'cited for our brand {n}×',
    srcNoOurs: 'not in our brand answers',
    srcRivalCited: '{name} {n}×',
    srcResponses: '{n} responses',
    srcQuestions: '{n} questions',
    srcModels: '{n} models',
    srcAnswersLine: '{cited} of {answers} category answers ({p}%) cited at least one source this week.',
    srcGapTitle: 'Citation gaps — cited in the category, but not in answers for your brand',
    srcGapSub: 'Content that gets your brand onto these domains makes AI answers far more likely to mention you.',
    srcNoGap: 'Your brand is already cited by most of the category’s top cited domains.',
    srcFail: 'Could not load citation data for this category.',
    tportal: 'Portal · Blog', tsocial: 'Social · Video', tcommunity: 'Community', tdirectory: 'Directory', tshopping: 'Shopping', tmedia: 'Media', treference: 'Reference', tpublic: 'Public', tother: 'Other',
    netTitle: 'Co-mention network',
    netSub: 'Brands named together in the same AI answers. Thicker lines mean they are recommended together more often.',
    netLoading: 'Loading co-mention network…',
    netFail: 'Could not load network data.',
    netLegendBrand: 'Your brand', netLegendComp: 'Competitor', netLegendOther: 'Other brands',
    netFlows: 'Domain → brand citation flow (last 4 weeks)',
    netFlowsSub: 'Which sites cite which brands together.',
    netClick: 'Click a node to see brand details here.',
    netShared: 'Named with your brand {n}× (questions {q} · services {s})',
    netAnswers: '{n} mentions',
    netRank: 'category #{r}',
    netNone: 'No co-mention network data.',
    netInWindow: '{from} ~ {to} · last 4 weeks',
    netCta: 'Diagnose this brand',
    netOutOfTop: 'Graph shows the top {n} brands; your brand is outside this range.',
    trendTitle: 'Weekly rank trend',
    trendSub: 'Weekly rank movement in the category over the last 12 weeks. Higher on the chart means better (smaller) rank.',
    trendLoading: 'Loading weekly trend…',
    trendFail: 'Could not load weekly trend; showing the recent 4-week summary instead.',
    trendTopN: 'Top {n} brands + your brand',
    trendRecent: 'Last 4 weeks rank',
    trendNoData: 'Not enough history for this category.',
    trendLegend: 'Legend',
    trendWeekLabel: 'week',
    trendNote: 'Source: GenRank.com · lines may break where the methodology version changes.',
    rxTitle: 'Your prescription',
    rxSub: 'A prioritized action plan generated from the diagnosis. Every sentence is tied to numbers.',
    rxEmpty: 'Not enough data to generate a prescription.',
    pri1: 'Top priority', pri2: 'Recommended', pri3: 'Note',
    rxEvidence: 'Evidence',
    rxViewQuestion: 'Open question detail',
    exportTitle: 'Share this diagnosis',
    exportSub: 'Copy a summary for reports, print to PDF, or copy the share link.',
    exportCopySummary: 'Copy summary',
    exportPrint: 'Print / PDF',
    exportLink: 'Copy link',
    exportJson: 'Data JSON',
    copied: 'Copied',
    copyFail: 'Could not copy. Please select and copy manually.',
    modalClose: 'Close',
    modalModels: 'Answers and citations by AI service',
    modalModelsTable: 'Appearance rank per model (this week)',
    modalRaw: 'Show full answer',
    modalCitations: 'Citations',
    modalNoCitations: 'No citations',
    modalStatusOk: 'OK', modalStatusEmpty: 'Empty', modalStatusFailed: 'Failed',
    modalSummaryOurs: 'Our brand',
    modalSummaryRival: 'Best rival',
    modalSummaryVerdict: 'Verdict',
    modalSummaryMentions: 'Brands named',
    modalSummaryModels: 'Services',
    modalSummaryWeek: 'Week',
    modalLoading: 'Loading question data…',
    modalFail: 'Could not load question data.',
    modalNotMentioned: '—',
    modalOursLegend: 'Your brand', modalCompLegend: 'Competitor', modalNone: 'No answer data for this question.',
    modalRankLabel: 'Rank',
    modalModelLabel: 'Service',
    catTitleSuffix: 'category insights',
    catQuestions: '{n} questions', catBrands: '{n} brands', catWeeks: '{n} weeks measured', catLatest: 'latest {week}',
    catLeaders: 'Current top 3 brands',
    catMovers: 'Rank movers this week',
    catRisers: 'Risers', catFallers: 'Fallers',
    catNoMovers: 'No rank movement this week.',
    catDiagnose: 'Diagnose',
    catMatrixTitle: 'Share heatmap by AI service (top 10 brands)',
    catQuestionsTitle: 'AI questions in this category',
    catQuestionsSub: 'What customers actually ask AI, with question popularity scores. Click a row for detailed answers.',
    catQText: 'Question', catQStatus: 'Status', catQIntent: 'Intent', catQScore: 'Question score',
    catRisersDesc: 'Biggest rank gains vs last week', catFallersDesc: 'Biggest rank drops vs last week',
    catFromTo: 'prev. #{p} → #{r}',
    catExplore: 'Explore category',
    catNotFound: 'Category not found.',
    catRankCol: 'Rank', catScoreCol: 'Score',
    sumHeading: '[BrandLens AI Brand Diagnosis Summary]',
    sumBrand: 'Brand',
    sumCat: 'Primary category',
    sumWeek: 'Week',
    sumScore: 'BrandLens score',
    sumVisibility: 'AI visibility (4w)',
    sumComps: 'Competitors',
    sumBattle: 'Question verdicts',
    sumRx: 'Key prescriptions',
    sumSource: 'Source: GenRank.com · BrandLens own analysis (not an official score)',
    weekChipPrefix: 'Week', weekDone: 'completed',
    personaTitle: 'The moment this page is opened',
    personaWho: 'Who', personaWhen: 'When', personaBefore: 'Before', personaAfter: 'After',
    briefingTitle: 'Live diagnosis this week',
    briefingSub: 'Weekly briefing built from real GenRank.com API v2 data. Search a brand for rivals, question detail and the weekly calendar.',
    briefingOpen: 'Open the full {brand} diagnosis',
    briefingRefresh: 'Refresh',
    genrankBrand: 'GenRank.com brand page', genrankCat: 'GenRank.com category page', genrankQ: 'GenRank.com question page',
    genrankSee: 'View on GenRank.com',
    wfTitle: 'Monday marketing execution workflow',
    wfSub: 'Not just a diagnosis: export a Tue–Fri .ics calendar, per-channel PR & content briefs and regional priority regions.',
    calTitle: 'Weekly execution calendar (.ics)',
    calSub: 'Add P1–P3 prescriptions to your calendar as Tue–Fri events this week.',
    calBtn: 'Download weekly calendar (.ics)',
    planDay: '{day} {date} {time}',
    briefTitle2: 'PR & content brief by channel',
    briefSub: 'Built from missing source domains and the real numbers of losing questions.',
    briefCopy: 'Copy brief', briefDownload: 'Download brief (.md)',
    briefHeadline: 'Headline ideas', briefMust: 'Must include', briefWhy: 'Why', briefFormat: 'Format', briefWhat: 'What', briefChecklist: 'Checklist', briefRivals: 'Rivals cited',
    briefLosing: 'Messaging for losing / gap questions',
    regionTitle: 'Regional AI recommendation temperature gap',
    regionSub: 'Uses the GenRank.com Regions index and regional questions to compare AI recommendation across Seoul, Gyeonggi, Busan and more.',
    regionCol: 'Region', regionOurRate: 'Our 4w visibility', regionDelta: 'vs national', regionWeek: 'This week', regionRank: 'Regional rank', regionTop: 'Top in region',
    regionPriority: 'Priority regions', regionStrong: 'Strong regions', regionUnavailable: 'Regional data is not available here.', regionOpen: 'Open all regions',
    regionPageTitle: 'Regional AI recommendation gap', regionPageSub: 'AI recommendation gaps across regions and local marketing priorities',
    rankOf: '#{r} / {t}',
    searchSuggestTitle: 'Try one of these brands',
    searchEmpty2: 'No matching brand. Pick a suggested brand to diagnose it.',
    searchFail: 'Search failed.',
    retry2: 'Try again',
    err429: 'Rate limit reached. Retry in {s}s.', err429b: 'Rate limit reached. Please try again shortly.',
    errTimeout: 'GenRank.com is taking too long (over 25s). Please try again shortly.',
    errNetwork: 'Network error. Check your connection and try again.',
    errServerKey: 'The GenRank API key is not configured on the server.',
    errUpstream: 'GenRank.com API is temporarily unavailable. Please try again shortly.',
    errGeneric: 'Could not load data.',
    errHint: 'If this persists, the GenRank.com API limit (30/min) may be reached. Please try again shortly.',
    loaderSlow: 'Taking longer than usual — GenRank.com API may be slow.',
    qPageTitle: 'AI question detail', qTopBrands: 'Brands named in this question (last 4 weeks)', qResponses: 'Answers and citations by AI service', qBackHome: 'Back to home',
    genrankSourceLine: 'Source: GenRank.com · All AI search index, mention and citation data comes from the GenRank.com API v2.',
    rx: {
      gap_question: (p, ctx) => ({
        title: `Total gap on “${p.question}”`,
        desc: `${esc(ctx.brandName)} is never mentioned in AI answers to this question, while ${p.rivals.slice(0, 3).map((r) => `<b>${esc(r.name)}</b> (${pct(r.inclusion)})`).join(', ')} are.`,
        action: 'Create comparison / guide content that answers this exact question and place it on sources AI cites (blogs, communities, media).',
        chips: p.rivals.map((r) => `${r.name} ${pct(r.inclusion)}`),
        questionSlug: p.slug
      }),
      behind_questions: (p) => ({
        title: `Behind rivals on ${p.count} questions`,
        desc: p.items.map((it) => `<b>${esc(it.question)}</b> — us ${pct(it.ours)} vs ${esc(it.rival_name)} ${pct(it.rival)}`).join('<br>'),
        action: 'To flip losing questions, add evidence-backed comparison content and third-party citations (reviews, communities, media) to close the visibility gap.',
        chips: [`${p.count} losing questions`],
        questionSlug: p.items[0] ? p.items[0].slug : null
      }),
      weak_surface: (p, ctx) => ({
        title: `Weak share on ${p.surface}`,
        desc: `On this AI service (weight ${p.weight}%), ${esc(ctx.brandName)} was mentioned ${p.ours.mentions} of ${p.ours.trials} times (${pct(p.ours.rate)}), while <b>${esc(p.rival.name)}</b> leads with ${p.rival.mentions}/${p.rival.trials} (${pct(p.rival.rate)}).`,
        action: 'Prioritise the source types and outlets this service cites most, and shape content to its answer style (tables, rankings, comparisons).',
        chips: [`gap ${(Math.abs(p.gap) * 100).toFixed(1)}%p`, `weight ${p.weight}%`, `${p.rival.name} ${pct(p.rival.rate)}`]
      }),
      strong_surface: (p, ctx) => ({
        title: `Leading on ${p.surface}`,
        desc: `${p.rival && p.rival.rate > 0 ? `+${(p.gap * 100).toFixed(1)}%p ahead of ${esc(p.rival.name)}` : `mention rate ${pct(p.ours.rate)} (${p.ours.mentions}/${p.ours.trials})`} — extend this strength to the other services.`,
        action: 'Repackage the messages and evidence that win on this service into content for the other services.',
        chips: [`us ${pct(p.ours.rate)}`, `weight ${p.weight}%`]
      }),
      source_gap: (p, ctx) => ({
        title: p.rivals && p.rivals.length ? `${p.domain} is cited for rivals, but not for you` : `${p.domain} is cited in the category, but not for your brand`,
        desc: p.rivals && p.rivals.length
          ? `This week <b>${esc(p.domain)}</b> (${ctx.typeLabel}) was cited in ${p.responses} answers across ${p.questions} questions of this category, alongside rival answers (${p.rivals.map((r) => `${esc(r.name)} ${r.answers}×`).join(', ')}).`
          : `This week <b>${esc(p.domain)}</b> (${ctx.typeLabel}) was cited in ${p.responses} answers across ${p.questions} questions of this category, but never in answers that mention your brand.`,
        action: 'Get content that features your brand onto this domain (reviews, articles, community posts, product pages).',
        chips: [`${p.responses} responses`, `${p.questions} questions`, ...(p.top_title ? [p.top_title.slice(0, 28)] : [])]
      }),
      source_mix: (p, ctx) => ({
        title: `Category citations concentrate in ${ctx.typeLabel}`,
        desc: `${p.share_pct}% of citing responses this week came from ${ctx.typeLabel} sources; the most cited domain is <b>${esc(p.top_domain)}</b> (${p.top_responses}×).`,
        action: 'Allocate your content assets in line with the source mix and build relationships with the top domains first.',
        chips: [`${ctx.typeLabel} ${p.share_pct}%`, `${p.top_domain} ${p.top_responses}×`]
      }),
      rank_slip: (p) => ({
        title: `Category rank ${p.prev_rank} → ${p.rank} (▼${p.delta})`,
        desc: `Fell ${p.delta} places from last week. Check the question win/loss map to see where you slipped.`,
        action: 'Review answers to the first questions that slipped, and see which new sources rivals are cited by.',
        chips: [`now #${p.rank}`, `prev. #${p.prev_rank}`]
      }),
      rank_up: (p) => ({
        title: `Category rank ${p.prev_rank} → ${p.rank} (▲${p.delta})`,
        desc: `Rose ${p.delta} places from last week. Check the questions and services driving it and reinforce them.`,
        action: 'Find the driver and extend it to similar questions and services.',
        chips: [`now #${p.rank}`, `prev. #${p.prev_rank}`]
      }),
      strength_question: (p) => ({
        title: `Strong on “${p.question}”`,
        desc: `4-week inclusion ${pct(p.inclusion)}, mean rank ${p.mean_rank == null ? '—' : p.mean_rank} — ahead of rivals.`,
        action: 'Reuse the winning message (differentiators, evidence, wording) across other content and marketing copy.',
        chips: [`inclusion ${pct(p.inclusion)}`, `mean rank ${p.mean_rank == null ? '—' : p.mean_rank}`],
        questionSlug: p.slug
      }),
      co_mention: (p, ctx) => ({
        title: `Most co-mentioned brand: “${p.name}”`,
        desc: `Named together in ${p.answers} answers across ${p.questions} questions and ${p.surfaces} services over the last 4 weeks.`,
        action: `Build “${p.name} vs ${ctx.brandName}” comparison content — AI is already connecting you.`,
        chips: [`${p.answers} co-mentions`, `${p.questions} questions`]
      })
    }
  };

  // ------------------------------------------------------------------ state
  const state = {
    lang: 'ko',
    view: 'home',
    brand: null,
    cat: null,
    comps: [],
    data: null,
    catData: null,
    presets: {},
    filter: 'all',
    loaderTimer: null,
    booted: false,
    graph: null,
    trend: null,
    modalSlug: null,
    home: null,
    questionData: null
  };

  function T() { return I18N[state.lang] || I18N.ko; }
  function t(key, params) {
    const dict = T();
    let s = dict[key];
    if (s === undefined) s = I18N.ko[key];
    if (s === undefined) return key;
    if (typeof s === 'function') return s(params || {});
    if (params) s = String(s).replace(/\{(\w+)\}/g, (m, k) => (params[k] !== undefined && params[k] !== null ? params[k] : m));
    return s;
  }
  const typeLabel = (ty) => t('t' + (ty || 'other'));
  const typeColor = (ty) => TYPE_COLORS[ty] || TYPE_COLORS.other;

  // ------------------------------------------------------------------ api
  function qsOf(params) {
    const p = new URLSearchParams();
    Object.keys(params || {}).forEach((k) => { const v = params[k]; if (v !== undefined && v !== null && v !== '') p.set(k, v); });
    return p.toString();
  }
  async function api(name, params, opts) {
    const qs = qsOf(params);
    const key = name + '?' + qs;
    if (window.__SSR__ && Object.prototype.hasOwnProperty.call(window.__SSR__, key)) {
      return JSON.parse(JSON.stringify(window.__SSR__[key]));
    }
    if (window.__SNAPSHOT__ && Object.prototype.hasOwnProperty.call(window.__SNAPSHOT__, key)) {
      return JSON.parse(JSON.stringify(window.__SNAPSHOT__[key]));
    }
    if (window.__SNAPSHOT_MODE__) {
      const err = new Error('Snapshot data missing: ' + key); err.status = 503; err.code = 'SNAPSHOT_MISSING'; throw err;
    }
    const timeoutMs = (opts && opts.timeoutMs) || 25000;
    const ctrl = (typeof AbortController !== 'undefined') ? new AbortController() : null;
    const timer = ctrl ? setTimeout(() => ctrl.abort(), timeoutMs) : null;
    let res;
    try {
      res = await fetch('/api/' + name + '?' + qs, { headers: { Accept: 'application/json' }, signal: ctrl ? ctrl.signal : undefined });
    } catch (e) {
      if (timer) clearTimeout(timer);
      const aborted = e && (e.name === 'AbortError' || e.code === 20);
      const err = new Error(aborted ? T().errTimeout : T().errNetwork);
      err.status = aborted ? 408 : 0; err.code = aborted ? 'TIMEOUT' : 'NETWORK';
      throw err;
    }
    if (timer) clearTimeout(timer);
    let body = null;
    try { body = await res.json(); } catch (e) { /* ignore */ }
    if (!res.ok) {
      const err = new Error((body && body.error) || ('HTTP ' + res.status));
      err.status = res.status; err.code = body && body.code; err.retry_after = body && body.retry_after; throw err;
    }
    return body;
  }

  function errorMessage(err) {
    const t0 = T();
    const status = err && err.status;
    const code = err && err.code;
    if (status === 429) return (err.retry_after ? t0.err429.replace('{s}', err.retry_after) : t0.err429b);
    if (status === 408 || code === 'TIMEOUT') return t0.errTimeout;
    if (status === 0 || code === 'NETWORK') return t0.errNetwork;
    if (code === 'SERVER_KEY_MISSING') return t0.errServerKey;
    if (status === 502 || status === 503 || status === 504) return t0.errUpstream + (err && err.message ? ' (' + err.message + ')' : '');
    return (err && err.message) || t0.errGeneric;
  }

  // ------------------------------------------------------------------ toast / loader
  let toastTimer = null;
  function showToast(msg) {
    const el = $('#toast'); if (!el) return;
    el.textContent = msg; el.classList.add('show');
    clearTimeout(toastTimer); toastTimer = setTimeout(() => el.classList.remove('show'), 2300);
  }

  function showLoader() {
    const app = $('#app');
    app.innerHTML = `<div class="loader"><div class="spinner"></div><h2>${esc(t('loadingTitle'))}</h2><p class="loader-hint">${esc(t('loadingHint'))}</p><ol class="loader-steps" id="loader-steps">${[1, 2, 3, 4].map((i) => `<li class="${i === 1 ? 'on' : ''}"><span class="bullet"></span>${esc(t('loading' + i))}</li>`).join('')}</ol><div class="loader-slow" id="loader-slow" hidden><p>${esc(t('loaderSlow'))}</p><button type="button" class="btn btn-ghost btn-sm" data-action="retry">${esc(t('retry'))}</button></div></div>`;
    clearInterval(state.loaderTimer);
    let i = 1;
    const started = Date.now();
    state.loaderTimer = setInterval(() => {
      const items = $$('#loader-steps li'); if (!items.length) { clearInterval(state.loaderTimer); return; }
      i = Math.min(i + 1, items.length);
      items.forEach((li, idx) => li.classList.toggle('on', idx < i));
      if (Date.now() - started > 12000) { const slow = $('#loader-slow'); if (slow) slow.hidden = false; }
    }, 650);
  }
  function stopLoader() { clearInterval(state.loaderTimer); state.loaderTimer = null; }

  function renderError(err) {
    stopLoader();
    const msg = errorMessage(err);
    const status = err && err.status;
    const hint = (status === 429 || status === 502 || status === 503 || status === 504 || status === 408 || status === 0 || (err && err.code === 'TIMEOUT')) ? T().errHint : '';
    $('#app').innerHTML = `<div class="error-box"><div class="err-icon">${icon('alert', 'ic-20')}</div><h2>${esc(t('errorTitle'))}</h2><p>${esc(msg)} ${err && err.code ? `<span class="chip">${esc(err.code)}</span>` : ''}</p>${hint ? `<p class="answers-line">${esc(hint)}</p>` : ''}<div class="error-actions"><button class="btn btn-primary" data-action="retry">${icon('bolt')}${esc(t('retry'))}</button><button class="btn btn-ghost" data-action="home">${esc(t('backHome'))}</button></div></div>`;
  }

  // ------------------------------------------------------------------ header/footer lang
  function setMeta(opts) {
    if (!opts) return;
    if (opts.title) document.title = opts.title;
    const setAttr = (sel, attr, val) => { const el = document.querySelector(sel); if (el && val != null) el.setAttribute(attr, val); };
    if (opts.description) {
      setAttr('meta[name="description"]', 'content', opts.description);
      setAttr('meta[property="og:description"]', 'content', opts.description);
      setAttr('meta[name="twitter:description"]', 'content', opts.description);
    }
    if (opts.title) {
      setAttr('meta[property="og:title"]', 'content', opts.title);
      setAttr('meta[name="twitter:title"]', 'content', opts.title);
    }
    if (opts.canonical) {
      setAttr('link[rel="canonical"]', 'href', opts.canonical);
      setAttr('meta[property="og:url"]', 'content', opts.canonical);
    }
  }
  const siteOrigin = () => (location.origin && location.origin.startsWith('http') ? location.origin : 'https://brandlens-jeongje0927.vercel.app');

  function applyChrome() {
    document.documentElement.lang = state.lang;
    const sub = $('#brand-sub'); if (sub) sub.textContent = t('brandSub');
    const sb = $('#source-badge'); if (sb) sb.textContent = t('source');
    const ko = $('#lang-ko'), en = $('#lang-en');
    if (ko) ko.classList.toggle('on', state.lang === 'ko');
    if (en) en.classList.toggle('on', state.lang === 'en');
    const ft = $('#footer-tagline'); if (ft) ft.textContent = t('footerTagline');
    const fs = $('#footer-source'); if (fs) fs.innerHTML = `<strong>${esc(t('footerSourcePre'))}</strong>${esc(t('footerSourceText'))}<a href="https://www.genrank.com" target="_blank" rel="noopener">${esc(t('footerSourceLink'))}</a>${esc(t('footerSourceAfter'))}`;
    const fn = $('#footer-note'); if (fn) fn.textContent = t('footerNote');
    const fm = $('#footer-meta'); if (fm) fm.textContent = t('footerMeta');
  }

  function setLang(lang) {
    state.lang = LANGS.includes(lang) ? lang : 'ko';
    state.home = null;
    try { localStorage.setItem('bl_lang', state.lang); } catch (e) { /* ignore */ }
    applyChrome();
  }
  const LANGS = ['ko', 'en'];

  // ------------------------------------------------------------------ router
  function buildUrl(params) {
    const p = params || {};
    const query = new URLSearchParams();
    let path = '/';
    if (p.qslug) path = '/question/' + encodeURIComponent(p.qslug);
    else if (p.page === 'regions') path = '/regions';
    else if (p.brand) {
      path = '/brand/' + encodeURIComponent(p.brand);
      if (p.cat) query.set('cat', p.cat);
    } else if (p.cat && p.page !== 'brand') {
      path = '/category/' + encodeURIComponent(p.cat);
    }
    if (p.lang && p.lang !== 'ko') query.set('lang', p.lang);
    if (p.comp) query.set('comp', p.comp);
    if (p.openq) query.set('openq', p.openq);
    const qs = query.toString();
    return path + (qs ? '?' + qs : '');
  }
  function pushUrl(params, replace) {
    const url = buildUrl(params);
    try { history[replace ? 'replaceState' : 'pushState'](null, '', url); } catch (e) { /* ignore */ }
  }
  function go(params) {
    closeModal(true);
    pushUrl(Object.assign({ lang: state.lang }, params), false);
    route();
  }

  function parseLoc() {
    const p = new URLSearchParams(location.search);
    const path = location.pathname.replace(/\/+$/, '') || '/';
    let page = 'home', brand = null, cat = null, qslug = null, m;
    if ((m = path.match(/^\/brand\/(.+)$/))) { page = 'brand'; brand = decodeURIComponent(m[1]); cat = p.get('cat') || null; }
    else if ((m = path.match(/^\/category\/(.+)$/))) { page = 'category'; cat = decodeURIComponent(m[1]); }
    else if ((m = path.match(/^\/question\/(.+)$/))) { page = 'question'; qslug = decodeURIComponent(m[1]); }
    else if (path === '/regions') { page = 'regions'; brand = p.get('brand') || null; }
    else if (p.get('brand')) { page = 'brand'; brand = p.get('brand'); cat = p.get('cat') || null; }
    else if (p.get('cat')) { page = 'category'; cat = p.get('cat'); }
    return { page, brand, cat, comp: p.get('comp') || null, openq: p.get('openq') || null, lang: p.get('lang') || null, qslug };
  }

  async function route() {
    stopLoader();
    const q = parseLoc();
    if (q.lang && LANGS.includes(q.lang)) setLang(q.lang);
    applyChrome();
    if (q.page === 'brand' && q.brand) { await loadDiagnosis(q.brand, q.cat, q.comp, q.openq); }
    else if (q.page === 'category' && q.cat) { await loadCategory(q.cat); }
    else if (q.page === 'question' && q.qslug) { await loadQuestionPage(q.qslug); }
    else if (q.page === 'regions') { await renderRegionsPage(q.brand); }
    else { state.view = 'home'; await renderHome(); }
    window.scrollTo({ top: 0, behavior: 'instant' in window ? 'instant' : 'auto' });
  }

  // ------------------------------------------------------------------ search component
  let searchSeq = 0;
  function attachSearch(root, opts) {
    const input = root.querySelector('input');
    const drop = root.querySelector('.suggest');
    if (!input || !drop) return;
    let timer = null, seq = 0, items = [], active = -1, lastFocus = false;

    function close() { drop.classList.add('hidden'); drop.innerHTML = ''; active = -1; items = []; }
    function fallbackSuggested() {
      const pr = state.presets && state.presets[state.lang];
      const out = [];
      if (pr && pr.presets) pr.presets.forEach((p) => { (p.leaders || []).slice(0, 1).forEach((l) => out.push({ slug: l.slug, name: l.name, category_key: p.key, category_name: p.name })); });
      return out;
    }
    function renderList(list, suggested, errMsg) {
      items = list; active = -1;
      if (!list.length) {
        const sugLen = (suggested && suggested.length) ? suggested.length : 0;
        const list2 = sugLen ? suggested : fallbackSuggested();
        const sugg = list2.map((s) => `<button type="button" class="sug" data-action="diagnose-brand" data-slug="${esc(s.slug)}" data-cat="${esc(s.category_key || '')}">${icon('plus')}${esc(s.name)}${s.category_name ? ` <small>· ${esc(s.category_name)}</small>` : ''}</button>`).join('');
        drop.innerHTML = `<div class="suggest-empty">${esc(errMsg || t('searchEmpty2'))}</div>${sugg ? `<div class="suggest-title">${esc(t('searchSuggestTitle'))}</div><div class="suggest-chips">${sugg}</div>` : ''}`;
        drop.classList.remove('hidden'); return;
      }
      drop.innerHTML = list.map((e, i) => {
        const cats = (e.categories || []).slice(0, 2).map((c) => c.name).filter(Boolean).join(' · ');
        const inc = e.score_summary && e.score_summary.inclusion_rate_4w;
        return `<div class="suggest-item" role="option" data-idx="${i}"><div class="suggest-avatar">${esc(initials(e.name))}</div><div class="suggest-main"><div class="suggest-name">${esc(e.name)}</div><div class="suggest-meta">${esc([e.type, cats].filter(Boolean).join(' · ') || '—')}</div></div>${inc != null ? `<span class="suggest-rate">${esc(pct(inc, 1))}</span>` : ''}</div>`;
      }).join('');
      drop.classList.remove('hidden');
    }
    async function runSearch(q) {
      const my = ++seq;
      try {
        const data = await api('search', { q, language: state.lang, limit: 8 });
        if (my !== seq) return;
        // 스냅샷 모드에서 해당 질의 데이터가 없으면 빈 목록으로 처리
        renderList(data.entities || [], data.suggested || []);
      } catch (e) {
        if (my !== seq) return;
        if (e && e.code === 'SNAPSHOT_MISSING') { renderList([]); return; }
        renderList([], [], errorMessage(e));
      }
    }
    input.addEventListener('input', () => {
      const q = input.value.trim();
      clearTimeout(timer);
      if (q.length < 2) { close(); return; }
      timer = setTimeout(() => runSearch(q), 220);
    });
    input.addEventListener('keydown', (e) => {
      if (drop.classList.contains('hidden')) return;
      if (e.key === 'ArrowDown') { e.preventDefault(); active = Math.min(active + 1, items.length - 1); paintActive(); }
      else if (e.key === 'ArrowUp') { e.preventDefault(); active = Math.max(active - 1, 0); paintActive(); }
      else if (e.key === 'Enter') { if (active >= 0 && items[active]) { e.preventDefault(); choose(items[active]); } else { e.preventDefault(); const q = input.value.trim(); if (q.length >= 2 && !items.length) runSearch(q); else if (items.length) choose(items[0]); else if (opts.onSubmit) opts.onSubmit(q); } }
      else if (e.key === 'Escape') { close(); }
    });
    function paintActive() { $$('.suggest-item', drop).forEach((el, i) => el.classList.toggle('active', i === active)); }
    drop.addEventListener('mousedown', (e) => {
      const it = e.target.closest('.suggest-item'); if (!it) return;
      e.preventDefault(); const idx = Number(it.dataset.idx); if (items[idx]) choose(items[idx]);
    });
    function choose(entity) { close(); input.value = entity.name; if (opts.onSelect) opts.onSelect(entity); }
    document.addEventListener('click', (e) => { if (!root.contains(e.target)) close(); });
    input.addEventListener('focus', () => { lastFocus = true; });
  }

  // ------------------------------------------------------------------ home view
  function weekBadgeText(wk) {
    if (!wk) return '';
    const prefix = state.lang === 'ko' ? '측정 주: ' : 'Week: ';
    return prefix + (wk.label_full || wk.label || '');
  }
  function updateWeekBadge(wk) {
    const el = $('#top-week-badge');
    if (el && wk) el.innerHTML = `<span class="wb-dot"></span>${esc(weekBadgeText(wk))}`;
  }
  function verdictChip(v) {
    return `<span class="verdict v-${esc(v)}">${esc(t('verdict_' + v))}</span>`;
  }
  function externalLink(url, label) {
    if (!url) return '';
    return `<a class="ext-link" href="${esc(safeUrl(url))}" target="_blank" rel="noopener noreferrer">${esc(label)} ↗</a>`;
  }
  function personaHtml(up) {
    if (!up || !up.line) return '';
    return `<div class="persona-box">
      <p class="persona-line">${icon('clock')}<span>${esc(up.line)}</span></p>
      <dl class="persona-grid">
        <div><dt>${esc(t('personaWho'))}</dt><dd>${esc(up.who || '')}</dd></div>
        <div><dt>${esc(t('personaWhen'))}</dt><dd>${esc(up.when || '')}</dd></div>
        <div><dt>${esc(t('personaBefore'))}</dt><dd>${esc(up.before || '')}</dd></div>
        <div><dt>${esc(t('personaAfter'))}</dt><dd><b>${esc(up.after || '')}</b></dd></div>
      </dl>
    </div>`;
  }

  function briefingHtml(home) {
    const d = home && home.diagnosis;
    if (!d) return `<div class="callout warn">${esc(t('errGeneric'))}${home && home.error ? ' — ' + esc(home.error) : ''}</div>`;
    const b = d.brand || {}, c = d.category || {}, sc = d.score || {}, inc = d.inclusion || {};
    const rg = d.regions_gap || {};
    const wl = d.workflow_links || {};
    const vc = d.verdict_counts || {};
    const vcTxt = ['gap', 'behind', 'parity', 'lead', 'dominant', 'open'].filter((k) => vc[k]).map((k) => `${t('verdict_' + k)} ${vc[k]}`).join(' · ');
    const qRows = (d.losses || []).concat(d.wins || []).slice(0, 6).map((q) => `<div class="ssr-q-row">
        ${verdictChip(q.verdict)}
        <span class="ssr-q-text"><a href="/question/${encodeURIComponent(q.slug)}">${esc(q.text)}</a> <a class="ext-mini" href="${esc(safeUrl(q.genrank_url))}" target="_blank" rel="noopener noreferrer">GenRank ↗</a></span>
        <span class="ssr-q-num"><b>${esc(state.lang === 'ko' ? '우리 ' : 'us ')}${esc(pct(q.ours, 1))}</b> vs ${esc(q.rival_name || '—')} ${esc(q.rival_inclusion != null ? pct(q.rival_inclusion, 1) : '—')}</span>
      </div>`).join('');
    const gaps = (d.source_gaps || []).map((g) => `<li><b>${esc(g.domain)}</b> <span class="badge-type">${esc(typeLabel(g.type))}</span> — ${esc(t('srcResponses', { n: nfmt(g.responses) }))} · ${esc(t('srcQuestions', { n: nfmt(g.questions) }))}${g.rivals && g.rivals.length ? ` · ${esc(t('briefRivals'))}: ${esc(g.rivals.map((r) => `${r.name} ${r.answers}`).join(', '))}` : ''}</li>`).join('');
    const plan = (d.weekly_plan || []).map((p) => `<li class="ssr-plan-item"><span class="plan-day">${esc(p.day)} ${esc(p.date_label)} ${esc(p.start)}</span><span class="rx-pri">P${esc(p.priority)}</span>
        <div class="plan-body"><b>${esc(p.title)}</b><div class="plan-action">${esc(p.action)}</div>${p.evidence && p.evidence.length ? `<div class="plan-ev">${esc(t('rxEvidence'))}: ${esc(p.evidence.join(' · '))}</div>` : ''}</div></li>`).join('');
    let regionHtml = '';
    if (rg.available) {
      const rows = (rg.regions || []).slice(0, 6).map((r) => `<tr><td class="heat-name">${esc(r.name)}</td><td><span class="chip">${esc(pct(r.rate_4w, 1))}</span></td><td class="${r.delta_pp > 0 ? 'delta-up' : 'delta-down'}">${esc((r.delta_pp > 0 ? '+' : '') + r.delta_pp + '%p')}</td><td>${esc(pct(r.week_rate, 1))}</td><td>${r.rank_in_region ? esc(t('rankOf', { r: r.rank_in_region, t: r.total_ranked })) : '—'}</td><td>${esc((r.top_entities && r.top_entities[0] && r.top_entities[0].name) || '—')}</td><td><a class="ext-mini" href="${esc(safeUrl(r.genrank_url))}" target="_blank" rel="noopener noreferrer">↗</a></td></tr>`).join('');
      regionHtml = `<div class="panel-title">${esc(t('regionTitle'))}</div><p class="answers-line">${esc(rg.summary || '')}</p>
        <div class="heat-scroll"><table class="heat"><thead><tr><th>${esc(t('regionCol'))}</th><th>${esc(t('regionOurRate'))}</th><th>${esc(t('regionDelta'))}</th><th>${esc(t('regionWeek'))}</th><th>${esc(t('regionRank'))}</th><th>${esc(t('regionTop'))}</th><th>GenRank.com</th></tr></thead><tbody>${rows}</tbody></table></div>
        ${rg.priority_regions && rg.priority_regions.length ? `<p class="callout warn"><b>${esc(t('regionPriority'))}:</b> ${esc(rg.priority_regions.map((x) => x.name).join(', '))}</p>` : ''}
        <p class="answers-line"><a href="/regions?brand=${encodeURIComponent(b.slug || '')}">${esc(t('regionOpen'))} →</a></p>`;
    }
    return `
      ${personaHtml(home.user_problem)}
      <article class="card section-body ssr-diag briefing-card">
        <div class="briefing-head">
          <div class="brand-identity">
            <div class="brand-avatar" aria-hidden="true">${esc(initials(b.name))}</div>
            <div style="min-width:0">
              <div class="brand-type">${esc(t('briefingTitle'))} · ${esc(d.week_label_full || d.week_label || '')}</div>
              <h3 class="brand-name">${esc(b.name)}</h3>
              <div class="badge-row">
                <a class="chip chip--amber" href="${esc(safeUrl(c.genrank_url))}" target="_blank" rel="noopener noreferrer">${esc(c.name)} ${esc(c.rank)}위 / ${esc(nfmt(c.total))} · GenRank.com ↗</a>
                <span class="chip week-chip">${esc(t('weekChipPrefix'))} ${esc(d.week_label_full || d.week_label || '')}</span>
                <a class="chip chip--outline" href="/category/${encodeURIComponent(c.key || '')}">${esc(t('catExplore'))}</a>
              </div>
            </div>
          </div>
          <a class="btn btn-primary" href="/brand/${encodeURIComponent(b.slug || '')}">${esc(t('briefingOpen', { brand: b.name }))} ${icon('arrowRight')}</a>
        </div>
        <div class="ssr-kpis">
          <div class="kpi-card"><div class="kpi-label">${esc(t('scoreTitle'))}</div><div class="kpi-value">${esc(sc.value != null ? Number(sc.value).toFixed(1) : '—')} <small>${esc(sc.grade || '')}</small></div><div class="kpi-sub">${esc(state.lang === 'ko' ? '업계 순위 50% + 점유율 30% + 질문 커버리지 20% · 자체 합성 지표' : 'standing 50% + share 30% + coverage 20% · own composite metric')}</div></div>
          <div class="kpi-card"><div class="kpi-label">${esc(t('kpiInclusion'))}</div><div class="kpi-value">${esc(pct(inc.rate, 1))}</div><div class="kpi-sub">${esc(t('kpiInclusionSub', { mentions: nfmt(inc.mentions), trials: nfmt(inc.trials) }))}</div></div>
          <div class="kpi-card"><div class="kpi-label">${esc(t('kpiRank'))}</div><div class="kpi-value">${esc(c.rank != null ? c.rank : '—')}<small>/ ${esc(nfmt(c.total))}</small></div><div class="kpi-sub">${esc(c.name)}</div></div>
          <div class="kpi-card"><div class="kpi-label">${esc(t('sumBattle'))}</div><div class="kpi-value">${esc(d.questions_total || 0)}<small>${esc(state.lang === 'ko' ? '개 질문' : ' questions')}</small></div><div class="kpi-sub">${esc(vcTxt)}</div></div>
        </div>
        <div class="panel-title">${esc(t('battleTitle'))}</div>
        <div class="ssr-q-list">${qRows}</div>
        <div class="split-2" style="margin-top:16px">
          <div><div class="panel-title">${esc(t('srcGapTitle'))}</div><ul class="ssr-gap-list">${gaps || `<li>${esc(t('srcNoGap'))}</li>`}</ul></div>
          <div><div class="panel-title">${esc(t('calTitle'))}</div><p class="answers-line">${esc(t('calSub'))}</p>
            <div class="ssr-actions"><a class="btn btn-primary btn-sm" href="${esc(safeHref(wl.calendar_ics))}">📅 ${esc(t('calBtn'))}</a>
            <a class="btn btn-ghost btn-sm" href="${esc(safeHref(wl.brief_md))}">📄 ${esc(t('briefDownload'))}</a></div></div>
        </div>
        <div class="panel-title" style="margin-top:18px">${esc(state.lang === 'ko' ? '이번 주 실행 플랜 (화~금)' : 'This week\'s execution plan (Tue–Fri)')}</div>
        <ol class="ssr-plan">${plan}</ol>
        <div style="margin-top:18px">${regionHtml}</div>
        <p class="ssr-source">${esc(t('genrankSourceLine'))} ${externalLink(b.genrank_url, t('genrankSee'))}</p>
      </article>`;
  }

  async function renderHome(force) {
    stopLoader();
    state.view = 'home'; state.brand = null; state.cat = null; state.data = null;
    const app = $('#app');
    const ssrHome = (window.__SSR__ && window.__SSR__.home) || null;
    if (!state.home && ssrHome && ssrHome.language === state.lang) state.home = ssrHome;
    const up = (state.home && state.home.user_problem) || {};
    app.innerHTML = `
      <section class="hero">
        <div class="hero-inner">
          <div class="hero-copy">
            <span class="hero-eyebrow"><span class="pulse"></span>${esc(t('heroEyebrow'))}</span>
            <h1 class="hero-title">${t('heroTitle')}</h1>
            <p class="hero-sub">${esc(t('heroSub'))}</p>
            ${up.who ? `<div class="hero-persona"><span>👤 ${esc(up.who)}</span><span>🕘 ${esc(up.when)}</span><span>⏱ ${esc(state.lang === 'ko' ? '2시간 → 30초 주간 실행 브리핑' : '2 hours → 30-second briefing')}</span></div>` : ''}
            <div class="search-wrap" id="home-search">
              <div class="search-box">
                ${icon('search', 'ic-20')}
                <input type="text" id="home-search-input" autocomplete="off" spellcheck="false" placeholder="${esc(t('searchPlaceholder'))}" aria-label="${esc(t('searchPlaceholder'))}">
                <button type="button" class="btn btn-primary" id="home-search-btn">${icon('search')}<span class="long">${esc(t('searchBtn'))}</span></button>
              </div>
              <div class="suggest hidden" role="listbox"></div>
            </div>
            <div class="hero-meta">
              <span>${icon('spark')}${esc(t('heroMeta1'))}</span>
              <span>${icon('shield')}${esc(t('heroMeta2'))}</span>
              <span>${icon('bolt')}${esc(t('heroMeta3'))}</span>
            </div>
          </div>
          <div class="hero-art" aria-hidden="true">${heroArt()}</div>
        </div>
      </section>
      <section class="home-section container">
        ${up.line ? `<div class="persona-banner"><span class="pulse"></span><b>${esc(up.who || '')}</b> — ${esc(up.line)}</div>` : ''}
        <div class="block-head"><div><h2 class="block-title">${esc(t('briefingTitle'))}</h2><p class="block-sub">${esc(t('briefingSub'))}</p></div></div>
        <div id="briefing-body"><div class="card" style="padding:20px;color:var(--muted)"><div class="spinner sm" style="display:inline-block;vertical-align:middle;margin-right:8px"></div>${esc(t('loadingTitle'))}</div></div>
      </section>
      <section class="home-section container">
        <div class="block-head">
          <div><h2 class="block-title">${esc(t('presetsTitle'))}</h2><p class="block-sub">${esc(t('presetsSub'))}</p></div>
        </div>
        <div class="preset-grid" id="preset-grid"><div class="card" style="padding:20px;color:var(--muted);grid-column:1/-1">${esc(t('presetsLoading'))}</div></div>
      </section>
      <section class="home-section tight container">
        <div class="block-head"><div><h2 class="block-title">${esc(t('stepsTitle'))}</h2></div></div>
        <div class="steps-grid">
          ${[1, 2, 3].map((i) => `<div class="step-card" data-step="${i}"><h3>${esc(t('step' + i + 'Title'))}</h3><p>${esc(t('step' + i + 'Desc'))}</p></div>`).join('')}
        </div>
      </section>
      <section class="container">
        <div class="home-cta">
          <div><h2>${esc(t('homeCtaTitle'))}</h2><p>${esc(t('homeCtaSub'))}</p></div>
          <button type="button" class="btn btn-primary" id="cta-search">${icon('radar')}${esc(t('homeCtaBtn'))}</button>
        </div>
      </section>`;

    const searchRoot = $('#home-search');
    attachSearch(searchRoot, { onSelect: (e) => go({ brand: e.slug }) });
    const input = $('#home-search-input');
    const submit = () => {
      const q = input.value.trim();
      if (q.length < 2) { input.focus(); return; }
      const first = searchRoot.querySelector('.suggest-item');
      if (first) { first.dispatchEvent(new MouseEvent('mousedown', { bubbles: true })); }
      else { const ev = new KeyboardEvent('keydown', { key: 'Enter', bubbles: true }); input.dispatchEvent(ev); }
    };
    $('#home-search-btn').addEventListener('click', submit);
    $('#cta-search').addEventListener('click', () => { input.focus(); window.scrollTo({ top: 0, behavior: 'smooth' }); });

    // 이번 주 브리핑 (서버 SSR 데이터가 있으면 바로 렌더)
    const briefing = async () => {
      const body = $('#briefing-body'); if (!body) return;
      try {
        let home = state.home;
        if (!home || force) { home = await api('home', { language: state.lang }); state.home = home; }
        if (home && home.week_info) updateWeekBadge(home.week_info);
        const el = $('#briefing-body'); if (!el) return;
        el.innerHTML = briefingHtml(home);
      } catch (e) {
        const el = $('#briefing-body'); if (!el) return;
        el.innerHTML = `<div class="error-box"><div class="err-icon">${icon('alert', 'ic-20')}</div><h3>${esc(t('errorTitle'))}</h3><p>${esc(errorMessage(e))}</p><p class="answers-line">${esc(t('errHint'))}</p><div class="error-actions"><button class="btn btn-primary" data-action="retry">${icon('bolt')}${esc(t('retry'))}</button></div></div>`;
      }
    };
    briefing();

    // presets
    try {
      let data = state.presets[state.lang];
      if (!data) {
        data = await api('presets', { language: state.lang });
        state.presets[state.lang] = data;
      }
      const grid = $('#preset-grid'); if (!grid) return;
      const presets = data.presets || [];
      if (!presets.length) { grid.innerHTML = `<div class="card" style="padding:20px;color:var(--muted);grid-column:1/-1">${esc(t('presetsFail'))}</div>`; return; }
      grid.innerHTML = presets.map((p) => {
        const leaders = (p.leaders || []).slice(0, 3);
        return `<article class="preset-card">
          <div class="preset-cat"><h3><a href="/category/${encodeURIComponent(p.key)}">${esc(p.name)}</a></h3><small>${esc(t('presetBrands', { n: nfmt(p.brands), q: nfmt(p.questions) }))} · ${externalLink(p.genrank_url, 'GenRank.com')}</small></div>
          <div class="preset-leaders">${leaders.map((l) => `<button type="button" class="preset-brand ${leaders[0] === l ? 'top' : ''}" data-action="diagnose-brand" data-slug="${esc(l.slug)}" data-cat="${esc(p.key)}" title="${esc(l.name)}">${leaders[0] === l ? icon('trophy') : ''}${esc(l.name)}</button>`).join('')}</div>
          <div class="preset-actions">
            <button type="button" class="btn btn-primary" data-action="diagnose-brand" data-slug="${esc(p.brand.slug)}" data-cat="${esc(p.key)}">${esc(t('presetDiagnose', { brand: p.brand.name }))}</button>
            <button type="button" class="btn btn-ghost" data-action="category" data-key="${esc(p.key)}">${esc(t('presetCategory'))}</button>
          </div>
        </article>`;
      }).join('');
    } catch (e) {
      const grid = $('#preset-grid'); if (grid) grid.innerHTML = `<div class="card" style="padding:20px;color:var(--muted);grid-column:1/-1">${esc(t('presetsFail'))} ${esc(errorMessage(e))}</div>`;
    }
  }

  function heroArt() {
    // 장식용 레이더/네트워크 그래픽 (실제 데이터와 무관한 일러스트)
    const pts = [[300, 120, 9], [120, 190, 7], [320, 270, 8], [150, 320, 6], [250, 200, 12], [360, 190, 5], [210, 95, 5], [90, 260, 4]];
    const edges = [[0, 4], [1, 4], [2, 4], [3, 4], [4, 5], [4, 6], [1, 3], [0, 7], [2, 5], [6, 0]];
    return `<svg viewBox="0 0 430 430" xmlns="http://www.w3.org/2000/svg">
      <defs>
        <radialGradient id="hg" cx="50%" cy="50%" r="50%"><stop offset="0" stop-color="#4f5bd5" stop-opacity=".55"/><stop offset="1" stop-color="#14182f" stop-opacity="0"/></radialGradient>
        <linearGradient id="hl" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#ffb020"/><stop offset="1" stop-color="#f97316"/></linearGradient>
      </defs>
      <circle cx="215" cy="215" r="200" fill="url(#hg)"/>
      <g fill="none" stroke="rgba(255,255,255,.14)" stroke-width="1.2">
        <circle cx="215" cy="215" r="70"/><circle cx="215" cy="215" r="125"/><circle cx="215" cy="215" r="180"/>
      </g>
      <g class="orbit" fill="none" stroke="rgba(255,176,32,.35)" stroke-width="1.6" stroke-dasharray="4 9">
        <circle cx="215" cy="215" r="152"/>
      </g>
      <g stroke="rgba(148,163,255,.45)" stroke-width="1.6">
        ${edges.map(([a, b]) => `<line x1="${pts[a][0]}" y1="${pts[a][1]}" x2="${pts[b][0]}" y2="${pts[b][1]}"/>`).join('')}
      </g>
      ${pts.map((p, i) => i === 4
        ? `<circle cx="${p[0]}" cy="${p[1]}" r="20" fill="url(#hl)" opacity=".22"/><circle cx="${p[0]}" cy="${p[1]}" r="12" fill="url(#hl)"/>`
        : `<circle cx="${p[0]}" cy="${p[1]}" r="${p[2]}" fill="${i % 3 === 0 ? '#60a5fa' : '#c7d2fe'}" opacity=".92"/>`).join('')}
      <g font-family="system-ui, sans-serif" font-size="11" font-weight="700" fill="#dfe5ff">
        <text x="262" y="112">ChatGPT</text><text x="40" y="176">Gemini</text><text x="336" y="286">Claude</text><text x="92" y="344">Naver AI</text><text x="286" y="192">Google AI</text>
      </g>
      <g transform="translate(315,350)">
        <rect x="0" y="0" width="104" height="46" rx="12" fill="rgba(255,255,255,.08)" stroke="rgba(255,255,255,.18)"/>
        <text x="12" y="19" font-family="system-ui, sans-serif" font-size="9.5" font-weight="700" fill="#aeb8e6">SOURCE</text>
        <text x="12" y="35" font-family="system-ui, sans-serif" font-size="12.5" font-weight="800" fill="#ffffff">GenRank.com</text>
      </g>
    </svg>`;
  }

  // ------------------------------------------------------------------ diagnosis: load & render
  async function loadDiagnosis(brand, cat, compParam, openq) {
    state.view = 'diagnosis'; state.brand = brand; state.cat = cat || null;
    state.comps = (compParam && compParam !== '__none__') ? compParam.split(',').filter(Boolean) : [];
    state.data = null; state.graph = null; state.trend = null; state.filter = 'all';
    showLoader();
    try {
      const params = { brand, language: state.lang };
      if (cat) params.cat = cat;
      if (compParam) params.competitors = compParam;
      const d = await api('diagnosis', params);
      stopLoader();
      state.data = d;
      state.comps = (d.competitors || []).map((c) => c.slug);
      updateWeekBadge(d.week_info);
      const ss0 = d.brand.score_summary || {};
      setMeta({
        title: state.lang === 'ko'
          ? `${d.brand.name} AI 검색 진단 — BrandLens 지수 ${Number(d.score.value).toFixed(1)} ${d.score.grade} · ${d.primary_category.name} ${d.primary_category.rank}위/${nfmt(d.primary_category.total)} | BrandLens`
          : `${d.brand.name} AI search diagnosis — BrandLens score ${Number(d.score.value).toFixed(1)} ${d.score.grade} | BrandLens`,
        description: `${d.week_label || ''} GenRank.com 데이터로 ${d.brand.name}의 AI 답변 노출률 ${pct(ss0.inclusion_rate_4w, 1)}, ${d.primary_category.name} ${d.primary_category.rank}위/${nfmt(d.primary_category.total)}, 질문별 승패·빠진 출처 도메인·지역 온도차·주간 실행 캘린더.`,
        canonical: `${siteOrigin()}/brand/${encodeURIComponent(d.brand.slug || brand)}`
      });
      renderDiagnosis();
      if (openq) openQuestion(openq);
      loadNetwork();
      loadTrend();
    } catch (e) {
      if (e && e.code === 'SNAPSHOT_MISSING') {
        $('#app').innerHTML = `<div class="error-box"><div class="err-icon">${icon('alert', 'ic-20')}</div><h2>${esc(t('errorTitle'))}</h2><p>${esc(e.message)}</p></div>`; return;
      }
      renderError(e);
    }
  }

  function renderDiagnosis() {
    const d = state.data; if (!d) return;
    const b = d.brand, pc = d.primary_category, sc = d.score;
    const catName = pc.name;
    const total = pc.total || (pc.rank ? '—' : '—');
    const ss = b.score_summary || {};

    // --- score ring
    const R = 54, C = 2 * Math.PI * R;
    const dash = (clamp(sc.value, 0, 100) / 100) * C;
    const bd = sc.breakdown || {};
    const bdRow = (key, detail) => {
      const item = bd[key] || { value: 0, weight: 0 };
      return `<div class="sb-row" title="${esc(t('bd_' + key))} ${pctp(item.value, 0)}"><span>${esc(t('bd_' + key))}</span><span class="sb-bar"><i style="width:${clamp(item.value, 0, 100)}%"></i></span><b>${esc(detail || pctp(item.value, 0))}</b></div>`;
    };

    // --- KPI values
    const rankDelta = (pc.previous_rank && pc.rank) ? (pc.previous_rank - pc.rank) : 0;
    let deltaHtml = '';
    if (pc.previous_rank && pc.rank) {
      if (rankDelta > 0) deltaHtml = `<span class="kpi-delta up">${icon('arrowUp')}${esc(t('kpiUp', { n: rankDelta }))}</span>`;
      else if (rankDelta < 0) deltaHtml = `<span class="kpi-delta down">${icon('arrowDown')}${esc(t('kpiDown', { n: -rankDelta }))}</span>`;
      else deltaHtml = `<span class="kpi-delta flat">${esc(t('kpiSame'))}</span>`;
    }
    const brandRow = d.matrix ? (d.matrix.rows || []).find((r) => r.is_brand) : null;

    // --- partial note
    let partialHtml = '';
    if (d.partial && d.partial.length) partialHtml = `<div class="partial-note" style="margin-top:12px">${esc(t('partialNote', { parts: d.partial.join(', ') }))}</div>`;

    $('#app').innerHTML = `
    <div class="diag-wrap">
      <div class="container">
        ${d.user_problem && d.user_problem.line ? `<div class="persona-banner"><span class="pulse"></span><b>${esc(d.user_problem.who || '')}</b> — ${esc(d.user_problem.line)}</div>` : ''}
        <nav class="breadcrumb" aria-label="breadcrumb">
          <button type="button" class="link" data-action="home">${esc(t('bcHome'))}</button><span class="sep">/</span>
          <button type="button" class="link" data-action="category" data-key="${esc(pc.key)}">${esc(catName)}</button><span class="sep">/</span>
          <span class="here">${esc(b.name)}</span>
        </nav>

        <div class="card diag-head">
          <div class="brand-identity">
            <div class="brand-avatar" aria-hidden="true">${esc(initials(b.name))}</div>
            <div style="min-width:0">
              <h1 class="brand-name">${esc(b.name)}</h1>
              <div class="brand-type">${esc(b.type || '')} ${b.genrank_url ? `· <a class="ext-mini" href="${esc(safeUrl(b.genrank_url))}" target="_blank" rel="noopener noreferrer">${esc(t('genrankBrand'))} ↗</a>` : ''}</div>
              ${b.description ? `<p class="brand-desc">${esc(b.description)}</p>` : ''}
              <div class="badge-row">
                <a class="chip chip--amber" href="${esc(safeUrl(pc.genrank_url || '#'))}" target="_blank" rel="noopener noreferrer" title="${esc(t('genrankCat'))}">${icon('trophy')} ${esc(catName)} ${esc(pc.rank != null ? pc.rank : '—')}위 / ${esc(nfmt(total))} · GenRank.com ↗</a>
                <span class="chip week-chip">${icon('clock')} ${esc(t('weekChipPrefix'))} ${esc((d.week_info && d.week_info.label_full) || d.week_label_full || t('weekOf', { date: weekFmt(d.week_start) }))}</span>
                <span class="chip chip--outline">${esc(t('methodology', { v: d.methodology_version || '—' }))}</span>
                ${(b.aliases || []).slice(0, 3).map((a) => `<span class="chip chip--outline">${esc(a)}</span>`).join('')}
              </div>
              <div class="brand-meta">
                <span>${icon('shield')}${esc(t('dataBy', { ver: d.api_version || '2' }))}</span>
                ${(d.categories_ranked || []).filter((c) => c.key !== pc.key).slice(0, 3).map((c) => `<a class="link" style="font-size:12px;color:var(--muted)" href="${esc(safeUrl(c.genrank_url || '#'))}" target="_blank" rel="noopener noreferrer" title="${esc(t('genrankCat'))}">${esc(c.name)} ${esc(c.rank)}위 ↗</a>`).join('')}
              </div>
            </div>
          </div>
          <div class="score-card">
            <div class="score-title">${esc(t('scoreTitle'))}</div>
            <div class="score-ring">
              <svg width="132" height="132" viewBox="0 0 132 132">
                <circle cx="66" cy="66" r="${R}" fill="none" stroke="#eef0f6" stroke-width="11"/>
                <circle cx="66" cy="66" r="${R}" fill="none" stroke="url(#ringg)" stroke-width="11" stroke-linecap="round" stroke-dasharray="${dash.toFixed(1)} ${C.toFixed(1)}"/>
                <defs><linearGradient id="ringg" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#ffb020"/><stop offset="1" stop-color="#f97316"/></linearGradient></defs>
              </svg>
              <div class="score-center"><span class="score-value">${esc(sc.value.toFixed(1))}</span><span class="score-grade">${esc(sc.grade)}</span></div>
            </div>
            <div class="score-breakdown">
              ${bdRow('standing', bd.standing && bd.standing.rank ? '#' + bd.standing.rank : null)}
              ${bdRow('presence', bd.presence && bd.presence.trials ? `${bd.presence.mentions}/${bd.presence.trials}` : null)}
              ${bdRow('coverage', bd.coverage && bd.coverage.total ? `${bd.coverage.covered}/${bd.coverage.total}` : null)}
            </div>
            <div class="score-note">${esc(t('scoreNote'))}</div>
          </div>
        </div>

        <div class="kpi-grid">
          <div class="kpi-card">
            <div class="kpi-label">${icon('target')}${esc(t('kpiInclusion'))}</div>
            <div class="kpi-value">${esc(pct(ss.inclusion_rate_4w, 1))}</div>
            <div class="kpi-sub">${esc(t('kpiInclusionSub', { mentions: nfmt(ss.mentions_4w), trials: nfmt(ss.trials_4w) }))}</div>
          </div>
          <div class="kpi-card">
            <div class="kpi-label">${icon('trophy')}${esc(t('kpiRank'))}</div>
            <div class="kpi-value">${esc(pc.rank != null ? pc.rank : '—')}<small>/ ${esc(nfmt(total))}</small> ${deltaHtml}</div>
            <div class="kpi-sub">${esc(t('kpiRankSub', { total: nfmt(total), score: pc.score != null ? Number(pc.score).toFixed(1) : '—' }))}${pc.previous_rank ? ` · ${esc(t('kpiPrev', { p: pc.previous_rank }))}` : ''}</div>
          </div>
          <div class="kpi-card">
            <div class="kpi-label">${icon('quote')}${esc(t('kpiQuestions'))}</div>
            <div class="kpi-value">${esc(nfmt(ss.questions))}</div>
            <div class="kpi-sub">${esc(t('kpiQuestionsSub', { n: pc.questions != null ? pc.questions : '—' }))}</div>
          </div>
          <div class="kpi-card">
            <div class="kpi-label">${icon('chart')}${esc(t('kpiMentions'))}</div>
            <div class="kpi-value">${esc(brandRow ? pct(brandRow.total.rate, 1) : '—')}</div>
            <div class="kpi-sub">${esc(brandRow ? t('kpiMentionsSub', { mentions: nfmt(brandRow.total.mentions), trials: nfmt(brandRow.total.trials), rate: pct(brandRow.total.rate, 1) }) : '—')}</div>
          </div>
        </div>
        ${partialHtml}

        <section class="section" id="sec-comp">
          <div class="section-head">
            <div>
              <div class="section-title"><span class="num">01</span>${esc(t('compTitle'))}</div>
              <p class="section-sub">${esc(t('compSub'))}</p>
            </div>
          </div>
          <div class="card section-body">${competitorsHtml(d)}</div>
        </section>

        <section class="section" id="sec-battle">
          <div class="section-head">
            <div>
              <div class="section-title"><span class="num">02</span>${esc(t('battleTitle'))}</div>
              <p class="section-sub">${esc(t('battleSub'))}</p>
            </div>
          </div>
          <div class="card section-body" id="battle-body">${battlefieldHtml(d)}</div>
        </section>

        <section class="section" id="sec-heat">
          <div class="section-head">
            <div>
              <div class="section-title"><span class="num">03</span>${esc(t('heatTitle'))}</div>
              <p class="section-sub">${esc(t('heatSub'))}</p>
            </div>
          </div>
          <div class="card section-body">${heatmapHtml(d.matrix, { brandId: b.id, comps: d.competitors, surfaceAnalysis: d.surface_analysis })}</div>
        </section>

        <section class="section" id="sec-src">
          <div class="section-head">
            <div>
              <div class="section-title"><span class="num">04</span>${esc(t('srcTitle'))}</div>
              <p class="section-sub">${esc(t('srcSub'))}</p>
            </div>
          </div>
          <div class="card section-body">${sourcesHtml(d)}</div>
        </section>

        <section class="section" id="network-section">
          <div class="section-head">
            <div>
              <div class="section-title"><span class="num">05</span>${esc(t('netTitle'))}</div>
              <p class="section-sub">${esc(t('netSub'))}</p>
            </div>
          </div>
          <div class="card section-body" id="network-body"><div class="modal-loading"><div class="spinner sm"></div>${esc(t('netLoading'))}</div></div>
        </section>

        <section class="section" id="trend-section">
          <div class="section-head">
            <div>
              <div class="section-title"><span class="num">06</span>${esc(t('trendTitle'))}</div>
              <p class="section-sub">${esc(t('trendSub'))}</p>
            </div>
          </div>
          <div class="card section-body" id="trend-body">${trendRecentHtml(d)}</div>
        </section>

        <section class="section" id="sec-rx">
          <div class="section-head">
            <div>
              <div class="section-title"><span class="num">07</span>${esc(t('rxTitle'))}</div>
              <p class="section-sub">${esc(t('rxSub'))}</p>
            </div>
          </div>
          <div class="rx-grid" id="rx-grid">${prescriptionHtml(d)}</div>
        </section>

        <section class="section" id="sec-workflow">
          <div class="section-head">
            <div>
              <div class="section-title"><span class="num">08</span>${esc(t('wfTitle'))}</div>
              <p class="section-sub">${esc(t('wfSub'))}</p>
            </div>
          </div>
          <div class="wf-grid">
            ${calendarHtml(d)}
            ${briefHtml(d)}
          </div>
          <div class="card section-body" id="region-card" style="margin-top:16px">${regionGapHtml(d.regions_gap, d)}</div>
        </section>

        <section class="section no-print">
          <div class="card export-card">
            <div><h3>${esc(t('exportTitle'))}</h3><p>${esc(t('exportSub'))}</p></div>
            <div class="export-actions">
              <button type="button" class="btn btn-primary" data-action="copy-summary">${icon('copy')}${esc(t('exportCopySummary'))}</button>
              <button type="button" class="btn btn-ghost" data-action="print">${icon('print')}${esc(t('exportPrint'))}</button>
              <button type="button" class="btn btn-ghost" data-action="copy-link">${icon('link')}${esc(t('exportLink'))}</button>
            </div>
          </div>
        </section>
      </div>
    </div>`;

    bindDiagnosisEvents();
  }

  // ------------------------------------------------------------------ 월요 실행 워크플로우 컴포넌트
  function calendarHtml(d) {
    const plan = d.weekly_plan || [];
    const wl = d.workflow_links || {};
    const items = plan.map((p) => `<li class="ssr-plan-item">
        <span class="plan-day">${esc(p.day)} ${esc(p.date_label)} ${esc(p.start)}</span>
        <span class="rx-pri">P${esc(p.priority)}</span>
        <div class="plan-body"><b>${esc(p.title)}</b><div class="plan-action">${esc(p.action)}</div>
        ${p.evidence && p.evidence.length ? `<div class="plan-ev">${esc(t('rxEvidence'))}: ${esc(p.evidence.join(' · '))}</div>` : ''}
        <div class="plan-links">${p.site_link ? `<a href="${esc(p.site_link)}">${esc(t('detailBtn'))}</a>` : ''}${p.genrank_url ? `${p.site_link ? ' · ' : ''}<a href="${esc(safeUrl(p.genrank_url))}" target="_blank" rel="noopener noreferrer">GenRank.com ↗</a>` : ''}</div>
        </div></li>`).join('');
    return `<div class="card section-body wf-card" id="wf-calendar">
      <div class="panel-title">${icon('clock')} ${esc(t('calTitle'))}</div>
      <p class="answers-line">${esc(t('calSub'))}</p>
      <div class="ssr-actions"><a class="btn btn-primary" href="${esc(safeHref(wl.calendar_ics))}">📅 ${esc(t('calBtn'))}</a></div>
      ${plan.length ? `<ol class="ssr-plan">${items}</ol>` : `<p class="callout muted">${esc(t('rxEmpty'))}</p>`}
    </div>`;
  }

  function briefHtml(d) {
    const br = d.brief || {};
    const wl = d.workflow_links || {};
    const chs = (br.channels || []).map((ch) => `<div class="ssr-brief-card">
        <div class="gdomain">${esc(ch.domain)} <span class="badge-type">${esc(ch.type_label || typeLabel(ch.type))}</span></div>
        <div class="gmeta">${esc(t('briefFormat'))}: ${esc(ch.format || '')}</div>
        <div class="gmeta">${esc(t('briefWhat'))}: ${esc(ch.what || '')}</div>
        ${ch.rival_text ? `<div class="grivals">${esc(t('briefRivals'))}: ${esc(ch.rival_text)}</div>` : ''}
        ${(ch.headlines || []).slice(0, 2).map((h) => `<div class="gmeta">💡 ${esc(h)}</div>`).join('')}
        <div class="gmeta"><small>${esc(t('briefMust'))}: ${esc((ch.must_include || []).join(' / '))}</small></div>
        <div class="gmeta"><small>${esc(t('briefChecklist'))}: ${esc((ch.checklist || []).join(' → '))}</small></div>
        ${ch.genrank_url ? `<div class="gmeta"><a class="ext-mini" href="${esc(safeUrl(ch.genrank_url))}" target="_blank" rel="noopener noreferrer">${esc(t('genrankQ'))} ↗</a></div>` : ''}
      </div>`).join('');
    const losing = (br.losing_questions || []).map((q) => `<li><b>${esc(q.text)}</b> — ${esc(state.lang === 'ko' ? '우리 ' : 'us ')}${esc(pct(q.ours, 1))} vs ${esc(q.rival_name || '—')} ${esc(pct(q.rival, 1))} <a class="ext-mini" href="${esc(safeUrl(q.genrank_url))}" target="_blank" rel="noopener noreferrer">GenRank ↗</a></li>`).join('');
    return `<div class="card section-body wf-card" id="wf-brief">
      <div class="panel-title">${icon('doc')} ${esc(t('briefTitle2'))}</div>
      <p class="answers-line">${esc(t('briefSub'))}</p>
      <div class="ssr-actions">
        <button type="button" class="btn btn-primary" data-action="copy-brief">${icon('copy')}${esc(t('briefCopy'))}</button>
        <a class="btn btn-ghost" href="${esc(safeHref(wl.brief_md))}">📄 ${esc(t('briefDownload'))}</a>
      </div>
      <div class="ssr-brief-grid">${chs || `<p class="callout muted">${esc(t('rxEmpty'))}</p>`}</div>
      ${losing ? `<div class="panel-title" style="margin-top:14px">${esc(t('briefLosing'))}</div><ul class="ssr-gap-list">${losing}</ul>` : ''}
    </div>`;
  }

  function regionGapHtml(rg) {
    if (!rg || !rg.available) {
      return `<div class="panel-title">${icon('globe')} ${esc(t('regionTitle'))}</div><p class="callout muted">${esc((rg && rg.reason) || t('regionUnavailable'))}</p>`;
    }
    const rows = (rg.regions || []).map((r) => `<tr>
        <td class="heat-name">${esc(r.name)}</td>
        <td><span class="chip">${esc(pct(r.rate_4w, 1))}</span> <small class="cnt">${esc(nfmt(r.mentions_4w))}/${esc(nfmt(r.trials_4w))}</small></td>
        <td class="${r.delta_pp > 0 ? 'delta-up' : 'delta-down'}">${esc((r.delta_pp > 0 ? '+' : '') + r.delta_pp + '%p')}</td>
        <td>${esc(pct(r.week_rate, 1))}</td>
        <td>${r.rank_in_region ? esc(t('rankOf', { r: r.rank_in_region, t: r.total_ranked })) : '—'}</td>
        <td>${esc((r.top_entities && r.top_entities[0] && r.top_entities[0].name) || '—')}</td>
        <td><a class="ext-mini" href="${esc(safeUrl(r.genrank_url))}" target="_blank" rel="noopener noreferrer" title="${esc(t('genrankQ'))}">${esc(t('genrankSee'))} ↗</a></td></tr>`).join('');
    return `<div class="panel-title">${icon('globe')} ${esc(t('regionTitle'))} <small>${esc((rg.category || {}).name || '')}</small></div>
      <p class="answers-line">${esc(t('regionSub'))}</p>
      <p class="callout warn"><b>${esc(rg.summary || '')}</b></p>
      <div class="heat-scroll"><table class="heat"><thead><tr><th>${esc(t('regionCol'))}</th><th>${esc(t('regionOurRate'))}</th><th>${esc(t('regionDelta'))}</th><th>${esc(t('regionWeek'))}</th><th>${esc(t('regionRank'))}</th><th>${esc(t('regionTop'))}</th><th>GenRank.com</th></tr></thead><tbody>${rows}</tbody></table></div>
      <div class="split-2" style="margin-top:12px">
        <div>${(rg.priority_regions || []).length ? `<div class="panel-title">${esc(t('regionPriority'))}</div><ul class="ssr-gap-list">${rg.priority_regions.map((x) => `<li><b>${esc(x.name)}</b> — ${esc(pct(x.rate_4w, 1))} (${esc(x.delta_pp > 0 ? '+' : '')}${esc(x.delta_pp)}%p) · Top: ${esc((x.top_entities || []).slice(0, 2).map((z) => z.name).join(', '))} · <a class="ext-mini" href="${esc(safeUrl(x.genrank_url))}" target="_blank" rel="noopener noreferrer">GenRank ↗</a></li>`).join('')}</ul>` : ''}</div>
        <div>${(rg.strong_regions || []).length ? `<div class="panel-title">${esc(t('regionStrong'))}</div><ul class="ssr-gap-list">${rg.strong_regions.map((x) => `<li><b>${esc(x.name)}</b> — ${esc(pct(x.rate_4w, 1))} · ${esc(t('regionWeek'))} ${esc(pct(x.week_rate, 1))} · <a class="ext-mini" href="${esc(safeUrl(x.genrank_url))}" target="_blank" rel="noopener noreferrer">GenRank ↗</a></li>`).join('')}</ul>` : ''}</div>
      </div>`;
  }

  // ------------------------------------------------------------------ competitors
  function competitorsHtml(d) {
    const b = d.brand, comps = d.competitors || [];
    const bRow = { id: b.id, slug: b.slug, name: b.name, isBrand: true, score_summary: b.score_summary, rank: d.primary_category.rank, prev: d.primary_category.previous_rank, questions: b.score_summary.questions, brandlens: d.score, type: b.type, genrank_url: b.genrank_url };
    const rows = [bRow].concat(comps.map((c) => ({ id: c.id, slug: c.slug, name: c.name, isBrand: false, score_summary: c.score_summary, rank: c.rank_in_category, prev: c.previous_rank, questions: c.questions_count, brandlens: c.brandlens, type: c.type, genrank_url: c.genrank_url })));

    const maxInc = Math.max(0.0001, ...rows.map((r) => (r.score_summary && r.score_summary.inclusion_rate_4w) || 0));

    const chips = comps.map((c, i) => `<span class="comp-chip"><span class="dot" style="background:${COMP_COLORS[i % 3]}"></span>${esc(c.name)}<button type="button" data-action="remove-comp" data-id="${esc(c.id)}" aria-label="${esc(t('compRemove'))}">${icon('close')}</button></span>`).join('');
    const sugList = (d.suggestions || []).filter((s) => !comps.some((c) => c.id === s.id)).slice(0, 6);
    const sugHtml = sugList.length ? `<div class="comp-suggest"><span>${esc(t('compSuggested'))}</span>${sugList.map((s) => {
      const reason = s.reason === 'peer' ? t('reasonPeer', { r: s.rank != null ? s.rank : '—' }) : t('reasonCo', { n: s.answers != null ? s.answers : '—' });
      return `<button type="button" class="sug" data-action="add-comp" data-slug="${esc(s.slug)}" data-id="${esc(s.id)}" ${comps.length >= 3 ? 'disabled' : ''}>${icon('plus')}${esc(s.name)} <small>· ${esc(reason)}</small></button>`;
    }).join('')}</div>` : '';

    const trs = rows.map((r, idx) => {
      const color = r.isBrand ? BRAND_COLOR : COMP_COLORS[(idx - 1) % 3];
      const ss = r.score_summary || {};
      const inc = ss.inclusion_rate_4w || 0;
      const rankCell = r.rank != null ? `${esc(r.rank)}위 / ${esc(nfmt(d.primary_category.total))}` : esc(t('cmpOutOf100'));
      let delta = '';
      if (r.prev && r.rank) { const dl = r.prev - r.rank; if (dl > 0) delta = `<span class="kpi-delta up">▲${dl}</span>`; else if (dl < 0) delta = `<span class="kpi-delta down">▼${-dl}</span>`; }
      return `<tr class="${r.isBrand ? 'cmp-row-brand' : ''}">
        <td><div class="cmp-name"><span class="dot" style="background:${color}"></span><div>${esc(r.name)}${r.isBrand ? `<small>${esc(t('cmpOurs'))}</small>` : (r.type ? `<small>${esc(r.type)}</small>` : '')}${r.genrank_url ? ` <a class="ext-mini" href="${esc(safeUrl(r.genrank_url))}" target="_blank" rel="noopener noreferrer">GenRank ↗</a>` : ''}</div></div></td>
        <td><span class="cmp-num">${rankCell}</span> ${delta}</td>
        <td class="cmp-bar-cell"><div class="cmp-num">${esc(pct(inc, 1))}</div><div class="cmp-bar"><i style="width:${(inc / maxInc) * 100}%;background:${color}"></i></div></td>
        <td><span class="cmp-num">${esc(nfmt(ss.mentions_4w))}</span> <span style="color:var(--muted);font-size:12px">/ ${esc(nfmt(ss.trials_4w))}</span></td>
        <td><span class="cmp-num">${esc(r.questions != null ? r.questions : '—')}</span></td>
        <td><span class="chip ${r.isBrand ? 'chip--amber' : 'chip--indigo'}">${esc(r.brandlens ? r.brandlens.value.toFixed(1) : '—')} · ${esc(r.brandlens ? r.brandlens.grade : '')}</span></td>
      </tr>`;
    }).join('');

    return `
      <div class="comp-toolbar">
        ${chips || `<span class="chip chip--outline">${esc(t('compNone'))}</span>`}
        <div class="comp-add-wrap" id="comp-add-wrap">
          <div style="display:flex;align-items:center;gap:6px;border:1px solid var(--line);border-radius:10px;padding:5px 10px;background:#fff;min-width:230px">
            ${icon('search')}<input id="comp-search-input" type="text" autocomplete="off" placeholder="${esc(t('compAddPlaceholder'))}" style="border:0;outline:0;font:inherit;font-size:13px;flex:1;min-width:0;background:transparent" ${comps.length >= 3 ? 'disabled' : ''}>
          </div>
          <div class="suggest hidden" role="listbox" style="top:calc(100% + 6px);min-width:300px"></div>
        </div>
        ${comps.length >= 3 ? `<span class="chip chip--outline">${esc(t('compLimit'))}</span>` : ''}
      </div>
      ${sugHtml}
      <div class="cmp-scroll">
        <table class="cmp-table">
          <thead><tr><th>${esc(t('cmpColBrand'))}</th><th>${esc(t('cmpColRank'))}</th><th>${esc(t('cmpColInclusion'))}</th><th>${esc(t('cmpColMentions'))}</th><th>${esc(t('cmpColQuestions'))}</th><th>${esc(t('cmpColScore'))}</th></tr></thead>
          <tbody>${trs}</tbody>
        </table>
      </div>`;
  }

  function bindCompSearch() {
    const wrap = $('#comp-add-wrap'); if (!wrap) return;
    const input = wrap.querySelector('input'); const drop = wrap.querySelector('.suggest');
    if (!input || !drop || input.disabled) return;
    attachSearch(wrap, {
      onSelect: (e) => addCompetitor(e.slug, e.id)
    });
  }

  function addCompetitor(slug, id) {
    const d = state.data; if (!d) return;
    const comps = d.competitors || [];
    if (comps.length >= 3) { showToast(t('compLimit')); return; }
    if (comps.some((c) => c.id === id || c.slug === slug)) return;
    const next = comps.map((c) => c.slug).concat([slug]).slice(0, 3);
    reloadWithComps(next);
  }
  function removeCompetitor(id) {
    const d = state.data; if (!d) return;
    const comps = d.competitors || [];
    const target = comps.find((c) => c.id === id); if (!target) return;
    const next = comps.filter((c) => c.id !== id).map((c) => c.slug);
    reloadWithComps(next);
  }
  async function reloadWithComps(slugs) {
    const d = state.data; if (!d) return;
    const compParam = slugs.length ? slugs.join(',') : '__none__';
    state.comps = slugs;
    pushUrl({ lang: state.lang, brand: d.brand.slug, cat: state.cat || undefined, comp: compParam }, true);
    // 같은 화면에서 비교 섹션만 다시 불러온다 (스크롤 유지)
    try {
      showCompBusy(true);
      const params = { brand: d.brand.slug, language: state.lang };
      if (state.cat) params.cat = state.cat;
      params.competitors = compParam;
      const nd = await api('diagnosis', params);
      state.data = nd;
      state.comps = (nd.competitors || []).map((c) => c.slug);
      state.filter = 'all';
      // 전체 재렌더 (스크롤 위치 보존)
      const y = window.scrollY;
      renderDiagnosis();
      window.scrollTo(0, y);
      loadNetwork(true);
      loadTrend(true);
    } catch (e) {
      showCompBusy(false);
      showToast(t('addCompError') + ' ' + (e.message || ''));
    }
  }
  function showCompBusy(on) {
    const sec = $('#sec-comp'); if (!sec) return;
    let ov = $('#comp-busy');
    if (on) {
      if (!ov) { ov = document.createElement('div'); ov.id = 'comp-busy'; ov.style.cssText = 'position:absolute;inset:0;background:rgba(255,255,255,.6);display:flex;align-items:center;justify-content:center;border-radius:20px;z-index:5'; ov.innerHTML = '<div class="spinner sm"></div>'; }
      const card = sec.querySelector('.section-body'); if (card) { card.style.position = 'relative'; card.appendChild(ov); }
    } else if (ov) ov.remove();
  }

  // ------------------------------------------------------------------ battlefield
  function battlefieldHtml(d) {
    const qs = d.questions || [];
    const counts = { all: qs.length };
    qs.forEach((q) => { counts[q.verdict] = (counts[q.verdict] || 0) + 1; });
    const order = ['gap', 'behind', 'parity', 'lead', 'dominant', 'open'];
    const filters = ['all'].concat(order.filter((v) => counts[v])).filter((v) => state.filter === 'all' || v === 'all' || counts[v]);
    if (state.filter !== 'all' && !counts[state.filter]) state.filter = 'all';
    const active = state.filter;

    const filterHtml = ['all'].concat(order).filter((v) => v === 'all' || counts[v]).map((v) => {
      const label = v === 'all' ? t('filterAll') : t('verdict_' + v);
      return `<button type="button" class="filter-btn ${active === v ? 'on' : ''}" data-action="filter" data-verdict="${v}">${esc(label)}<span class="n">${counts[v] || 0}</span></button>`;
    }).join('');

    const list = qs.filter((q) => active === 'all' || q.verdict === active);
    if (!list.length) return `<div class="filter-row">${filterHtml}</div><p class="callout muted">${esc(t('battleEmpty'))}</p>`;

    const compColor = (id) => { const idx = (d.competitors || []).findIndex((c) => c.id === id); return idx >= 0 ? COMP_COLORS[idx % 3] : OTHER_COLOR; };

    const rows = list.map((q) => {
      const ours = q.ours || { inclusion: 0, mean_rank: null, models: 0 };
      const rival = q.best_rival;
      const max = Math.max(ours.inclusion || 0, rival ? rival.inclusion : 0, 0.01);
      const isWin = q.verdict === 'lead' || q.verdict === 'dominant';
      const isLose = q.verdict === 'gap' || q.verdict === 'behind';
      const metaBits = [];
      if (q.intent) metaBits.push(t('intent_' + q.intent) !== 'intent_' + q.intent ? t('intent_' + q.intent) : q.intent);
      if (q.weeks_measured != null) metaBits.push(t('weeksN', { n: q.weeks_measured }));
      if (q.status === 'retired') metaBits.push(t('statusRetired'));
      return `<div class="q-row" role="button" tabindex="0" data-action="question" data-slug="${esc(q.slug)}">
        <span class="q-verdict">${verdictChip(q.verdict)}</span>
        <span class="q-text">${esc(q.text)}<small>${esc(metaBits.join(' · '))}</small></span>
        <span class="q-side ${isWin ? 'is-winner' : isLose ? 'is-loser' : ''}">
          <span class="q-side-label"><span>${esc(t('colOurs'))}</span><b>${esc(pct(ours.inclusion, 1))}${ours.mean_rank != null ? ` · ${esc(t('meanRank', { r: ours.mean_rank }))}` : ''}</b></span>
          <span class="q-bar"><i style="width:${(ours.inclusion / max) * 100}%"></i></span>
        </span>
        <span class="q-side rival ${rival && rival.inclusion > (ours.inclusion || 0) ? 'is-winner' : ''}">
          <span class="q-side-label"><span>${rival ? esc(rival.name) : esc(t('colRival'))}</span><b>${rival ? esc(pct(rival.inclusion, 1)) + (rival.mean_rank != null ? ` · ${esc(t('meanRank', { r: rival.mean_rank }))}` : '') : esc(t('neverMentioned'))}</b></span>
          <span class="q-bar rival"><i style="width:${rival ? (rival.inclusion / max) * 100 : 0}%;background:${rival ? compColor(rival.id) : '#cbd5e1'}"></i></span>
        </span>
        <a class="q-ext ext-mini" href="${esc(safeUrl(q.genrank_url))}" target="_blank" rel="noopener noreferrer" title="${esc(t('genrankQ'))}">GenRank ↗</a>
        <span class="q-detail-btn btn btn-xs btn-ghost">${icon('arrowRight')}</span>
      </div>`;
    }).join('');

    return `<div class="filter-row">${filterHtml}</div><div class="q-list">${rows}</div><p class="q-footnote">${esc(t('battleFootnote'))}</p>`;
  }

  // ------------------------------------------------------------------ heatmap
  function heatmapHtml(matrix, opts) {
    if (!matrix || !matrix.rows || !matrix.rows.length) return `<p class="callout muted">${esc(t('heatFailed'))}</p>`;
    const brandId = opts.brandId; const comps = opts.comps || [];
    const compIndex = (id) => comps.findIndex((c) => c.id === id);
    const surfaces = matrix.surfaces || [];
    const rows = matrix.rows || [];
    const maxRate = Math.max(0.0001, ...rows.flatMap((r) => (r.cells || []).map((c) => c.rate || 0)));

    // insight callouts
    let callouts = '';
    const sa = opts.surfaceAnalysis || [];
    if (sa.length && comps.length) {
      const worst = sa.reduce((a, b) => (b.gap < a.gap ? b : a), sa[0]);
      const best = sa.reduce((a, b) => (b.gap > a.gap ? b : a), sa[0]);
      if (worst.gap <= -0.03 && worst.best_rival && worst.best_rival.mentions > 0) {
        callouts += `<div class="callout warn"><strong>${esc(t('heatWeak'))}</strong>${esc(t('heatWeakDesc', { surface: worst.name, ours: pct(worst.ours.rate), om: worst.ours.mentions, ot: worst.ours.trials, rival: worst.best_rival.name, rr: pct(worst.best_rival.rate), rm: worst.best_rival.mentions, rt: worst.best_rival.trials, gap: (Math.abs(worst.gap) * 100).toFixed(1) }))}</div>`;
      }
      if (best.gap >= 0.03 && best.ours.mentions > 0) {
        const txt = best.best_rival && best.best_rival.rate > 0
          ? t('heatStrongDesc', { surface: best.name, ours: pct(best.ours.rate), om: best.ours.mentions, ot: best.ours.trials, rival: best.best_rival.name, rr: pct(best.best_rival.rate), gap: (best.gap * 100).toFixed(1) })
          : t('heatStrongAlone', { surface: best.name, ours: pct(best.ours.rate), om: best.ours.mentions, ot: best.ours.trials });
        callouts += `<div class="callout good"><strong>${esc(t('heatStrong'))}</strong>${esc(txt)}</div>`;
      }
    }
    const calloutHtml = callouts ? `<div class="heat-insights">${callouts}</div>` : '';

    const dotFor = (r) => {
      if (brandId && r.id === brandId) return BRAND_COLOR;
      const ci = compIndex(r.id);
      if (ci >= 0) return COMP_COLORS[ci % 3];
      return OTHER_COLOR;
    };

    const head = `<tr><th>${esc(t('heatModel'))}</th>${surfaces.map((s) => `<th>${esc(s.name)}<span class="w">${esc(t('weightN', { w: s.weight }))}</span></th>`).join('')}<th>${esc(t('heatTotal'))}</th></tr>`;
    const body = rows.map((r) => {
      const isBrand = brandId && r.id === brandId;
      const ci = compIndex(r.id);
      const cls = isBrand ? 'is-brand' : ci >= 0 ? 'is-comp' : '';
      const dot = dotFor(r);
      const name = `<div class="heat-name-in"><span class="dot" style="background:${dot}"></span><span>${esc(r.name)}${r.rank ? ` <small>${esc(t('heatRankN', { r: r.rank }))}</small>` : ''}</span></div>`;
      const cells = surfaces.map((s, i) => {
        const c = (r.cells || [])[i] || { mentions: 0, trials: 0, rate: 0 };
        const rate = c.rate || 0;
        if (!rate) return `<td><div class="heat-cell zero ${isBrand ? 'hl' : ''}" title="${esc(t('heatCellTitle', { brand: r.name, model: s.name, m: c.mentions, t: c.trials, rate: pct(rate) }))}"><span class="rate">0%</span><span class="cnt">0/${c.trials || 0}</span></div></td>`;
        const alpha = 0.10 + 0.62 * (rate / maxRate);
        const bg = `rgba(99,102,241,${alpha.toFixed(2)})`;
        return `<td><div class="heat-cell ${isBrand ? 'hl' : ''}" style="background:${bg}" title="${esc(t('heatCellTitle', { brand: r.name, model: s.name, m: c.mentions, t: c.trials, rate: pct(rate) }))}"><span class="rate">${esc(pct(rate, 0))}</span><span class="cnt">${c.mentions}/${c.trials}</span></div></td>`;
      }).join('');
      const tot = r.total || { mentions: 0, trials: 0, rate: 0 };
      return `<tr class="${cls}"><td class="heat-name">${name}</td>${cells}<td><span class="chip ${isBrand ? 'chip--amber' : ''}">${esc(pct(tot.rate, 1))}</span><span class="cnt" style="display:block;font-size:10px;color:var(--muted)">${tot.mentions}/${tot.trials}</span></td></tr>`;
    }).join('');

    return `${calloutHtml}<div class="heat-scroll"><table class="heat"><thead>${head}</thead><tbody>${body}</tbody></table></div>
      <div class="heat-legend"><span>${esc(t('heatLegendLow'))}</span><span class="scale"></span><span>${esc(t('heatLegendHigh'))}</span>${opts.window ? `<span style="margin-left:auto">${esc(opts.window.from_week || '')} ~ ${esc(opts.window.to_week || '')} · ${esc(t('srcWeek', { week: (opts.window.to_week || '').slice(0, 10) }))}</span>` : ''}</div>`;
  }

  // ------------------------------------------------------------------ sources
  function sourcesHtml(d) {
    return sourcesPanelHtml({
      citations: d.citations, types: d.source_types_total, brandSources: d.brand.sources, comps: d.competitors,
      sourceGap: d.source_gap, hasBrand: true
    });
  }

  function sourcesPanelHtml(ctx) {
    const cit = ctx.citations;
    if (!cit) return `<p class="callout muted">${esc(t('srcFail'))}</p>`;
    const types = (ctx.types || []).filter((ty) => ty.responses > 0);
    const typeBar = types.length ? `<div class="type-bar">${types.map((ty) => `<i style="width:${ty.share_pct}%;background:${typeColor(ty.type)}" title="${esc(typeLabel(ty.type))} ${ty.share_pct}%"></i>`).join('')}</div>` : '';
    const typeList = `<ul class="type-list">${(ctx.types || []).map((ty) => `<li><span class="tdot" style="background:${typeColor(ty.type)}"></span><span class="tname">${esc(typeLabel(ty.type))}</span><span class="tnum">${ty.responses}회</span><span class="tpct">${ty.share_pct}%</span></li>`).join('')}</ul>`;

    // answers line
    let ansLine = '';
    if (Array.isArray(cit.answers) && cit.answers.length) {
      const answers = cit.answers.reduce((a, x) => a + (x.answers || 0), 0);
      const cited = cit.answers.reduce((a, x) => a + (x.cited_answers || 0), 0);
      ansLine = `<div class="answers-line">${esc(t('srcAnswersLine', { answers: nfmt(answers), cited: nfmt(cited), p: answers ? ((cited / answers) * 100).toFixed(0) : 0 }))}</div>`;
    }

    // domain list with ours/rivals flags
    const oursMap = {}; (ctx.brandSources || []).forEach((s) => { oursMap[s.domain] = s; });
    const compSources = ctx.comps || [];
    const domains = (cit.domains || []).slice(0, 12);
    const domainRows = domains.map((dm, i) => {
      const inOurs = oursMap[dm.domain];
      const rivalTags = [];
      compSources.forEach((c, ci) => {
        const s = (c.sources || []).find((x) => x.domain === dm.domain && (x.answers || 0) > 0);
        if (s) rivalTags.push(`<span class="src-tag rival">${esc(t('srcRivalCited', { name: c.name, n: s.answers }))}</span>`);
      });
      const oursTag = ctx.hasBrand ? (inOurs ? `<span class="src-tag ok">${icon('check')} ${esc(t('srcOursCited', { n: inOurs.answers }))}</span>` : `<span class="src-tag no">${esc(t('srcNoOurs'))}</span>`) : '';
      const top = (dm.urls || [])[0];
      return `<div class="domain-row">
        <div class="domain-idx">${String(i + 1).padStart(2, '0')}</div>
        <div style="min-width:0">
          <div class="domain-top"><span class="domain-name">${esc(dm.domain)}</span><span class="badge-type" style="background:${typeColor(dm.type)}1a;color:${typeColor(dm.type)}">${esc(typeLabel(dm.type))}</span></div>
          <div class="domain-stats"><span>${esc(t('srcResponses', { n: dm.responses }))}</span><span>${esc(t('srcQuestions', { n: dm.questions }))}</span><span>${esc(t('srcModels', { n: dm.models }))}</span></div>
          ${(oursTag || rivalTags.length) ? `<div class="src-tags">${oursTag}${rivalTags.join('')}</div>` : ''}
          ${top && top.url ? `<a class="domain-url" href="${esc(safeUrl(top.url))}" target="_blank" rel="noopener">${icon('external')} ${esc(top.title || top.url)}</a>` : ''}
        </div>
      </div>`;
    }).join('');

    // source gap
    let gapHtml = '';
    if (ctx.hasBrand) {
      const gaps = (ctx.sourceGap || []).slice().sort((a, b) => (b.rivals.length - a.rivals.length) || (b.responses - a.responses)).slice(0, 3);
      if (gaps.length) {
        gapHtml = `<div class="gap-block">
          <div class="panel-title">${esc(t('srcGapTitle'))}</div>
          <p class="answers-line">${esc(t('srcGapSub'))}</p>
          <div class="gap-list">${gaps.map((g) => `<div class="gap-card">
            <div class="gdomain">${esc(g.domain)} <span class="badge-type">${esc(typeLabel(g.type))}</span></div>
            <div class="gmeta">${esc(t('srcResponses', { n: g.responses }))} · ${esc(t('srcQuestions', { n: g.questions }))} · ${esc(t('srcModels', { n: g.models }))}</div>
            ${g.rivals.length ? `<div class="grivals">${g.rivals.map((r) => esc(t('srcRivalCited', { name: r.name, n: r.answers }))).join(' · ')}</div>` : `<div class="gmeta">${esc(t('srcNoOurs'))}</div>`}
          </div>`).join('')}</div>
        </div>`;
      } else if ((cit.domains || []).length) {
        gapHtml = `<div class="gap-block"><div class="callout good">${esc(t('srcNoGap'))}</div></div>`;
      }
    }

    return `<div class="split-2">
        <div>
          <div class="panel-title">${esc(t('srcTypeTitle'))} <small>${esc(t('srcWeek', { week: weekFmt(cit.week_start) }))}</small></div>
          ${ansLine}${typeBar}${typeList}
        </div>
        <div>
          <div class="panel-title">${esc(t('srcDomainsTitle'))} <small>${esc(t('weekOf', { date: weekFmt(cit.week_start) }))}</small></div>
          <div class="domain-list">${domainRows || `<p class="callout muted">${esc(t('srcFail'))}</p>`}</div>
        </div>
      </div>${gapHtml}`;
  }

  // ------------------------------------------------------------------ network
  async function loadNetwork(silent) {
    const d = state.data; if (!d || state.view !== 'diagnosis') return;
    const body = $('#network-body'); if (!body) return;
    if (!silent) body.innerHTML = `<div class="modal-loading"><div class="spinner sm"></div>${esc(t('netLoading'))}</div>`;
    try {
      const data = await api('network', { category: d.primary_category.key, language: state.lang, nodes: 18, domains: 10 });
      state.graph = data;
      const el = $('#network-body'); if (!el) return;
      el.innerHTML = networkHtml(data, { brandId: d.brand.id, comps: d.competitors });
      bindGraphEvents();
    } catch (e) {
      const el = $('#network-body'); if (el) el.innerHTML = `<p class="callout muted">${esc(t('netFail'))}</p>`;
    }
  }

  function networkHtml(graph, opts) {
    const nodes = graph.nodes || []; const edges = graph.edges || [];
    if (!nodes.length) return `<p class="callout muted">${esc(t('netNone'))}</p>`;
    const brandId = opts.brandId || null;
    const comps = opts.comps || [];
    const compIdx = (id) => comps.findIndex((c) => c.id === id);
    const hasBrand = brandId && nodes.some((n) => n.id === brandId);

    const W = 760, H = 470;
    const pos = layoutGraph(nodes, edges, W, H);
    const posById = {}; nodes.forEach((n, i) => { posById[n.id] = pos[i]; });
    const nodeById = {}; nodes.forEach((n) => { nodeById[n.id] = n; });
    const maxAns = Math.max(1, ...nodes.map((n) => n.answers || 0));
    const maxEdge = Math.max(1, ...edges.map((e) => e.answers || 0));
    const radOf = (n) => 8 + 16 * Math.sqrt((n.answers || 1) / maxAns);

    const edgeSvg = edges.map((e) => {
      const a = posById[e.a], b = posById[e.b]; if (!a || !b) return '';
      const w = 1 + 4 * ((e.answers || 0) / maxEdge);
      const touchesBrand = brandId && (e.a === brandId || e.b === brandId);
      return `<line class="gedge ${touchesBrand ? 'is-brand' : ''}" x1="${a.x.toFixed(1)}" y1="${a.y.toFixed(1)}" x2="${b.x.toFixed(1)}" y2="${b.y.toFixed(1)}" stroke-width="${w.toFixed(1)}" stroke-opacity="${(0.1 + 0.42 * ((e.answers || 0) / maxEdge)).toFixed(2)}"><title>${esc((nodeById[e.a] || {}).name || '')} × ${esc((nodeById[e.b] || {}).name || '')}: ${e.answers}회</title></line>`;
    }).join('');

    const nodeSvg = nodes.map((n) => {
      const p = posById[n.id];
      const r = radOf(n);
      const isBrand = brandId && n.id === brandId;
      const ci = compIdx(n.id);
      const fill = isBrand ? BRAND_COLOR : ci >= 0 ? COMP_COLORS[ci % 3] : '#cbd5e1';
      const cls = `gnode ${isBrand ? 'is-brand' : ci >= 0 ? 'is-comp' : ''}`;
      const showLabel = true;
      const label = n.name.length > 12 ? n.name.slice(0, 11) + '…' : n.name;
      const ly = p.y - r - 5 < 14 ? p.y + r + 13 : p.y - r - 5;
      return `<g class="${cls}" data-node-id="${esc(n.id)}" tabindex="0" role="button" aria-label="${esc(n.name)}">
        <circle cx="${p.x.toFixed(1)}" cy="${p.y.toFixed(1)}" r="${r.toFixed(1)}" fill="${fill}" stroke="#fff" stroke-width="2.5"><title>${esc(n.name)} — ${n.answers}회</title></circle>
        ${showLabel ? `<text x="${p.x.toFixed(1)}" y="${ly.toFixed(1)}" text-anchor="middle">${esc(label)}</text>` : ''}
      </g>`;
    }).join('');

    // flows
    const ents = {}; ((graph.sources || {}).entities || []).forEach((e) => { ents[e.id] = e; });
    const links = ((graph.sources || {}).links || []).slice(0, 8);
    const flows = links.map((l) => `<div class="flow-row"><span class="fd">${esc(l.domain)}</span><span class="flow-arrow">→</span><span class="fe">${esc((ents[l.entity_id] || {}).name || '')}</span><span class="fa">${l.answers}회</span></div>`).join('');

    return `<div class="net-layout">
      <div>
        <div class="graph-box">
          <svg viewBox="0 0 ${W} ${H}" role="img" aria-label="${esc(t('netTitle'))}">${edgeSvg}${nodeSvg}</svg>
          <div class="graph-legend">
            <span><i class="ldot" style="background:${BRAND_COLOR}"></i>${esc(t('netLegendBrand'))}</span>
            ${comps.map((c, i) => `<span><i class="ldot" style="background:${COMP_COLORS[i % 3]}"></i>${esc(c.name)}</span>`).join('')}
            <span><i class="ldot" style="background:#cbd5e1"></i>${esc(t('netLegendOther'))}</span>
            <span style="margin-left:auto">${esc(t('netInWindow', { from: shortWeek((graph.window || {}).from_week), to: shortWeek((graph.window || {}).to_week) }))}</span>
          </div>
        </div>
        ${brandId && !hasBrand ? `<p class="callout muted" style="margin-top:10px">${esc(t('netOutOfTop', { n: nodes.length }))}</p>` : ''}
      </div>
      <div>
        <div class="graph-info" id="graph-info"><p style="color:var(--muted);font-size:12.5px">${esc(t('netClick'))}</p></div>
        <div class="panel-title" style="margin-top:16px">${esc(t('netFlows'))}</div>
        <p class="answers-line">${esc(t('netFlowsSub'))}</p>
        <div class="flow-list">${flows || `<span class="answers-line">—</span>`}</div>
      </div>
    </div>`;
  }

  function layoutGraph(nodes, edges, W, H) {
    const n = nodes.length; if (!n) return [];
    const idx = new Map(nodes.map((d, i) => [d.id, i]));
    const cx = W / 2, cy = H / 2;
    // 결정적 초기 배치: 순위가 높을수록 중앙에 가깝게 나선형으로
    const pos = nodes.map((d, i) => {
      const ang = i * 2.399963; const rr = Math.min(W, H) * 0.16 + Math.min(W, H) * 0.006 * i * 3.2;
      const r2 = Math.min(rr, Math.min(W, H) * 0.40);
      return { x: cx + r2 * Math.cos(ang), y: cy + r2 * Math.sin(ang) };
    });
    const maxE = Math.max(1, ...edges.map((e) => e.answers || 1));
    const k = Math.sqrt((W * H) / Math.max(n, 1)) * 0.60;
    const ITER = 280;
    for (let it = 0; it < ITER; it++) {
      const disp = pos.map(() => ({ x: 0, y: 0 }));
      for (let i = 0; i < n; i++) {
        for (let j = i + 1; j < n; j++) {
          let dx = pos[i].x - pos[j].x, dy = pos[i].y - pos[j].y;
          let dist = Math.hypot(dx, dy) || 0.01;
          const rep = (k * k) / dist * 1.05;
          const ux = dx / dist, uy = dy / dist;
          disp[i].x += ux * rep; disp[i].y += uy * rep; disp[j].x -= ux * rep; disp[j].y -= uy * rep;
        }
      }
      for (const e of edges) {
        const a = idx.get(e.a), b = idx.get(e.b); if (a == null || b == null) continue;
        const w = 0.35 + 1.65 * ((e.answers || 1) / maxE);
        let dx = pos[a].x - pos[b].x, dy = pos[a].y - pos[b].y;
        let dist = Math.hypot(dx, dy) || 0.01;
        const att = (dist * dist) / k * 0.26 * w;
        const ux = dx / dist, uy = dy / dist;
        disp[a].x -= ux * att; disp[a].y -= uy * att; disp[b].x += ux * att; disp[b].y += uy * att;
      }
      for (let i = 0; i < n; i++) { disp[i].x += (cx - pos[i].x) * 0.014; disp[i].y += (cy - pos[i].y) * 0.014; }
      const temp = 30 * (1 - it / ITER) + 1.2;
      for (let i = 0; i < n; i++) {
        const dx = disp[i].x, dy = disp[i].y; const dl = Math.hypot(dx, dy) || 0.01;
        const lim = Math.min(dl, temp);
        pos[i].x = clamp(pos[i].x + (dx / dl) * lim, 64, W - 64);
        pos[i].y = clamp(pos[i].y + (dy / dl) * lim, 30, H - 30);
      }
    }
    return pos;
  }

  let graphBound = false;
  function bindGraphEvents() {
    if (graphBound) return; graphBound = true;
    document.addEventListener('click', (ev) => {
      const g = ev.target.closest('.gnode'); if (!g) return;
      const id = g.getAttribute('data-node-id'); showGraphInfo(id);
    });
  }
  function showGraphInfo(nodeId) {
    const graph = state.graph; const d = state.data;
    const box = $('#graph-info'); if (!graph || !box) return;
    const node = (graph.nodes || []).find((n) => n.id === nodeId); if (!node) return;
    const brandId = d ? d.brand.id : null;
    const edge = (graph.edges || []).find((e) => (e.a === nodeId && e.b === brandId) || (e.b === nodeId && e.a === brandId));
    const isBrand = brandId && nodeId === brandId;
    const compIdx = d ? (d.competitors || []).findIndex((c) => c.id === nodeId) : -1;
    box.innerHTML = `<h4>${esc(node.name)}</h4>
      <div class="gi-meta">${node.rank ? esc(t('netRank', { r: node.rank })) + ' · ' : ''}${esc(t('netAnswers', { n: node.answers }))}</div>
      ${edge && !isBrand ? `<div>${icon('link')} ${esc(t('netShared', { n: edge.answers, q: edge.questions, s: edge.surfaces }))}</div>` : ''}
      ${node.id !== brandId ? `<button type="button" class="btn btn-sm btn-soft" data-action="diagnose-brand" data-slug="${esc(node.slug)}">${esc(t('netCta'))} ${icon('arrowRight')}</button>` : (compIdx >= 0 ? `<div class="chip chip--indigo">${esc(t('netLegendComp'))}</div>` : `<div class="chip chip--amber">${esc(t('netLegendBrand'))}</div>`)}
    `;
  }

  // ------------------------------------------------------------------ trend
  function trendRecentHtml(d) {
    const tr = (d.brand.trend || []).find((x) => x.category && x.category.key === d.primary_category.key) || (d.brand.trend || [])[0];
    if (!tr || !tr.points || !tr.points.length) return `<div class="modal-loading"><div class="spinner sm"></div>${esc(t('trendLoading'))}</div>`;
    return `<div class="panel-title">${esc(t('trendRecent'))} <small>${esc((tr.category || {}).name_ko ? (state.lang === 'ko' ? tr.category.name_ko : (tr.category.name_en || tr.category.name_ko)) : '')}</small></div>
      <div class="trend-recent">${tr.points.map((p) => `<span class="trend-chip"><small>${esc(weekFmt(p.week_start))}</small> <b>${p.rank != null ? p.rank + '위' : '—'}</b> <small>/ ${esc(nfmt(p.total))}</small></span>`).join('')}</div>
      <div class="modal-loading" id="trend-loading"><div class="spinner sm"></div>${esc(t('trendLoading'))}</div>`;
  }

  async function loadTrend() {
    const d = state.data; if (!d || state.view !== 'diagnosis') return;
    try {
      const data = await api('trend', { category: d.primary_category.key, entity: d.brand.id, language: state.lang, weeks: 12, top: 5 });
      state.trend = data;
      const body = $('#trend-body'); if (!body) return;
      body.innerHTML = trendHtml(data, { brandId: d.brand.id });
    } catch (e) {
      const body = $('#trend-body');
      if (body) {
        const loader = $('#trend-loading'); if (loader) loader.remove();
        body.insertAdjacentHTML('beforeend', `<p class="callout muted" style="margin-top:10px">${esc(t('trendFail'))}</p>`);
      }
    }
  }

  function trendHtml(data, opts) {
    const weeks = data.weeks || []; const points = data.points || []; const entities = data.entities || [];
    if (weeks.length < 2 || !points.length) return `<p class="callout muted">${esc(t('trendNoData'))}</p>`;
    const weekIdx = {}; weeks.forEach((w, i) => { weekIdx[w.week_start] = i; });
    const brandId = opts.brandId;
    // 시리즈: 현재 상위 5 + 우리 브랜드
    const seriesEnts = [];
    const seen = new Set();
    entities.filter((e) => e.current_rank != null && e.current_rank <= 5).sort((a, b) => a.current_rank - b.current_rank).forEach((e) => { if (!seen.has(e.id)) { seen.add(e.id); seriesEnts.push(e); } });
    const brandEnt = entities.find((e) => e.id === brandId);
    if (brandEnt && !seen.has(brandEnt.id)) { seen.add(brandEnt.id); seriesEnts.push(brandEnt); }
    const series = seriesEnts.map((e) => {
      const vals = new Array(weeks.length).fill(null);
      points.forEach((p) => { if (p.entity_id === e.id && weekIdx[p.week_start] != null) vals[weekIdx[p.week_start]] = p.rank; });
      return { id: e.id, name: e.name, isBrand: e.id === brandId, vals };
    }).filter((s) => s.vals.some((v) => v != null));
    if (!series.length) return `<p class="callout muted">${esc(t('trendNoData'))}</p>`;

    const W = 880, H = 330, padL = 48, padR = 150, padT = 20, padB = 36;
    const allVals = series.flatMap((s) => s.vals.filter((v) => v != null));
    const yMax = Math.max(5, Math.min(60, Math.max(...allVals)));
    const x = (i) => padL + (weeks.length === 1 ? 0 : (i / (weeks.length - 1)) * (W - padL - padR));
    const y = (r) => padT + ((clamp(r, 1, yMax) - 1) / (yMax - 1)) * (H - padT - padB);
    const palette = ['#6366f1', '#0ea5e9', '#14b8a6', '#ec4899', '#8b5cf6', '#64748b'];

    // grid
    const ticks = Array.from(new Set([1, Math.max(1, Math.round(yMax / 2)), yMax])).sort((a, b) => a - b);
    const grid = ticks.map((tk) => `<line x1="${padL}" x2="${W - padR}" y1="${y(tk).toFixed(1)}" y2="${y(tk).toFixed(1)}" stroke="#eef0f6" stroke-width="1"/><text x="${padL - 8}" y="${(y(tk) + 4).toFixed(1)}" text-anchor="end" font-size="11" fill="#98a2b3">${tk}${state.lang === 'ko' ? '위' : ''}</text>`).join('');
    // x labels
    const xLabels = weeks.map((w, i) => {
      if (weeks.length > 7 && i !== 0 && i !== weeks.length - 1 && i % (weeks.length > 10 ? 3 : 2) !== 0) return '';
      return `<text x="${x(i).toFixed(1)}" y="${H - 12}" text-anchor="middle" font-size="11" fill="#98a2b3">${esc(shortWeek(w.week_start))}</text>`;
    }).join('');

    // lines + end labels
    const endLabels = [];
    let nonBrandColor = 0;
    const lines = series.map((s) => {
      const color = s.isBrand ? '#f97316' : palette[nonBrandColor++ % palette.length];
      let dPath = ''; let pen = false;
      s.vals.forEach((v, i) => {
        if (v == null) { pen = false; return; }
        const X = x(i).toFixed(1), Y = y(v).toFixed(1);
        dPath += `${pen ? 'L' : 'M'}${X} ${Y}`;
        pen = true;
      });
      const dots = s.vals.map((v, i) => (v == null ? '' : `<circle cx="${x(i).toFixed(1)}" cy="${y(v).toFixed(1)}" r="${s.isBrand ? 4.2 : 3}" fill="${color}" stroke="#fff" stroke-width="1.5"><title>${esc(s.name)} · ${esc(weekFmt(weeks[i].week_start))}: ${v}${state.lang === 'ko' ? '위' : ''}</title></circle>`)).join('');
      // last point label
      let li = -1; for (let i = s.vals.length - 1; i >= 0; i--) { if (s.vals[i] != null) { li = i; break; } }
      if (li >= 0) endLabels.push({ name: s.name, y: y(s.vals[li]), x: x(li), color, isBrand: s.isBrand });
      return `<path d="${dPath}" fill="none" stroke="${color}" stroke-width="${s.isBrand ? 3.4 : 2}" stroke-linecap="round" stroke-linejoin="round" opacity="${s.isBrand ? 1 : 0.8}"/>${dots}`;
    }).join('');

    // collision-adjust end labels
    endLabels.sort((a, b) => a.y - b.y);
    for (let i = 1; i < endLabels.length; i++) { if (endLabels[i].y - endLabels[i - 1].y < 15) endLabels[i].y = endLabels[i - 1].y + 15; }
    const labelSvg = endLabels.map((l) => `<text x="${(W - padR + 10).toFixed(1)}" y="${(l.y + 4).toFixed(1)}" font-size="11.5" font-weight="${l.isBrand ? 800 : 600}" fill="${l.isBrand ? '#9a5200' : '#475467'}">${esc(l.name.length > 14 ? l.name.slice(0, 13) + '…' : l.name)}</text>`).join('');

    const legend = series.map((s, i) => {
      const color = s.isBrand ? '#f97316' : palette[series.slice(0, i).filter((q) => !q.isBrand).length % palette.length];
      return `<span><i class="ldot" style="background:${color}"></i>${esc(s.name)}</span>`;
    }).join('');

    return `<div class="trend-legend">${legend}<span style="margin-left:auto;color:var(--muted);font-weight:500">${esc(t('trendTopN', { n: 5 }))}</span></div>
      <div class="trend-box"><svg viewBox="0 0 ${W} ${H}" role="img" aria-label="${esc(t('trendTitle'))}">${grid}${xLabels}${lines}${labelSvg}</svg></div>
      <p class="trend-note">${esc(t('trendNote'))}</p>`;
  }

  // ------------------------------------------------------------------ prescription
  function insightCtx(d) {
    return {
      brandName: d.brand ? d.brand.name : '',
      typeLabelFor: (ty) => typeLabel(ty)
    };
  }
  function renderInsight(i, d) {
    const Tt = T(); const fn = Tt.rx && Tt.rx[i.code]; if (!fn) return '';
    const p = i.params || {};
    const ctx = insightCtx(d);
    ctx.typeLabel = typeLabel((p.type || 'other'));
    let r; try { r = fn(p, ctx); } catch (e) { return ''; }
    if (!r) return '';
    const pri = t('pri' + i.priority) || '';
    const chips = (r.chips || []).filter(Boolean).map((c) => `<span class="chip">${esc(c)}</span>`).join('');
    return `<article class="rx-card p${i.priority}">
      <div class="rx-top"><span class="rx-pri">${esc(pri)}</span><span class="rx-code">${esc(i.code.toUpperCase().replace(/_/g, ' '))}</span></div>
      <div class="rx-title">${esc(r.title)}</div>
      <div class="rx-desc">${r.desc}</div>
      <div class="rx-action">${icon('bolt')}<span>${esc(r.action)}</span></div>
      ${chips ? `<div class="rx-chips"><span style="font-size:11px;color:var(--muted);font-weight:700">${esc(t('rxEvidence'))}</span>${chips}</div>` : ''}
      ${r.questionSlug ? `<button type="button" class="btn btn-xs btn-ghost rx-link" data-action="question" data-slug="${esc(r.questionSlug)}">${esc(t('rxViewQuestion'))} ${icon('arrowRight')}</button>` : ''}
    </article>`;
  }
  function prescriptionHtml(d) {
    const list = d.insights || [];
    if (!list.length) return `<div class="callout muted">${esc(t('rxEmpty'))}</div>`;
    const html = list.map((i) => renderInsight(i, d)).join('');
    return html || `<div class="callout muted">${esc(t('rxEmpty'))}</div>`;
  }

  // ------------------------------------------------------------------ events for diagnosis
  function bindDiagnosisEvents() {
    bindCompSearch();
  }

  // ------------------------------------------------------------------ question modal
  function findQuestionText(slug) {
    const d = state.data;
    if (d && d.questions) { const q = d.questions.find((x) => x.slug === slug); if (q && q.text) return q.text; }
    if (state.catData && state.catData.questions) { const q = state.catData.questions.find((x) => x.slug === slug); if (q && q.text) return q.text; }
    return slug;
  }

  function openQuestion(slug) {
    state.modalSlug = slug;
    // URL 에 openq 추가
    const cur = parseLoc();
    pushUrl({ lang: state.lang, brand: cur.brand, cat: cur.cat, comp: cur.comp, openq: slug }, true);
    const root = $('#modal-root');
    root.innerHTML = `<div class="modal-backdrop" data-action="modal-backdrop">
      <div class="modal" role="dialog" aria-modal="true" aria-label="${esc(t('detailBtn'))}">
        <div class="modal-head">
          <div><h3>${esc(findQuestionText(slug))}</h3><div class="meta"><span class="chip chip--outline">${esc(slug)}</span></div></div>
          <button type="button" class="modal-close" data-action="close-modal" aria-label="${esc(t('modalClose'))}">${icon('close')}</button>
        </div>
        <div class="modal-body" id="modal-body"><div class="modal-loading"><div class="spinner sm"></div>${esc(t('modalLoading'))}</div></div>
      </div>
    </div>`;
    document.body.style.overflow = 'hidden';

    api('question', { slug, language: state.lang }).then((q) => {
      if (state.modalSlug !== slug) return;
      renderQuestionModal(q);
    }).catch((e) => {
      if (state.modalSlug !== slug) return;
      const body = $('#modal-body');
      if (body) body.innerHTML = `<p class="callout muted">${esc(t('modalFail'))} ${esc(e.message || '')}</p>`;
    });
  }

  function closeModal(silent) {
    const root = $('#modal-root'); if (!root) return;
    if (root.innerHTML) root.innerHTML = '';
    document.body.style.overflow = '';
    if (!silent) {
      const cur = parseLoc();
      if (cur.openq) pushUrl({ lang: state.lang, brand: cur.brand, cat: cur.cat, comp: cur.comp }, true);
    }
    state.modalSlug = null;
  }

  function questionContext() {
    const d = state.data;
    if (d) return { brandId: d.brand.id, brandName: d.brand.name, comps: d.competitors || [], verdict: (d.questions || []).find((q) => q.slug === state.modalSlug) };
    return { brandId: null, brandName: null, comps: [], verdict: null };
  }

  function renderQuestionModal(q) {
    const body = $('#modal-body'); if (!body) return;
    const ctx = questionContext();
    const brandId = ctx.brandId;
    const compIdx = (id) => (ctx.comps || []).findIndex((c) => c.id === id);
    const wrapHead = $('.modal-head');
    if (wrapHead) {
      const bits = [];
      const intent = q.question.intent || (ctx.verdict && ctx.verdict.intent);
      if (intent) bits.push(`<span class="chip">${esc(t('intent_' + intent) !== 'intent_' + intent ? t('intent_' + intent) : intent)}</span>`);
      bits.push(`<span class="chip ${q.question.status === 'retired' ? 'chip--outline' : 'chip--emerald'}">${esc(q.question.status === 'retired' ? t('statusRetired') : t('statusActive'))}</span>`);
      bits.push(`<span class="chip chip--outline">${icon('clock')} ${esc(t('weekOf', { date: weekFmt(q.week_start) }))}</span>`);
      if (q.methodology_version) bits.push(`<span class="chip chip--outline">${esc(t('methodology', { v: q.methodology_version }))}</span>`);
      if (q.question && q.question.genrank_url) bits.push(`<a class="chip chip--amber" href="${esc(safeUrl(q.question.genrank_url))}" target="_blank" rel="noopener noreferrer">${esc(t('genrankQ'))} ↗</a>`);
      if (q.question && q.question.page_url) bits.push(`<a class="chip chip--outline" href="/question/${encodeURIComponent(q.question.slug)}">${esc(t('detailBtn'))} →</a>`);
      const meta = wrapHead.querySelector('.meta'); if (meta) meta.innerHTML = bits.join('');
    }

    const responses = q.responses || [];
    const models = q.models || [];
    const modelById = {}; models.forEach((m) => { modelById[m.model_id] = m; });
    const respByModel = {}; responses.forEach((r) => { respByModel[r.model_id] = r; });

    // ---- summary strip
    let summary = '';
    if (brandId && ctx.verdict) {
      const ours = ctx.verdict.ours || { inclusion: 0, mean_rank: null };
      const rival = ctx.verdict.best_rival;
      summary = `<div class="summary-strip">
        <div class="sum-box"><div class="sum-label">${esc(t('modalSummaryOurs'))}</div><div class="sum-value">${esc(pct(ours.inclusion, 1))} ${ours.mean_rank != null ? `<small style="font-size:12px;color:var(--muted)">${esc(t('meanRank', { r: ours.mean_rank }))}</small>` : ''}</div></div>
        <div class="sum-box"><div class="sum-label">${esc(t('modalSummaryRival'))}</div><div class="sum-value">${rival ? `${esc(rival.name)} <small style="font-size:12px;color:var(--muted)">${esc(pct(rival.inclusion, 1))}</small>` : '—'}</div></div>
        <div class="sum-box"><div class="sum-label">${esc(t('modalSummaryVerdict'))}</div><div class="sum-value">${verdictChip(ctx.verdict.verdict)}</div></div>
      </div>`;
    } else {
      const entCount = new Set(); responses.forEach((r) => (r.entities || []).forEach((e) => entCount.add(e.id)));
      summary = `<div class="summary-strip">
        <div class="sum-box"><div class="sum-label">${esc(t('modalSummaryMentions'))}</div><div class="sum-value">${entCount.size}</div></div>
        <div class="sum-box"><div class="sum-label">${esc(t('modalSummaryModels'))}</div><div class="sum-value">${responses.length}</div></div>
        <div class="sum-box"><div class="sum-label">${esc(t('modalSummaryWeek'))}</div><div class="sum-value">${esc(weekFmt(q.week_start))}</div></div>
      </div>`;
    }

    // ---- model x entity matrix (this week's responses)
    let matrixHtml = '';
    if (responses.length) {
      const entMap = {};
      responses.forEach((r) => (r.entities || []).forEach((e) => { if (!entMap[e.id]) entMap[e.id] = { id: e.id, name: e.name, best: 999, mentions: 0 }; entMap[e.id].mentions += 1; entMap[e.id].best = Math.min(entMap[e.id].best, e.rank || 999); }));
      let ents = Object.values(entMap).sort((a, b) => a.best - b.best || b.mentions - a.mentions);
      // 항상 우리 브랜드·경쟁사 포함
      const mustIds = new Set([brandId].concat((ctx.comps || []).map((c) => c.id)).filter(Boolean));
      ents = ents.filter((e) => e.best <= 10 || mustIds.has(e.id)).slice(0, 12);
      const activeModels = models.filter((m) => respByModel[m.model_id]).concat(responses.filter((r) => !modelById[r.model_id]).map((r) => ({ model_id: r.model_id, name: r.model_id })));
      const mhead = activeModels.map((m) => `<th>${esc(m.name)}</th>`).join('');
      const mrows = ents.map((e) => {
        const isBrand = e.id === brandId; const ci = compIdx(e.id);
        const cls = isBrand ? 'is-brand' : ci >= 0 ? 'is-comp' : '';
        const cells = activeModels.map((m) => {
          const r = respByModel[m.model_id];
          const hit = r && (r.entities || []).find((x) => x.id === e.id);
          return hit ? `<td class="${hit.rank === 1 ? 'rank1' : ''}">#${hit.rank}</td>` : `<td class="none">—</td>`;
        }).join('');
        const pillCls = isBrand ? 'ent-pill is-brand' : ci >= 0 ? 'ent-pill is-comp' : 'ent-pill';
        return `<tr class="${cls}"><td><span class="${pillCls}">${esc(e.name)}</span></td>${cells}</tr>`;
      }).join('');
      matrixHtml = `<div class="panel-title" style="margin-top:18px">${esc(t('modalModelsTable'))}</div>
        <div class="model-matrix-scroll"><table class="mm-table"><thead><tr><th>${esc(t('modalRankLabel'))}</th>${mhead}</tr></thead><tbody>${mrows}</tbody></table></div>`;
    }

    // ---- per-model cards
    const ordered = models.map((m) => ({ m, r: respByModel[m.model_id] })).filter((x) => x.r);
    responses.forEach((r) => { if (!modelById[r.model_id]) ordered.push({ m: { model_id: r.model_id, name: r.model_id, provider: '', weight: null }, r }); });
    const cards = ordered.map(({ m, r }) => {
      const status = r.status || 'ok';
      const statusLabel = status === 'ok' ? t('modalStatusOk') : status === 'empty' ? t('modalStatusEmpty') : t('modalStatusFailed');
      const ents = (r.entities || []).map((e) => {
        const isBrand = e.id === brandId; const ci = compIdx(e.id);
        const cls = isBrand ? 'ent-pill is-brand' : ci >= 0 ? 'ent-pill is-comp' : 'ent-pill';
        return `<span class="${cls}"><span class="rk">#${e.rank}</span>${esc(e.name)}</span>`;
      }).join('');
      const cits = (r.citations || []).map((c) => `<a class="cit-chip" href="${esc(safeUrl(c.url))}" target="_blank" rel="noopener" title="${esc(c.title || c.url || '')}">${esc(c.domain || '')}${c.type ? ` · ${esc(typeLabel(c.type))}` : ''}</a>`).join('');
      return `<div class="model-card">
        <div class="model-head"><span class="model-name">${esc(m.name)}</span><span class="model-provider">${esc([m.provider, m.weight != null ? t('weightN', { w: (m.weight <= 1 ? Math.round(m.weight * 100) : m.weight) }) : ''].filter(Boolean).join(' · '))}</span><span class="model-status ${status}">${esc(statusLabel)}</span></div>
        <div class="model-body">
          ${ents ? `<div class="ent-row">${ents}</div>` : ''}
          ${cits ? `<div class="cit-row"><span style="font-size:11px;color:var(--muted);font-weight:700;align-self:center">${esc(t('modalCitations'))}</span>${cits}</div>` : `<div class="answers-line">${esc(t('modalNoCitations'))}</div>`}
          ${r.response_text ? `<details class="raw"><summary>${esc(t('modalRaw'))}</summary><div class="resp-text">${esc(r.response_text)}</div></details>` : ''}
        </div>
      </div>`;
    }).join('');

    body.innerHTML = `${summary}
      <div class="panel-title">${esc(t('modalModels'))} <small>${esc(t('weekOf', { date: weekFmt(q.week_start) }))}</small></div>
      ${cards || `<p class="callout muted">${esc(t('modalNone'))}</p>`}
      ${matrixHtml}`;
  }

  // ------------------------------------------------------------------ category view
  async function loadCategory(key) {
    state.view = 'category'; state.cat = key; state.brand = null; state.comps = []; state.data = null; state.catData = null;
    showLoader();
    try {
      const data = await api('category', { key, language: state.lang });
      stopLoader();
      state.catData = data;
      state.graph = data.graph || null;
      updateWeekBadge(data.week_info);
      const cname = data.category_name || (data.category && (state.lang === 'ko' ? data.category.name_ko : data.category.name_en)) || key;
      setMeta({
        title: state.lang === 'ko' ? `${cname} AI 추천 순위·질문 — 카테고리 인사이트 | BrandLens (GenRank.com 데이터)` : `${cname} AI recommendation ranking & questions | BrandLens`,
        description: `${data.week_label || ''} GenRank.com 데이터 기준 ${cname} 카테고리 인기 브랜드, 질문 목록, AI 서비스별 점유 히트맵과 인용 도메인.`,
        canonical: `${siteOrigin()}/category/${encodeURIComponent(key)}`
      });
      renderCategory(data);
    } catch (e) {
      renderError(e);
    }
  }

  function renderCategory(cd) {
    const c = cd.category || {};
    const name = state.lang === 'ko' ? (c.name_ko || c.name_en) : (c.name_en || c.name_ko);
    const leaders = c.leaders || [];
    const roll = cd.rollup || {};
    const ancestors = (cd.ancestors || []).map((a) => `${state.lang === 'ko' ? (a.name_ko || a.name_en) : (a.name_en || a.name_ko)}`).join(' › ');

    const moverRow = (r) => {
      const dl = r.previous_rank - r.rank;
      const catKey = (cd.category || {}).key || '';
      return `<button type="button" class="mover-row" style="background:none;border:0;border-bottom:1px solid var(--line-soft);width:100%;text-align:left;cursor:pointer;font:inherit;color:inherit" data-action="diagnose-brand" data-slug="${esc(r.slug)}" data-cat="${esc(catKey)}">
        <span class="mover-rank">${esc(r.rank)}위</span><span class="mover-name">${esc(r.name)}</span><span class="mover-prev">${esc(t('catFromTo', { p: r.previous_rank, r: r.rank }))}</span>
        <span class="mover-delta ${dl > 0 ? 'up' : 'down'}">${dl > 0 ? '▲' + dl : '▼' + (-dl)}</span></button>`;
    };

    const qs = cd.questions || [];
    const qrows = qs.map((q) => {
      const intent = q.intent ? (t('intent_' + q.intent) !== 'intent_' + q.intent ? t('intent_' + q.intent) : q.intent) : '—';
      return `<tr data-action="question" data-slug="${esc(q.slug)}">
        <td><div class="cq-text">${esc(q.text)}</div><div style="font-size:11px;color:var(--muted)">${esc(q.slug)}</div></td>
        <td><span class="chip ${q.status === 'retired' ? 'chip--outline' : 'chip--emerald'}">${esc(q.status === 'retired' ? t('statusRetired') : t('statusActive'))}</span></td>
        <td>${esc(intent)}</td>
        <td><span class="cmp-num">${q.rank && q.rank.score != null ? Number(q.rank.score).toFixed(1) : '—'}</span></td>
        <td>${q.weeks_measured != null ? esc(t('weeksN', { n: q.weeks_measured })) : '—'}</td>
        <td><a class="ext-mini" href="${esc(safeUrl(q.genrank_url || '#'))}" target="_blank" rel="noopener noreferrer" title="${esc(t('genrankQ'))}">GenRank ↗</a></td>
      </tr>`;
    }).join('');

    $('#app').innerHTML = `
    <div class="diag-wrap"><div class="container">
      <nav class="breadcrumb"><button type="button" class="link" data-action="home">${esc(t('bcHome'))}</button><span class="sep">/</span><span class="here">${esc(name)}</span></nav>
      <div class="card diag-head" style="grid-template-columns:1fr">
        <div class="brand-identity">
          <div class="brand-avatar" aria-hidden="true">${icon('compass', 'ic-20')}</div>
          <div style="min-width:0">
            <div class="brand-type">${esc(ancestors)}</div>
            <h1 class="brand-name">${esc(name)} <span style="font-size:16px;font-weight:700;color:var(--muted)">${esc(t('catTitleSuffix'))}</span></h1>
            <div class="badge-row">
              <span class="chip chip--amber">${icon('quote')} ${esc(t('catQuestions', { n: nfmt(c.questions) }))}</span>
              <span class="chip">${icon('users')} ${esc(t('catBrands', { n: nfmt(c.brands) }))}</span>
              <span class="chip chip--outline">${icon('chart')} ${esc(t('catWeeks', { n: roll.weeks_measured != null ? roll.weeks_measured : '—' }))}</span>
              <span class="chip week-chip">${icon('clock')} ${esc(t('weekChipPrefix'))} ${esc(cd.week_label_full || t('catLatest', { week: weekFmt(roll.latest_week || cd.week_start) }))}</span>
              <span class="chip chip--outline">${esc(t('methodology', { v: roll.methodology_version || cd.methodology_version || '—' }))}</span>
              <a class="chip chip--outline" href="${esc(safeUrl(cd.genrank_url || '#'))}" target="_blank" rel="noopener noreferrer">${esc(t('genrankCat'))} ↗</a>
            </div>
          </div>
        </div>
      </div>

      <section class="section">
        <div class="section-head"><div><div class="section-title">${icon('trophy')}${esc(t('catLeaders'))}</div></div></div>
        <div class="podium-grid">
          ${leaders.map((l, i) => `<div class="podium-card">
            <div class="podium-rank">${state.lang === 'ko' ? (i + 1) + '위' : '#' + (i + 1)}</div>
            <div class="podium-name">${esc(l.name)}</div>
            <div class="podium-score">${esc(t('catScoreCol'))} ${l.score != null ? Number(l.score).toFixed(1) : '—'}${l.genrank_url ? ` · <a class="ext-mini" href="${esc(safeUrl(l.genrank_url))}" target="_blank" rel="noopener noreferrer">GenRank ↗</a>` : ''}</div>
            <button type="button" class="btn btn-primary btn-sm" data-action="diagnose-brand" data-slug="${esc(l.slug)}" data-cat="${esc(c.key)}">${esc(t('catDiagnose'))} ${icon('arrowRight')}</button>
          </div>`).join('')}
        </div>
      </section>

      <section class="section">
        <div class="section-head"><div><div class="section-title">${icon('chart')}${esc(t('catMovers'))}</div></div></div>
        <div class="card section-body movers-grid">
          <div><div class="panel-title">${esc(t('catRisers'))} <small>${esc(t('catRisersDesc'))}</small></div><div class="mover-list">${(cd.risers || []).map(moverRow).join('') || `<p class="answers-line">${esc(t('catNoMovers'))}</p>`}</div></div>
          <div><div class="panel-title">${esc(t('catFallers'))} <small>${esc(t('catFallersDesc'))}</small></div><div class="mover-list">${(cd.fallers || []).map(moverRow).join('') || `<p class="answers-line">${esc(t('catNoMovers'))}</p>`}</div></div>
        </div>
      </section>

      <section class="section">
        <div class="section-head"><div><div class="section-title"><span class="num">02</span>${esc(t('catMatrixTitle'))}</div></div></div>
        <div class="card section-body">${heatmapHtml(cd.matrix, { brandId: null, comps: [], surfaceAnalysis: null, window: cd.matrix ? cd.matrix.window : null })}</div>
      </section>

      <section class="section">
        <div class="section-head"><div><div class="section-title"><span class="num">03</span>${esc(t('srcTitle'))}</div><p class="section-sub">${esc(t('srcSub'))}</p></div></div>
        <div class="card section-body">${sourcesPanelHtml({ citations: cd.citations, types: cd.source_types_total, brandSources: [], comps: [], sourceGap: [], hasBrand: false })}</div>
      </section>

      <section class="section">
        <div class="section-head"><div><div class="section-title"><span class="num">04</span>${esc(t('netTitle'))}</div><p class="section-sub">${esc(t('netSub'))}</p></div></div>
        <div class="card section-body" id="network-body">${cd.graph ? networkHtml(cd.graph, { brandId: null, comps: [] }) : `<p class="callout muted">${esc(t('netNone'))}</p>`}</div>
      </section>

      <section class="section">
        <div class="section-head"><div><div class="section-title"><span class="num">05</span>${esc(t('catQuestionsTitle'))}</div><p class="section-sub">${esc(t('catQuestionsSub'))}</p></div></div>
        <div class="card section-body" style="overflow-x:auto">
          <table class="cq-table" style="min-width:640px">
            <thead><tr><th>${esc(t('catQText'))}</th><th>${esc(t('catQStatus'))}</th><th>${esc(t('catQIntent'))}</th><th>${esc(t('catQScore'))}</th><th>${esc(t('modalSummaryWeek'))}</th><th>GenRank.com</th></tr></thead>
            <tbody>${qrows}</tbody>
          </table>
        </div>
      </section>
    </div></div>`;
    bindGraphEvents();
  }

  // ------------------------------------------------------------------ 질문 단독 페이지 / 지역 페이지
  async function loadQuestionPage(slug) {
    state.view = 'question'; state.questionData = null; state.data = null;
    showLoader();
    try {
      const qd = await api('question', { slug, language: state.lang });
      stopLoader();
      state.questionData = qd;
      updateWeekBadge({ label_full: (qd.week_label || '') + (state.lang === 'ko' ? ' · 완료' : ' · completed') });
      const qtext = (qd.question && qd.question.text) || slug;
      setMeta({
        title: state.lang === 'ko' ? `‘${qtext}’ AI 답변 분석 — 등장 브랜드·인용 출처 | BrandLens (GenRank.com)` : `“${qtext}” AI answer analysis | BrandLens`,
        description: `${qd.week_label || ''} GenRank.com 데이터: 6개 AI 서비스 답변에서 이 질문에 등장한 브랜드와 인용 출처.`,
        canonical: `${siteOrigin()}/question/${encodeURIComponent(slug)}`
      });
      renderQuestionPage(qd);
    } catch (e) { renderError(e); }
  }

  function renderQuestionPage(qd) {
    const q = qd.question || {};
    const qtext = q.text || q.slug;
    const top = qd.top_entities || [];
    const models = {}; (qd.models || []).forEach((m) => { models[m.model_id] = m; });
    const topRows = top.map((te, i) => `<tr>
        <td>${i + 1}</td>
        <td><a class="cq-text" href="/brand/${encodeURIComponent(te.slug || te.id)}">${esc(te.name)}</a></td>
        <td><span class="chip">${esc(pct(te.inclusion, 1))}</span></td>
        <td>${esc(nfmt(te.mentions))}/${esc(nfmt(te.trials))}</td>
        <td>${te.mean_rank != null ? esc(te.mean_rank) : '—'}</td>
        <td><a class="ext-mini" href="${esc(safeUrl(te.genrank_url))}" target="_blank" rel="noopener noreferrer">${esc(t('genrankSee'))} ↗</a></td></tr>`).join('');
    const cards = (qd.responses || []).map((r) => {
      const m = models[r.model_id] || { name: r.model_id };
      const status = r.status || 'ok';
      const ents = (r.entities || []).slice(0, 10).map((e) => `<span class="ent-pill"><span class="rk">#${esc(e.rank)}</span>${esc(e.name)}</span>`).join('');
      const cits = (r.citations || []).filter((c) => c.url).slice(0, 8).map((c) => `<a class="cit-chip" href="${esc(safeUrl(c.url))}" target="_blank" rel="noopener noreferrer" title="${esc(c.title || c.url)}">${esc(c.domain || '')}</a>`).join('');
      return `<div class="model-card"><div class="model-head"><span class="model-name">${esc(m.name)}</span><span class="model-provider">${esc(m.provider || '')}</span><span class="model-status ${esc(status)}">${esc(status === 'ok' ? t('modalStatusOk') : status === 'empty' ? t('modalStatusEmpty') : t('modalStatusFailed'))}</span></div>
        <div class="model-body">${ents ? `<div class="ent-row">${ents}</div>` : ''}${cits ? `<div class="cit-row"><span style="font-size:11px;color:var(--muted);font-weight:700;align-self:center">${esc(t('modalCitations'))}</span>${cits}</div>` : `<div class="answers-line">${esc(t('modalNoCitations'))}</div>`}
        ${r.response_text ? `<details class="raw"><summary>${esc(t('modalRaw'))}</summary><div class="resp-text">${esc(r.response_text)}</div></details>` : ''}</div></div>`;
    }).join('');
    $('#app').innerHTML = `<div class="diag-wrap"><div class="container">
      <nav class="breadcrumb"><button type="button" class="link" data-action="home">${esc(t('bcHome'))}</button><span class="sep">/</span>${(q.categories || [])[0] ? `<button type="button" class="link" data-action="category" data-key="${esc(q.categories[0])}">${esc(q.categories[0])}</button><span class="sep">/</span>` : ''}<span class="here">${esc(qtext)}</span></nav>
      <div class="card diag-head" style="grid-template-columns:1fr"><div class="brand-identity" style="align-items:flex-start">
        <div class="brand-avatar" aria-hidden="true">?</div>
        <div style="min-width:0">
          <div class="brand-type">${esc(t('qPageTitle'))} · ${esc(qd.week_label || '')} · ${esc(t('methodology', { v: qd.methodology_version || '—' }))}</div>
          <h1 class="brand-name" style="font-size:26px">${esc(qtext)}</h1>
          <div class="badge-row">
            <span class="chip ${q.status === 'active' ? 'chip--emerald' : 'chip--outline'}">${esc(q.status === 'active' ? t('statusActive') : t('statusRetired'))}</span>
            ${q.intent ? `<span class="chip">${esc(t('intent_' + q.intent) !== 'intent_' + q.intent ? t('intent_' + q.intent) : q.intent)}</span>` : ''}
            ${(q.categories || []).slice(0, 3).map((ck) => `<button type="button" class="chip chip--outline" data-action="category" data-key="${esc(ck)}">${esc(ck)}</button>`).join('')}
            <a class="chip chip--amber" href="${esc(safeUrl(q.genrank_url || '#'))}" target="_blank" rel="noopener noreferrer">${esc(t('genrankQ'))} ↗</a>
          </div>
        </div></div></div>
      <section class="section"><div class="section-head"><div><div class="section-title">${esc(t('qTopBrands'))}</div></div></div>
        <div class="card section-body" style="overflow-x:auto"><table class="cq-table" style="min-width:640px"><thead><tr><th>${esc(t('modalRankLabel'))}</th><th>${esc(t('cmpColBrand'))}</th><th>${esc(t('cmpColInclusion'))}</th><th>${esc(t('cmpColMentions'))}</th><th>${state.lang === 'ko' ? '평균 순위' : 'Mean rank'}</th><th>GenRank.com</th></tr></thead><tbody>${topRows}</tbody></table></div></section>
      <section class="section"><div class="section-head"><div><div class="section-title">${esc(t('qResponses'))}</div></div></div><div class="card section-body">${cards || `<p class="callout muted">${esc(t('modalNone'))}</p>`}</div></section>
      <p class="ssr-source">${esc(t('genrankSourceLine'))}</p>
    </div></div>`;
  }

  async function renderRegionsPage(brand) {
    state.view = 'regions';
    showLoader();
    try {
      let home = state.home;
      if (!home) { home = await api('home', { language: state.lang }); state.home = home; }
      const slug = brand || home.demo_brand;
      let d = null;
      if (slug === home.demo_brand && home.diagnosis) d = home.diagnosis;
      if (!d) { d = await api('diagnosis', { brand: slug, language: state.lang }); }
      stopLoader();
      const rg = d.regions_gap || {};
      const b = d.brand || {};
      setMeta({
        title: state.lang === 'ko' ? `지역 상권별 AI 추천 온도차 — ${b.name} ${(rg.category || {}).name || ''} | BrandLens (GenRank.com)` : `Regional AI recommendation gap — ${b.name} | BrandLens`,
        description: rg.summary || t('regionPageSub'),
        canonical: `${siteOrigin()}/regions`
      });
      updateWeekBadge(home.week_info);
      $('#app').innerHTML = `<div class="diag-wrap"><div class="container">
        <nav class="breadcrumb"><button type="button" class="link" data-action="home">${esc(t('bcHome'))}</button><span class="sep">/</span><span class="here">${esc(t('regionPageTitle'))}</span></nav>
        <div class="card diag-head" style="grid-template-columns:1fr"><div class="brand-identity">
          <div class="brand-avatar" aria-hidden="true">◎</div>
          <div style="min-width:0"><h1 class="brand-name">${esc(t('regionPageTitle'))}</h1>
          <p class="brand-desc">${esc(t('regionPageSub'))}</p>
          <div class="badge-row"><a class="chip chip--amber" href="/brand/${encodeURIComponent(b.slug || slug)}">${esc(b.name || slug)} ${esc(t('briefingOpen', { brand: '' }).replace(/\s+/g, ' ').trim())} →</a>
          <a class="chip chip--outline" href="${esc(safeUrl((rg.category || {}).genrank_url || b.genrank_url || '#'))}" target="_blank" rel="noopener noreferrer">${esc(t('genrankCat'))} ↗</a></div></div></div></div>
        <section class="section"><div class="card section-body">${regionGapHtml(rg)}</div></section>
        <p class="ssr-source">${esc(t('genrankSourceLine'))}</p></div></div>`;
    } catch (e) { renderError(e); }
  }

  // ------------------------------------------------------------------ export
  function buildSummaryText(d) {
    const Tt = T();
    const ss = d.brand.score_summary || {};
    const pc = d.primary_category;
    const L = [];
    L.push(Tt.sumHeading);
    L.push(`${Tt.sumBrand}: ${d.brand.name}`);
    L.push(`${Tt.sumCat}: ${pc.name} — ${pc.rank != null ? pc.rank : '—'}/${pc.total != null ? nfmt(pc.total) : '—'}`);
    L.push(`${Tt.sumWeek}: ${weekFmt(d.week_start)} · ${Tt.methodology.replace('{v}', d.methodology_version || '')}`);
    L.push(`${Tt.sumScore}: ${d.score.value.toFixed(1)} (${d.score.grade}) — ${Tt.bd_standing} ${d.score.breakdown.standing.value} · ${Tt.bd_presence} ${d.score.breakdown.presence.value} · ${Tt.bd_coverage} ${d.score.breakdown.coverage.value}`);
    L.push(`${Tt.sumVisibility}: ${pct(ss.inclusion_rate_4w)} (${ss.mentions_4w}/${ss.trials_4w}) · ${Tt.kpiQuestions} ${ss.questions}`);
    if ((d.competitors || []).length) L.push(`${Tt.sumComps}: ` + d.competitors.map((c) => `${c.name}(${c.rank_in_category ? c.rank_in_category + (state.lang === 'ko' ? '위' : '') : '—'}, ${pct((c.score_summary || {}).inclusion_rate_4w)})`).join(' · '));
    const vc = {}; (d.questions || []).forEach((q) => { vc[q.verdict] = (vc[q.verdict] || 0) + 1; });
    L.push(`${Tt.sumBattle}: ` + Object.keys(vc).map((k) => `${Tt['verdict_' + k]} ${vc[k]}`).join(' · '));
    L.push(`${Tt.sumRx}:`);
    let n = 1;
    (d.insights || []).forEach((i) => {
      const fn = Tt.rx && Tt.rx[i.code]; if (!fn) return;
      const ctx = insightCtx(d); ctx.typeLabel = typeLabel((i.params || {}).type || 'other');
      try { const r = fn(i.params || {}, ctx); if (r) { L.push(`${n++}. ${r.title} — ${stripTags(r.desc)} → ${r.action}`); } } catch (e) { /* skip */ }
    });
    L.push(Tt.sumSource);
    L.push(state.lang === 'ko' ? (location.origin && location.origin.startsWith('http') ? '공유 링크: ' + location.href.replace(/[?&]openq=[^&]+/, '') : '') : 'Share link: ' + location.href.replace(/[?&]openq=[^&]+/, ''));
    return L.filter(Boolean).join('\n');
  }
  async function copyText(text) {
    try {
      if (navigator.clipboard && navigator.clipboard.writeText) { await navigator.clipboard.writeText(text); showToast(t('copied')); return; }
      const ta = document.createElement('textarea'); ta.value = text; ta.style.position = 'fixed'; ta.style.opacity = '0'; document.body.appendChild(ta); ta.select(); document.execCommand('copy'); ta.remove(); showToast(t('copied'));
    } catch (e) { showToast(t('copyFail')); }
  }

  // ------------------------------------------------------------------ global events
  document.addEventListener('click', (ev) => {
    const el = ev.target.closest('[data-action]');
    if (!el) return;
    const action = el.getAttribute('data-action');
    if (action === 'modal-backdrop') { if (ev.target === el) closeModal(); return; }
    if (action === 'home') { ev.preventDefault(); go({}); return; }
    if (action === 'lang') {
      ev.preventDefault();
      const l = el.getAttribute('data-lang');
      if (l === state.lang) return;
      setLang(l);
      const q = parseLoc();
      pushUrl(Object.assign({}, q, { lang: state.lang, openq: null }), true);
      route();
      return;
    }
    if (action === 'category') { ev.preventDefault(); go({ cat: el.getAttribute('data-key') }); return; }
    if (action === 'retry') { route(); return; }
    if (action === 'diagnose-brand') { ev.preventDefault(); const slug = el.getAttribute('data-slug'); if (slug) { const cat = el.getAttribute('data-cat') || undefined; go({ brand: slug, cat }); } return; }
    if (action === 'switch-cat') { ev.preventDefault(); const d = state.data; if (!d) return; go({ brand: d.brand.slug, cat: el.getAttribute('data-key') }); return; }
    if (action === 'add-comp') { ev.preventDefault(); addCompetitor(el.getAttribute('data-slug'), el.getAttribute('data-id')); return; }
    if (action === 'remove-comp') { ev.preventDefault(); removeCompetitor(el.getAttribute('data-id')); return; }
    if (action === 'filter') {
      ev.preventDefault();
      state.filter = el.getAttribute('data-verdict') || 'all';
      const d = state.data; const body = $('#battle-body');
      if (d && body) body.innerHTML = battlefieldHtml(d);
      return;
    }
    if (action === 'question') {
      ev.preventDefault();
      if (ev.target.closest && ev.target.closest('a[href]')) return;
      const slug = el.getAttribute('data-slug'); if (slug) openQuestion(slug); return;
    }
    if (action === 'close-modal') { ev.preventDefault(); closeModal(); return; }
    if (action === 'print') { ev.preventDefault(); window.print(); return; }
    if (action === 'copy-link') { ev.preventDefault(); copyText(location.href.replace(/[?&]openq=[^&]+/, '')); return; }
    if (action === 'copy-summary') { ev.preventDefault(); if (state.data) copyText(buildSummaryText(state.data)); return; }
    if (action === 'copy-brief') { ev.preventDefault(); const md = state.data && state.data.brief && state.data.brief.markdown; if (md) copyText(md); else showToast(t('rxEmpty')); return; }
  });

  document.addEventListener('keydown', (ev) => {
    if (ev.key === 'Escape') { if (state.modalSlug) closeModal(); }
  });

  window.addEventListener('popstate', () => { closeModal(true); route(); });

  // ------------------------------------------------------------------ boot
  function boot() {
    let savedLang = null;
    try { savedLang = localStorage.getItem('bl_lang'); } catch (e) { /* ignore */ }
    const q = parseLoc();
    if (q.lang && LANGS.includes(q.lang)) setLang(q.lang);
    else if (savedLang && LANGS.includes(savedLang)) setLang(savedLang);
    else setLang('ko');
    state.booted = true;
    route();
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', boot);
  else boot();
})();
