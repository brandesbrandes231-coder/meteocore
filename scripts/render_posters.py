#!/usr/bin/env python3
"""Render the Anemos HTML poster at native 1080x1920 using Chromium."""
from __future__ import annotations
import argparse, csv, http.server, os, socketserver, threading
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo
from playwright.sync_api import sync_playwright
from PIL import Image

ROOT=Path(__file__).resolve().parents[1]
OUTPUT=ROOT/'docs'/'output'
HOURS={'10:00','13:00','16:00','19:00','22:00'}

class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *_args): pass


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--date',default=datetime.now(ZoneInfo('Asia/Jakarta')).strftime('%Y-%m-%d'))
    parser.add_argument('--locations',nargs='+',default=['dago','jatinangor'])
    args=parser.parse_args()
    csv_path=ROOT/'data'/'forecast.csv'
    with csv_path.open(encoding='utf-8-sig',newline='') as f:
        rows=list(csv.DictReader(f))
    if not rows: raise SystemExit('CSV kosong atau tidak memiliki header.')
    required={'location_slug','location_name','target_date','jam','dominant_category','temp_mean','rh_mean','heat_index_mean'}
    missing=required-set(rows[0])
    if missing: raise SystemExit('Kolom CSV wajib tidak ada: '+', '.join(sorted(missing)))
    OUTPUT.mkdir(parents=True,exist_ok=True)
    os.chdir(ROOT)
    server=socketserver.TCPServer(('127.0.0.1',0),lambda *a,**kw:QuietHandler(*a,directory=str(ROOT),**kw))
    thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
    base=f'http://127.0.0.1:{server.server_address[1]}/index.html'
    try:
        with sync_playwright() as p:
            browser=p.chromium.launch(headless=True, executable_path=os.environ.get('CHROMIUM_PATH') or ('/usr/bin/chromium' if Path('/usr/bin/chromium').exists() else None))
            for location in args.locations:
                subset=[r for r in rows if r['location_slug'].strip().lower()==location.lower() and r['target_date']==args.date]
                available={r['jam'][:5] for r in subset}
                missing_hours=HOURS-available
                if missing_hours:
                    print(f'SKIP {location} {args.date}: jam tidak tersedia {sorted(missing_hours)}')
                    continue
                page=browser.new_page(viewport={'width':1080,'height':1920},device_scale_factor=1)
                page.goto(f'{base}?location={location}&date={args.date}&export=1',wait_until='networkidle')
                page.wait_for_function("document.querySelector('#status')?.textContent.includes('Data berhasil dimuat')",timeout=30000)
                page.wait_for_function("[...document.querySelectorAll('#forecast img')].every(img=>img.complete && img.naturalWidth>0)",timeout=30000)
                page.locator('#poster').screenshot(path=str(OUTPUT/f'anemos-{location}-{args.date}.png'),animations='disabled')
                image=Image.open(OUTPUT/f'anemos-{location}-{args.date}.png')
                if image.size!=(1080,1920): raise SystemExit(f'Ukuran poster salah: {image.size}')
                print(f'OK {location}: {image.size}')
                page.close()
            browser.close()
    finally:
        server.shutdown();server.server_close()
    if not list(OUTPUT.glob(f'anemos-*-{args.date}.png')):
        raise SystemExit(f'Tidak ada poster yang dibuat untuk {args.date}.')

if __name__=='__main__': main()
