"""The exclusive LIVE card of a promo code: add it to data/catalog.json and draw its six forms.

    python scripts/build_live_exclusive.py [--catalog-only]

Nikita Kucherov (Tampa Bay, 86), collection «live» (so his level is his real form, untradable,
never upgraded) at base OVR 76, above the usual LIVE cards (72–75). He is in economy.LIVE_CARDS
for the form and in economy.LIVE_EXCLUSIVE, so no pack, choice, «LIVE-карта дня» or album page
holds him: only the promo code economy.PROMO_CODES «LIVE86» gives him. Stats follow his Default
card raised by the OVR difference. Image: Card Studio «Live Red · Scoreboard» (live8, like the
other LIVE cards) with the fire of the exclusives, one picture per form level 0..5, through
scripts/render_staff_cards.cjs into data/season_cards/. Photo: the NHL headshot.
"""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from build_season_cards import import_png  # noqa: E402

KEYS = ("SKT", "SHT", "PAS", "HND", "DEF", "PHY")
SOURCE, OVR, KEY = "default:NHL_TAMPA_BAY_86_KUCHEROV", 76, "KUCHEROV"
CARD_ID = "live:NHL_TAMPA_BAY_86_KUCHEROV"


def entry(catalog: dict) -> dict:
    src = next(c for c in catalog["cards"] if c["id"] == SOURCE)
    diff = OVR - src["base_ovr"]
    return {
        "id": CARD_ID,
        "collection": "live",
        "league": "NHL",
        "club": src["club"],
        "club_ru": src["club_ru"],
        "first_name": src["first_name"],
        "last_name": src["last_name"],
        "number": src["number"],
        "position": src["position"],
        "base_ovr": OVR,
        "stats": {k: min(99, src["stats"][k] + diff) for k in KEYS},
        "has_photo": True,
        "photo_key": KEY,
        "accent": src["accent"],
        "images": {"archive": "season_cards", "files": []},
    }


def main() -> None:
    path = ROOT / "data/catalog.json"
    catalog = json.loads(path.read_text("utf-8"))
    card = entry(catalog)
    catalog["cards"] = [c for c in catalog["cards"] if c["id"] != CARD_ID] + [card]
    path.write_text(json.dumps(catalog, ensure_ascii=False, indent=2) + "\n", "utf-8")
    print("catalog: the exclusive LIVE card")
    if "--catalog-only" in sys.argv:
        return
    job = {
        "id": CARD_ID,
        "collection": "live8",
        "firstName": card["first_name"],
        "lastName": card["last_name"],
        "league": "NHL",
        "position": card["position"],
        "number": card["number"],
        "club": card["club"],
        "ovr": OVR,
        "stats": [card["stats"][k] for k in KEYS],
        "role": "Форма · последние 5 матчей",  # the ticker, as on the other LIVE cards
        "accent": card["accent"],
        "photo": str(ROOT / "data/special_photos" / f"{KEY}.png"),
        "exclusive": True,  # the fire of the exclusives: only from the promo code
    }
    with tempfile.TemporaryDirectory() as tmp:
        jobs_file = Path(tmp) / "jobs.json"
        jobs_file.write_text(json.dumps([job]), "utf-8")
        out = Path(tmp) / "png"
        subprocess.run(
            ["node", str(ROOT / "scripts/render_staff_cards.cjs"), str(jobs_file), str(out)],
            check=True,
        )
        import_png(out)


if __name__ == "__main__":
    main()
