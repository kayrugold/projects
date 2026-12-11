"""Draw placement estimates at garment and listing thumbnail scale."""

from PIL import Image, ImageDraw

from linehaul_plan import GARMENTS


def garment_proof(ink, category, garment, placeholder, layer, size):
    width, height = size
    card = Image.new("RGBA", size, "#f6f5f2")
    draw = ImageDraw.Draw(card)
    color = GARMENTS[garment]
    def point(x, y):
        return (round(x * width), round(y * height))

    position = placeholder["position"]
    if category == "stickers":
        cx, cy, print_width = .5, .5, .72
    elif category == "hats":
        draw.rounded_rectangle((*point(.19, .26), *point(.81, .70)), radius=round(height*.16), fill=color)
        draw.ellipse((*point(.18, .57), *point(.82, .81)), fill=color, outline="#454851", width=2)
        cx, cy, print_width = .5, .48, .40
    elif category == "beanies":
        draw.rounded_rectangle((*point(.22, .12), *point(.78, .81)), radius=round(height*.18), fill=color)
        draw.rounded_rectangle((*point(.21, .63), *point(.79, .83)), radius=round(height*.02), fill=color,
                               outline="#50535b", width=2)
        cx, cy, print_width = .5, .73, .45
    else:
        long = category in {"hoodies", "long-sleeves"}
        outer_y, inner_y = (.82, .74) if long else (.36, .38)
        outline = ((.33,.12),(.44,.095),(.56,.095),(.67,.12),(.93,outer_y),(.79,inner_y),
                   (.72,.31),(.73,.91),(.27,.91),(.28,.31),(.21,inner_y),(.07,outer_y))
        draw.polygon([point(x, y) for x, y in outline], fill=color)
        draw.arc((*point(.42,.055), *point(.58,.17)), 5, 175, fill="#62656a", width=2)
        if category == "hoodies" and position.startswith("front"):
            draw.line([point(.37,.76), point(.40,.63), point(.60,.63), point(.63,.76)],
                      fill="#64676b", width=2)
        if category == "pocket-tees":
            draw.rectangle((*point(.55,.30), *point(.66,.47)), outline="#64676b", width=2)
            cx = .605 if position != "right_chest" else .395
            cy = .26 if position == "above_pocket" else .385
            print_width = .085
        else:
            cx, cy, print_width = .5, .44, .36
            if category == "hoodies" and position.startswith("front"):
                cy = .39
    area_width = width * print_width
    area_height = area_width * placeholder["height"] / placeholder["width"]
    px = cx * width + (layer["x"] - .5) * area_width
    py = cy * height + (layer["y"] - .5) * area_height
    draw_width = max(1, round(layer["scale"] * area_width))
    art = ink.resize((draw_width, max(1, round(draw_width * ink.height / ink.width))), Image.Resampling.LANCZOS)
    card.alpha_composite(art, (round(px-art.width/2), round(py-art.height/2)))
    return card.convert("RGB")
