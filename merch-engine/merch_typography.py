"""Deterministic print-ready typography. No external image or AI service."""
from pathlib import Path
import math
import random
from PIL import Image, ImageDraw, ImageFont, ImageOps

ROOT = Path(__file__).resolve().parent.parent
FONTS = [str(ROOT / "assets/fonts/BlackOpsOne-Regular.ttf"), "DejaVuSans-Bold.ttf",
         "DejaVuSerif-Bold.ttf", "DejaVuSansCondensed-Bold.ttf", "LiberationSans-Bold.ttf"]
LAYOUTS = ("arch", "stack", "headline", "footer", "side")
RESAMPLE = Image.Resampling.LANCZOS


def crop(im):
    return im.crop(im.getchannel("A").getbbox())


def ink_palette(image, seed):
    """Sample opaque artwork, prefer light ink with a dark, contrasting outline."""
    rng = random.Random(str(seed)+":ink")
    defaults = [("#f4e6c9","#252321"),("#b4d6e6","#202b36"),("#edc18d","#342523")]
    if image is None: return rng.choice(defaults)
    sample = image.copy()
    sample.thumbnail((100,100))
    pixels = [p[:3] for p in sample.getdata() if p[3] >= 200]
    if not pixels: return rng.choice(defaults)
    sampled = Image.new("RGB", (len(pixels),1)); sampled.putdata(pixels)
    q = sampled.quantize(colors=8)
    colors = [tuple(q.getpalette()[i*3:i*3+3]) for _,i in sorted(q.getcolors(),reverse=True)]
    lum = lambda c: .2126*c[0]+.7152*c[1]+.0722*c[2]
    lights = [c for c in colors if lum(c)>160]
    darks = [c for c in colors if lum(c)<110]
    light = lights[0] if lights else (244,230,201)
    dark = darks[0] if darks else (26,31,38)
    # Alternate cream/dark and dark/cream for variation, both with a strong border.
    return (dark,light) if rng.randrange(4)==0 else (light,dark)


def font_for(seed, size):
    choices = FONTS[:]
    random.Random(str(seed)+":font").shuffle(choices)
    for name in choices:
        try: return ImageFont.truetype(name,size)
        except OSError: continue
    return ImageFont.load_default(size=size)


def lettering(phrase, width, seed, palette, curve=0, max_size=530):
    lines = [line.strip().upper() for line in phrase.split("/") if line.strip()]
    if not lines: raise ValueError("Empty phrase")
    fill, outline = palette
    rendered = []
    for line in lines:
        base = font_for(seed, max_size)
        size = max(12,min(max_size,int(max_size*(width*.92)/max(1,base.getlength(line)))))
        font = font_for(seed,size)
        stroke = max(3,round(size*.045))
        if curve:
            # Individually rotated glyphs along a shallow circular arc.
            radius = width*1.05
            widths = [font.getlength(c) for c in line]
            length = sum(widths)
            angle = -length/(2*radius)
            im = Image.new("RGBA",(width+size*2,size*3+int(width*.18)))
            for char, advance in zip(line,widths):
                angle += advance/(2*radius)
                if char.strip():
                    l,t,r,b = font.getbbox(char,stroke_width=stroke)
                    glyph = Image.new("RGBA",(r-l+8,b-t+8))
                    ImageDraw.Draw(glyph).text((4-l,4-t),char,font=font,fill=fill,stroke_width=stroke,stroke_fill=outline)
                    glyph = glyph.rotate(-curve*math.degrees(angle),resample=Image.Resampling.BICUBIC,expand=True)
                    x = im.width/2+radius*math.sin(angle)
                    y = im.height/2 + curve*radius*(1-math.cos(angle))
                    im.alpha_composite(glyph,(round(x-glyph.width/2),round(y-glyph.height/2)))
                angle += advance/(2*radius)
        else:
            l,t,r,b = font.getbbox(line,stroke_width=stroke)
            im = Image.new("RGBA",(r-l+8,b-t+8))
            ImageDraw.Draw(im).text((4-l,4-t),line,font=font,fill=fill,stroke_width=stroke,stroke_fill=outline)
        rendered.append(crop(im))
    return stack(rendered, max(16,width//80))


def stack(layers,gap=24, horizontal=False):
    if len(layers)==1: return layers[0]
    if horizontal:
        w = sum(p.width for p in layers)+gap*(len(layers)-1)
        h = max(p.height for p in layers)
    else:
        w = max(p.width for p in layers)
        h = sum(p.height for p in layers)+gap*(len(layers)-1)
    out = Image.new("RGBA",(w,h))
    offset = 0
    for p in layers:
        out.alpha_composite(p,(offset,(h-p.height)//2) if horizontal else ((w-p.width)//2,offset))
        offset += (p.width if horizontal else p.height)+gap
    return out


def arrange(phrase,pictures,palette,seed,category,layout=None):
    width = 3000
    wide = category in {"hats","distressed-hats","beanies","mugs","tumblers","cups"}
    rng = random.Random(str(seed)+":layout-v2")
    layout = layout or rng.choice(("side","headline","footer") if wide else LAYOUTS)
    if layout not in LAYOUTS: raise ValueError("Unknown layout")
    if not pictures: return lettering(phrase,width,seed,palette,max_size=650)
    art = [ImageOps.contain(p,(width,2100),method=RESAMPLE) for p in pictures]
    if not phrase: return stack(art)
    lines = [x.strip() for x in phrase.split("/") if x.strip()]
    # Keep the phrase verbatim; use word boundaries rather than inventing words.
    if len(lines)==1 and layout in ("arch","stack") and len(lines[0].split())>=4:
        words=lines[0].split(); n=(len(words)+1)//2
        lines=[" ".join(words[:n])," ".join(words[n:])]
    if layout=="side":
        art = [ImageOps.contain(p,(1300,1250),method=RESAMPLE) for p in pictures]
        words = lines
        if len(words)==1 and len(words[0].split())>=3:
            parts=words[0].split(); n=(len(parts)+1)//2
            words=[" ".join(parts[:n])," ".join(parts[n:])]
        text = lettering(" / ".join(words),1650,seed,palette,max_size=480)
        return stack([stack(art),text] if rng.choice([True,False]) else [text,stack(art)],55,True)
    if wide: art=[ImageOps.contain(p,(width,1000),method=RESAMPLE) for p in art]
    if layout in ("arch","stack") and len(lines)>1:
        top=lettering(lines[0],width,seed,palette,curve=1 if layout=="arch" else 0)
        bottom=lettering(" / ".join(lines[1:]),width,seed,palette,curve=-1 if layout=="arch" else 0)
        return stack([top,*art,bottom],32)
    text=lettering(" / ".join(lines),width,seed,palette,curve=1 if layout=="arch" else 0)
    return stack([*art,text] if layout=="footer" else [text,*art],35)
