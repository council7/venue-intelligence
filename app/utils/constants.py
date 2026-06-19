"""Shared constants for the Urban Rose dashboard."""

EVENT_TYPES = {
    "DJ Night": "dj",
    "Live Music": "live_music",
    "Trivia Night": "trivia",
    "Comedy Night": "comedy",
    "Wine / Spirits Tasting": "tasting",
    "Open Mic": "open_mic",
    "Other": "other",
}

TYPE_DISPLAY = {
    "dj": "DJ Night",
    "live_music": "Live Music",
    "trivia": "Trivia Night",
    "comedy": "Comedy Night",
    "tasting": "Wine / Spirits Tasting",
    "open_mic": "Open Mic",
    "other": "Other",
}

DAY_ORDER = [
    "Monday", "Tuesday", "Wednesday", "Thursday",
    "Friday", "Saturday", "Sunday",
]

DATE_RANGE_OPTIONS = {
    "7d": 7,
    "30d": 30,
    "90d": 90,
    "All": None,
}

ROSE = {
    "bg": "#0f0b12",
    "surface": "#1c1524",
    "primary": "#c96b7e",
    "deep": "#7d3a54",
    "heading": "#e8c0ca",
    "text": "#ede0e5",
    "muted": "#8a6e78",
    "positive": "#7ec99a",
    "negative": "#c97a7a",
    "warning": "#e8b86d",
}
