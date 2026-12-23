"""One name per country, whatever the report of the day called it."""

from __future__ import annotations

from functools import cache
from importlib import resources

# Old name -> (current country, province). A province of None keeps the original one.
ALIASES: dict[str, tuple[str, str | None]] = {
    "Mainland China": ("China", None),
    "Hong Kong": ("China", "Hong Kong"),
    "Hong Kong SAR": ("China", "Hong Kong"),
    "Macau": ("China", "Macau"),
    "Macao SAR": ("China", "Macau"),
    "Taiwan": ("Taiwan*", None),
    "Taipei and environs": ("Taiwan*", None),
    "South Korea": ("Korea, South", None),
    "Republic of Korea": ("Korea, South", None),
    "Others": ("Diamond Princess", ""),
    "Cruise Ship": ("Diamond Princess", ""),
    "Czech Republic": ("Czechia", None),
    "Iran (Islamic Republic of)": ("Iran", None),
    "Russian Federation": ("Russia", None),
    "Viet Nam": ("Vietnam", None),
    "Republic of Moldova": ("Moldova", None),
    "Republic of Ireland": ("Ireland", None),
    "Republic of the Congo": ("Congo (Brazzaville)", None),
    "The Gambia": ("Gambia", None),
    "Gambia, The": ("Gambia", None),
    "The Bahamas": ("Bahamas", None),
    "Bahamas, The": ("Bahamas", None),
    "Vatican City": ("Holy See", None),
    "East Timor": ("Timor-Leste", None),
    "Ivory Coast": ("Cote d'Ivoire", None),
    "Cape Verde": ("Cabo Verde", None),
    "occupied Palestinian territory": ("West Bank and Gaza", None),
    "Palestine": ("West Bank and Gaza", None),
    "North Ireland": ("United Kingdom", "Northern Ireland"),
    "Puerto Rico": ("US", "Puerto Rico"),
    "Guam": ("US", "Guam"),
}
# Territories that were listed as countries before becoming provinces.
_PROVINCE = {"St. Martin": "St Martin", "Saint Martin": "St Martin"}
for _parent, _places in {
    "France": ["Martinique", "French Guiana", "Reunion", "Guadeloupe", "Mayotte",
               "Saint Barthelemy", "St. Martin", "Saint Martin"],
    "United Kingdom": ["Jersey", "Guernsey", "Gibraltar", "Cayman Islands", "Channel Islands"],
    "Denmark": ["Faroe Islands", "Greenland"],
    "Netherlands": ["Aruba", "Curacao"],
}.items():  # fmt: skip
    for _place in _places:
        ALIASES[_place] = (_parent, _PROVINCE.get(_place, _place))


@cache
def known() -> frozenset[str]:
    text = (resources.files("rafid") / "reference" / "countries.txt").read_text("utf-8")
    return frozenset(line for line in text.splitlines() if line and not line.startswith("#"))


def alias_rows() -> list[tuple[str, str, str | None]]:
    return [(old, new, province) for old, (new, province) in sorted(ALIASES.items())]
