# 한우 인사이트 (hanwoo-analytics) 작업 메모

## 주소
- PC: https://rlrkakrrlek93-jih.github.io/hanwoo-analytics/
- 모바일: https://rlrkakrrlek93-jih.github.io/hanwoo-analytics/app.html
  (폭 820px 이하에서 PC 주소로 들어오면 app.html로 자동 이동)
- 관리자 패널: 주소 끝에 `?admin` (예: `/?admin`, `/app.html?admin`)

## 꼭 지킬 것
- **PC 페이지는 `index.html`을 직접 고치지 말고 `dashboard_template.html`을 고친다.** 매일 자동 업데이트(update.py/auto_quality.py)가 템플릿에 데이터를 넣어 `index.html`을 다시 만든다. 템플릿을 고친 뒤 `index.html`도 같은 내용으로 맞춰 둔다(DATA·UPDATE_META 줄만 다름).
- **수정은 항상 PC와 모바일을 같이 한다.** 화면 파일이 따로 있음.
  - PC: `index.html`(+ 안의 스크립트), `market-indicators.js`, `semen_sales_chart.js`, `calf-prices.js`, `mobile.css`(PC 페이지 반응형용)
  - 모바일: `app.html`, `app.js`, `app.css`
  - 공용: `calf-chart.js`, `calf-chart.css`, `thankscow-brand.css/js`, `*.json` 데이터
- 모바일을 바꾸면 `service-worker.js`의 `CACHE` 버전과 `app.html`의 `?v=` 값을 올린다.
- **수소는 다루지 않는다.** 경락가격 분류는 거세우 · 암소 · 육우 거세우 (PC·모바일 동일). 판정두수 합계는 한우 암·수·거세 전체라 그대로 둠.
- 수정 전 변경 범위를 확인하고, 반영 후 PC·모바일 화면을 둘 다 열어서 확인한다.
- 공식 원자료에 없는 값을 임의로 만들거나 보정하지 않는다.

## 데이터 메모
- 자동 수집: GitHub Actions `Hanwoo Daily Update`(매일 18:15 KST, main에 push할 때도 실행), 송아지 가격은 `calf-price.yml`.
- 2025-10 사육두수(288.9만 두)와 2025-12 거세우 경락가격(21,296원, 10월과 같음)은 공식 원자료를 다시 확인한 결과 실제 공표값임(2026-12-03). 사육두수 2025-10은 그래프에서만 제외해 표시.
- 정액 판매량(KREI): 정액 표는 3·6·9·12월호에 실림. 새 호가 이전 달 숫자를 고치면 최신 호 값을 자동 반영(`semen_krei_sync.py` merge, 상태는 `semen_krei_status.json`의 conflicts_preserved에 action으로 기록).
- 전망(예측): `forecast.py` → `forecast_data.json`(6개월, 80% 범위, 과거 모의예측 검증). 1++·도체중 2024~ 과거자료는 `forecast_history_sync.py` → `quality_history.json`(홈페이지 표시 데이터와 별도; 육질등급표는 한 달씩 조회해야 정확). 워크플로 `forecast.yml` 매월 16일 19:47 KST + 수동 실행. 화면: 시장 3단 그래프(사육·판정·거세우 가격), 송아지 그래프(공용 calf-chart.js), 품질 거세우 그래프(도체중·경락단가·1++)에 점선+빈 점+80% 범위 막대로 표시(PC·모바일). 다음 해는 보라색(2027) 선. 실적이 들어온 달의 전망은 자동으로 숨김.
- 유인물: `handout.html`(A4 2쪽, 최신 JSON으로 자동 구성: 핵심 지표표·6개월 전망표·그래프 4개·주의사항). PC 상단 '🖨 유인물 인쇄'(?print=1로 인쇄창 자동), 모바일 헤더 프린터 아이콘. 지표·화면을 바꾸면 유인물도 같이 확인.
- 송아지: 카드 = 최근 조사일 가격, 그래프 = 아그로픽 월평균 재집계, "공식 발표 월평균" = 축평원 월평균. 세 값은 기준이 달라 서로 다를 수 있음.

## 작업 이력
- 2026-12-03: 전체 점검 후 수정(수소 제거, 모바일 표/스크롤, 송아지 라벨, 그래프 겹침, 관리자 패널 숨김, 캐시 등). 수집기가 미발표 월 때문에 과거 월 재확인을 못 하던 버그 수정.
- 2026-12-03: 경락가격 분류에 육우 거세우 추가. `market_supply_sync.py`가 같은 공식표(E1080008)의 육우·거세·전체 행에서 `auction_price_by_sex.beef_steer`를 수집.
- 2026-12-09: 정액 판매량(KREI) 수집이 12-02부터 aglook.kr 인증서 오류로 실패. `semen_krei_sync.py`에 인증서 체인 보완(검증은 유지) 추가. KREI 한육우 관측은 매월 초 발간, 보통 2~3개월 전 달까지 정액 판매량 수록.
- 2026-12-09: KREI 정액 최신 호 수정값 자동 반영. 주간 예약 점검(월요일 저녁) 설정.
- 2026-12-14: 6개월 전망 모형·보고서 작성(거세우 가격, 송아지, 판정·사육두수, 1++·도체중). KREI 12월호 전망과 판정/도축 1분기 -8.3% vs -9.1% (홈페이지 판정두수 기준; 보고서 초안의 -8.5%는 KREI 표의 2026년 값을 써서 생긴 차이로 정정), 12월 사육두수 -2.4% vs -2.3%로 일치.
- 2026-12-14: 전망을 홈페이지 PC·모바일 그래프에 추가(1안: 같은 1~12월 축에 2027 전망선). 품질 그래프에 '1++ 출현율' 지표 추가. 정액 안내 문구의 '2026년 7월까지' 고정 표현 제거.
- 2026-12-14: A4 유인물(handout.html)과 PC·모바일 인쇄 버튼 추가.
