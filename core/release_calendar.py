from datetime import datetime
from zoneinfo import ZoneInfo

import requests
from django.core.cache import cache
from django.utils.dateparse import parse_datetime

TIME_ZONES = {
    "America/New_York": "Eastern",
    "America/Chicago": "Central",
    "America/Denver": "Mountain",
    "America/Los_Angeles": "Pacific",
    "Europe/London": "United Kingdom",
    "UTC": "UTC",
}
REGIONS = {"US": "United States", "CA": "Canada", "GB": "United Kingdom"}
SCHEDULE_URL = "https://api.tvmaze.com/schedule/web"


def streaming_releases(day, region, zone):
    key = f"tvmaze-web-v1:{day}"
    episodes = cache.get(key)
    if episodes is None:
        try:
            response = requests.get(
                SCHEDULE_URL, params={"date": day.isoformat()},
                headers={"User-Agent": "StreamFolio Release Calendar"}, timeout=(2, 5),
            )
            response.raise_for_status()
            episodes = response.json()
        except (requests.RequestException, ValueError):
            return None
        if not isinstance(episodes, list):
            return None
        cache.set(key, episodes, 900)

    releases = []
    for episode in episodes:
        show = (episode.get("_embedded") or {}).get("show") or {}
        channel = show.get("webChannel") or {}
        country = (channel.get("country") or {}).get("code")
        if not channel.get("name") or not show.get("name") or (country and country != region):
            continue
        local_time = None
        if episode.get("airtime") and episode.get("airstamp"):
            try:
                stamp = parse_datetime(episode["airstamp"])
            except ValueError:
                stamp = None
            if stamp and stamp.tzinfo:
                local_time = stamp.astimezone(ZoneInfo(zone))
        releases.append({
            "show": show["name"], "episode": episode.get("name"),
            "season": episode.get("season"), "number": episode.get("number"),
            "platform": channel["name"], "global_release": not country, "time": local_time,
        })
    releases.sort(key=lambda item: (
        item["time"] is None,
        item["time"].isoformat() if isinstance(item["time"], datetime) else "",
        item["show"].casefold(),
        item["number"] or 0,
    ))
    return releases
