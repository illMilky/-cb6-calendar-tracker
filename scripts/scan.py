import json, csv, io
from pathlib import Path
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from urllib.request import urlopen
from icalendar import Calendar
import recurring_ical_events

TZ = ZoneInfo("America/New_York")
URL = "https://calendar.google.com/calendar/ical/queenscb6secretary%40gmail.com/public/basic.ics"
now = datetime.now(TZ)
with urlopen(URL, timeout=60) as response:
    raw = response.read()
cal = Calendar.from_ical(raw)
if cal.name != "VCALENDAR":
    raise ValueError("Invalid calendar")
def fmt(value):
    return value.astimezone(TZ).isoformat() if isinstance(value, datetime) and value.tzinfo else value.isoformat()
events = {}
for e in recurring_ical_events.of(cal).between(now.date(), now.date()+timedelta(days=90)):
    start = fmt(e.decoded("DTSTART"))
    key = str(e["UID"]) + "|" + (fmt(e.decoded("RECURRENCE-ID")) if e.get("RECURRENCE-ID") else "")
    events[key] = dict(title=str(e.get("SUMMARY","")), start=start, end=fmt(e.decoded("DTEND")) if e.get("DTEND") else "", location=str(e.get("LOCATION","")), description=str(e.get("DESCRIPTION","")), status=str(e.get("STATUS","")), url=str(e.get("URL","")))
p = Path("data/events.json")
p.parent.mkdir(exist_ok=True)
old = json.loads(p.read_text()) if p.exists() else {}
changes = []
for k,v in events.items():
    if k not in old: changes.append(["NEW",v])
    elif v != old[k]: changes.append(["CANCELLED" if v["status"]=="CANCELLED" else "RESCHEDULED" if v["start"]!=old[k]["start"] else "UPDATED",v])
for k,v in old.items():
    if k not in events and now.date().isoformat() <= v["start"][:10] < (now.date()+timedelta(days=90)).isoformat(): changes.append(["REMOVED",v])
p.write_text(json.dumps(events,indent=2,ensure_ascii=False))
h=Path("history"); h.mkdir(exist_ok=True)
(h/(now.strftime("%Y-%m-%dT%H%M%S")+".json")).write_text(json.dumps({"scanned":now.isoformat(),"events":events,"changes":changes},indent=2,ensure_ascii=False))
with open("data/events.csv","w",newline="") as f:
    w=csv.DictWriter(f,fieldnames=["title","start","end","location","description","status","url"]); w.writeheader(); w.writerows(events.values())
lines=["# CB6 Public Calendar","",f"Last verified: {now.strftime('%m/%d %I:%M %p %Z')}","",f"{len(changes)} changes" if changes else "NO CHANGES","", "## Upcoming 30 days",""]
for v in sorted(events.values(),key=lambda v:v["start"]):
    if v["start"][:10] >= (now.date()+timedelta(days=30)).isoformat(): continue
    d=datetime.fromisoformat(v["start"])
    lines += [f"### {d.month}/{d.day} — {v['title']}", d.strftime("%I:%M %p %Z") if "T" in v["start"] else "All day",v["location"],v["status"],v["description"],v["url"],""]
lines += ["## Changes",""]+[f"- {kind}: {v['title']} ({v['start']})" for kind,v in changes]
Path("DASHBOARD.md").write_text("\n".join(lines)+"\n")
