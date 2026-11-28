# -*- coding: utf-8 -*-
"""
우아날씨기록 수집기 — 기상청 지상(종관, ASOS) 일자료 조회서비스 (data.go.kr 15059093, apis.data.go.kr/1360000/AsosDalyInfoService/getWthrDataList)
stnIds 필수 → data/stations.json 의 관측소(97곳)별로 2000-01-01부터 어제까지 일자료를 받아 data/asos/{지점}.json.gz 에 누적(이어받기).
저장 필드(날짜별 배열): [평균기온, 최저기온, 최고기온, 강수량, 평균풍속, 최대풍속, 평균상대습도, 일조시간, 신적설, 1시간최다강수량]
키: 환경변수 API_KEY → DATA_GO_KR_API_KEY → 로컬 ../hosppass/.env (코드에 넣지 않는다).
사용: python scripts/fetch_data.py [--from 2000] [--workers 4]
"""
import concurrent.futures as cf, gzip, json, os, re, sys, time
from datetime import date, timedelta
from pathlib import Path

import requests

sys.stdout.reconfigure(encoding="utf-8")
ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
AS = DATA / "asos"
AS.mkdir(parents=True, exist_ok=True)
URL = "https://apis.data.go.kr/1360000/AsosDalyInfoService/getWthrDataList"
FIELDS = ["avgTa", "minTa", "maxTa", "sumRn", "avgWs", "maxWs", "avgRhm", "ssDur", "ddMes", "hr1MaxRn"]


def api_key():
    for n in ("API_KEY", "DATA_GO_KR_API_KEY"):
        if os.environ.get(n):
            return os.environ[n].strip()
    for p in (ROOT / ".env", ROOT.parent / "hosppass" / ".env"):
        if p.exists():
            m = re.search(r"^API_KEY\s*=\s*(\S+)", p.read_text(encoding="utf-8"), re.M)
            if m:
                return m.group(1).strip("\"'")
    sys.exit("API_KEY 필요")


KEY = api_key()


def call(stn, a, b):
    last = ""
    for k in range(6):
        try:
            r = requests.get(URL, params=dict(serviceKey=KEY, pageNo=1, numOfRows=999, dataType="JSON", dataCd="ASOS", dateCd="DAY", startDt=a.strftime("%Y%m%d"), endDt=b.strftime("%Y%m%d"), stnIds=str(stn)), timeout=90)
            txt = r.text
            if "LIMITED_NUMBER" in txt:
                raise SystemExit("일일 한도 도달: " + txt[:100])
            j = r.json()["response"]
            if j["header"]["resultCode"] == "03":
                return []
            if j["header"]["resultCode"] != "00":
                raise RuntimeError(j["header"]["resultMsg"])
            it = j["body"].get("items") or {}
            return (it.get("item") if it else []) or []
        except SystemExit:
            raise
        except Exception as e:
            last = str(e)
            time.sleep(2 + 3 * k)
    raise RuntimeError("실패 %s %s %s" % (stn, a, last))


def num(v):
    v = (v or "").strip()
    if v == "":
        return None
    try:
        return float(v)
    except ValueError:
        return None


def work(stn, start_year):
    p = AS / ("%s.json.gz" % stn)
    cur = {}
    if p.exists():
        cur = json.loads(gzip.open(p, "rt", encoding="utf-8").read())
    first = date(start_year, 1, 1)
    start = (date.fromisoformat(max(cur)) + timedelta(days=1)) if cur else first
    end = date.today() - timedelta(days=1)
    n0 = len(cur)
    d = start
    while d <= end:
        e = min(d + timedelta(days=998), end)
        for x in call(stn, d, e):
            row = [num(x.get(f)) for f in FIELDS]
            if any(v is not None for v in row[:3]):
                cur[x["tm"]] = row
        d = e + timedelta(days=1)
    with gzip.GzipFile(p, "wb", compresslevel=9, mtime=0) as f:
        f.write(json.dumps(dict(sorted(cur.items())), separators=(",", ":")).encode("utf-8"))
    return stn, n0, len(cur)


def main():
    sy = int(sys.argv[sys.argv.index("--from") + 1]) if "--from" in sys.argv else 2000
    w = int(sys.argv[sys.argv.index("--workers") + 1]) if "--workers" in sys.argv else 4
    st = json.loads((DATA / "stations.json").read_text(encoding="utf-8"))
    tot = 0
    with cf.ThreadPoolExecutor(w) as ex:
        for stn, a, b in ex.map(lambda s: work(s, sy), list(st)):
            tot += b - a
            print("%s %s: %d → %d" % (stn, st[stn], a, b), flush=True)
    print("완료, 신규 행", tot)


if __name__ == "__main__":
    main()
