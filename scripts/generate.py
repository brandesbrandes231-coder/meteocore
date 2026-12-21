#!/usr/bin/env python3
"""Generate Anemos Outlook posters from the established forecast CSV."""
from __future__ import annotations
import argparse, csv, os, re
from datetime import datetime
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
ASSET = ROOT / "assets" / "templates"
OUT = ROOT / "docs" / "output"
W, H = 1080, 1920
TIMES = ["10:00", "13:00", "16:00", "19:00", "22:00"]
CATEGORIES = [
    ("%cerah", "Cerah", "day"),
    ("%cerah_berawan", "Cerah Berawan", "day"),
    ("%berawan", "Berawan", "day"),
    ("%hujan_ringan", "Hujan Ringan", "day"),
    ("%hujan_sedang", "Hujan Sedang", "day"),
    ("%hujan_lebat", "Hujan Lebat", "day"),
    ("%hujan_petir", "Hujan Petir", "day"),
]
# Source icon crops from the supplied Anemos visual-stock guide (page 17).
# Coordinates are based on the original 1080x1920 PNG.
ICON_CROPS = {
    "Berawan": (0, 0, 181, 219),
    "Cerah": (0, 226, 181, 390),
    "Berawan (malam)": (0, 1258, 181, 1423),
    "Hujan Ringan": (0, 568, 181, 734),
    "Hujan Sedang": (0, 741, 181, 907),
    "Hujan Lebat": (0, 914, 181, 1080),
    "Hujan Petir": (0, 1086, 181, 1250),
    "Cerah (malam)": (0, 1431, 181, 1596),
}
# Poster row geometry (1080x1920 master export).
ROWS = [(642, 834), (854, 1044), (1066, 1256), (1278, 1468), (1490, 1680)]
NAVY = (48, 42, 112)
ORANGE = (255, 91, 64)
BLACK = (0, 0, 0)
WHITE = (255, 255, 255)
BG = (244, 244, 244)

def font(size, bold=False):
    candidates = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "C:/Windows/Fonts/arialbd.ttf" if bold else "C:/Windows/Fonts/arial.ttf",
    ]
    for p in candidates:
        if os.path.exists(p):
            return ImageFont.truetype(p, size)
    return ImageFont.load_default()

def fmt_num(v, digits=0):
    try:
        return f"{float(v):.{digits}f}".replace(".", ",")
    except (TypeError, ValueError):
        return str(v or "—")

def fmt_pct(v):
    try:
        return f"{round(float(v))}%"
    except (TypeError, ValueError):
        return "—"

def clean_category(s):
    s = (s or "").strip().lower()
    aliases = {
        "cerah berawan (siang)": "Cerah Berawan",
        "cerah berawan": "Cerah Berawan",
        "berawan (siang)": "Berawan",
        "berawan": "Berawan",
        "cerah (siang)": "Cerah",
        "cerah": "Cerah",
        "hujan ringan": "Hujan Ringan",
        "hujan sedang": "Hujan Sedang",
        "hujan lebat": "Hujan Lebat",
        "hujan petir": "Hujan Petir",
        "berawan (malam)": "Berawan (malam)",
        "cerah (malam)": "Cerah (malam)",
    }
    return aliases.get(s, (s.title() if s else "Berawan"))

def category_color(cat):
    return {
        "Cerah": ((255, 203, 62), (255, 238, 153)),
        "Cerah Berawan": ((91, 196, 232), (157, 220, 242)),
        "Berawan": ((98, 194, 229), (151, 215, 237)),
        "Berawan (malam)": ((151, 94, 255), (196, 185, 220)),
        "Cerah (malam)": ((83, 59, 161), (151, 132, 194)),
        "Hujan Ringan": ((0, 95, 205), (83, 177, 224)),
        "Hujan Sedang": ((0, 70, 151), (109, 151, 197)),
        "Hujan Lebat": ((0, 55, 119), (63, 99, 137)),
        "Hujan Petir": ((0, 44, 94), (63, 99, 137)),
    }.get(cat, ((0, 95, 205), (83, 177, 224)))

def probability_lines(row, dominant):
    values = []
    for col, label, _ in CATEGORIES:
        raw = row.get(col, "")
        try:
            val = float(raw)
        except (TypeError, ValueError):
            continue
        if val > 0.4:
            values.append((val, label))
    values.sort(reverse=True)
    # Keep dominant category first, then the next strongest categories.
    dom = next((x for x in values if x[1].lower() == dominant.lower()), None)
    if dom:
        values.remove(dom)
        values.insert(0, dom)
    elif values:
        dominant = values[0][1]
    return dominant, values[:4]

def draw_text_fit(draw, xy, text, max_width, start_size, bold=False, fill=BLACK):
    size = start_size
    while size > 17:
        f = font(size, bold)
        if draw.textbbox((0, 0), text, font=f)[2] <= max_width:
            break
        size -= 1
    draw.text(xy, text, font=font(size, bold), fill=fill)

