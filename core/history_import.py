import csv
from datetime import date, datetime, timedelta, timezone
from hashlib import sha256
from io import StringIO

from django.core.files.base import ContentFile
from django.db import transaction

from .models import WatchHistory

MAX_FILE_BYTES = 2 * 1024 * 1024
MAX_ROWS = 5000

PROVIDERS = {
    "netflix": ("Netflix", "https://www.netflix.com/viewingactivity"),
    "prime-video": ("Prime Video", "https://www.primevideo.com/settings/watch-history"),
    "disney-plus": ("Disney+", "https://help.disneyplus.com/"),
    "hulu": ("Hulu", "https://help.hulu.com/"),
    "max": ("Max", "https://help.max.com/"),
    "apple-tv": ("Apple TV", "https://privacy.apple.com/"),
    "peacock": ("Peacock", "https://www.peacocktv.com/help"),
    "paramount-plus": ("Paramount+", "https://support.paramountplus.com/"),
    "youtube": ("YouTube", "https://myactivity.google.com/product/youtube"),
}


def review_history(upload, provider, today):
    if upload.size > MAX_FILE_BYTES:
        raise ValueError("Choose a CSV file under 2 MB.")
    try:
        source = upload.read().decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise ValueError("Save the CSV as UTF-8 and try again.") from exc
    if "\x00" in source:
        raise ValueError("Choose a plain CSV with Title and Date columns.")
    reader = csv.reader(StringIO(source, newline=""), strict=True)
    rows = {}
    rejected = 0
    duplicates = 0
    try:
        header = [value.strip().casefold() for value in next(reader, [])]
        if header.count("title") != 1 or header.count("date") != 1:
            raise ValueError("The CSV needs one Title column and one Date column.")
        title_index, date_index = header.index("title"), header.index("date")
        for number, record in enumerate(reader, 1):
            if number > MAX_ROWS:
                raise ValueError("Import up to 5,000 rows at a time. Split larger files into batches.")
            if not record:
                continue
            try:
                title = record[title_index].strip()
                raw_date = record[date_index].strip()
                if provider == "netflix" and "/" in raw_date:
                    year = raw_date.rsplit("/", 1)[-1]
                    date_format = "%m/%d/%y" if len(year) == 2 else "%m/%d/%Y"
                    watched = datetime.strptime(raw_date, date_format).date()
                else:
                    watched = date.fromisoformat(raw_date)
                if not title or len(title) > 255 or not date(1900, 1, 1) <= watched <= today + timedelta(days=1):
                    raise ValueError
            except (IndexError, ValueError):
                rejected += 1
                continue
            key = sha256(f"{provider}\n{watched.isoformat()}\n{' '.join(title.casefold().split())}".encode()).hexdigest()
            if key in rows:
                duplicates += 1
            else:
                rows[key] = (title, watched.isoformat())
    except csv.Error as exc:
        raise ValueError("This CSV could not be read. Check the file and try again.") from exc
    if not rows:
        raise ValueError("No valid viewing rows were found in the file.")
    return rows, rejected, duplicates


def _visible_date(text):
    text = text.strip()
    if "," in text and text.split(",", 1)[0] in (
        "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday",
    ):
        text = text.split(",", 1)[1].strip()
    for pattern in ("%Y-%m-%d", "%m/%d/%Y", "%m/%d/%y", "%B %d, %Y", "%b %d, %Y"):
        try:
            return datetime.strptime(text, pattern).date()
        except ValueError:
            continue
    return None


def review_pasted_history(text, provider, today):
    if len(text) > 100_000 or "\x00" in text:
        raise ValueError("Paste up to 100,000 characters of viewing history at a time.")
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    if len(lines) > MAX_ROWS:
        raise ValueError("Paste up to 5,000 lines at a time.")
    buffer = StringIO(newline="")
    writer = csv.writer(buffer)
    writer.writerow(("Title", "Date"))
    date_heading = None
    ignored = 0
    for line in lines:
        columns = [column.strip() for column in line.split("\t") if column.strip()]
        parsed = [(index, _visible_date(value)) for index, value in enumerate(columns)]
        dates = [(index, value) for index, value in parsed if value]
        if len(columns) == 1 and dates:
            date_heading = dates[0][1]
        elif len(dates) == 1 and len(columns) >= 2:
            index, watched = dates[0]
            title_columns = [value for offset, value in enumerate(columns) if offset != index]
            writer.writerow((title_columns[0], watched.isoformat()))
            ignored += len(title_columns) - 1
        elif len(columns) == 1 and date_heading:
            writer.writerow((columns[0], date_heading.isoformat()))
        else:
            ignored += 1
    if buffer.getvalue() == "Title,Date\r\n":
        raise ValueError("No dated titles found. Copy a title and date together, or place titles under a date heading.")
    rows, rejected, duplicates = review_history(ContentFile(buffer.getvalue().encode()), provider, today)
    return rows, rejected + ignored, duplicates


def import_history(user, provider, rows):
    items = []
    for key, (title, watched) in rows.items():
        items.append(WatchHistory(
            user=user, imported_key=key, title=title,
            watched_at=datetime.combine(date.fromisoformat(watched), datetime.min.time(), timezone.utc),
            service_name=PROVIDERS[provider][0], status="watched",
        ))
    with transaction.atomic():
        WatchHistory.objects.bulk_create(
            items, update_conflicts=True, update_fields=["imported_key"], unique_fields=["user", "imported_key"],
            batch_size=300,
        )
