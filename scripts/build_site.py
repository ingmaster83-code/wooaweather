# -*- coding: utf-8 -*-
"""우아날씨기록 정적 사이트 생성기 — 기상청 ASOS 일자료(2000~) 기반 관측소별 월·연도별 기록.
입력: data/stations.json, data/asos/{지점}.json.gz ({날짜: [평균기온,최저,최고,강수량,평균풍속,최대풍속,평균습도,일조,신적설,1시간최다강수]})
출력: _site/ — 관측소(97) · 관측소×연도 · 관측소×월(일별 표) · 전국 연도별·월별 비교 · 역대 순위 · 안내 · sitemap(4만 단위 분할).
용어: '평균'은 2000년 이후 관측 평균(기상청 평년값 아님). 폭염일=일 최고기온 33℃ 이상, 열대야일=일 최저기온 25℃ 이상(일 최저 기준 근사), 호우일=일 강수량 80mm 이상.
"""
import collections, gzip, json, shutil, sys
from datetime import datetime, timedelta, timezone

from common import *  # noqa

sys.stdout.reconfigure(encoding="utf-8")
DATA = ROOT / "data"
TODAY = (datetime.now(timezone.utc) + timedelta(hours=9)).date()
SIDO = {90: "강원", 93: "강원", 95: "강원", 98: "경기", 99: "경기", 100: "강원", 101: "강원", 102: "인천", 104: "강원", 105: "강원", 106: "강원", 108: "서울", 112: "인천", 114: "강원", 115: "경북", 119: "경기", 121: "강원",
        127: "충북", 129: "충남", 130: "경북", 131: "충북", 133: "대전", 135: "충북", 136: "경북", 137: "경북", 138: "경북", 140: "전북", 143: "대구", 146: "전북", 152: "울산", 155: "경남", 156: "광주", 159: "부산", 162: "경남",
        165: "전남", 168: "전남", 169: "전남", 170: "전남", 172: "전북", 174: "전남", 177: "충남", 181: "충북", 184: "제주", 185: "제주", 188: "제주", 189: "제주", 192: "경남", 201: "인천", 202: "경기", 203: "경기", 211: "강원",
        212: "강원", 216: "강원", 217: "강원", 221: "충북", 226: "충북", 232: "충남", 235: "충남", 236: "충남", 238: "충남", 239: "세종", 243: "전북", 244: "전북", 245: "전북", 247: "전북", 248: "전북", 251: "전북", 252: "전남",
        253: "경남", 254: "전북", 255: "경남", 257: "경남", 258: "전남", 259: "전남", 260: "전남", 261: "전남", 262: "전남", 263: "경남", 264: "경남", 266: "전남", 268: "전남", 271: "경북", 272: "경북", 273: "경북", 276: "경북",
        277: "경북", 278: "경북", 279: "경북", 281: "경북", 283: "경북", 284: "경남", 285: "경남", 288: "경남", 289: "경남", 294: "경남", 295: "경남", 296: "부산"}
ORDER = ["서울", "부산", "대구", "인천", "광주", "대전", "울산", "세종", "경기", "강원", "충북", "충남", "전북", "전남", "경북", "경남", "제주"]
WD = "월화수목금토일"
# 필드 인덱스
AVG, MIN, MAX, RN, WS, WSX, RH, SS, SNOW, RN1 = range(10)


def f1(v, unit="", nd=1):
    return "-" if v is None else ("%.*f%s" % (nd, v, unit))


def avg(xs):
    xs = [x for x in xs if x is not None]
    return sum(xs) / len(xs) if xs else None


def md(d):
    return "%d월 %d일" % (int(d[5:7]), int(d[8:10]))


def load():
    st = json.loads((DATA / "stations.json").read_text(encoding="utf-8"))
    out = []
    for sid, nm in st.items():
        p = DATA / "asos" / ("%s.json.gz" % sid)
        if not p.exists():
            continue
        days = json.loads(gzip.open(p, "rt", encoding="utf-8").read())
        if len(days) < 400:
            continue
        out.append(dict(id=int(sid), name=nm, sido=SIDO.get(int(sid), ""), days=days))
    out.sort(key=lambda s: (ORDER.index(s["sido"]) if s["sido"] in ORDER else 99, s["name"]))
    return out


