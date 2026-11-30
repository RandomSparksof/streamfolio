from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse

from .models import User, WatchHistory


class HistoryImportTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user("importer", "importer@example.test")
        self.other = User.objects.create_user("otherimporter", "otherimporter@example.test")
        self.url = reverse("streaming-services")

    def preview(self, body, provider="netflix"):
        return self.client.post(self.url, {
            "provider": provider,
            "history_file": SimpleUploadedFile("history.csv", body, "text/csv"),
        })

    def test_import_is_private_previewed_and_deduplicated(self):
        self.assertEqual(self.client.get(self.url).status_code, 302)
        self.client.force_login(self.user)
        content = b'\xef\xbb\xbfTitle,Date\r\n"Show, Episode 1",11/02/26\r\n"Show, Episode 1",11/02/2026\r\nInvalid,no\r\n'
        preview = self.preview(content)
        self.assertContains(preview, "1 new · 1 duplicates · 1 invalid rows")
        self.assertFalse(WatchHistory.objects.exists())
        key = preview.context["preview_id"]
        self.assertRedirects(
            self.client.post(self.url, {"action": "confirm", "preview_id": key}),
            reverse("history"),
        )
        entry = WatchHistory.objects.get()
        self.assertEqual((entry.user, entry.title, entry.service_name), (self.user, "Show, Episode 1", "Netflix"))
        entry.notes = "Keep this"
        entry.save()
        replay = self.preview(content)
        self.assertContains(replay, "0 new · 2 duplicates")
        self.client.post(self.url, {"action": "confirm", "preview_id": replay.context["preview_id"]})
        self.assertEqual(WatchHistory.objects.count(), 1)
        entry.refresh_from_db()
        self.assertEqual(entry.notes, "Keep this")
        self.client.force_login(self.other)
        self.assertNotContains(self.client.get(reverse("history")), "Show, Episode 1")

    def test_manual_provider_cancel_and_replaced_preview(self):
        self.client.force_login(self.user)
        self.assertContains(self.preview(b"Password,OTP\nsecret,123"), "needs one Title column")
        older = self.preview(b"Title,Date\nExample Show,2026-11-02\n", "prime-video")
        newer = self.preview(b"Title,Date\nAnother Show,2026-11-02\n", "disney-plus")
        self.assertContains(self.client.post(self.url, {
            "action": "confirm", "preview_id": older.context["preview_id"],
        }), "preview expired or was replaced")
        self.assertRedirects(self.client.post(self.url, {
            "action": "cancel", "preview_id": newer.context["preview_id"],
        }), self.url)
        self.assertFalse(WatchHistory.objects.exists())

    def test_paste_visible_history_with_no_file(self):
        self.client.force_login(self.user)
        text = "Viewing activity\n11/2/26\tNetflix Episode\nTuesday, November 3, 2026\nSecond Show\nThird Show"
        preview = self.client.post(self.url, {"provider": "netflix", "history_text": text})
        self.assertContains(preview, "3 new")
        self.assertContains(preview, "2026-11-03")
        self.assertFalse(WatchHistory.objects.exists())
        self.assertRedirects(self.client.post(self.url, {
            "action": "confirm", "preview_id": preview.context["preview_id"],
        }), reverse("history"))
        self.assertEqual(WatchHistory.objects.filter(user=self.user, service_name="Netflix").count(), 3)

    def test_paste_undated_page_does_not_create_history(self):
        self.client.force_login(self.user)
        response = self.client.post(self.url, {
            "provider": "disney-plus", "history_text": "Continue watching\nUndated Show",
        })
        self.assertContains(response, "No dated titles found")
        self.assertFalse(WatchHistory.objects.exists())
