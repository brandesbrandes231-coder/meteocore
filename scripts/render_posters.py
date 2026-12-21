#!/usr/bin/env python3
"""Render Anemos Outlook daily briefs from the ensemble CSV."""
# Visual stock atlas is stored in assets/guide/anemos_guide_assets.jpg.
from __future__ import annotations
import argparse, csv, json, math, base64, io
from collections import Counter
from datetime import date, timedelta, datetime
from zoneinfo import ZoneInfo
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'docs' / 'output'
FONT_DIR = ROOT / 'assets' / 'fonts'
ASSET_DIR = ROOT / 'assets' / 'guide'
W, H = 1080, 1920
OUTPUT_SIZE = (2160, 3840)  # 4K vertical export; preserve the 9:16 layout
TIMES = ('10:00', '13:00', '16:00', '19:00', '22:00')
NAVY = '#2d266c'; DEEP = '#022f63'; CORAL = '#ff5a3c'; BLACK = '#101828'

# Font roles follow the user's Canva specification. Cocomat Pro is substituted
# with Nunito Sans ExtraBold because the proprietary font file was not supplied.
FONT_FILES = {
    'arimo': FONT_DIR / 'Arimo[wght].ttf',
    'nunito': FONT_DIR / 'NunitoSans[YTLC,opsz,wdth,wght].ttf',
    'poppins': FONT_DIR / 'Poppins[wght].ttf',
}
_CACHE = {}
def get_font(role: str, size: int, weight: int = 400):
    key = (role, size, weight)
    if key in _CACHE: return _CACHE[key]
    # Poppins is downloaded as static Regular/Bold files by the workflow.
    # The previous renderer requested a variable-font filename that was never downloaded,
    # silently falling back to DejaVu Sans and changing the poster typography.
    path = (FONT_DIR / ('Poppins-Bold.ttf' if weight >= 700 else 'Poppins-Regular.ttf')) if role == 'poppins' else FONT_FILES[role]
    if not path.exists():
        fallbacks = {
            'arimo': '/usr/share/fonts/truetype/liberation2/LiberationSans-Regular.ttf',
            'nunito': '/usr/share/fonts/truetype/noto/NotoSans-Bold.ttf' if weight >= 700 else '/usr/share/fonts/truetype/noto/NotoSans-Regular.ttf',
            'poppins': '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf' if weight >= 700 else '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',
        }
        path = Path(fallbacks[role])
    f = ImageFont.truetype(str(path), size)
    try:
        axes = f.get_variation_axes()
        for i, axis in enumerate(axes):
            name = axis.get('name', '').lower()
            if 'weight' in name:
                axes[i]['default'] = weight
        vals = [a.get('default', a.get('maximum', 400)) for a in axes]
        f.set_variation_by_axes(vals)
    except Exception:
        try: f.set_variation_by_name('Bold' if weight >= 700 else 'Regular')
        except Exception: pass
    _CACHE[key] = f
    return f

def num(row, key):
    try: return float(str(row.get(key, '')).replace('+/-','').replace(',','.'))
    except (ValueError, TypeError): return None

def fmt(v): return '—' if v is None else f'{v:.1f}'.replace('.', ',')
def fmt_int(v): return '—' if v is None else str(round(v))
def heat_label(c):
    if c is None: return '—'
    if c < 27: return 'Safe'
    if c < 32: return 'Caution'
    if c < 39.4: return 'Extreme Caution'
    if c < 51.1: return 'Danger'
    return 'Extreme Danger'
def date_label(s):
    d = date.fromisoformat(s)
    days = ('Senin','Selasa','Rabu','Kamis','Jumat','Sabtu','Minggu')
    months = ('Januari','Februari','Maret','April','Mei','Juni','Juli','Agustus','September','Oktober','November','Desember')
    return f'{days[d.weekday()]}, {d.day} {months[d.month-1]} {d.year}'

