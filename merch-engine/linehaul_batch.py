"""Original, deterministic Linehaul-only batch planning and artwork."""
import hashlib
import random
import math
from PIL import Image, ImageDraw, ImageFont

PRODUCTS = ['work-tees']*5 + ['pocket-tees'] + ['long-sleeves']*2 + ['hoodies']*2 + ['hats','beanies','stickers']
EVERYDAY = [('diesel','DIESEL / AND DISCIPLINE'),('truck','WHILE YOU SLEEP / WE HAUL'),('coffee','BLACK COFFEE / HEAVY FREIGHT'),('tools','STEEL TOES / STEADY HANDS'),('road','YARD TO YARD / MILE AFTER MILE'),('truck','NIGHT FREIGHT / NO SHORTCUTS'),('coffee','TRUCK STOP / COFFEE CREW'),('tools','GREASE STEEL / AND GRIT'),('road','EARNED BEFORE / SUNRISE'),('diesel','HEAVY IRON / LONG MILES'),('truck','KEEP THE / FREIGHT MOVING'),('road','LINEHAUL / AFTER DARK'),('coffee','FIRST COFFEE / THEN FREIGHT'),('tools','SHOP BUILT / ROAD TESTED'),('truck','DROP AND HOOK / ROLL ON'),('diesel','COLD STEEL / HOT DIESEL'),('road','WEST COAST / NIGHT RUN'),('coffee','THERMOS FULL / TRAILER FULL')]
WINTER = [('snow','FROZEN ROADS / HOT COFFEE'),('snow','CHAIN UP / ROLL OUT'),('truck','WINTER FREIGHT / DIVISION'),('snow','COLD STARTS / LONG MILES'),('diesel','FROST ON / THE STACKS'),('road','SNOW PASS / NIGHT HAUL'),('coffee','HOT COFFEE / COLD CAB'),('snow','WINTER MILES / HEAVY IRON'),('truck','FREIGHT DOES NOT / HIBERNATE'),('road','WINTER ROAD / STEADY HANDS')]
CHRISTMAS = [('tree','CHRISTMAS FREIGHT / NIGHT CREW'),('truck','SANTA\'S / LINEHAUL DIVISION'),('tree','HAULING HOME / THE HOLIDAYS'),('diesel','SILENT NIGHT / LOUD DIESEL'),('truck','SLEIGH CREW / EIGHTEEN WHEELS'),('tree','CHRISTMAS MILES / AND SMILES'),('coffee','HOT COFFEE / HOLIDAY FREIGHT'),('tree','NORTH POLE / FREIGHT DIVISION'),('truck','DELIVERING CHRISTMAS / MILE BY MILE'),('tree','EVERGREEN / EXPRESS')]

def plan(day, batch, event=None, used=()):
    rng=random.Random(f'{day}:{batch}')
    winter=day.month in (12,1,2)
    holiday=day.month==12 and day.day<=25
    seasonal=WINTER if winter else [('road',f'{"SUMMER" if day.month in (6,7,8) else "SEASONAL"} FREIGHT / {tail}') for tail in ('EARLY DISPATCH','LONG MILES','STEADY HANDS','OPEN HIGHWAY','HEAVY IRON','NIGHT CREW','ROAD READY')]
    holiday_pool=CHRISTMAS if holiday else []
    if not holiday and event and event.get('slug') not in ('winter-run','summer-haul','night-shift'):
        label=event['slug'].replace('-',' ').upper()
        holiday_pool=[('truck',f'{label} / {tail}') for tail in ('FREIGHT CREW','NIGHT RUN','LINEHAUL DIVISION','LONG MILES','ROAD CREW','HEAVY IRON')]
    pools=[list(EVERYDAY),list(seasonal),list(holiday_pool)]
    allocation=[0]*5+[1]*4+[2]*4 if holiday_pool else [0]*8+[1]*5
    rng.shuffle(allocation)
    for p in pools:rng.shuffle(p)
    used={x.replace(" / ", " ").upper() for x in used}
    result=[]
    for i,(category,theme) in enumerate(zip(PRODUCTS,allocation)):
        choices=[(symbol,phrase) for symbol,phrase in pools[theme] if phrase.replace(" / ", " ") not in used]
        if not choices: choices=[(symbol,phrase) for symbol,phrase in pools[theme] if phrase not in {x['phrase'] for x in result}]
        if not choices: raise ValueError('Not enough distinct concepts')
        symbol,phrase=choices[0];used.add(phrase.replace(" / ", " "))
        result.append(dict(category=category,symbol=symbol,phrase=phrase,theme=theme,layout=(i+int(hashlib.sha256(f'{day}:{batch}'.encode()).hexdigest()[:4],16))%5))
    return result

