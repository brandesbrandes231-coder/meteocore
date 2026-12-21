#!/usr/bin/env python3
"""Render Anemos Outlook posters from the ensemble CSV using the documented 1080x1920 layout."""
from __future__ import annotations
import argparse, csv, json
from datetime import date, datetime
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/"docs"/"output"
TIMES=("10:00","13:00","16:00","19:00","22:00")
NAVY="#29276f"; DARK="#003566"; CORAL="#ff573d"; CYAN="#58b6df"; BLUE="#0562c9"; PURPLE="#9160f5"
FONT="/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
BOLD="/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"

def font(size,bold=False):
    p=BOLD if bold else FONT
    return ImageFont.truetype(p,size)

def n(row,key):
    try: return float(str(row.get(key,"")).replace("+/-","").replace(",","."))
    except (ValueError,TypeError): return None

def fmt(v):
    return "—" if v is None else f"{v:.1f}".replace(".",",")

def day_label(s):
    d=date.fromisoformat(s)
    days=("Senin","Selasa","Rabu","Kamis","Jumat","Sabtu","Minggu")
    months=("Januari","Februari","Maret","April","Mei","Juni","Juli","Agustus","September","Oktober","November","Desember")
    return f"{days[d.weekday()]}, {d.day} {months[d.month-1]} {d.year}"

def heat_label(c):
    if c is None: return "—"
    if c<27: return "Safe"
    if c<32: return "Caution"
    if c<41: return "Extreme Caution"
    if c<54: return "Danger"
    return "Extreme Danger"

def category(row):
    keys=[("%cerah","Cerah"),("%cerah_berawan","Cerah Berawan"),("%berawan","Berawan"),("%hujan_ringan","Hujan Ringan"),("%hujan_sedang","Hujan Sedang"),("%hujan_lebat","Hujan Lebat")]
    vals=[(label,n(row,key) or 0) for key,label in keys]
    vals.sort(key=lambda x:x[1],reverse=True)
    return [(label,v) for label,v in vals if v>0.05][:3]

def palette(label):
    x=label.lower()
    if "petir" in x: return "#062e61","#062e61"
    if "hujan lebat" in x: return "#0562c9","#59b4df"
    if "hujan sedang" in x: return "#07519d","#8eadd0"
    if "hujan" in x: return "#0562c9","#59b4df"
    if "cerah" in x: return "#ffca3d","#ffca3d"
    if "berawan" in x: return "#9160f5","#c7bddf"
    return "#58c2e8","#58c2e8"

def draw_icon(d,kind,cx,cy,scale=1,white=False):
    fg="#f8f5ff" if white else "#29276f"
    if kind=="rain":
        d.arc((cx-55*scale,cy-35*scale,cx+55*scale,cy+45*scale),180,350,fill=fg,width=int(10*scale))
        d.arc((cx-38*scale,cy-65*scale,cx+40*scale,cy+30*scale),180,350,fill=fg,width=int(10*scale))
        d.arc((cx-5*scale,cy-55*scale,cx+75*scale,cy+35*scale),190,350,fill=fg,width=int(10*scale))
        for x in (-30,0,30):
            d.line((cx+x*scale,cy+42*scale,cx+(x-7)*scale,cy+65*scale),fill=fg,width=int(8*scale))
    elif kind=="night":
        d.ellipse((cx-57*scale,cy-55*scale,cx+57*scale,cy+59*scale),outline=fg,width=int(10*scale))
        d.ellipse((cx-12*scale,cy-70*scale,cx+78*scale,cy+28*scale),fill="#c7bddf")
    elif kind=="sun":
        d.ellipse((cx-38*scale,cy-38*scale,cx+38*scale,cy+38*scale),outline=fg,width=int(10*scale))
        for a in range(0,360,45):
            import math
            x1=cx+48*scale*math.cos(math.radians(a)); y1=cy+48*scale*math.sin(math.radians(a))
            x2=cx+67*scale*math.cos(math.radians(a)); y2=cy+67*scale*math.sin(math.radians(a))
            d.line((x1,y1,x2,y2),fill=fg,width=int(9*scale))
    else:
        d.ellipse((cx-54*scale,cy-12*scale,cx+54*scale,cy+46*scale),outline=fg,width=int(10*scale))
        d.arc((cx-20*scale,cy-55*scale,cx+57*scale,cy+43*scale),180,340,fill=fg,width=int(10*scale))
        d.line((cx+50*scale,cy-38*scale,cx+50*scale,cy-20*scale),fill=fg,width=int(8*scale))

def metric_icon(d,x,y,kind):
    if kind=="temp":
        d.rounded_rectangle((x+9,y,x+24,y+53),radius=8,outline="#ff0754",width=5)
        d.ellipse((x+4,y+40,x+29,y+65),outline="#ff0754",width=5)
    elif kind=="rh":
        d.ellipse((x,y+4,x+38,y+56),fill="#1e9fdf")
        d.text((x+5,y+15),"%",font=font(23,True),fill="white")
    else:
        d.arc((x,y+5,x+52,y+55),190,350,fill=CORAL,width=5)
        for a in (210,250,290,330):
            import math
            x1=x+25+27*math.cos(math.radians(a)); y1=y+30+27*math.sin(math.radians(a))
            x2=x+25+37*math.cos(math.radians(a)); y2=y+30+37*math.sin(math.radians(a))
            d.line((x1,y1,x2,y2),fill=CORAL,width=5)

