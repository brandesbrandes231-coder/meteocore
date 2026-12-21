#!/usr/bin/env python3
"""Render Anemos Outlook daily briefs from the ensemble CSV. Typography roles follow the Canva brief; output is published from the repository root."""
from __future__ import annotations
import argparse, csv, json, math
from datetime import date
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'docs' / 'output'
FONT_DIR = ROOT / 'assets' / 'fonts'
W, H = 1080, 1920
TIMES = ('10:00', '13:00', '16:00', '19:00', '22:00')
NAVY = '#2d266c'; DEEP = '#022f63'; CORAL = '#f95738'; BLACK = '#080808'
FONT_FILES = {
    'arimo': FONT_DIR / 'Arimo[wght].ttf',
    'nunito': FONT_DIR / 'NunitoSans[YTLC,opsz,wdth,wght].ttf',
    'poppins': FONT_DIR / 'Poppins[wght].ttf',
}
_CACHE = {}
def get_font(role: str, size: int, weight: int = 400):
    key = (role, size, weight)
    if key in _CACHE: return _CACHE[key]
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
        vals = []
        for axis in axes:
            name = axis.get('name', '').lower()
            vals.append(weight if 'weight' in name else axis.get('default', axis.get('maximum', 400)))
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

def drop_pattern(d):
    for x,y,r in [(40,42,19),(118,65,16),(202,27,13),(282,78,20),(360,31,13),(15,190,12),(94,155,16),(177,213,11),(347,185,17)]:
        d.ellipse((x-r,y-r,x+r,y+r), fill='#dedede')

def weather_icon(d, box, kind, color):
    x0,y0,x1,y1=box; cx=(x0+x1)//2; cy=(y0+y1)//2
    s=min(x1-x0,y1-y0)/190; sw=max(5,int(10*s))
    if kind == 'sun':
        d.ellipse((cx-38*s,cy-38*s,cx+38*s,cy+38*s),outline=color,width=sw)
        for a in range(0,360,45):
            r1,r2=49*s,68*s; ax,ay=math.cos(math.radians(a)),math.sin(math.radians(a))
            d.line((cx+ax*r1,cy+ay*r1,cx+ax*r2,cy+ay*r2),fill=color,width=sw)
    elif kind == 'night-cloud':
        d.arc((cx-75*s,cy-58*s,cx+75*s,cy+80*s),185,355,fill=color,width=sw)
        d.arc((cx-8*s,cy-72*s,cx+90*s,cy+24*s),90,265,fill=color,width=sw)
        d.arc((cx-80*s,cy-10*s,cx+64*s,cy+82*s),180,355,fill=color,width=sw)
    elif kind.startswith('rain'):
        d.arc((cx-74*s,cy-55*s,cx+74*s,cy+72*s),180,350,fill=color,width=sw)
        d.arc((cx-48*s,cy-88*s,cx+45*s,cy+54*s),185,345,fill=color,width=sw)
        d.arc((cx-4*s,cy-75*s,cx+78*s,cy+50*s),190,350,fill=color,width=sw)
        count = 3 if kind != 'rain-heavy' else 4
        for i in range(count):
            xx=cx+(i-(count-1)/2)*35*s
            d.line((xx,cy+47*s,xx-8*s,cy+72*s),fill=color,width=sw)
    else:
        d.arc((cx-78*s,cy-35*s,cx+70*s,cy+78*s),180,350,fill=color,width=sw)
        d.arc((cx-30*s,cy-80*s,cx+72*s,cy+65*s),180,340,fill=color,width=sw)
        d.line((cx-68*s,cy+20*s,cx+55*s,cy+20*s),fill=color,width=sw)

