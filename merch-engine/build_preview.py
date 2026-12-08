"""Build bundled local preview assets. Uses Pillow and a deterministic illustrated shirt."""
import json
import math
import random

from PIL import Image, ImageDraw, ImageFilter
from generate_merch import art, lifestyle
from season import ROOT, write_calendar

SHIRT = [(205,109),(285,73),(335,105),(465,105),(515,73),(595,109),
         (715,216),(630,324),(568,280),(582,602),(218,602),(232,280),(170,324),(85,216)]
BOX = [253,143,294,342]
SCENES = {
    "shop": ((65,55,42),(19,20,21),(44,45,45)),
    "steel": ((76,77,76),(28,31,34),(48,55,59)),
    "cab": ((74,56,38),(24,22,23),(49,47,43)),
}


def shirt_surface(path, scene):
    w,h=800,650
    high,low,cloth=SCENES[scene]
    rng=random.Random(scene)
    img=Image.new("RGB",(w,h))
    mask=Image.new("L",(w,h))
    ImageDraw.Draw(mask).polygon(SHIRT,fill=255)
    shadow=mask.filter(ImageFilter.GaussianBlur(19))
    surface=img.load()
    for y in range(h):
        for x in range(w):
            light=math.exp(-((x-410)**2/176000+(y-118)**2/85000))
            texture=rng.uniform(-5,5)
            if mask.getpixel((x,y)):
                cloth_light=10*light + 7*math.sin(.06*x+.019*y)+4*math.cos(.11*x-.035*y)
                cloth_light+=8*math.cos(.029*y+.024*x)*math.exp(-((x-260)/135)**2)
                rgb=[c+cloth_light+texture*.56 for c in cloth]
            else:
                shade=shadow.getpixel((x,max(0,y-14)))*.07
                rgb=[a+(b-a)*light+texture-shade for a,b in zip(low,high)]
            surface[x,y]=tuple(max(0,min(255,int(v))) for v in rgb)
    draw=ImageDraw.Draw(img)
    draw.line(SHIRT+[SHIRT[0]],fill="#555552",width=2)
    draw.arc((330,62,470,154),5,175,fill="#77736b",width=6)
    draw.arc((334,58,466,144),9,171,fill="#252627",width=8)
    draw.line([(224,593),(394,595),(576,593)],fill="#55554f",width=2)
    img.save(path,optimize=True)
    path.with_suffix(".json").write_text(json.dumps({"box":BOX})+"\n")


def main():
    write_calendar()
    target=ROOT/"public/merch"
    sample=art("public",(850,1020),"NIGHT LINE / HAUL CREW","example",None)
    sample.save(target/"linehaul-art.webp",quality=89)
    samples=[("shop","Night Line Haul Crew","NIGHT LINE / HAUL CREW","work-tees",2499,[]),
             ("steel","Mile After Mile","MILE AFTER / MILE","work-tees",2499,[]),
             ("cab","Cold Start Winter Run","COLD START / WINTER RUN","work-tees",2699,["holiday","winter-run"])]
    products=[]
    for index,(scene,title,slogan,category,price,tags) in enumerate(samples,1):
        blank=ROOT/f"assets/mockups/work-tees-{scene}.png"
        shirt_surface(blank,scene)
        filename=f"sample-{scene}.webp"
        design=art("public",(850,1020),slogan,scene,None)
        lifestyle(design,blank,target/filename)
        products.append({"id":f"preview-{index}","title":title,"category":category,
                         "description":"Distressed highway badge on a heavy cotton work tee.",
                         "tags":["public",category,*tags],"images":[{"src":f"/merch/{filename}","variant_ids":[]}],
                         "variants":[{"id":i,"title":f"{color} / {size}","price":price+(350 if size=="2XL" else 0),
                                      "sku":f"LH-{index}{color[0]}{size}"}
                                     for i,(color,size) in enumerate(((c,s) for c in ("Black","Navy") for s in ("S","M","L","XL","2XL")),1)]})
    (target/"preview.json").write_text(json.dumps({"public":products},indent=2)+"\n")


if __name__=="__main__":
    main()