def render(rows,loc,date_s,target):
    rows.sort(key=lambda r:TIMES.index(r["jam"][:5]))
    city=rows[0].get("location_name") or loc.title()
    im=Image.new("RGB",(1080,1920),"#f4f4f4"); d=ImageDraw.Draw(im)
    # Header and rain motif
    for x,y,r in [(42,42,18),(120,60,16),(205,25,13),(270,72,19),(345,30,12),(20,190,12),(92,150,15),(178,210,10),(340,180,17)]:
        d.ellipse((x-r,y-r,x+r,y+r),fill="#dedede")
    d.rounded_rectangle((760,75,1045,205),radius=70,fill="white")
    d.ellipse((790,93,900,203),fill="#17178a")
    d.ellipse((815,118,875,178),outline="#ffe600",width=5)
    d.text((915,125),"✦",font=font(64,True),fill="#e7b62c")
    d.text((90,208),"✿",font=font(90,True),fill=NAVY)
    d.text((205,224),"anemos",font=font(62,True),fill=NAVY)
    d.text((455,239),"Outlook",font=font(39),fill=NAVY)
    d.text((90,340),city,font=font(76,True),fill=NAVY)
    d.text((90,454),day_label(date_s),font=font(39,True),fill=CORAL)
    # Main table
    d.rounded_rectangle((28,568,1052,1692),radius=28,fill="#eeeeee")
    d.text((40,575),"WIB",font=font(31,True),fill=DARK)
    d.text((350,575),"Kemungkinan Cuaca",font=font(34,True),fill=DARK)
    for i,row in enumerate(rows):
        y=625+i*207
        cats=category(row); primary=cats[0][0] if cats else row.get("dominant_category","Berawan")
        left,right=palette(primary)
        d.rounded_rectangle((125,y,800,y+190),radius=0,fill=right)
        d.rectangle((125,y,339,y+190),fill=left)
        kind="rain" if "hujan" in primary.lower() else ("night" if i==4 else ("sun" if "cerah" in primary.lower() else "cloud"))
        draw_icon(d,kind,232,y+91,1.05,"rain" in kind or "hujan" in primary.lower())
        d.text((53,y+68),row["jam"][:5],font=font(30,True),fill=DARK)
        for j,(label,val) in enumerate(cats[:3]):
            d.text((363,y+20+j*47),f"{round(val)}% {label}",font=font(29 if j==0 else 26,j==0),fill="#080808")
        # right-side metric block
        t=n(row,"temp_mean"); rh=n(row,"rh_mean"); hi=n(row,"heat_index_mean")
        vals=[("temp",f"{fmt(t)}°C (± {fmt(n(row,'temp_error'))})"),("rh",f"{fmt(rh)}% (± {fmt(n(row,'rh_error'))})"),("heat",f"{fmt(hi)}°C (± {fmt(n(row,'heat_index_error'))})")]
        for j,(kind,value) in enumerate(vals):
            yy=y+5+j*57
            metric_icon(d,817,yy,kind)
            d.text((870,yy+7),value,font=font(23,True),fill=NAVY)
            if kind=="heat": d.text((870,yy+34),heat_label(hi),font=font(20,True),fill=NAVY)
        d.line((28,y+196,1052,y+196),fill="white",width=6)
    # Legend and footer
    d.rounded_rectangle((28,1697,1052,1784),radius=28,fill="#e2eaf2")
    metric_icon(d,140,1710,"temp"); d.text((180,1730),"Suhu Udara",font=font(24,True),fill=DARK)
    metric_icon(d,433,1710,"rh"); d.text((480,1730),"Kelembapan",font=font(24,True),fill=DARK)
    metric_icon(d,750,1710,"heat"); d.text((800,1730),"Indeks Panas",font=font(24,True),fill=DARK)
    d.text((45,1830),"Prediksi ini bersifat eksperimental",font=font(25,True),fill=DARK)
    im.save(target,optimize=True)

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--date",default="")
    ap.add_argument("--locations",nargs="+",default=["dago","jatinangor"],choices=["dago","jatinangor"])
    ap.add_argument("--csv",default="data/forecast.csv")
    args=ap.parse_args()
    with (ROOT/args.csv).open(encoding="utf-8-sig",newline="") as f: rows=list(csv.DictReader(f))
    dates=sorted({r["target_date"] for r in rows})
    if not dates: raise SystemExit("CSV tidak memiliki tanggal prakiraan.")
    date_s=args.date or dates[-1]
    OUT.mkdir(parents=True,exist_ok=True); manifest=[]
    for loc in args.locations:
        selected=[r for r in rows if r["location_slug"]==loc and r["target_date"]==date_s and r["jam"][:5] in TIMES]
        bytime={r["jam"][:5]:r for r in selected}
        if set(bytime)!=set(TIMES): raise SystemExit(f"Data {loc} {date_s} tidak lengkap: {sorted(bytime)}")
        target=OUT/f"anemos-{loc}-{date_s}.png"
        render([bytime[t] for t in TIMES],loc,date_s,target)
        manifest.append({"location":loc,"date":date_s,"file":target.name})
        print(f"OK {target.relative_to(ROOT)}")
    (OUT/"manifest.json").write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding="utf-8")
if __name__=="__main__": main()
