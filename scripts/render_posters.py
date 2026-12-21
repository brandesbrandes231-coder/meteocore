#!/usr/bin/env python3
"""Render Anemos Outlook daily briefs from the ensemble CSV."""
# Visual stock atlas is stored in assets/guide/anemos_guide_assets.jpg.
from __future__ import annotations
import argparse, csv, json, math
from datetime import date, timedelta, datetime
from zoneinfo import ZoneInfo
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'docs' / 'output'
FONT_DIR = ROOT / 'assets' / 'fonts'
ASSET_DIR = ROOT / 'assets' / 'guide'
W, H = 1080, 1920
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
    if 'hujan lebat' in s: return '#083f7e','#527fae','#f5f8ff','rain-heavy'
    if 'hujan sedang' in s: return '#07519d','#7199c5','#ffffff','rain-medium'
    if 'hujan' in s: return '#0562c9','#59b4df','#ffffff','rain-light'
    if 'cerah' in s: return '#ffca3d','#fff09a',NAVY,'sun'
    if night: return '#9160f5','#c7bddf','#ffffff','night-cloud'
    if 'berawan' in s: return '#59c2e8','#9bd8ee',NAVY,'cloud-sun'
    return '#aeb0b2','#d2d2d2','#ffffff','cloud'

def stock_tile_index(label, hour):
    s=label.lower()
    if 'petir' in s: return 6
    if 'hujan lebat' in s: return 5
    if 'hujan sedang' in s: return 4
    if 'hujan' in s: return 3
    if 'cerah' in s and hour >= 19: return 8
    if 'cerah' in s: return 1
    if 'berawan' in s and hour >= 19: return 7
    if 'berawan' in s: return 2
    return 0

