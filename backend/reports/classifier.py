import re

VERSION = "ru-1.2.0"

HEATING = re.compile(
    r"\b(?:отоплени[еяюим]|радиатор\w*|батаре[яеию]\w*|теплоснабжени\w*)\b"
)
HOT_WATER = re.compile(
    r"\b(?:гвс|горяч\w*\s+(?:вод\w*|кран\w*)|горяч\w*\s+водоснабжени\w*)\b"
)
POWER = re.compile(
    r"\b(?:электричеств\w*|электроснабжени\w*|электроэнерги\w*|"
    r"(?:нет|пропал\w*|отключ\w*)\s+свет\w*)\b"
)
COLD_WATER = re.compile(r"\b(?:хвс|холодн\w*\s+(?:вод\w*|водоснабжени\w*))\b")
BOTH_WATER = re.compile(
    r"\b(?:горяч\w*\s+и\s+холодн\w*|холодн\w*\s+и\s+горяч\w*)\s+вод\w*\b"
)
WASTEWATER = re.compile(r"\b(?:канализац\w*|водоотведени\w*|сточн\w*\s+вод\w*)\b")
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
    if BOTH_WATER.search(normalized):
        return None
    detected = [
        service
        for service, pattern, text in (
            ("HEATING", HEATING, NORMAL_HEATING.sub(" ", normalized)),
            ("HOT_WATER", HOT_WATER, NORMAL_WATER.sub(" ", normalized)),
            ("POWER", POWER, normalized),
            ("COLD_WATER", COLD_WATER, normalized),
            ("WASTEWATER", WASTEWATER, normalized),
        )
        if pattern.search(text)
    ]
    return detected[0] if len(detected) == 1 else None


def classify_report(report):
    if report.classification_source == "MANUAL" or not report.description:
        return report.service, report.symptom, report.classifier_version
    suggested = classify(report.description)
    return (
        report.explicit_service or suggested,
        f"HELP_{suggested}" if suggested else "UNKNOWN",
        VERSION,
    )
