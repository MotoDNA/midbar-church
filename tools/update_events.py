#!/usr/bin/env python3
"""광야교회 예배 일정(구조화 데이터) 자동 갱신

index.html 안의 구글용 정보(JSON-LD)에 있는 예배(Event) 일정을
'다음 예배 날짜'로 맞추고, 구글이 권장하는 항목을 채웁니다.
  startDate / endDate : 다음 주일·금요일 예배 시작·끝 시각
  eventStatus         : 예정대로 진행 (EventScheduled)
  offers              : 무료 (0원)
  performer           : 담임목사 박규성
  image               : 대표 사진

예배 시간이 바뀌면 아래 SERVICES 만 고치면 됩니다.
GitHub Actions(.github/workflows/update-word.yml)가 1시간마다 실행하며,
날짜가 바뀔 때만 index.html 이 수정됩니다.
"""
import json
import os
import re
from datetime import datetime, timedelta, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
INDEX = os.path.join(ROOT, "index.html")
KST = timezone(timedelta(hours=9))
SITE = "https://midbarchurch.org/"

# 예배 이름 → (요일 0=월 … 6=일, 시작 "HH:MM", 끝 "HH:MM")
SERVICES = {
    "주일 예배": (6, "17:00", "18:30"),
    "금요기도회": (4, "20:30", "22:00"),
}

IMAGES = [SITE + "og-image.jpg?v=6", SITE + "poster.jpg"]


def next_occurrence(now, weekday, start, end):
    sh, sm = map(int, start.split(":"))
    eh, em = map(int, end.split(":"))
    day = now.date() + timedelta(days=(weekday - now.weekday()) % 7)
    s = datetime(day.year, day.month, day.day, sh, sm, tzinfo=KST)
    e = datetime(day.year, day.month, day.day, eh, em, tzinfo=KST)
    if e <= now:  # 오늘 예배가 이미 끝났으면 다음 주
        s += timedelta(days=7)
        e += timedelta(days=7)
    return s, e


def fill(ev, now):
    name = ev.get("name")
    if name not in SERVICES:
        return
    wd, start, end = SERVICES[name]
    s, e = next_occurrence(now, wd, start, end)
    ev["startDate"] = s.isoformat()
    ev["endDate"] = e.isoformat()
    sched = ev.get("eventSchedule")
    if isinstance(sched, dict):
        sched["startTime"] = start
        sched["endTime"] = end
        sched["duration"] = "PT%dM" % ((e - s).seconds // 60)
    ev["eventStatus"] = "https://schema.org/EventScheduled"
    ev["image"] = IMAGES
    ev["performer"] = {"@type": "Person", "@id": SITE + "#pastor", "name": "박규성"}
    ev["offers"] = {
        "@type": "Offer",
        "name": "자유 참석 (무료)",
        "price": 0,
        "priceCurrency": "KRW",
        "availability": "https://schema.org/InStock",
        "url": SITE + "#worship",
        "validFrom": "2026-09-18T00:00:00+09:00",
    }
    ev["isAccessibleForFree"] = True


def main():
    html = open(INDEX, encoding="utf-8").read()
    m = re.search(r'(<script type="application/ld\+json">\n)(.*?)(\n</script>)', html, re.S)
    if not m:
        raise SystemExit("index.html 에서 구조화 데이터를 찾지 못했습니다.")
    data = json.loads(m.group(2))
    now = datetime.now(KST)
    for node in data.get("@graph", []):
        for ev in node.get("event", []) or []:
            if ev.get("@type") == "Event":
                fill(ev, now)
    new = json.dumps(data, indent=1, ensure_ascii=False)
    if new == m.group(2):
        print("예배 일정 변경 없음")
        return
    html = html[: m.start(2)] + new + html[m.end(2):]
    open(INDEX, "w", encoding="utf-8").write(html)
    print("예배 일정 갱신 완료")


if __name__ == "__main__":
    main()