def render(row, location, date_iso, template_path, output_path):
    im = Image.open(template_path).convert("RGB")
    d = ImageDraw.Draw(im)
    # Header title/date. Keep the original logo, droplet pattern and partner marks.
    d.rectangle((72, 292, 1010, 475), fill=BG)
    city = location.replace("_", " ").title()
    draw_text_fit(d, (88, 350), city, 900, 78, True, NAVY)
    dt = datetime.strptime(date_iso, "%Y-%m-%d")
    hari = ["Senin","Selasa","Rabu","Kamis","Jumat","Sabtu","Minggu"][dt.weekday()]
    bulan = ["Januari","Februari","Maret","April","Mei","Juni","Juli","Agustus","September","Oktober","November","Desember"][dt.month-1]
    d.text((89, 466), f"{hari}, {dt.day} {bulan} {dt.year}", font=font(42, True), fill=ORANGE)

    # Update the five data rows. Keep the grid, footer, logo and base layout untouched.
    for i, (y0, y1) in enumerate(ROWS):
        # This row data is already filtered and ordered by the caller.
        r = row[i]
        dominant = clean_category(r.get("dominant_category"))
        dominant, probs = probability_lines(r, dominant)
        c1, c2 = category_color(dominant)
        # Replace the weather tile using colors and the matching icon from the supplied guide.
        d.rectangle((125, y0+5, 340, y1-5), fill=c1)
        d.rectangle((340, y0+5, 795, y1-5), fill=c2)
        icon_key = dominant
        if icon_key not in ICON_CROPS:
            icon_key = "Berawan"
        guide = Image.open(ASSET / "17.png").convert("RGB")
        crop = guide.crop(ICON_CROPS[icon_key]).resize((150, 150), Image.Resampling.LANCZOS)
        im.paste(crop, (157, y0+20))
        d = ImageDraw.Draw(im)

        # Probability text area
        d.rectangle((355, y0+18, 790, y1-12), fill=c2)
        if probs:
            main = f"{fmt_pct(probs[0][0])} {probs[0][1]}"
            draw_text_fit(d, (365, y0+32), main, 410, 37, True, BLACK)
            for j, (val, label) in enumerate(probs[1:4], start=1):
                d.text((365, y0+32+j*42), f"{fmt_pct(val)} {label}", font=font(30), fill=BLACK)

        # Right-hand measurements; preserve the existing thermometer / RH / heat icons.
        d.rectangle((865, y0+6, 1072, y1-5), fill=BG)
        temp = f"{fmt_num(r.get('temp_mean'))}°C (± {fmt_num(r.get('temp_error'),1)})"
        rh = f"{fmt_num(r.get('rh_mean'))}% (± {fmt_num(r.get('rh_error'),1)})"
        hi = f"{fmt_num(r.get('heat_index_mean'))}°C (± {fmt_num(r.get('heat_index_error', r.get('heat_error')) ,1)})"
        d.text((868, y0+24), temp, font=font(25, True), fill=NAVY)
        d.text((868, y0+83), rh, font=font(25, True), fill=NAVY)
        d.text((868, y0+142), hi, font=font(25, True), fill=NAVY)
        status = r.get("status", "").strip()
        if not status:
            try:
                status = "Caution" if float(r.get("heat_index_mean", 0)) >= 26.7 else "Safe"
            except ValueError:
                status = "Safe"
        d.text((868, y0+171), status, font=font(23, True), fill=NAVY)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    im.save(output_path, quality=95)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--csv", default=str(ROOT / "data" / "forecast.csv"))
    ap.add_argument("--date", required=True, help="YYYY-MM-DD")
    ap.add_argument("--location", required=True, help="dago atau jatinangor")
    args = ap.parse_args()

    with open(args.csv, newline="", encoding="utf-8-sig") as f:
        all_rows = list(csv.DictReader(f))

    location = args.location.lower()

    # Filter lokasi dan tanggal terlebih dahulu.
    selected = [
        r for r in all_rows
        if r.get("target_date", "").strip() == args.date
        and r.get("location_slug", "").strip().lower() == location
    ]

    # Fallback jika slug tidak tersedia.
    if not selected:
        selected = [
            r for r in all_rows
            if r.get("target_date", "").strip() == args.date
            and re.sub(
                r"[^a-z0-9]+", "",
                r.get("location_name", "").lower()
            ) == re.sub(r"[^a-z0-9]+", "", location)
        ]

    # Ambil hanya lima jam yang digunakan pada poster.
    def tkey(r):
        return r.get("jam", "").strip().replace(".", ":")[:5]

    selected = [r for r in selected if tkey(r) in TIMES]
    selected.sort(key=lambda r: TIMES.index(tkey(r)))

    if len(selected) != 5:
        raise SystemExit(
            f"Butuh 5 data untuk {location} {args.date}; "
            f"ditemukan {len(selected)}."
        )

    template = ASSET / (
        "143.png"
        if location in ("dago", "bandung", "kota_bandung")
        else "144.png"
    )

    out = OUT / f"anemos-{location}-{args.date}.png"

    render(selected, location, args.date, template, out)
    print(f"Poster dibuat: {out}")


if __name__ == "__main__":
    main()

