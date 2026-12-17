"""Small deterministic merch art styles and conservative OCR. No paid AI calls."""
from functools import lru_cache
from io import BytesIO
from pathlib import Path
import random
import re
import shutil
import subprocess
from PIL import Image, ImageDraw

AUTO = '__ocr__'
FINISHED = '__finished__'
STYLES = ('hybrid', 'image-only', 'finished', 'text-only', 'native')


@lru_cache(maxsize=512)
def has_lettering(path):
    """Look for lettering on dark and light mock backgrounds; uncertainty is safe."""
    if not shutil.which('tesseract'):
        print('Warning: OCR unavailable; treating unclassified artwork as finished.')
        return True
    try:
        with Image.open(path) as src:
            image = src.convert('RGBA')
            alpha = image.getchannel('A')
            image = image.crop(alpha.point(lambda a: 255 if a > 5 else 0).getbbox() or alpha.getbbox())
            image.thumbnail((1600,1600), Image.Resampling.LANCZOS)
        short_words = []
        for background in ('white', '#171717'):
            words = set()
            rgb = Image.new('RGB',image.size,background)
            rgb.paste(image,mask=image.getchannel('A'))
            data = BytesIO(); rgb.save(data,format='PNG')
            output = subprocess.run(['tesseract','stdin','stdout','--psm','11','tsv'],input=data.getvalue(),stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=15,check=True).stdout.decode('utf-8','replace')
            for line in output.splitlines()[1:]:
                fields = line.split('\t')
                if len(fields) < 12: continue
                token = re.sub(r'[^A-Za-z0-9]','',fields[11]).upper()
                confidence = float(fields[10])
                if len(token) >= 3 and confidence >= 55:
                    return True
                if len(token) >= 2 and confidence >= 45:
                    words.add(token)
            if len(words) >= 2: return True
            short_words.append(words)
        return bool(set.intersection(*short_words))
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        print(f'Warning: OCR could not classify {Path(path).name}: {type(exc).__name__}; preserving artwork.')
        return True


def is_finished(asset):
    path, lettering, _ = asset
    return has_lettering(path) if lettering == AUTO else bool(lettering)


def choose_asset(style, candidates, rng):
    """Try a small sample to avoid scanning a large archive; don't reject a product."""
    if style not in ('hybrid','image-only','finished') or not candidates:
        return None, style if style in ('native','text-only') else 'native'
    # New artwork stays before the legacy library; callers shuffle within each collection.
    if style == 'image-only':
        asset = candidates[0]
        return asset, 'finished' if is_finished(asset) else 'image-only'
    wanted = style == 'finished'
    for asset in candidates[:10]:
        if is_finished(asset) == wanted:
            return asset, style
    asset = candidates[0]
    return asset, 'finished' if is_finished(asset) else 'image-only'


def native_art(phrase, seed):
    """Original spot illustrations in ink-friendly palettes, transparent by default."""
    rng = random.Random(seed)
    phrase = phrase.lower()
    color, accent = rng.choice([('#f4e6c9','#c65b42'),('#b4d6e6','#f1b75d'),('#e1e5d9','#6f938a'),('#e7e0c7','#7786a9')])
    dark = '#202b36'
    im = Image.new('RGBA',(1200,850)); d = ImageDraw.Draw(im)
    if 'coffee' in phrase or 'caffeine' in phrase or 'thermos' in phrase:
        d.rounded_rectangle((250,230,830,670),radius=80,fill=color,outline=dark,width=18)
        d.arc((740,280,1080,580),-90,90,fill=accent,width=60)
        for x in (400,550,700): d.arc((x-55,60,x+55,270),100,260,fill=accent,width=18)
        d.line((210,720,920,720),fill=color,width=24)
    elif 'snow' in phrase or 'winter' in phrase or 'mountain' in phrase or 'grade' in phrase or 'christmas' in phrase:
        d.polygon([(55,690),(340,220),(470,410),(760,90),(1150,690)],fill=color,outline=dark,width=14)
        d.polygon([(600,335),(760,90),(925,360),(775,295),(730,350),(690,290)],fill=accent)
        d.polygon([(80,770),(460,565),(620,565),(1120,770)],fill=dark)
        d.line((580,585,610,665,760,770),fill=accent,width=22)
    elif any(word in phrase for word in ('diesel','iron','gear','engine','steel')):
        for x in (345,755):
            d.rounded_rectangle((x-160,170,x+160,420),radius=20,fill=color,outline=dark,width=16)
            for y in (215,265,315): d.line((x-145,y,x+145,y),fill=accent,width=20)
            d.rounded_rectangle((x-47,405,x+47,665),radius=12,fill=color,outline=dark,width=12)
            d.ellipse((x-105,590,x+105,800),fill=color,outline=dark,width=18)
            d.ellipse((x-47,648,x+47,742),fill=dark)
    else:
        # Stylized road and wheel; no logos or stock backgrounds.
        d.ellipse((275,75,925,725),fill=dark,outline=color,width=35)
        d.ellipse((400,200,800,600),outline=accent,width=24)
        d.ellipse((520,320,680,480),fill=color)
        for angle in (0,60,120,180,240,300):
            import math
            a=math.radians(angle); x=600+235*math.cos(a); y=400+235*math.sin(a)
            d.ellipse((x-24,y-24,x+24,y+24),fill=color)
        d.line((100,770,1100,770),fill=accent,width=24)
    return im.crop(im.getchannel('A').getbbox())