def metric_icon(d,x,y,kind):
    if kind=='temp':
        d.rounded_rectangle((x+10,y,x+25,y+48),radius=8,outline='#ff0754',width=5)
        d.ellipse((x+4,y+39,x+31,y+66),outline='#ff0754',width=5)
    elif kind=='rh':
        d.ellipse((x,y+2,x+42,y+58),fill='#1e9fdf')
        d.text((x+5,y+14),'%',font=get_font('poppins',25,700),fill='white')
    else:
        d.arc((x,y+4,x+52,y+57),190,350,fill=CORAL,width=5)
        for a in (210,250,290,330):
            ax,ay=math.cos(math.radians(a)),math.sin(math.radians(a))
            d.line((x+26+25*ax,y+31+25*ay,x+26+38*ax,y+31+38*ay),fill=CORAL,width=5)
        d.arc((x+11,y+18,x+41,y+50),20,160,fill=CORAL,width=4)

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
    im=Image.new('RGB',(W,H),'#f4f4f4'); d=ImageDraw.Draw(im)
    drop_pattern(d)
    d.rounded_rectangle((760,76,1048,205),radius=68,fill='#ffffff')
    d.text((90,214),'anemos',font=get_font('nunito',61,800),fill=NAVY)
    d.text((455,232),'Outlook',font=get_font('arimo',42,400),fill=NAVY)
    city_font=fit_text(d,city,'nunito',880,78,800,38)
    d.text((90,326),city,font=city_font,fill=NAVY)
    d.text((90,449),date_label(date_s),font=get_font('nunito',42,700),fill=CORAL)
    d.rounded_rectangle((28,568,1052,1692),radius=28,fill='#eeeeee')
    d.text((39,574),'WIB',font=get_font('poppins',31,700),fill=DEEP)
    d.text((350,574),'Kemungkinan Cuaca',font=get_font('nunito',38,800),fill=DEEP)
    for i,row in enumerate(rows):
        y=625+i*207
        cats=categories(row)
        primary=cats[0][0] if cats else row.get('dominant_category','Berawan')
        left,right,icon_color,kind=theme(primary,night=(i==4))
        d.rectangle((125,y,339,y+190),fill=left)
        d.rectangle((339,y,800,y+190),fill=right)
        weather_icon(d,(128,y+3,336,y+187),kind,icon_color)
        ftime=get_font('poppins',30,700)
        layer=Image.new('RGBA',(115,185),(0,0,0,0)); ld=ImageDraw.Draw(layer)
        ld.text((20,40),row['jam'][:5].replace(':','.'),font=ftime,fill=DEEP)
        layer=layer.rotate(90,expand=True); im.paste(layer,(37,y+39),layer); d=ImageDraw.Draw(im)
        for j,(label,val) in enumerate(cats):
            s=f'{round(val):d}% {label}'
            f=fit_text(d,s,'poppins',445,31 if j==0 else 28,700 if j==0 else 400,19)
            d.text((363,y+20+j*47),s,font=f,fill=BLACK)
        t=num(row,'temp_mean'); rh=num(row,'rh_mean'); hi=num(row,'heat_index_mean')
        vals=[('temp',f'{fmt(t)}°C (± {fmt(num(row,"temp_error"))})'),('rh',f'{fmt_int(rh)}% (± {fmt_int(num(row,"rh_error"))})'),('heat',f'{fmt(hi)}°C (± {fmt(num(row,"heat_index_error"))})')]
        for j,(kindm,value) in enumerate(vals):
            yy=y+4+j*57
            metric_icon(d,817,yy,kindm)
            d.text((870,yy+6),value,font=fit_text(d,value,'poppins',174,20,700,14),fill=NAVY)
            if kindm=='heat': d.text((870,yy+32),heat_label(hi),font=get_font('poppins',17,400),fill=NAVY)
        d.line((28,y+196,1052,y+196),fill='white',width=6)
    d.rounded_rectangle((28,1697,1052,1784),radius=28,fill='#e2eaf2')
    metric_icon(d,140,1710,'temp'); d.text((180,1730),'Suhu Udara',font=get_font('poppins',24,400),fill=DEEP)
    metric_icon(d,433,1710,'rh'); d.text((480,1730),'Kelembapan',font=get_font('poppins',24,400),fill=DEEP)
    metric_icon(d,750,1710,'heat'); d.text((800,1730),'Indeks Panas',font=get_font('poppins',24,400),fill=DEEP)
    d.text((45,1830),'Prediksi ini bersifat eksperimental',font=get_font('poppins',25,700),fill=DEEP)
    im.save(target,optimize=True)

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--date',default='')
    ap.add_argument('--locations',nargs='+',default=['dago','jatinangor'],choices=['dago','jatinangor'])
    ap.add_argument('--csv',default='data/forecast.csv')
    args=ap.parse_args()
    with (ROOT/args.csv).open(encoding='utf-8-sig',newline='') as f: rows=list(csv.DictReader(f))
    dates=sorted({r['target_date'] for r in rows})
    if not dates: raise SystemExit('CSV tidak memiliki tanggal prakiraan.')
    date_s=args.date or dates[-1]
    OUT.mkdir(parents=True,exist_ok=True); manifest=[]
    for loc in args.locations:
        selected=[r for r in rows if r['location_slug']==loc and r['target_date']==date_s and r['jam'][:5] in TIMES]
        bytime={r['jam'][:5]:r for r in selected}
        if set(bytime)!=set(TIMES): raise SystemExit(f'Data {loc} {date_s} tidak lengkap: {sorted(bytime)}')
        target=OUT/f'anemos-{loc}-{date_s}.png'
        render([bytime[t] for t in TIMES],loc,date_s,target)
        manifest.append({'location':loc,'date':date_s,'file':target.name})
        print(f'OK {target.relative_to(ROOT)}')
    (OUT/'manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf-8')
if __name__=='__main__': main()
