"""Local demo catalog. Service labels illustrate ranking and are not availability claims."""

MODES = {
    "exact": ("Exact match", "No deviation from listed preferences"),
    "slight": ("Slight exploration", "Slight deviation with commonly accessible and highly rated content"),
    "broad": ("Broad exploration", "Broader recommendations that might require exploring new genres or subscriptions"),
}

CATALOG = [
    ("Signal at Dawn", "Sci-fi", "Series", 9, "Sample Plus", "violet"),
    ("Paper Satellites", "Sci-fi", "Movie", 8, "Sample Cinema", "blue"),
    ("The Borrowed Weekend", "Comedy", "Movie", 9, "Sample Plus", "pink"),
    ("West of Here", "Drama", "Series", 9, "Sample Plus", "teal"),
    ("Little Atlas", "Documentary", "Movie", 8, "Sample Cinema", "amber"),
    ("A Door in the Rain", "Mystery", "Series", 9, "Sample Select", "blue"),
    ("The Orchard After Dark", "Horror", "Movie", 8, "Sample Select", "violet"),
    ("Below the Break", "Action", "Movie", 9, "Sample Select", "teal"),
    ("Beneath the Cloudline", "Animation", "Movie", 8, "Sample Plus", "amber"),
]


def recommendations(mode, preferred, saved_titles):
    for title, genre, kind, rating, sample_service, palette in CATALOG:
        if title.casefold() in saved_titles:
            continue
        match = genre.casefold() in preferred
        if mode == "exact" and match:
            reason = f"Matches your {genre} preference."
        elif mode == "slight" and preferred and not match and rating >= 8 and sample_service == "Sample Plus":
            reason = f"Highly rated in the sample catalog and introduces {genre}."
        elif mode == "broad" and preferred and not match and sample_service != "Sample Plus":
            reason = f"Explore {genre} and a different sample service."
        else:
            continue
        yield {"title": title, "genre": genre, "kind": kind, "palette": palette, "reason": reason}