def artwork(size, slogan, symbol, layout, font, embroidery=False):
    w,h=size; img=Image.new('RGBA',size); d=ImageDraw.Draw(img)
    # Dark backing plus light lettering stays visible on both dark and light blanks.
    palettes=[('#202a30','#f4e6c9','#bc5a40'),('#172f39','#f4f2e6','#4c9a92'),('#283328','#f5e7c7','#bd824b'),('#292b31','#f2f1ed','#8198ad'),('#382b27','#fff0d5','#b44838')]
    dark,light,accent=palettes[layout%5]
    def xy(x,y):return int(x*w),int(y*h)
    def poly(coords,c):d.polygon([xy(*p) for p in coords],fill=c)
    def line(coords,c,th=.016):d.line([xy(*p) for p in coords],fill=c,width=max(2,int(w*th)),joint='curve')
    def rect(x0,y0,x1,y1,c):d.rectangle([xy(x0,y0),xy(x1,y1)],fill=c)
    def ellipse(x0,y0,x1,y1,c):d.ellipse([xy(x0,y0),xy(x1,y1)],fill=c)
    def text(s,x,y,limit,sz,c):
        f=font(max(8,int(w*sz)))
        while f.size>8 and f.getlength(s)>w*limit:f=font(max(8,f.size-2))
        d.text(xy(x,y),s,font=f,fill=c,anchor='mm')
    # Compact filled emblems are deliberately used for universal contrast.
    if layout==0: poly([(.12,.18),(.5,.09),(.88,.18),(.85,.74),(.5,.91),(.15,.74)],dark)
    elif layout==1: ellipse(.09,.09,.91,.91,dark)
    elif layout==2: d.rounded_rectangle([xy(.08,.14),xy(.92,.86)],radius=int(w*.07),fill=dark)
    elif layout==3: poly([(.08,.23),(.22,.12),(.78,.12),(.92,.23),(.92,.77),(.78,.88),(.22,.88),(.08,.77)],dark)
    else: poly([(.08,.15),(.92,.15),(.85,.85),(.15,.85)],dark)
    text('LINEHAUL OUTFITTERS',.5,.23,.70,.045,light)
    if symbol=='truck':
        rect(.23,.35,.57,.48,light);poly([(.58,.36),(.68,.36),(.77,.43),(.77,.49),(.58,.49)],accent);rect(.62,.38,.68,.42,dark)
        for x in (.31,.66,.73):ellipse(x-.035,.46,x+.035,.53,dark);ellipse(x-.018,.478,x+.018,.512,light)
    elif symbol=='coffee':
        d.rounded_rectangle([xy(.37,.32),xy(.60,.51)],radius=int(w*.025),fill=light);d.arc([xy(.57,.35),xy(.72,.48)],-90,90,fill=accent,width=int(w*.025));line([(.44,.30),(.41,.27)],accent);line([(.53,.30),(.50,.27)],accent)
    elif symbol=='tools':
        line([(.35,.49),(.64,.32)],light,.05);line([(.35,.32),(.64,.49)],accent,.05);ellipse(.31,.28,.40,.36,accent);ellipse(.60,.28,.69,.36,light)
    elif symbol in ('road','snow'):
        poly([(.19,.47),(.39,.29),(.49,.39),(.64,.28),(.81,.47)],accent);poly([(.30,.48),(.48,.40),(.52,.40),(.70,.48)],light);line([(.5,.42),(.5,.50)],dark,.012)
        if symbol=='snow':poly([(.34,.34),(.39,.29),(.45,.35)],light);poly([(.59,.33),(.64,.28),(.69,.33)],light)
    elif symbol=='tree':
        for y in (.29,.35,.41):poly([(.50,y),(.33,y+.10),(.67,y+.10)],light if y==.29 else accent)
        rect(.48,.49,.52,.54,light)
    else:
        rect(.35,.31,.65,.42,light);line([(.38,.34),(.62,.34)],dark);line([(.38,.39),(.62,.39)],dark);rect(.47,.42,.53,.52,accent);ellipse(.43,.49,.57,.56,accent)
    line([(.24,.56),(.76,.56)],accent,.009)
    parts=slogan.split(' / ')
    for i,p in enumerate(parts):text(p,.5,.65+(i-(len(parts)-1)/2)*.10,.70,.09,light)
    text('BUILT FOR THE ROAD',.5,.80,.64,.035,accent if not embroidery else light)
    if img.getbbox() is None:raise ValueError('Blank artwork')
    return img