CATEGORIES = [('%cerah','Cerah'),('%cerah_berawan','Cerah Berawan'),('%berawan','Berawan'),('%hujan_ringan','Hujan Ringan'),('%hujan_sedang','Hujan Sedang'),('%hujan_lebat','Hujan Lebat')]
def categories(row):
    vals = [(label, num(row,key) or 0) for key,label in CATEGORIES]
    vals.sort(key=lambda x:x[1], reverse=True)
    return [(k,v) for k,v in vals if v > 0.05][:3]

def theme(label, night=False):
    s = label.lower()
    if 'petir' in s: return '#033e84','#41638a','#ffffff','storm'
    if 'hujan lebat' in s: return '#033e84','#41638a','#ffffff','rain-heavy'
    if 'hujan sedang' in s: return '#04499c','#6892c4','#ffffff','rain-medium'
    if 'hujan' in s: return '#0562d0','#76c1ec',NAVY,'rain-light'
    if 'cerah berawan' in s and night: return '#b4a7d6','#c7bddf',NAVY,'cloud-night'
    if 'cerah berawan' in s: return '#64caf2','#a2dff7',NAVY,'cloud-sun'
    if 'cerah' in s and night: return '#8e7cc3','#b4a7d6','#ffffff','clear-night'
    if 'cerah' in s: return '#fdca40','#fff297',NAVY,'sun'
    if 'berawan' in s and night: return '#b4a7d6','#c7bddf',NAVY,'cloud-night'
    if 'berawan' in s: return '#64caf2','#a2dff7',NAVY,'cloud-sun'
    return '#b2b2b2','#d1d1d1',NAVY,'cloud'

def stock_tile_index(label, hour):
    s=label.lower()
    if 'petir' in s: return 6
    if 'hujan lebat' in s: return 5
    if 'hujan sedang' in s: return 4
    if 'hujan' in s: return 3
    if 'cerah berawan' in s: return 7 if hour >= 19 else 0
    if 'cerah' in s and hour >= 19: return 8
    if 'cerah' in s: return 1
    if 'berawan' in s and hour >= 19: return 7
    if 'berawan' in s: return 0
    return 2

def daily_palette(rows):
    """Choose a restrained paper tint and accent from the modal 5-slot category."""
    counts=Counter()
    for row in rows:
        cats=categories(row)
        label=cats[0][0] if cats else row.get('dominant_category','Berawan')
        hour=int(row['jam'][:2])
        if hour>=19 and any(k in label.lower() for k in ('cerah','berawan')):
            label += ' (Malam)'
        counts[label]+=1
    dominant=counts.most_common(1)[0][0] if counts else 'Berawan'
    s=dominant.lower()
    if 'hujan' in s or 'petir' in s: return '#edf5fc','#1767b4'
    if 'cerah' in s and 'malam' in s: return '#f1eef9','#7662a8'
    if 'cerah' in s: return '#fff8e8','#e7b52e'
    if 'berawan' in s and 'malam' in s: return '#f1eef8','#8276a5'
    if 'berawan' in s: return '#f2f5f6','#8c9aa5'
    return '#f5f3f7','#645b91'

