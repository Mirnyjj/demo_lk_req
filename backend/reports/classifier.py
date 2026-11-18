import re

VERSION = "ru-1.1.0"

HEATING = re.compile(
    r"\b(?:отоплени[еяюим]|радиатор\w*|батаре[яеию]\w*|теплоснабжени\w*)\b"
)
HOT_WATER = re.compile(
    r"\b(?:гвс|горяч\w*\s+(?:вод\w*|кран\w*)|горяч\w*\s+водоснабжени\w*)\b"
)
NORMAL_HEATING = re.compile(
    r"\b(?:батаре[яеию]\w*|радиатор\w*)\s+(?:уже\s+)?"
    r"(?:не\s+холодн\w*|нормальн\w*|горяч\w*|тепл\w*)\b"
    r"|\b(?:отоплени\w*\s+(?:работа\w*|есть)|нет\s+проблем\w*\s+с\s+отоплени\w*)\b"
)
NORMAL_WATER = re.compile(
    r"\bгоряч\w*\s+вод\w*\s+(?:есть|нормальн\w*|не\s+холодн\w*)\b"
    r"|\b(?:есть\s+горяч\w*\s+вод\w*|нет\s+проблем\w*\s+с\s+горяч\w*\s+вод\w*)\b"
)


def classify(description):
    normalized = " ".join(re.findall(r"\w+", description.casefold().replace("ё", "е")))
    heating = bool(HEATING.search(NORMAL_HEATING.sub(" ", normalized)))
    water = bool(HOT_WATER.search(NORMAL_WATER.sub(" ", normalized)))
    if heating == water:
        return None
    return "HEATING" if heating else "HOT_WATER"


def classify_report(report):
    if report.classification_source == "MANUAL" or not report.description:
        return report.service, report.symptom, report.classifier_version
    suggested = classify(report.description)
    return (
        report.explicit_service or suggested,
        f"HELP_{suggested}" if suggested else "UNKNOWN",
        VERSION,
    )
