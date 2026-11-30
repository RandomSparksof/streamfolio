from unittest.mock import patch

import requests
from django.core.cache import cache
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from .models import User, WatchHistory


def sample_episode(name, platform, country=None, time="20:00"):
    return {
        "name": "Episode title", "season": 1, "number": 2, "airtime": time,
        "airstamp": "2026-11-30T02:00:00+00:00",
        "_embedded": {"show": {
            "name": name, "webChannel": {
                "name": platform, "country": {"code": country} if country else None,
            },
        }},
    }


class ReleaseCalendarTests(TestCase):
    def setUp(self):
        cache.clear()
        self.addCleanup(cache.clear)
        self.url = reverse("release-calendar")
        self.user = User.objects.create_user(username="calendar-user", email="cal@example.test")

    def test_requires_sign_in(self):
        self.assertRedirects(self.client.get(self.url), f"/login/?next={self.url}")

    @patch("core.release_calendar.requests.get")
    def test_calendar_lists_platform_local_time_and_tracked_filter(self, get):
        self.client.force_login(self.user)
        get.return_value.json.return_value = [
            sample_episode("Global show", "Global platform", time=""),
            sample_episode("Local show", "US platform", "US"),
            sample_episode("Foreign show", "UK platform", "GB"),
        ]
        WatchHistory.objects.create(user=self.user, title="Local show", watched_at=timezone.now())
        response = self.client.get(self.url, {"tz": "America/Chicago"})
        self.assertContains(response, "US platform")
        self.assertContains(response, "Sun 8:00 PM CST")
        self.assertContains(response, "Time unconfirmed")
        self.assertNotContains(response, "Foreign show")
        response = self.client.get(self.url, {"tracked": "1", "platform": "US platform"})
        self.assertContains(response, "Local show")
        self.assertNotContains(response, "Global show")
        self.assertEqual(get.call_count, 1)

    @patch("core.release_calendar.requests.get", side_effect=requests.Timeout)
    def test_failed_feed_is_distinct_from_no_releases(self, get):
        self.client.force_login(self.user)
        response = self.client.get(self.url)
        self.assertContains(response, "schedule feed is temporarily unavailable")
        self.assertNotContains(response, "No streaming episodes")