def load_guide_assets():
    # Prefer recovered high-resolution source assets when present; keep the
    # existing repository atlas as a safe fallback until all source files land.
    atlas_path = ASSET_DIR / 'weather_atlas.webp'
    if atlas_path.exists():
        atlas = Image.open(atlas_path).convert('RGBA')
        tiles = []
        for i in range(9):
            x0=(i % 3) * atlas.width // 3
            y0=(i // 3) * atlas.height // 3
            x1=(i % 3 + 1) * atlas.width // 3
            y1=(i // 3 + 1) * atlas.height // 3
            tiles.append(atlas.crop((x0,y0,x1,y1)).resize((184,184),Image.Resampling.LANCZOS))
    elif (ASSET_DIR / 'visual_stock.jpg').exists():
        sheet = Image.open(ASSET_DIR / 'visual_stock.jpg').convert('RGB')
        tiles = [sheet.crop(((i % 3) * 140 + 2, (i // 3) * 140 + 2, (i % 3) * 140 + 137, (i // 3) * 140 + 137)).resize((184, 184), Image.Resampling.LANCZOS) for i in range(9)]
    else:
        atlas = Image.open(ASSET_DIR / 'anemos_guide_assets.jpg').convert('RGB')
        sheet = atlas.crop((0, 400, 337, 1264))
        tiles = [sheet.crop((0, i * 96, 337, (i + 1) * 96)).resize((184, 184), Image.Resampling.LANCZOS) for i in range(9)]

    hmme_path = ASSET_DIR / 'logo_hmme.webp'
    hmme = Image.open(hmme_path).convert('RGBA') if hmme_path.exists() else Image.new('RGBA',(110,110),(255,255,255,0))
    metric_paths = {'temp':'metric_temp.webp','rh':'metric_rh.webp','heat':'metric_heat.webp'}
    metrics = {}
    for key, filename in metric_paths.items():
        path = ASSET_DIR / filename
        metrics[key] = Image.open(path).convert('RGBA') if path.exists() else None

    wordmark_path = ASSET_DIR / 'anemos_wordmark.webp'
    wordmark = Image.open(wordmark_path).convert('RGBA') if wordmark_path.exists() else None
    if wordmark is None:
        wordmark_b64 = ASSET_DIR / 'anemos_wordmark.jpg.b64'
        if wordmark_b64.exists():
            raw = base64.b64decode(wordmark_b64.read_text(encoding='ascii').strip())
            wordmark = Image.open(io.BytesIO(raw)).convert('RGBA')
            ImageDraw.floodfill(wordmark, (0, 0), (255, 255, 255, 0), thresh=24)
    # Institution artwork is optional. Never decode placeholder text as an image.
    institution_path = ASSET_DIR / 'institution_logos.jpg'
    institution = Image.open(institution_path).convert('RGB') if institution_path.exists() else None
    return tiles, hmme, metrics, wordmark, institution

def metric_icon(d,x,y,kind,metrics):
    # Keep all three metric symbols inside a compact 40 px visual cell.
    icon=metrics.get(kind)
    if icon is not None:
        icon=icon.copy().convert('RGBA')
        icon.thumbnail((36,36),Image.Resampling.LANCZOS)
        px=icon.load()
        for yy in range(icon.height):
            for xx in range(icon.width):
                r,g,b,a=px[xx,yy]
                if r>245 and g>245 and b>245: px[xx,yy]=(255,255,255,0)
        d._image.paste(icon,(x+(36-icon.width)//2,y+(40-icon.height)//2),icon)
        return
    # Compact fallbacks preserve alignment until original HD metric assets ship.
    if kind=='temp':
        d.rounded_rectangle((x+14,y+1,x+23,y+26),radius=5,outline='#ff0754',width=3)
        d.ellipse((x+8,y+21,x+29,y+41),outline='#ff0754',width=3)
        d.line((x+18,y+9,x+18,y+30),fill='#ff0754',width=3)
    elif kind=='rh':
        d.ellipse((x+4,y+1,x+34,y+39),fill='#1e9fdf')
        d.text((x+9,y+9),'%',font=get_font('poppins',16,700),fill='white')
    else:
        d.arc((x+5,y+3,x+34,y+29),185,355,fill='#ff5a3c',width=3)
        for xx in (10,19,28):
            d.line((x+xx,y+1,x+xx,y+7),fill='#ff5a3c',width=3)
        d.arc((x+7,y+20,x+17,y+38),190,350,fill='#ff5a3c',width=3)
        d.arc((x+20,y+20,x+30,y+38),190,350,fill='#ff5a3c',width=3)
def fit_text(d, text, role, max_width, start_size, weight, min_size=16):
    size=start_size
    while size>min_size:
        f=get_font(role,size,weight)
        if d.textbbox((0,0),text,font=f)[2] <= max_width: return f
        size-=1
    return get_font(role,min_size,weight)

def render(rows, loc, date_s, target):
    rows=sorted(rows,key=lambda r:TIMES.index(r['jam'][:5]))
    city={'dago':'Kota Bandung','jatinangor':'Jatinangor'}.get(loc, rows[0].get('location_name') or loc.title())
    paper,accent=daily_palette(rows)
    im=Image.new('RGB',(W,H),paper)
    d=ImageDraw.Draw(im)
    d.rectangle((0,0,W,14),fill=accent)
    d.rectangle((0,H-14,W,H),fill=accent)
    tiles,hmme,metric_icons,wordmark,institution=load_guide_assets()

    # Header: compact brand area, matching the supplied Anemos poster proportions.
    if wordmark is not None:
        wordmark=wordmark.resize((520,84),Image.Resampling.LANCZOS)
        im.paste(wordmark,(76,195),wordmark)
    else:
        d.text((76,205),'anemos',font=get_font('nunito',61,800),fill=NAVY)
        d.text((305,240),'OUTLOOK',font=get_font('arimo',25,700),fill=DEEP)
    # Do not draw an empty white badge when official institution artwork is absent.
    if institution is not None:
        institution.thumbnail((220,110),Image.Resampling.LANCZOS)
        im.paste(institution,(810,73))
    elif hmme.getbbox():
        hmme.thumbnail((76,76),Image.Resampling.LANCZOS)
        im.paste(hmme,(930,82),hmme)
    d=ImageDraw.Draw(im)

    city_font=fit_text(d,city,'nunito',850,76,800,40)
    d.text((78,350),city,font=city_font,fill=NAVY)
    d.text((82,450),date_label(date_s),font=get_font('nunito',39,700),fill=CORAL)

    # Five forecast rows: time | original weather tile | probability | parameters.
    d.text((37,572),'WIB',font=get_font('poppins',25,700),fill=DEEP)
    d.text((320,572),'Kemungkinan Cuaca',font=get_font('nunito',32,800),fill=DEEP)

    row_top=620
    row_h=204
    for i,row in enumerate(rows):
        y=row_top+i*row_h
        cats=categories(row)
        primary=cats[0][0] if cats else row.get('dominant_category','Berawan')
        hour=int(row['jam'][:2])
        icon_color,prob_color,text_color,_=theme(primary,hour>=19)
        tile=tiles[stock_tile_index(primary,hour)].convert('RGB')
        tile=tile.resize((180,180),Image.Resampling.LANCZOS)

        # Row backgrounds and separators.
        d.rectangle((24,y,112,y+184),fill='#f0f0f0')
        d.rectangle((315,y,770,y+184),fill=prob_color)
        d.rectangle((770,y,1040,y+184),fill='#f0f0f0')
        im.paste(tile,(130,y+2))
        d=ImageDraw.Draw(im)

        # Vertical observation time.
        layer=Image.new('RGBA',(184,80),(0,0,0,0))
        ld=ImageDraw.Draw(layer)
        ld.text((48,22),row['jam'][:5].replace(':','.'),font=get_font('poppins',28,700),fill=DEEP)
        layer=layer.rotate(90,expand=True)
        im.paste(layer,(28,y),layer)
        d=ImageDraw.Draw(im)

        # Dominant probability and the next two categories.
        for j,(label,val) in enumerate(cats[:3]):
            line=f'{round(val):d}% {label}'
            font=fit_text(d,line,'poppins',430,27 if j==0 else 22,700 if j==0 else 400,15)
            d.text((335,y+24+j*48),line,font=font,fill=text_color)

        # Meteorological parameters.
        t=num(row,'temp_mean'); rh=num(row,'rh_mean'); hi=num(row,'heat_index_mean')
        vals=[
            ('temp',f'{fmt(t)}°C (± {fmt(num(row,"temp_error"))})'),
            ('rh',f'{fmt_int(rh)}% (± {fmt_int(num(row,"rh_error"))})'),
            ('heat',f'{fmt(hi)}°C (± {fmt(num(row,"heat_index_error"))})')
        ]
        for j,(kindm,value) in enumerate(vals):
            yy=y+7+j*58
            metric_icon(d,780,yy+4,kindm,metric_icons)
            value_font=fit_text(d,value,'poppins',210,15,700,12)
            d.text((824,yy+5),value,font=value_font,fill=NAVY)
            if kindm=='heat':
                d.text((824,yy+28),heat_label(hi),font=get_font('poppins',12,400),fill='#526078')
        d.line((24,y+190,1040,y+190),fill='#ffffff',width=4)

    # Compact legend and experimental disclaimer.
    legend_y=1660
    d.rounded_rectangle((30,legend_y,1050,1745),radius=28,fill='#ececf1')
    legend_items=[('temp','Suhu Udara'),('rh','Kelembapan'),('heat','Indeks Panas')]
    positions=[190,475,760]
    for (kind,label),x in zip(legend_items,positions):
        metric_icon(d,x,legend_y+20,kind,metric_icons)
        d.text((x+48,legend_y+30),label,font=get_font('poppins',16,400),fill=DEEP)
    d.text((42,1790),'Prediksi ini bersifat eksperimental.',font=get_font('poppins',22,700),fill=CORAL)
    d.text((42,1834),'Gunakan informasi resmi BMKG untuk keputusan keselamatan.',font=get_font('poppins',16,400),fill='#667085')
    # Export at 4K vertical resolution. Keep the established 9:16 composition and
    # use high-quality Lanczos resampling for every raster and vector-rendered layer.
    export = im.resize(OUTPUT_SIZE, Image.Resampling.LANCZOS)
    export.save(target, format='PNG', optimize=True, dpi=(300, 300))

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--date',default='')
    ap.add_argument('--locations',nargs='+',default=['dago','jatinangor'],choices=['dago','jatinangor'])
    ap.add_argument('--csv',default='data/forecast.csv')
    args=ap.parse_args()
    with (ROOT/args.csv).open(encoding='utf-8-sig',newline='') as f:
        rows=list(csv.DictReader(f))
    available=sorted({r['target_date'] for r in rows})
    if not available:
        raise SystemExit('CSV tidak memiliki tanggal prakiraan.')
    if args.date:
        target_dates=[args.date]
    else:
        today=datetime.now(ZoneInfo('Asia/Jakarta')).date().isoformat()
        today_date=datetime.fromisoformat(today).date()
        wanted={(today_date+timedelta(days=i)).isoformat() for i in range(3)}
        complete_dates=set()
        for date_s in available:
            if date_s not in wanted:
                continue
            valid=True
            for loc in args.locations:
                hours={r['jam'][:5] for r in rows if r['location_slug']==loc and r['target_date']==date_s}
                if not set(TIMES).issubset(hours):
                    valid=False
                    break
            if valid:
                complete_dates.add(date_s)
        target_dates=sorted(complete_dates)
    print(f'CSV: {len(rows)} baris; tanggal tersedia: {", ".join(available)}')
    print(f'Tanggal target lengkap untuk {", ".join(args.locations)}: {", ".join(target_dates) if target_dates else "tidak ada"}')
    if not target_dates:
        raise SystemExit('CSV belum memiliki data lengkap untuk minimal satu dari tiga hari (hari ini, besok, lusa) pada seluruh lokasi yang dipilih.')
    OUT.mkdir(parents=True,exist_ok=True)
    manifest=[]
    for date_s in target_dates:
        for loc in args.locations:
            selected=[r for r in rows if r['location_slug']==loc and r['target_date']==date_s and r['jam'][:5] in TIMES]
            bytime={r['jam'][:5]:r for r in selected}
            if set(bytime)!=set(TIMES):
                raise SystemExit(f'Data {loc} {date_s} tidak lengkap: {sorted(bytime)}')
            target=OUT/f'anemos-{loc}-{date_s}.png'
            render([bytime[t] for t in TIMES],loc,date_s,target)
            manifest.append({'location':loc,'date':date_s,'file':target.name})
            print(f'OK {target.relative_to(ROOT)}')
    (OUT/'manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf-8')

if __name__ == '__main__':
    main()
