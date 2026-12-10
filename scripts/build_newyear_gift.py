"""One Midnight-themed New Year gift card, built from an existing player record."""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from build_season_cards import import_png  # noqa: E402

CARD_ID = "newyear:NHL_COLORADO_29_MACKINNON"
SOURCE_ID = "default:NHL_COLORADO_29_MACKINNON"
OVR = 80
STATS = ("SKT", "SHT", "PAS", "HND", "DEF", "PHY")


def main() -> None:
    catalog_path = ROOT / "data/catalog.json"
    catalog = json.loads(catalog_path.read_text(encoding="utf-8"))
    source = next(card for card in catalog["cards"] if card["id"] == SOURCE_ID)
    difference = OVR - source["base_ovr"]
    card = {
        key: source[key]
        for key in ("league", "club", "club_ru", "first_name", "last_name", "number", "position")
    }
    card.update(
        id=CARD_ID,
        collection="newyear",
        base_ovr=OVR,
        stats={key: max(40, min(99, source["stats"][key] + difference)) for key in STATS},
        has_photo=True,
        photo_key="MACKINNON",
        accent="#ffd166",
        images={"archive": "season_cards", "files": []},
    )
    catalog["cards"] = [c for c in catalog["cards"] if c["id"] != CARD_ID] + [card]
    catalog_path.write_text(
        json.dumps(catalog, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    if "--catalog-only" in sys.argv:
        return
    job = dict(
        id=CARD_ID,
        collection="ny3",
        firstName=card["first_name"],
        lastName=card["last_name"],
        league=card["league"],
        position=card["position"],
        number=card["number"],
        club=card["club"].replace("_", " "),
        ovr=OVR,
        stats=[card["stats"][key] for key in STATS],
        accent="#ffd166",
        photo=str(ROOT / "data/special_photos/MACKINNON.png"),
    )
    with tempfile.TemporaryDirectory() as tmp:
        jobs = Path(tmp) / "jobs.json"
        jobs.write_text(json.dumps([job]), encoding="utf-8")
        out = Path(tmp) / "png"
        subprocess.run(
            ["node", str(ROOT / "scripts/render_staff_cards.cjs"), str(jobs), str(out)], check=True
        )
        import_png(out)


if __name__ == "__main__":
    main()
