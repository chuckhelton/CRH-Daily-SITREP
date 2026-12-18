import json
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone

# Midway, GA coordinates (Liberty County / NWS Charleston)
NWS_POINTS_URL = "https://api.weather.gov/points/31.8055,-81.4309"
NWS_ALERTS_URL = "https://api.weather.gov/alerts/active?point=31.8055,-81.4309"
HEADERS = {"User-Agent": "CatbirdRoadHub-SITREP/1.0 (github-pages-dashboard)"}

RSS_FEEDS = {
    "world": "https://feeds.npr.org/1004/rss.xml",       # NPR World
    "us": "https://feeds.npr.org/1003/rss.xml",          # NPR US
    "local": [
        "https://thecurrentga.org/feed/",                # The Current GA
        "https://www.wjcl.com/topstories-rss",           # WJCL Savannah
        "https://news.google.com/rss/search?q=Midway+GA+OR+%22Liberty+County%22+site:newsbreak.com&hl=en-US&gl=US&ceid=US:en",  # NewsBreak via Google News
    ],
}

def fetch_url(url, as_json=False):
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=15) as resp:
        data = resp.read()
        return json.loads(data.decode("utf-8")) if as_json else data

def fetch_rss(url, limit=2):
    items = []
    try:
        raw = fetch_url(url)
        root = ET.fromstring(raw)
        for item in root.findall(".//item")[:limit]:
            title = item.findtext("title", "").strip()
            link = item.findtext("link", "").strip()
            if title and link:
                items.append({
                    "title": title,
                    "link": link,
                    "severity": "MONITORING"
                })
    except Exception as e:
        items.append({"title": f"Feed temporarily unavailable ({e})", "link": "#", "severity": "MONITORING"})
    return items

def fetch_weather():
    weather = {
        "location": "Midway, GA",
        "temp": "--",
        "short": "Unavailable",
        "wind": "--",
        "alerts": []
    }
    try:
        pts = fetch_url(NWS_POINTS_URL, as_json=True)
        forecast_url = pts["properties"]["forecast"]
        fc = fetch_url(forecast_url, as_json=True)
        periods = fc["properties"]["periods"]
        if periods:
            today = periods[0]
            weather["temp"] = f"{today['temperature']}°{today['temperatureUnit']}"
            weather["short"] = today["shortForecast"]
            weather["wind"] = f"{today['windSpeed']} {today['windDirection']}"
            weather["detail"] = today["detailedForecast"]
    except Exception:
        pass

    try:
        alerts = fetch_url(NWS_ALERTS_URL, as_json=True)
        for feat in alerts.get("features", [])[:3]:
            props = feat.get("properties", {})
            weather["alerts"].append({
                "event": props.get("event", "Weather Alert"),
                "severity": props.get("severity", "Moderate"),
                "headline": props.get("headline", "")
            })
    except Exception:
        pass
    return weather

def main():
    world = fetch_rss(RSS_FEEDS["world"], limit=3)
    us = fetch_rss(RSS_FEEDS["us"], limit=3)

    local = []
    for url in RSS_FEEDS["local"]:
        local.extend(fetch_rss(url, limit=2))

    weather = fetch_weather()

    critical = sum(1 for a in weather["alerts"] if a["severity"] in ("Extreme", "Severe"))
    elevated = len(weather["alerts"]) - critical
    monitoring = len(world) + len(us) + len(local)

    sitrep = {
        "updated_utc": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
        "posture": {
            "critical": critical,
            "active_crisis": 0,
            "elevated": elevated,
            "monitoring": monitoring
        },
        "world": world,
        "us": us,
        "local": local,
        "weather": weather
    }

    with open("sitrep.json", "w", encoding="utf-8") as f:
        json.dump(sitrep, f, indent=2)

if __name__ == "__main__":
    main()
