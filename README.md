# 우아날씨기록 (wooaweather)

기상청 지상(종관, ASOS) 일자료 조회서비스(data.go.kr 15059093, `1360000/AsosDalyInfoService/getWthrDataList`)로 만든 과거 날씨 기록 사이트(Python 정적 생성). https://wooaweather.wooahouse.com
- `data/stations.json` — 관측소 97곳(stnIds 필수라 1~330 스캔으로 찾음). `scripts/fetch_data.py` — 2000-01-01부터 어제까지 증분 수집 → `data/asos/{지점}.json.gz`(약 13MB, 85만 일).
- `scripts/build_site.py` — 관측소·연도·월(일별 표) 3만 페이지 + 전국 연도·월 비교 + 역대 순위. 평균은 2000년 이후 관측 평균(기상청 평년값 아님), 폭염일 일최고 33℃↑, 열대야 일최저 25℃↑ 근사.
- Actions: push 빌드, 매월 3일 06:00 KST 증분 수집→커밋→빌드. 시크릿 `API_KEY`. 네이버 토큰은 `scripts/common.py` `NAVER_TOKEN`.
