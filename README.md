# Market Liquidity Monitor · 증시 유동성 모니터

국내 증시의 가용 자금과 신용 위험을 비교하는 개인 연구용 정적 대시보드.
[대시보드](https://jaehochoidev-star.github.io/market-liquidity-monitor/)

## 첫 설정

1. 공공데이터포털에서 **[금융위원회 금융투자협회종합통계정보](https://www.data.go.kr/data/15094809/openapi.do)** (증시자금추이·신용공여잔고추이·일자별CMA현황)와 **[금융위원회 지수시세정보](https://www.data.go.kr/data/15094807/openapi.do)** (주가지수시세)의 활용신청을 완료합니다.
2. 저장소 Settings → Secrets and variables → Actions → New repository secret에 일반 인증키(Decoding)를 이름 **FSC_PUBLIC_DATA_KEY**로 등록합니다. 서비스별 활용신청이 필요합니다. 인증키를 소스, 이력 또는 채팅에 넣지 않습니다.
3. Settings → Pages → Source를 GitHub Actions로 설정합니다.
4. Actions → 유동성 데이터 수집 및 Pages → Run workflow → refresh. 최초 수집 시 최근 3년 이력, 이후 마지막 관측일 전 10일~현재를 갱신합니다. backfill은 최근 3년을 다시 확인하는 옵션이며 rebuild는 API 호출 없이 기존 자료만 배포합니다.
5. 처음에는 실제 API 응답·금액 단위·CMA 합계 및 지수 구분을 공식 [FreeSIS](https://freesis.kofia.or.kr/stat/main.do) 및 지수시세 표본과 대조합니다. 인증키 미등록 상태에서 테스트된 예시 응답만으로 실수집을 완료했다고 판단하지 않습니다.

## 수집 · 표시 기준

| 시계열 | 원천 | 필드/필터 | 단위 |
|---|---|---|---|
| 투자자예탁금 (파생상품 예수금 제외) | 증시자금추이 | invrDpsgAmt | 원 |
| 신용거래융자 전체 | 신용공여잔고추이 | crdTrFingWhl | 원 |
| CMA 잔액 전체 | 일자별 CMA 현황 | actBal / mngInvTgt=합계, invrCtg=합계 | 원 |
| 코스피 | 주가지수 시세 V3 | clpr / idxNm=코스피 | 지수 |
| 코스닥 | 주가지수 시세 V3 | clpr / idxNm=코스닥 | 지수 |

필드 매핑과 CMA 금액 단위는 최초 실제 API 응답과 공식 표본을 대조하기 전까지 운영 검증 대기 상태입니다. 특정 응답의 열 또는 집계 기준이 누락되면 그 시계열 전체를 실패로 표시하고 이전 데이터를 보존합니다. 다른 원천으로 몰래 전환하거나 값을 추정하지 않습니다.

- 지표별 최신 기준일, 마지막 수집 시도·성공 시각, 5·20 관측값 상대 변화율 표시.
- 금액 차트는 조원 환산. 예탁금과 CMA는 중복 가능성이 있으므로 합산하지 않음.
- 지수 비교는 예탁금·코스피·코스닥 동일 관측일 중 선택 구간 첫날을 100으로 환산. 서로 다른 날짜를 혼합하거나 결측을 전일 값으로 채우지 않음.
- 레버리지 위험 참고 지표 = 신용거래융자 / 동일일의 투자자예탁금 × 100. 최근 3년 관측값 백분위는 표본 수 60 이상일 때만 표시. 매수/매도 판단을 자동화하지 않음.
- API 공식 설명은 익영업일 13시 이후 공개이나 지표별 실제 공개 시점은 차이가 있을 수 있음. 평일 16:07 KST에 수집 시도. 최신 관측일을 명시하고 미수집 시 0으로 표시하지 않음.
- 수집은 날짜별 구간·페이지 검증 후 독립 시계열 단위로 완료된 데이터만 병합. 오류/누락/이상 날짜/중복/비양수는 실패. 이전 자료는 삭제하지 않음.
- 재현 가능한 JSON, API 승인 정보 및 소스 출처를 보존. 공개 저장소에는 공식 공개 데이터 및 요약만 보관하고 계좌·인증키는 절대 저장하지 않음.

## 개발 및 검증

Python 3.11+, Node.js 22+. 외부 Python 패키지 또는 차트 CDN 없음.

```sh
python -m unittest discover -s tests -v
node tests/test_app.cjs
python collector.py --validate-only
python build_site.py
python -m http.server 8000 --directory dist
```

수집 시 인증키는 환경변수로 설정한 뒤 `python collector.py` 실행. 처음에는 실제 데이터가 비어 있어 화면이 명시적으로 '실제 데이터 아직 없음'을 표시합니다. 테스트의 가상 데이터는 운영 JSON에 포함되지 않습니다.

## 공식 문서

- [금융투자협회종합통계정보](https://www.data.go.kr/data/15094809/openapi.do)
- [지수시세정보](https://www.data.go.kr/data/15094807/openapi.do)
- [금융투자협회 FreeSIS](https://freesis.kofia.or.kr/stat/main.do)

투자 참고용. 원천 자료 정정, 공개 지연, 구분 및 단위 변경 여부를 항상 확인합니다.