def ym_stats(rows):
    """rows: [(date, arr)] 한 달/한 해"""
    arrs = [a for _, a in rows]
    avgt, mn, mx = avg([a[AVG] for a in arrs]), None, None
    mx = max(((a[MAX], d) for d, a in rows if a[MAX] is not None), default=(None, ""))
    mn = min(((a[MIN], d) for d, a in rows if a[MIN] is not None), default=(None, ""))
    rain = sum(a[RN] or 0 for a in arrs)
    wet = sum(1 for a in arrs if (a[RN] or 0) >= 0.1)
    heavy = max(((a[RN], d) for d, a in rows if a[RN] is not None), default=(None, ""))
    return dict(n=len(rows), avg=avgt, hi=mx, lo=mn, rain=rain, wet=wet, rain_max=heavy, heat=sum(1 for a in arrs if (a[MAX] or -99) >= 33), tropical=sum(1 for a in arrs if (a[MIN] or -99) >= 25),
                frost=sum(1 for a in arrs if (a[MIN] or 99) < 0), snow=sum(a[SNOW] or 0 for a in arrs), sun=sum(a[SS] or 0 for a in arrs), ws=avg([a[WS] for a in arrs]), rh=avg([a[RH] for a in arrs]))


def table_days(rows):
    r = []
    for d, a in rows:
        dd = datetime.strptime(d, "%Y-%m-%d").date()
        r.append("<tr><th>%d일(%s)</th><td>%s</td><td>%s</td><td>%s</td><td>%s</td><td>%s</td><td>%s</td></tr>" % (dd.day, WD[dd.weekday()], f1(a[AVG]), f1(a[MIN]), f1(a[MAX]), f1(a[RN], "", 1) if a[RN] is not None else "0.0", f1(a[WS]), f1(a[SS])))
    return '<div class="tbl-wrap"><table class="tbl"><tr><th>일</th><th>평균기온(℃)</th><th>최저(℃)</th><th>최고(℃)</th><th>강수량(mm)</th><th>평균풍속(m/s)</th><th>일조(시간)</th></tr>%s</table></div>' % "".join(r)


