#!/usr/bin/env python3
"""Render Anemos Outlook posters from the same HTML/SVG generator used by GitHub Pages."""
from __future__ import annotations
import argparse, http.server, os, socket, threading
from pathlib import Path
from urllib.parse import quote
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "docs" / "output"
LOCATIONS = ("dago", "jatinangor")

class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *_args):
        pass

def free_port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--date", default="", help="YYYY-MM-DD; default latest date available in CSV")
    parser.add_argument("--locations", nargs="+", default=list(LOCATIONS), choices=LOCATIONS)
    parser.add_argument("--csv", default="data/forecast.csv")
    args = parser.parse_args()
    csv_path = ROOT / args.csv
    if not csv_path.exists() or csv_path.stat().st_size == 0:
        raise SystemExit(f"CSV missing or empty: {csv_path}")
    OUTPUT.mkdir(parents=True, exist_ok=True)
    port = free_port()
    os.chdir(ROOT)
    server = http.server.ThreadingHTTPServer(("127.0.0.1", port), QuietHandler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch()
            page = browser.new_page(viewport={"width": 1080, "height": 1920}, device_scale_factor=1)
            for location in args.locations:
                query = f"render=1&location={quote(location)}"
                if args.date:
                    query += f"&date={quote(args.date)}"
                page.goto(f"http://127.0.0.1:{port}/index.html?{query}", wait_until="networkidle")
                try:
                    page.wait_for_function("window.__ANEMOS_READY__ === true", timeout=30000)
                except Exception as exc:
                    status = page.locator("#status").inner_text()
                    raise SystemExit(f"Poster {location} not ready: {status}") from exc
                date = page.locator("#date").input_value()
                target = OUTPUT / f"anemos-{location}-{date}.png"
                page.locator("#posterSvg").screenshot(path=str(target), animations="disabled")
                print(f"Generated {target.relative_to(ROOT)}")
            browser.close()
    finally:
        server.shutdown()
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
