"""열린잔디 지표 계산: 88잔디마당 행사일 × 잔디 개방기간 중첩 분석.
입력: raw_outdoor_events.tsv (기관 공식 공연·행사 일정 '옥외/기타' 수집본)
출력: metrics.json (데모용), metrics_table.csv, 그래프 PNG
"""
import csv, json, sys, datetime as dt, collections, os

SRC, OUT = sys.argv[1], sys.argv[2]
os.makedirs(OUT, exist_ok=True)
D = dt.date.fromisoformat

rows = list(csv.DictReader(open(SRC, encoding="utf-8"), delimiter="\t"))
events = []
for r in rows:
    v = r["venue"].replace(" ", "")
    strict = "88잔디" in v
    events.append({"start": r["start"], "end": r["end"], "title": r["title"],
                   "venue": r["venue"], "certain88": strict})

SEASONS = {"csv": ((6, 1), (10, 31)),       # 공개데이터·FAQ 기준
           "practice": ((5, 15), (10, 31))}  # 2026-04 민원 답변 기준(5월 중순~10월)


def daterange(a, b):
    for i in range((b - a).days + 1):
        yield a + dt.timedelta(i)


def event_days(year, include_ambiguous, pad=0):
    s = set()
    for e in events:
        if not include_ambiguous and not e["certain88"]:
            continue
        for d in daterange(D(e["start"]), D(e["end"])):
            for k in range(-pad, pad + 1):
                x = d + dt.timedelta(k)
                if x.year == year:
                    s.add(x)
    return s


def season_days(year, key):
    (m1, d1), (m2, d2) = SEASONS[key]
    return list(daterange(dt.date(year, m1, d1), dt.date(year, m2, d2)))


def longest_free_run(days, evd):
    best = cur = 0
    for d in days:
        cur = 0 if d in evd else cur + 1
        best = max(best, cur)
    return best


years = sorted({D(e["start"]).year for e in events})
table = []
for y in years:
    for amb in (False, True):
        for key in SEASONS:
            for pad in (0, 1, 2):
                evd = event_days(y, amb, pad)
                sd = season_days(y, key)
                wk = [d for d in sd if d.weekday() >= 5]
                o = [d for d in wk if d in evd]
                g = [d for d in wk if d.month in (6, 9, 10)]
                og = [d for d in g if d in evd]
                outside = sorted(d for d in event_days(y, amb, 0) if d not in set(sd))
                table.append({
                    "year": y, "include_ambiguous": amb, "season": key, "pad": pad,
                    "weekend_days": len(wk), "event_weekend_days": len(o),
                    "overlap_rate": round(len(o) / len(wk), 4),
                    "jso_weekend_days": len(g), "jso_event_days": len(og),
                    "jso_rate": round(len(og) / len(g), 4) if g else None,
                    "event_days_outside_season": len(outside),
                    "outside_dates": [d.isoformat() for d in outside],
                    "longest_free_run_days": longest_free_run(sd, evd),
                    "n_events": sum(1 for e in events if D(e["start"]).year == y and (amb or e["certain88"])),
                })

with open(os.path.join(OUT, "metrics_table.csv"), "w", newline="", encoding="utf-8-sig") as f:
    w = csv.DictWriter(f, fieldnames=[k for k in table[0] if k != "outside_dates"])
    w.writeheader()
    for t in table:
        w.writerow({k: v for k, v in t.items() if k != "outside_dates"})

# 월별 행사일(기본: 확정88, 패딩0)
monthly = collections.defaultdict(lambda: collections.Counter())
for y in years:
    for d in event_days(y, False, 0):
        monthly[y][d.month] += 1

json.dump({"events": events, "table": table,
           "monthly": {y: dict(c) for y, c in monthly.items()},
           "seasons": {k: [f"{a[0]:02d}-{a[1]:02d}", f"{b[0]:02d}-{b[1]:02d}"] for k, (a, b) in SEASONS.items()}},
          open(os.path.join(OUT, "metrics.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)

# 요약 출력
print("year | csv overlap (strict) | practice overlap (strict) | practice incl. ambiguous | practice ±1 | JSO(csv) | outside-practice days | longest free run (practice)")
for y in years:
    def g(amb, key, pad):
        return next(t for t in table if t["year"] == y and t["include_ambiguous"] == amb and t["season"] == key and t["pad"] == pad)
    a, b, c, p1 = g(False, "csv", 0), g(False, "practice", 0), g(True, "practice", 0), g(False, "practice", 1)
    print(y, f"{a['overlap_rate']:.0%}", f"{b['overlap_rate']:.0%}", f"{c['overlap_rate']:.0%}", f"{p1['overlap_rate']:.0%}",
          f"{a['jso_rate']:.0%}", b["event_days_outside_season"], b["outside_dates"], b["longest_free_run_days"])