def load_guide_assets():
    # Atlas assembled from the original 300-DPI Anemos visual-stock PNG.
    if (ASSET_DIR / 'visual_stock.jpg').exists():
        sheet = Image.open(ASSET_DIR / 'visual_stock.jpg').convert('RGB')
        tiles = [sheet.crop(((i % 3) * 140 + 2, (i // 3) * 140 + 2, (i % 3) * 140 + 137, (i // 3) * 140 + 137)).resize((184, 184), Image.Resampling.LANCZOS) for i in range(9)]
        hmme = sheet.crop((350, 420, 420, 490)).convert('RGBA')
        metrics = {
            'heat': sheet.crop((350,350,420,420)).convert('RGB'),
            'temp': sheet.crop((430,350,500,420)).convert('RGB'),
            'rh': sheet.crop((430,420,500,490)).convert('RGB'),
        }
    else:
        atlas = Image.open(ASSET_DIR / 'anemos_guide_assets.jpg').convert('RGB')
        sheet = atlas.crop((0, 400, 337, 1264))
        tiles = [sheet.crop((0, i * 96, 337, (i + 1) * 96)).resize((184, 184), Image.Resampling.LANCZOS) for i in range(9)]
        hmme = Image.new('RGBA', (110, 110), (255, 255, 255, 0))
        metrics = {'temp': None, 'rh': None, 'heat': None}
    return tiles, hmme, metrics
def metric_icon(d,x,y,kind,metrics):
    icon=metrics.get(kind)
    if icon is not None:
        icon=icon.resize((46,46),Image.Resampling.LANCZOS).convert('RGBA')
        px=icon.load()
        for yy in range(icon.height):
            for xx in range(icon.width):
                r,g,b,a=px[xx,yy]
                if r>245 and g>245 and b>245: px[xx,yy]=(255,255,255,0)
        d._image.paste(icon,(x,y),icon)
        return
    # Safe fallback until the original HD stock atlas is uploaded.
    if kind=='temp':
        d.rounded_rectangle((x+10,y,x+25,y+48),radius=8,outline='#ff0754',width=5)
        d.ellipse((x+4,y+39,x+31,y+66),outline='#ff0754',width=5)
    elif kind=='rh':
        d.ellipse((x,y+2,x+42,y+58),fill='#1e9fdf')
        d.text((x+5,y+14),'%',font=get_font('poppins',25,700),fill='white')
    else:
        d.arc((x,y+4,x+52,y+57),190,350,fill='#ff5a3c',width=5)
        for angle in (210,250,290,330):
            ax,ay=math.cos(math.radians(angle)),math.sin(math.radians(angle))
            d.line((x+26+25*ax,y+31+25*ay,x+26+38*ax,y+31+38*ay),fill='#ff5a3c',width=5)
        d.arc((x+11,y+18,x+41,y+50),20,160,fill='#ff5a3c',width=4)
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
    # Canvas and header
    im=Image.new('RGB',(W,H),'#f5f3f5'); d=ImageDraw.Draw(im)
    tiles,hmme,metric_icons=load_guide_assets()
    # Clean header with the official HD HMME mark and Anemos wordmark typography.
    d.rounded_rectangle((28,28,1052,530),radius=28,fill='#ffffff',outline='#e1e6ee',width=2)
    d.text((72,58),'anemos',font=get_font('nunito',58,800),fill=NAVY)
    d.text((305,92),'OUTLOOK',font=get_font('poppins',19,700),fill=CORAL)
    d.text((72,142),'METEOROLOGICAL DAILY BRIEF',font=get_font('poppins',18,700),fill=DEEP)
    hmme.thumbnail((145,145),Image.Resampling.LANCZOS)
    im.paste(hmme,(865,48),hmme)
    d=ImageDraw.Draw(im)
    d.line((72,225,1008,225),fill='#d8e0ea',width=2)
    city_font=fit_text(d,city,'nunito',880,78,800,38)
    d.text((72,265),city,font=city_font,fill=NAVY)
    d.text((74,390),date_label(date_s),font=get_font('nunito',42,700),fill=CORAL)
    d.text((74,463),'Prakiraan probabilistik · 5 waktu pengamatan',font=get_font('poppins',18,400),fill='#667085')
    # Table shell
    d.rounded_rectangle((28,568,1052,1682),radius=26,fill='#f5f3f5',outline='#d9dfe8',width=2)
    d.text((42,579),'WIB',font=get_font('poppins',27,700),fill=DEEP)
    d.text((350,579),'Kemungkinan Cuaca',font=get_font('nunito',35,800),fill=DEEP)
    d.text((830,584),'PARAMETER',font=get_font('poppins',15,700),fill='#667085')
    for i,row in enumerate(rows):
        y=630+i*204
        cats=categories(row)
        primary=cats[0][0] if cats else row.get('dominant_category','Berawan')
        tile=tiles[stock_tile_index(primary, int(row['jam'][:2]))]
        right_color=tile.getpixel((175,90))
        d.rectangle((339,y,800,y+184),fill=right_color)
        im.paste(tile,(339,y))
        d=ImageDraw.Draw(im)
        d.rectangle((523,y,800,y+184),fill=right_color)
        d.rectangle((800,y,1038,y+184),fill='#f5f3f5')
        d.line((800,y,800,y+184),fill='#d6dce6',width=2)
        # Vertical hour labels
        ftime=get_font('poppins',30,700)
        layer=Image.new('RGBA',(115,185),(0,0,0,0)); ld=ImageDraw.Draw(layer)
        ld.text((20,40),row['jam'][:5].replace(':','.'),font=ftime,fill=DEEP)
        layer=layer.rotate(90,expand=True)
        im.paste(layer,(37,y+39),layer); d=ImageDraw.Draw(im)
        # Probability labels, dominant category bold
        for j,(label,val) in enumerate(cats[:3]):
            s=f'{round(val):d}% {label}'
            f=fit_text(d,s,'poppins',245,25 if j==0 else 21,700 if j==0 else 400,15)
            d.text((540,y+20+j*49),s,font=f,fill=BLACK)
        # Right-side metrics
        t=num(row,'temp_mean'); rh=num(row,'rh_mean'); hi=num(row,'heat_index_mean')
        vals=[('temp',f'{fmt(t)}°C (± {fmt(num(row,"temp_error"))})'),('rh',f'{fmt_int(rh)}% (± {fmt_int(num(row,"rh_error"))})'),('heat',f'{fmt(hi)}°C (± {fmt(num(row,"heat_index_error"))})')]
        for j,(kindm,value) in enumerate(vals):
            yy=y+7+j*56
            metric_icon(d,814,yy,kindm,metric_icons)
            d.text((858,yy+8),value,font=fit_text(d,value,'poppins',174,18,700,13),fill=NAVY)
            if kindm=='heat': d.text((858,yy+32),heat_label(hi),font=get_font('poppins',15,400),fill='#526078')
        d.line((42,y+192,1038,y+192),fill='white',width=4)
    # Footer legend and experimental note
    d.rounded_rectangle((28,1695,1052,1888),radius=24,fill='#f5f3f5',outline='#dce3ed',width=2)
    d.text((58,1720),'KETERANGAN',font=get_font('poppins',18,700),fill=DEEP)
    d.text((58,1755),'Persentase menunjukkan peluang kategori cuaca pada waktu tersebut.',font=get_font('poppins',18,400),fill='#344054')
    d.text((58,1805),'Prediksi ini bersifat eksperimental.',font=get_font('poppins',22,700),fill=CORAL)
    d.text((58,1848),'Gunakan informasi resmi BMKG untuk keputusan keselamatan.',font=get_font('poppins',15,400),fill='#667085')
    im.save(target,optimize=True)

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

