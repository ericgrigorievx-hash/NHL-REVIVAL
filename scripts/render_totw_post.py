"""Channel post pictures for a Team of the Week: one per league, six cards each.

    python scripts/render_totw_post.py --week 02 --dates "5–11 октября" --out <dir>

Takes the TOTW cards whose id ends with _W<week> from data/catalog.json and their level 0
images from data/season_cards. Writes totw_<week>_khl.jpg and totw_<week>_nhl.jpg (not committed).
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

from hockey_bot.bot.rendering import INK, SECONDARY, asset_name, eyebrow, label
from hockey_bot.game import economy
from hockey_bot.paths import project_root

GOLD, GOLD_SOFT = "#f3c95d", "#9a6e16"
W, H = 1080, 1350
CARD_W, CARD_H, GAP = 300, 420, 30
ORDER = {"LW": 0, "C": 1, "RW": 2, "D": 3, "LD": 3, "RD": 3, "G": 5}


def _background() -> Image.Image:
    img = Image.new("RGB", (W, H), "#090d14")
    d = ImageDraw.Draw(img)
    top, bottom = (32, 39, 52), (9, 13, 20)
    for y in range(H):
        k = y / (H - 1)
        d.line((0, y, W, y), fill=tuple(round(top[i] + (bottom[i] - top[i]) * k) for i in range(3)))
    glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(glow).ellipse((140, 260, 940, 1060), fill=(243, 201, 93, 46))
    glow = glow.filter(ImageFilter.GaussianBlur(160))
    out = img.convert("RGBA")
    out.alpha_composite(glow)
    # thin gold rays from the top right corner, like on the cards; only over the header
    rays = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(rays)
    for i in range(7):
        d.line((W, 0, 380 + i * 95, H), fill=(243, 201, 93, 40), width=2)
    rays.putalpha(rays.getchannel("A").crop((0, 0, W, 262)).resize((W, 262)).crop((0, 0, W, H)))
    out.alpha_composite(rays)
    return out


def _card(template_id: str) -> Image.Image:
    path = project_root() / "data" / "season_cards" / asset_name(template_id, 0)
    with Image.open(path) as src:
        card = src.convert("RGBA").resize((CARD_W, CARD_H), Image.LANCZOS)
    mask = Image.new("L", card.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, CARD_W - 1, CARD_H - 1), 14, fill=255)
    card.putalpha(mask)
    return card


def render(league: str, cards: list[dict], week: str, dates: str) -> Image.Image:
    img = _background()
    draw = ImageDraw.Draw(img)
    eyebrow(draw, (60, 74), f"FACEOFF · Team of the Week · Week {week}", GOLD)
    label(
        draw,
        (60, 112),
        f"Команда недели · {'КХЛ' if league == 'KHL' else 'НХЛ'}",
        64,
        INK,
        weight="bold",
    )
    label(draw, (60, 196), f"Лучшие игроки {dates} — уже в боте", 30, SECONDARY)
    draw.line((60, 262, W - 60, 262), fill=GOLD_SOFT, width=2)
    x0 = (W - 3 * CARD_W - 2 * GAP) // 2
    for i, c in enumerate(sorted(cards, key=lambda c: (ORDER.get(c["position"], 4), c["id"]))):
        x = x0 + (i % 3) * (CARD_W + GAP)
        y = 300 + (i // 3) * (CARD_H + 40)
        shadow = Image.new("RGBA", img.size, (0, 0, 0, 0))
        ImageDraw.Draw(shadow).rounded_rectangle(
            (x + 6, y + 14, x + CARD_W + 6, y + CARD_H + 14), 16, fill=(0, 0, 0, 150)
        )
        img.alpha_composite(shadow.filter(ImageFilter.GaussianBlur(12)))
        img.alpha_composite(_card(c["id"]), (x, y))
    draw = ImageDraw.Draw(img)
    foot = 300 + 2 * (CARD_H + 40) + 6
    label(draw, (W // 2, foot + 24), "@nhlplay_bot", 34, GOLD, weight="bold", anchor="mm")
    label(
        draw,
        (W // 2, foot + 70),
        "Карты TOTW — в наградах, паках и за топ недели",
        26,
        SECONDARY,
        anchor="mm",
    )
    return img.convert("RGB")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--week", required=True)
    parser.add_argument("--dates", required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    catalog = json.loads((project_root() / "data/catalog.json").read_text(encoding="utf-8"))
    week_cards = [
        c
        for c in catalog["cards"]
        if c["collection"] == "totw"
        and c["id"].endswith(f"_W{args.week}")
        and c["id"] not in economy.RETIRED_TEMPLATES
    ]
    args.out.mkdir(parents=True, exist_ok=True)
    for league in ("KHL", "NHL"):
        cards = [c for c in week_cards if c["league"] == league]
        if len(cards) != 6:
            raise SystemExit(f"{league}: {len(cards)} cards for week {args.week}, expected 6")
        path = args.out / f"totw_{args.week}_{league.lower()}.jpg"
        render(league, cards, args.week, args.dates).save(path, "JPEG", quality=92)
        print(path)


if __name__ == "__main__":
    main()