def build():
    sts = load()
    print("관측소", len(sts), "일자료", sum(len(s["days"]) for s in sts))
    OUT.mkdir(parents=True, exist_ok=True)
    for ch in OUT.iterdir():
        shutil.rmtree(ch) if ch.is_dir() else ch.unlink()
    names = {s["name"] for s in sts}
    allyears = set()
    clim = {}   # (station, month) → 평균 통계
    by_sy = {}  # (name, year) → stats
    by_sm = {}  # (name, ym) → stats
    ext = []    # 역대 극값 (name, date, value)
    for s in sts:
        byym = collections.defaultdict(list)
        byy = collections.defaultdict(list)
        for d, a in s["days"].items():
            byym[d[:7]].append((d, a))
            byy[d[:4]].append((d, a))
        s["byym"], s["byy"] = dict(byym), dict(byy)
        for ym, rows in byym.items():
            if len(rows) >= 20 or ym == TODAY.strftime("%Y-%m"):
                by_sm[(s["name"], ym)] = ym_stats(rows)
        for y, rows in byy.items():
            by_sy[(s["name"], y)] = ym_stats(rows)
            allyears.add(y)
        # 월 평균(2000 이후, 완전한 달만): 월별 평균기온·월강수량 평균
        for m in range(1, 13):
            full = [by_sm[(s["name"], ym)] for ym in byym if int(ym[5:7]) == m and (s["name"], ym) in by_sm and by_sm[(s["name"], ym)]["n"] >= 28]
            if full:
                clim[(s["name"], m)] = dict(avg=avg([x["avg"] for x in full]), hi=avg([x["hi"][0] for x in full]), lo=avg([x["lo"][0] for x in full]), rain=avg([x["rain"] for x in full]), wet=avg([x["wet"] for x in full]), n=len(full))
        hot = max(((a[MAX], d) for d, a in s["days"].items() if a[MAX] is not None), default=None)
        cold = min(((a[MIN], d) for d, a in s["days"].items() if a[MIN] is not None), default=None)
        wet = max(((a[RN], d) for d, a in s["days"].items() if a[RN] is not None), default=None)
        s["hot"], s["cold"], s["wetmax"] = hot, cold, wet
    years = sorted(allyears)
    first_y = {s["name"]: min(s["byy"]) for s in sts}
    # ───── 월 페이지
    for s in sts:
        nm, sd = s["name"], s["sido"]
        for ym, rows in sorted(s["byym"].items()):
            if (nm, ym) not in by_sm:
                continue
            y, m = int(ym[:4]), int(ym[5:])
            st = by_sm[(nm, ym)]
            cl = clim.get((nm, m))
            lead = "%s의 %d년 %d월 평균기온은 %s, 월 강수량은 %smm였습니다." % (nm, y, m, f1(st["avg"], "℃"), f1(st["rain"], "", 1))
            if st["hi"][0] is not None:
                lead += " 가장 더웠던 날은 %s(최고 %s℃), 가장 추웠던 날은 %s(최저 %s℃)입니다." % (md(st["hi"][1]), f1(st["hi"][0]), md(st["lo"][1]), f1(st["lo"][0]))
            if cl and cl["avg"] is not None and st["avg"] is not None and cl["n"] >= 5:
                diff = st["avg"] - cl["avg"]
                lead += " 2000년 이후 같은 달 평균(%s)보다 %s℃ %s." % (f1(cl["avg"], "℃"), "%.1f" % abs(diff), "높았습니다" if diff > 0.05 else ("낮았습니다" if diff < -0.05 else "거의 같았습니다"))
            facts = []
            if st["wet"]:
                facts.append("비 또는 눈이 온 날(강수량 0.1mm 이상)은 %d일, 하루 최다 강수량은 %s(%smm)였습니다." % (st["wet"], md(st["rain_max"][1]) if st["rain_max"][0] else "-", f1(st["rain_max"][0], "", 1)))
            if st["heat"]:
                facts.append("최고기온 33℃ 이상인 폭염일은 %d일이었습니다." % st["heat"])
            if st["tropical"]:
                facts.append("최저기온 25℃ 이상인 날(열대야 근사)은 %d일이었습니다." % st["tropical"])
            if st["frost"]:
                facts.append("최저기온 0℃ 미만인 날은 %d일이었습니다." % st["frost"])
            if st["snow"] > 0:
                facts.append("신적설 합계는 %scm였습니다." % f1(st["snow"], "", 1))
            prev = "%04d-%02d" % ((y, m - 1) if m > 1 else (y - 1, 12))
            nxt = "%04d-%02d" % ((y, m + 1) if m < 12 else (y + 1, 1))
            nav = ""
            if (nm, prev) in by_sm:
                nav += '<a class="chip" href="/station/%s/%s/">‹ %s</a> ' % (q(nm), prev, prev.replace("-", "년 ") + "월")
            if (nm, nxt) in by_sm:
                nav += '<a class="chip" href="/station/%s/%s/">%s ›</a>' % (q(nm), nxt, nxt.replace("-", "년 ") + "월")
            body = ['<div class="page-head"><h1>%s %d년 %d월 날씨 기록</h1><p>일별 기온·강수량·풍속·일조 (기상청 관측)</p></div>' % (esc(nm), y, m), '<p class="lead">%s</p>' % esc(lead), ad(), table_days(rows)]
            if facts:
                body.append('<h2 class="group-title">이달의 기록</h2><ul class="lead">%s</ul>' % "".join("<li>%s</li>" % esc(f) for f in facts))
            body.append('<div class="chips">%s%s<a class="chip" href="/station/%s/">%s 관측소</a></div>' % (nav, ('<a class="chip" href="/station/%s/%d/">%s %d년 기록</a>' % (q(nm), y, esc(nm), y)) if (by_sy[(nm, str(y))]["n"] >= 200 or str(y) == str(TODAY.year)) else "", q(nm), esc(nm)))
            body.append('<div class="note-box">기상청 ASOS 일자료 기준이며 관측소 위치의 값입니다. 일부 날짜는 결측일 수 있습니다. 폭염일은 일 최고 33℃ 이상, 열대야는 일 최저 25℃ 이상으로 근사했습니다.</div>')
            path = "/station/%s/%s/" % (nm, ym)
            faq = [("%s %d년 %d월 평균기온은 얼마였나요?" % (nm, y, m), "%s의 %d년 %d월 평균기온은 %s였고 월 강수량은 %smm였습니다." % (nm, y, m, f1(st["avg"], "℃"), f1(st["rain"], "", 1)))]
            write(path, layout(path, "%s %d년 %d월 날씨 - 평균기온 %s·강수량 %smm" % (nm, y, m, f1(st["avg"], "℃"), f1(st["rain"], "", 0)),
                               "%s %d년 %d월 일별 날씨 기록. 평균기온 %s, 최고 %s℃·최저 %s℃, 월 강수량 %smm, 비 온 날 %d일." % (nm, y, m, f1(st["avg"], "℃"), f1(st["hi"][0]), f1(st["lo"][0]), f1(st["rain"], "", 1), st["wet"]),
                               "\n".join(body), faq, [("홈", "/"), (nm, "/station/%s/" % nm)] + ([("%d년" % y, "/station/%s/%d/" % (nm, y))] if (by_sy[(nm, str(y))]["n"] >= 200 or str(y) == str(TODAY.year)) else []) + [("%d월" % m, path)], coupang=False), "0.4")
        # 연도 페이지
        for y in sorted(s["byy"]):
            st = by_sy[(nm, y)]
            if st["n"] < 200 and y != str(TODAY.year):
                continue
            rows = []
            for m in range(1, 13):
                ym = "%s-%02d" % (y, m)
                if (nm, ym) in by_sm:
                    x = by_sm[(nm, ym)]
                    rows.append('<tr><th><a href="/station/%s/%s/">%d월</a></th><td>%s</td><td>%s</td><td>%s</td><td>%s</td><td>%d일</td></tr>' % (q(nm), ym, m, f1(x["avg"]), f1(x["hi"][0]), f1(x["lo"][0]), f1(x["rain"], "", 1), x["wet"]))
            lead = "%s의 %s년 평균기온은 %s, 연 강수량은 %smm였습니다. 가장 더웠던 날은 %s(%s℃), 가장 추웠던 날은 %s(%s℃)입니다. 폭염일 %d일, 최저 0℃ 미만인 날 %d일이었습니다." % (
                nm, y, f1(st["avg"], "℃"), f1(st["rain"], "", 0), md(st["hi"][1]), f1(st["hi"][0]), md(st["lo"][1]), f1(st["lo"][0]), st["heat"], st["frost"])
            body = ['<div class="page-head"><h1>%s %s년 날씨 기록</h1><p>월별 평균기온·강수량 요약</p></div>' % (esc(nm), y), '<p class="lead">%s</p>' % esc(lead), ad(),
                    '<div class="tbl-wrap"><table class="tbl"><tr><th>월</th><th>평균기온(℃)</th><th>최고(℃)</th><th>최저(℃)</th><th>강수량(mm)</th><th>비 온 날</th></tr>%s</table></div>' % "".join(rows),
                    '<div class="chips"><a class="chip" href="/station/%s/">%s 관측소</a><a class="chip" href="/year/%s/">%s년 전국 비교</a></div>' % (q(nm), esc(nm), y, y)]
            path = "/station/%s/%s/" % (nm, y)
            write(path, layout(path, "%s %s년 날씨 - 연평균기온 %s·연강수량 %smm" % (nm, y, f1(st["avg"], "℃"), f1(st["rain"], "", 0)), "%s %s년 월별 날씨 기록. 연평균기온 %s, 연 강수량 %smm, 폭염일 %d일." % (nm, y, f1(st["avg"], "℃"), f1(st["rain"], "", 0), st["heat"]),
                               "\n".join(body), [("%s %s년 연평균기온은 얼마였나요?" % (nm, y), "%s의 %s년 평균기온은 %s, 연 강수량은 %smm였습니다." % (nm, y, f1(st["avg"], "℃"), f1(st["rain"], "", 0)))],
                               [("홈", "/"), (nm, "/station/%s/" % nm), ("%s년" % y, path)]), "0.5")
        # 관측소 페이지
        ymrows = []
        for y in sorted(s["byy"], reverse=True):
            if (nm, y) in by_sy and (by_sy[(nm, y)]["n"] >= 200 or y == str(TODAY.year)):
                x = by_sy[(nm, y)]
                ymrows.append('<tr><th><a href="/station/%s/%s/">%s년</a></th><td>%s</td><td>%s</td><td>%s</td><td>%s</td><td>%d일</td></tr>' % (q(nm), y, y, f1(x["avg"]), f1(x["hi"][0]), f1(x["lo"][0]), f1(x["rain"], "", 0), x["heat"]))
        climrows = "".join('<tr><th>%d월</th><td>%s</td><td>%s</td><td>%s</td><td>%s</td></tr>' % (m, f1(clim[(nm, m)]["avg"]), f1(clim[(nm, m)]["hi"]), f1(clim[(nm, m)]["lo"]), f1(clim[(nm, m)]["rain"], "", 0)) for m in range(1, 13) if (nm, m) in clim)
        fy = first_y[nm]
        hot, cold, wetm = s["hot"], s["cold"], s["wetmax"]
        lead = "%s 관측소(%s)는 %s년부터의 기록이 있습니다. 관측 기간 중 가장 높았던 기온은 %s℃(%s), 가장 낮았던 기온은 %s℃(%s), 하루 최다 강수량은 %smm(%s)입니다." % (
            nm, s["sido"], fy, f1(hot[0]), hot[1], f1(cold[0]), cold[1], f1(wetm[0], "", 1), wetm[1])
        recent = sorted(s["byym"])[-12:]
        body = ['<div class="page-head"><h1>%s 날씨 기록 — 월별·연도별</h1><p>%s · 기상청 ASOS 관측</p></div>' % (esc(nm), esc(s["sido"])), '<p class="lead">%s</p>' % esc(lead), ad(),
                '<h2 class="group-title">월별 평균 (%s년 이후)</h2><div class="tbl-wrap"><table class="tbl"><tr><th>월</th><th>평균기온(℃)</th><th>평균 최고(℃)</th><th>평균 최저(℃)</th><th>월 강수량(mm)</th></tr>%s</table></div>' % (fy, climrows),
                '<h2 class="group-title">연도별 기록</h2><div class="tbl-wrap"><table class="tbl"><tr><th>연도</th><th>평균기온(℃)</th><th>최고(℃)</th><th>최저(℃)</th><th>강수량(mm)</th><th>폭염일</th></tr>%s</table></div>' % "".join(ymrows),
                '<h2 class="group-title">최근 12개월</h2><div class="chips">%s</div>' % "".join('<a class="chip" href="/station/%s/%s/">%s</a>' % (q(nm), ym, ym.replace("-", "년 ") + "월") for ym in reversed(recent) if (nm, ym) in by_sm)]
        path = "/station/%s/" % nm
        write(path, layout(path, "%s 날씨 기록 - 월별 평균기온·강수량·역대 최고기온" % nm, "%s 관측소의 %s년 이후 월별·연도별 평균기온, 강수량, 역대 최고·최저기온 기록. 일별 날씨도 확인하세요." % (nm, fy), "\n".join(body),
                           [("%s의 역대 최고기온은 몇 도인가요?" % nm, "%s의 관측 기간(%s년~) 최고기온은 %s℃로 %s에 기록됐습니다." % (nm, fy, f1(hot[0]), hot[1])), ("%s의 역대 최저기온은 몇 도인가요?" % nm, "관측 기간 최저기온은 %s℃로 %s에 기록됐습니다." % (f1(cold[0]), cold[1]))],
                           [("홈", "/"), ("관측소", "/station/"), (nm, path)], coupang=True), "0.8")
    # ───── 전국 연도별
    for y in years:
        rows = [(by_sy[(s["name"], y)], s) for s in sts if (s["name"], y) in by_sy and by_sy[(s["name"], y)]["n"] >= 330]
        if len(rows) < 5:
            continue
        rows.sort(key=lambda v: -(v[0]["avg"] or -99))
        tr = "".join('<tr><td>%d</td><td><a href="/station/%s/%s/">%s</a></td><td>%s</td><td>%s</td><td>%s</td><td>%s</td><td>%d일</td></tr>' % (i + 1, q(s["name"]), y, esc(s["name"]), esc(s["sido"]), f1(x["avg"]), f1(x["hi"][0]), f1(x["rain"], "", 0), x["heat"]) for i, (x, s) in enumerate(rows))
        hotst = max(rows, key=lambda v: v[0]["hi"][0] or -99); coldst = min(rows, key=lambda v: v[0]["lo"][0] if v[0]["lo"][0] is not None else 99)
        wetst = max(rows, key=lambda v: v[0]["rain"])
        lead = "%s년 전국 %d개 관측소 중 연평균기온이 가장 높은 곳은 %s(%s), 가장 낮은 곳은 %s(%s)였습니다. 최고기온 기록은 %s의 %s℃(%s), 최저기온 기록은 %s의 %s℃(%s)이고 연 강수량이 가장 많은 곳은 %s(%smm)입니다." % (
            y, len(rows), rows[0][1]["name"], f1(rows[0][0]["avg"], "℃"), rows[-1][1]["name"], f1(rows[-1][0]["avg"], "℃"), hotst[1]["name"], f1(hotst[0]["hi"][0]), md(hotst[0]["hi"][1]), coldst[1]["name"], f1(coldst[0]["lo"][0]), md(coldst[0]["lo"][1]), wetst[1]["name"], f1(wetst[0]["rain"], "", 0))
        body = ['<div class="page-head"><h1>%s년 전국 날씨 기록 — 관측소별 비교</h1><p>연평균기온·최고기온·연강수량·폭염일</p></div>' % y, '<p class="lead">%s</p>' % esc(lead), ad(),
                '<div class="tbl-wrap"><table class="tbl"><tr><th>순위</th><th>관측소</th><th>시도</th><th>평균기온(℃)</th><th>최고(℃)</th><th>강수량(mm)</th><th>폭염일</th></tr>%s</table></div>' % tr]
        path = "/year/%s/" % y
        write(path, layout(path, "%s년 전국 날씨 기록 - 관측소별 평균기온·강수량 순위" % y, "%s년 전국 기상관측소 %d곳의 연평균기온, 최고기온, 연 강수량, 폭염일 비교. 가장 더웠던 곳과 비가 많았던 곳을 확인하세요." % (y, len(rows)), "\n".join(body),
                           [("%s년 가장 더웠던 지역은 어디인가요?" % y, "연평균기온이 가장 높은 곳은 %s(%s)입니다." % (rows[0][1]["name"], f1(rows[0][0]["avg"], "℃")))], [("홈", "/"), ("연도별", "/year/"), ("%s년" % y, path)], coupang=True), "0.7")
    write("/year/", layout("/year/", "연도별 전국 날씨 기록", "연도별 전국 관측소 평균기온·강수량 비교", '<div class="page-head"><h1>연도별 전국 날씨 기록</h1></div>' + ad() + '<div class="chips">%s</div>' % "".join('<a class="chip" href="/year/%s/">%s년</a>' % (y, y) for y in reversed(years)), None, [("홈", "/"), ("연도별", "/year/")]), "0.7")
    # ───── 월별 기후 (전국 비교)
    for m in range(1, 13):
        rows = [(clim[(s["name"], m)], s) for s in sts if (s["name"], m) in clim and clim[(s["name"], m)]["n"] >= 10]
        rows.sort(key=lambda v: -(v[0]["avg"] or -99))
        tr = "".join('<tr><td>%d</td><td><a href="/station/%s/">%s</a></td><td>%s</td><td>%s</td><td>%s</td></tr>' % (i + 1, q(s["name"]), esc(s["name"]), f1(c["avg"]), f1(c["rain"], "", 0), f1(c["wet"], "", 1)) for i, (c, s) in enumerate(rows))
        body = ['<div class="page-head"><h1>%d월 날씨 — 지역별 평균기온·강수량</h1><p>2000년 이후 관측 평균</p></div>' % m,
                '<p class="lead">%d월 평균기온이 가장 높은 곳은 %s(%s), 가장 낮은 곳은 %s(%s)입니다. 월 강수량이 가장 많은 곳은 %s(%smm)입니다.</p>' % (
                    m, rows[0][1]["name"], f1(rows[0][0]["avg"], "℃"), rows[-1][1]["name"], f1(rows[-1][0]["avg"], "℃"), max(rows, key=lambda v: v[0]["rain"])[1]["name"], f1(max(rows, key=lambda v: v[0]["rain"])[0]["rain"], "", 0)), ad(),
                '<div class="tbl-wrap"><table class="tbl"><tr><th>순위</th><th>관측소</th><th>평균기온(℃)</th><th>월 강수량(mm)</th><th>비 온 날</th></tr>%s</table></div>' % tr,
                '<div class="chips">%s</div>' % "".join('<a class="chip" href="/month/%d/">%d월</a>' % (k, k) for k in range(1, 13))]
        path = "/month/%d/" % m
        write(path, layout(path, "%d월 날씨 - 전국 지역별 평균기온·강수량" % m, "%d월 전국 관측소 %d곳의 평균기온과 월 강수량(2000년 이후 평균)을 비교했습니다." % (m, len(rows)), "\n".join(body), None, [("홈", "/"), ("월별 기후", "/month/"), ("%d월" % m, path)], coupang=True), "0.7")
    write("/month/", layout("/month/", "월별 기후 비교", "1~12월 지역별 평균기온·강수량", '<div class="page-head"><h1>월별 기후 비교</h1></div>' + ad() + '<div class="chips">%s</div>' % "".join('<a class="chip" href="/month/%d/">%d월</a>' % (k, k) for k in range(1, 13)), None, [("홈", "/"), ("월별 기후", "/month/")]), "0.7")
    # ───── 역대 순위
    def rank(title, key, label, unit, rev, path, items):
        L = sorted(items, key=key, reverse=rev)[:50]
        tr = "".join('<tr><td>%d</td><td><a href="/station/%s/">%s</a></td><td>%s</td><td>%s</td></tr>' % (i + 1, q(n), esc(n), esc(d), f1(v, unit)) for i, (n, d, v) in enumerate(L))
        write(path, layout(path, title, "%s 2000년 이후 기상청 관측소 기록 상위 50개입니다." % label, '<div class="page-head"><h1>%s</h1><p>2000년 이후 기상청 ASOS 관측소 기록</p></div>' % title + ad() +
                           '<div class="tbl-wrap"><table class="tbl"><tr><th>순위</th><th>관측소</th><th>날짜</th><th>%s</th></tr>%s</table></div>' % (label, tr), None, [("홈", "/"), ("역대 순위", "/ranking/"), (title, path)], coupang=True), "0.7")
    hot = [(s["name"], s["hot"][1], s["hot"][0]) for s in sts if s["hot"]]
    # 관측소별 최고 외에 전체 일별 최고기온 상위(관측소 중복 허용)
    topday = []
    for s in sts:
        for d, a in s["days"].items():
            if a[MAX] is not None and a[MAX] >= 38:
                topday.append((s["name"], d, a[MAX]))
    topday.sort(key=lambda v: -v[2])
    rank("역대 최고기온 순위 - 2000년 이후 일 최고기온 TOP50", lambda v: (-v[2], v[1]), "최고기온(℃)", "℃", False, "/ranking/hot/", [(n, d, "%.1f℃" % v) if False else (n, d, v) for n, d, v in topday[:200]])
    cold = []
    for s in sts:
        for d, a in s["days"].items():
            if a[MIN] is not None and a[MIN] <= -20:
                cold.append((s["name"], d, a[MIN]))
    rank("역대 최저기온 순위 - 2000년 이후 일 최저기온 TOP50", lambda v: (v[2], v[1]), "최저기온(℃)", "℃", False, "/ranking/cold/", cold)
    rain = []
    for s in sts:
        for d, a in s["days"].items():
            if a[RN] is not None and a[RN] >= 200:
                rain.append((s["name"], d, a[RN]))
    rank("하루 최다 강수량 순위 - 2000년 이후 일 강수량 TOP50", lambda v: (-v[2], v[1]), "일 강수량(mm)", "mm", False, "/ranking/rain/", rain)
    write("/ranking/", layout("/ranking/", "역대 날씨 기록 순위", "역대 최고·최저기온, 하루 최다 강수량 순위", '<div class="page-head"><h1>역대 날씨 기록 순위</h1></div>' + ad() + '<div class="card-grid"><a class="card" href="/ranking/hot/"><b>최고기온 순위</b><span>가장 더웠던 날</span></a><a class="card" href="/ranking/cold/"><b>최저기온 순위</b><span>가장 추웠던 날</span></a><a class="card" href="/ranking/rain/"><b>하루 최다 강수량</b><span>비가 가장 많이 온 날</span></a></div>', None, [("홈", "/"), ("역대 순위", "/ranking/")]), "0.7")
    # ───── 관측소 목록·홈
    by_sido = collections.defaultdict(list)
    for s in sts:
        by_sido[s["sido"]].append(s)
    grid = "".join('<h2 class="group-title">%s</h2><div class="chips">%s</div>' % (esc(sd), "".join('<a class="chip" href="/station/%s/">%s</a>' % (q(s["name"]), esc(s["name"])) for s in by_sido[sd])) for sd in ORDER if sd in by_sido)
    write("/station/", layout("/station/", "관측소별 날씨 기록", "전국 기상관측소 %d곳의 월별·연도별 날씨 기록" % len(sts), '<div class="page-head"><h1>관측소별 날씨 기록</h1></div>' + ad() + grid, None, [("홈", "/"), ("관측소", "/station/")]), "0.8")
    seoul = next((s for s in sts if s["name"] == "서울"), sts[0])
    rec = [ym for ym in sorted(seoul["byym"]) if (seoul["name"], ym) in by_sm][-6:]
    ly = years[-1]
    body = ['<div class="hero"><h1>우리 동네 과거 날씨 기록</h1><p>기상청 관측소 %d곳의 2000년 이후 일별 기온·강수량을 월별·연도별로 확인하세요</p><div class="today-box"><div><small>관측소</small><b>%d곳</b></div><div><small>기록 기간</small><b>%s~%s년</b></div><div><small>일별 자료</small><b>%s일치</b></div></div></div>' % (
        len(sts), len(sts), years[0], years[-1], "{:,}".format(sum(len(s["days"]) for s in sts))),
            '<div class="search-box"><input id="q" type="search" placeholder="관측소 검색 (예: 서울, 강릉, 제주)" autocomplete="off"><div id="sr" class="sr-list"></div></div>', ad(),
            '<h2 class="group-title">서울 최근 기록</h2><div class="chips">%s</div>' % "".join('<a class="chip" href="/station/%s/%s/">%s</a>' % (q(seoul["name"]), ym, ym.replace("-", "년 ") + "월") for ym in reversed(rec)),
            '<h2 class="group-title">전국 비교</h2><div class="card-grid"><a class="card" href="/year/%s/"><b>%s년 전국 날씨</b><span>관측소별 평균기온·강수량</span></a><a class="card" href="/ranking/"><b>역대 기록 순위</b><span>최고·최저기온, 최다 강수량</span></a><a class="card" href="/month/7/"><b>월별 기후</b><span>지역별 월 평균</span></a></div>' % (ly, ly),
            '<h2 class="group-title">관측소</h2>' + grid, '<script src="/assets/js/search.js"></script>']
    faq = [("과거 날씨 기록은 어디서 가져왔나요?", "기상청이 공공데이터포털에 공개한 지상(종관, ASOS) 일자료를 정리했습니다. 관측소 위치의 하루 평균·최고·최저기온, 강수량, 풍속, 일조 등입니다."),
           ("우리 동네가 관측소 목록에 없어요.", "기상청 종관기상관측소 %d곳의 기록만 실었습니다. 가장 가까운 관측소의 기록을 참고하세요." % len(sts)),
           ("평균은 평년값과 같은가요?", "아닙니다. 이 사이트의 평균은 2000년 이후 관측값의 단순 평균이며 기상청 평년값(30년 기준)과 다를 수 있습니다.")]
    write("/", layout("/", "과거 날씨 기록 - 관측소별 월별·연도별 평균기온·강수량 | 우아날씨기록", "기상청 관측소 %d곳의 2000년 이후 일별 날씨를 월별·연도별로 확인하세요. 평균기온, 강수량, 역대 최고·최저기온 기록을 제공합니다." % len(sts), "\n".join(body), faq, None, "website",
                      [{"@context": "https://schema.org", "@type": "WebSite", "name": "우아날씨기록", "url": BASE + "/", "potentialAction": {"@type": "SearchAction", "target": BASE + "/?q={q}", "query-input": "required name=q"}}]), "1.0")
    idx = [[s["name"], "/station/%s/" % s["name"], s["sido"], "", ""] for s in sts]
    (OUT / "search_index.json").write_text(json.dumps(idx, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    pages_static()
    finish()


def pages_static():
    write("/guide/", layout("/guide/", "과거 날씨 기록 보는 방법", "관측소별 날씨 기록과 용어를 설명합니다.", '<div class="page-head"><h1>과거 날씨 기록 보는 방법</h1></div>' + ad() +
          '<h2 class="group-title">용어</h2><ul class="lead"><li><b>평균기온</b> — 하루 평균기온의 월·연 평균입니다.</li><li><b>폭염일</b> — 일 최고기온 33℃ 이상인 날입니다.</li><li><b>열대야(근사)</b> — 일 최저기온 25℃ 이상인 날로 근사했습니다(기상청 정의는 밤 시간대 최저기온 기준).</li><li><b>비 온 날</b> — 일 강수량 0.1mm 이상인 날입니다.</li></ul>'
          '<h2 class="group-title">보는 법</h2><ol class="lead"><li><a href="/station/">관측소</a>를 고릅니다.</li><li>연도·월 페이지에서 일별 기록을 확인합니다.</li><li><a href="/year/">연도별</a>·<a href="/month/">월별</a> 비교로 지역 간 차이를 봅니다.</li></ol>', None, [("홈", "/"), ("이용 안내", "/guide/")]), "0.4")
    write("/about/", layout("/about/", "데이터 설명", "우아날씨기록 데이터 설명", '<div class="page-head"><h1>데이터 설명</h1></div><p class="lead">우아날씨기록은 기상청이 공공데이터포털에 공개한 <b>지상(종관, ASOS) 일자료 조회서비스</b>(15059093)의 2000년 이후 기록을 정리합니다. 관측소 위치의 값이므로 같은 시군구 안에서도 차이가 있을 수 있고, 결측일이 있을 수 있습니다. 평균은 2000년 이후 관측값 평균이며 기상청 공식 평년값이 아닙니다. 매월 새 자료를 받아 갱신합니다.</p>', None, [("홈", "/"), ("데이터 설명", "/about/")]), "0.3")
    write("/privacy/", layout("/privacy/", "개인정보처리방침", "우아날씨기록 개인정보처리방침", '<div class="page-head"><h1>개인정보처리방침</h1></div><p class="lead">우아날씨기록은 회원가입·로그인 없이 이용하며 개인정보를 수집하지 않습니다. 사이트 개선을 위해 Google Analytics를 사용하고, 광고 게재를 위해 Google AdSense와 쿠팡 파트너스를 사용하며 이 과정에서 쿠키가 사용될 수 있습니다.</p>', None, [("홈", "/"), ("개인정보처리방침", "/privacy/")]), sitemap=False)


def finish():
    shutil.copytree(ROOT / "assets", OUT / "assets")
    for nf in ROOT.glob("naver*.html"):
        shutil.copy(nf, OUT / nf.name)
    today = TODAY.isoformat()
    chunks = [WRITTEN[i:i + 40000] for i in range(0, len(WRITTEN), 40000)]
    names = []
    for i, ch in enumerate(chunks, 1):
        fn = "sitemap-%d.xml" % i
        names.append(fn)
        urls = "".join("<url><loc>%s%s</loc><lastmod>%s</lastmod><priority>%s</priority></url>" % (BASE, q(p), today, pr) for p, pr in ch)
        (OUT / fn).write_text('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">%s</urlset>\n' % urls, encoding="utf-8")
    (OUT / "sitemap.xml").write_text('<?xml version="1.0" encoding="UTF-8"?>\n<sitemapindex xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">%s</sitemapindex>\n' % "".join("<sitemap><loc>%s/%s</loc><lastmod>%s</lastmod></sitemap>" % (BASE, n, today) for n in names), encoding="utf-8")
    (OUT / "robots.txt").write_text("User-agent: *\nAllow: /\n\nSitemap: %s/sitemap.xml\n" % BASE, encoding="utf-8")
    (OUT / "CNAME").write_text("wooaweather.wooahouse.com\n", encoding="utf-8")
    (OUT / "404.html").write_text(layout("/404.html", "페이지를 찾을 수 없습니다", "요청한 페이지를 찾을 수 없습니다.", '<div class="page-head"><h1>페이지를 찾을 수 없습니다</h1></div><div class="chips"><a class="chip" href="/">홈으로</a><a class="chip" href="/station/">관측소</a></div>', None, None, noindex=True), encoding="utf-8")
    print("페이지", len(WRITTEN), "(sitemap %d개)" % len(names))


if __name__ == "__main__":
    build()
