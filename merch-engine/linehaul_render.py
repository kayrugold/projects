"""Transparent Linehaul compositions using the site's OFL typefaces."""

from collections import Counter
import math
import random
from functools import lru_cache

from PIL import Image, ImageChops, ImageColor, ImageDraw, ImageFilter, ImageFont

from season import ROOT

FONTS = {"industrial": "BlackOpsOne-Regular.ttf", "condensed": "Oswald.ttf", "mono": "JetBrainsMono.ttf"}
PALETTES = {
    "heritage": ("#f6e4bf", "#eeb066"),
    "winter": ("#e8f7ff", "#91d1ee"),
    "christmas": ("#fff1d9", "#f09472"),
    "reflective": ("#fff4de", "#f6cd78"),
}
INK = "#20262d"


@lru_cache(maxsize=128)
def font(face, size):
    return ImageFont.truetype(str(ROOT / "public/merch" / FONTS[face]), size)


def fitted(draw, value, face, width, maximum):
    lo, hi = 8, maximum
    while lo < hi:
        size = (lo + hi + 1) // 2
        if draw.textlength(value, font=font(face, size)) <= width:
            lo = size
        else:
            hi = size - 1
    return font(face, lo)


def visible_bounds(image):
    return image.getchannel("A").point(lambda alpha: 255 if alpha >= 48 else 0).getbbox()


def validate_art(image):
    if image.mode != "RGBA":
        raise ValueError("Artwork must have an RGBA alpha channel")
    alpha = image.getchannel("A")
    box = alpha.getbbox()
    if not box or alpha.getextrema()[0] != 0:
        raise ValueError("Artwork needs visible ink and transparent pixels")
    silhouette = alpha.crop(box).point(lambda value: 255 if value >= 230 else 0)
    if silhouette.histogram()[255] >= silhouette.width * silhouette.height * .96:
        raise ValueError("Artwork has an opaque rectangular silhouette")
    return box


def trimmed(image):
    original = validate_art(image)
    box = visible_bounds(image)
    if not box:
        raise ValueError("Artwork is too faint to place on a garment")
    left, top, right, bottom = box
    fringe = max(2, round(max(right - left, bottom - top) * .01))
    return image.crop((max(original[0], left - fringe), max(original[1], top - fringe),
                       min(original[2], right + fringe), min(original[3], bottom + fringe)))


def has_flat_panel(image, bounds):
    """Flag large fields of nearly uniform, opaque ink behind the design."""
    sample = image.crop(bounds)
    sample.thumbnail((128, 128), Image.Resampling.BOX)
    opaque = sample.getchannel("A").filter(ImageFilter.MinFilter(7))
    tones = Counter((red // 24, green // 24, blue // 24)
                    for (red, green, blue, _), alpha in zip(sample.getdata(), opaque.getdata()) if alpha >= 230)
    return max(tones.values(), default=0) >= sample.width * sample.height * .35


def landing(image, maximum):
    """Fit with padding using the source pixels available for production."""
    copy = image.copy()
    copy.thumbnail(maximum, Image.Resampling.LANCZOS)
    return copy


def title_lines(draw, words, width, y, step, face, color, limit=.81, max_size=.11):
    for index, word in enumerate(words):
        print_font = fitted(draw, word, face, width * limit, round(width * max_size))
        draw.text((width / 2, y + index * step), word, font=print_font, fill=color, anchor="mm")


def arc_text(image, text, face, color, center, radius, max_size, span=1.3):
    draw = ImageDraw.Draw(image)
    typeface = fitted(draw, text, face, radius * span, max_size)
    lengths = [typeface.getlength(glyph) for glyph in text]
    offset = -sum(lengths) / 2
    for glyph, length in zip(text, lengths):
        angle = (offset + length / 2) / radius
        offset += length
        if glyph.isspace():
            continue
        tile_size = typeface.size * 3
        tile = Image.new("RGBA", (tile_size, tile_size))
        ImageDraw.Draw(tile).text((tile_size / 2, tile_size / 2), glyph, font=typeface, fill=color, anchor="mm")
        tile = tile.rotate(-math.degrees(angle), Image.Resampling.BICUBIC, expand=True)
        x = center[0] + math.sin(angle) * radius
        y = center[1] - math.cos(angle) * radius
        image.alpha_composite(tile, (round(x - tile.width / 2), round(y - tile.height / 2)))


def distress(image, seed):
    alpha = image.getchannel("A")
    rng = random.Random(seed)
    mask = Image.new("L", image.size, 255)
    draw = ImageDraw.Draw(mask)
    width, height = image.size
    for _ in range(width):
        x, y = rng.randrange(width), rng.randrange(height)
        draw.line((x, y, x + rng.randint(3, 14), y + 2), fill=0, width=rng.randint(1, 4))
    image.putalpha(ImageChops.multiply(alpha, mask))


def cap_art(draw, layout, words, light, accent):
    # The cap profile uses a 1600 × 560 artboard with open shapes for stitching.
    def label(text, x, y, limit, maximum, color, face="industrial"):
        draw.text((x, y), text, font=fitted(draw, text, face, limit, maximum), fill=color, anchor="mm")

    if layout == "cap-lettering":
        title_lines(draw, words, 1600, 280 - (len(words) - 1) * 106, 212, "industrial", light, .91, .17)
    elif layout == "cap-crest":
        if words == ["LINEHAUL", "FREIGHT CO."]:
            light, accent = "#fff0d0", "#eba94a"
        draw.polygon([(183, 102), (615, 102), (800, 46), (985, 102), (1417, 102),
                      (1370, 349), (800, 525), (230, 349)], outline=accent, width=22)
        label(words[0], 800, 232 if len(words) > 1 else 282, 1065, 208, light)
        if len(words) > 1:
            label(words[1], 800, 394, 620, 95, accent, "condensed")
    elif layout == "cap-shop":
        draw.arc((550, 25, 1050, 525), 42, 138, fill=accent, width=23)
        draw.arc((550, 25, 1050, 525), 222, 318, fill=accent, width=23)
        draw.line((684, 392, 918, 157), fill=accent, width=42)
        draw.line((916, 392, 682, 157), fill=accent, width=42)
        for polygon in (
            [(886, 181), (888, 127), (932, 104), (909, 149), (931, 171), (974, 146), (952, 191)],
            [(714, 181), (712, 127), (668, 104), (691, 149), (669, 171), (626, 146), (648, 191)],
        ):
            draw.polygon(polygon, fill=accent)
        label(words[0], 351, 270, 325, 149, light, "condensed")
        label(words[-1], 1249, 270, 325, 149, light, "condensed")
    else:
        draw.polygon([(688, 59), (912, 59), (963, 142), (1012, 142), (1032, 272),
                      (1083, 272), (1083, 401), (517, 401), (517, 272), (568, 272),
                      (588, 142), (637, 142)], outline=light, width=28)
        draw.polygon([(683, 125), (779, 125), (779, 206), (642, 206)], fill=accent)
        draw.polygon([(821, 125), (917, 125), (958, 206), (821, 206)], fill=accent)
        draw.rounded_rectangle((714, 246, 886, 401), radius=23, outline=light, width=21)
        for x in (760, 800, 840):
            draw.line((x, 280, x, 369), fill=light, width=19)
        draw.rounded_rectangle((556, 296, 665, 340), radius=10, fill=accent)
        draw.rounded_rectangle((935, 296, 1044, 340), radius=10, fill=accent)
        for points in (
            [(213, 254), (473, 254), (499, 286), (249, 286)],
            [(1101, 286), (1127, 254), (1387, 254), (1351, 286)],
            [(282, 320), (473, 320), (499, 352), (318, 352)],
            [(1101, 352), (1127, 320), (1318, 320), (1282, 352)],
        ):
            draw.polygon(points, fill=accent)
        draw.line((394, 415, 1206, 415), fill=light, width=18)
        label(" ".join(words), 800, 493, 1174, 100, light, "condensed")


def native(design, profile):
    width, height = profile["canvas"]
    image = Image.new("RGBA", (width, height))
    draw = ImageDraw.Draw(image)
    light, accent = PALETTES[design["palette"]]
    face = design["font"]
    words = design["slogan"].split(" / ")
    layout = design["layout"]
    if profile["placement"] == "chest" and len(words) == 1 and len(words[0]) > 17:
        tokens = words[0].split()
        if len(tokens) > 1:
            split = min(range(1, len(tokens)), key=lambda i: abs(len(" ".join(tokens[:i])) -
                                                                 len(" ".join(tokens[i:]))))
            words = [" ".join(tokens[:split]), " ".join(tokens[split:])]
    line = max(6, round(width * .014))
    if profile["placement"] == "pocket-safe":
        title_lines(draw, words, width, height * (.5 if len(words) == 1 else .31), height * .37,
                    "industrial", light, .94, height * .46 / width)
    elif profile["placement"] == "embroidery" and layout.startswith("cap-"):
        cap_art(draw, layout, words, light, accent)
    elif profile["placement"] == "embroidery":
        # Short, bold lettering works on the small embroidery field.
        ornament = layout in {"compact-emblem", "compact-stripes"}
        title_lines(draw, words, width, height * (.44 if ornament else .5) - (len(words) - 1) * height * .17,
                    height * .34, "industrial", light, .90, height * .40 / width)
        if layout == "compact-emblem":
            x, y = width * .50, height * .81
            radius = height * .088
            draw.polygon(((x, y - radius), (x + radius, y), (x, y + radius), (x - radius, y)), fill=accent)
        elif layout == "compact-stripes":
            y = height * .80
            for x in (width * .38, width * .52):
                draw.polygon(((x + line, y), (x + width * .10, y),
                              (x + width * .10 - line, y + line * 2), (x, y + line * 2)), fill=accent)
    elif layout == "highway-shield":
        points = [(width*x, height*y) for x, y in
                  ((.12,.16),(.28,.12),(.50,.17),(.72,.12),(.88,.16),(.86,.67),(.72,.84),(.5,.91),(.28,.84),(.14,.67))]
        draw.polygon(points, fill=INK if profile["placement"] == "sticker" else None, outline=light, width=line)
        if profile["placement"] == "sticker":
            draw.line((width * .28, height * .70, width * .72, height * .70), fill=accent, width=line)
        top = .37 if profile["placement"] == "sticker" else .50 - (len(words) - 1) * .095
        title_lines(draw, words, width, height * top, height * .19, face, light, .67, .145)
    elif layout == "round-stamp":
        diameter = min(width, height) * .84
        x, y = (width - diameter) / 2, (height - diameter) / 2
        draw.ellipse((x, y, x + diameter, y + diameter),
                     fill=INK if profile["placement"] == "sticker" else None, outline=accent, width=line)
        header, *body = words
        arc_text(image, header, face, accent, (width / 2, y + diameter * .62),
                 diameter * .44, round(width * .14), span=1.65)
        if body:
            title_lines(draw, body, width, height * .56, height * .13, face, light, .67, .145)
        else:
            center = (width / 2, height * .54)
            radius = width * .06
            draw.polygon([(center[0], center[1] - radius), (center[0] + radius, center[1]),
                          (center[0], center[1] + radius), (center[0] - radius, center[1])], fill=light)
        if profile["placement"] == "sticker":
            draw.line((width * .34, height * .70, width * .66, height * .70), fill=accent, width=line)
    else:
        sticker = profile["placement"] == "sticker"
        foreground = INK if sticker else light
        step = .145 if sticker else .20
        title_lines(draw, words, width, height * .39, height * step, face, foreground, .85, .16)
        if layout == "road-stripes" or sticker:
            y = height * (.49 + step * (len(words) - 1) if sticker else .76)
            for index in range(3):
                x = width * (.24 + .18 * index)
                draw.polygon(((x,y),(x+width*.13,y),(x+width*.115,y+line),(x-width*.015,y+line)), fill=accent)
        if layout == "industrial-stack":
            distress(image, design["slogan"])
    return trimmed(image)


def cohesive_sticker(image):
    """Give all artwork elements a shared opaque silhouette and transparent exterior."""
    alpha = image.getchannel("A").point(lambda value: 255 if value >= 48 else 0)
    width, height = image.size
    pixels = alpha.tobytes()
    extremes = []
    for y in range(height):
        row = pixels[y * width:(y + 1) * width]
        first, last = row.find(b"\xff"), row.rfind(b"\xff")
        if first >= 0:
            extremes.extend(((first, y), (last, y)))
    if not extremes:
        raise ValueError("Sticker artwork contains no visible ink")

    def chain(points):
        edge = []
        for point in points:
            while len(edge) >= 2:
                a, b = edge[-2:]
                if (b[0] - a[0]) * (point[1] - a[1]) > (b[1] - a[1]) * (point[0] - a[0]):
                    break
                edge.pop()
            edge.append(point)
        return edge

    points = sorted(set(extremes))
    hull = chain(points)[:-1] + chain(reversed(points))[:-1] if len(points) > 1 else points
    border = max(2, round(min(width, height) * .045))
    mask = Image.new("L", (width + (border + 1) * 2, height + (border + 1) * 2))
    hull = [(x + border + 1, y + border + 1) for x, y in hull]
    draw = ImageDraw.Draw(mask)
    if len(hull) >= 3:
        draw.polygon(hull, fill=255)
    if len(hull) >= 2:
        draw.line(hull + hull[:1], fill=255, width=2 * border, joint="curve")
    for x, y in hull:
        draw.ellipse((x - border, y - border, x + border, y + border), fill=255)
    backing = max(("#fff2d8", INK), key=lambda color: garment_contrast(image, color))
    sticker = Image.new("RGBA", mask.size, backing)
    sticker.alpha_composite(image, (border + 1, border + 1))
    sticker.putalpha(mask)
    return sticker.crop(mask.getbbox())


def render(design, profile, artwork=None):
    image, source_width = render_design(design, profile, artwork)
    if profile["placement"] != "sticker":
        return image, source_width
    sticker = cohesive_sticker(image)
    return sticker, math.floor(source_width * sticker.width / image.width)


def render_design(design, profile, artwork=None):
    if design["mode"] == "native":
        image = native(design, profile)
        return image, image.width
    source = trimmed(artwork)
    if design["mode"] == "premium":
        return source, source.width
    max_width, max_height = profile["canvas"]
    light, accent = PALETTES[design["palette"]]
    words = design["slogan"].split(" / ")
    stacked = design["layout"] == "hybrid-stack"
    # Ignore faint export speckles when positioning the illustration, while
    # retaining a margin of original soft alpha around its visible edges.
    illustration = landing(source, (round(max_width * .90), round(max_height * .72)))
    width = min(max_width, max(illustration.width, round(illustration.height * .82)))
    gap = max(4, round(width * .028))
    layout_font = design["font"]
    if stacked:
        step = round(width * .116)
        heading = Image.new("RGBA", (width, step * (len(words) + 1)))
        heading_draw = ImageDraw.Draw(heading)
        heading_draw.line((width * .30, gap, width * .70, gap), fill=accent, width=max(3, round(width * .008)))
        title_lines(heading_draw, words, width, step, step, layout_font, light, .96, .135)
    else:
        heading = Image.new("RGBA", (width, round(width * .33)))
        arc_text(heading, " ".join(words), "condensed", light,
                 (width / 2, width * .70), width * .61, round(width * .15))
    heading = trimmed(heading)
    pieces = (illustration, heading) if stacked else (heading, illustration)
    if design.get("artwork", {}).get("brand_credit") and "LINEHAUL" not in design["slogan"].upper():
        credit = Image.new("RGBA", (width, round(width * .08)))
        ImageDraw.Draw(credit).text((width / 2, credit.height / 2), "LINEHAUL OUTFITTERS",
                                    fill=accent, font=font("mono", round(width * .034)), anchor="mm")
        pieces = (*pieces, trimmed(credit))
    image = Image.new("RGBA", (width, sum(piece.height for piece in pieces) + gap * (len(pieces)-1)))
    top = 0
    for piece in pieces:
        image.alpha_composite(piece, ((width - piece.width) // 2, top))
        top += piece.height + gap
    image = trimmed(image)
    # Relative illustration scale, measured in the final cropped composition.
    return image, math.floor(image.width * source.width / illustration.width)


def garment_contrast(image, garment):
    """Median WCAG-style contrast across visible ink, sampled for product QC."""
    sample = landing(image, (96, 96))
    def luminance(rgb):
        channels = [v / 255 for v in rgb]
        return sum(w * (x / 12.92 if x <= .04045 else ((x + .055) / 1.055) ** 2.4)
                   for w, x in zip((.2126, .7152, .0722), channels))
    cloth = luminance(ImageColor.getrgb(garment))
    values = sorted((max(cloth, lum) + .05) / (min(cloth, lum) + .05)
                    for r, g, b, a in sample.getdata() if a >= 180
                    for lum in [luminance((r, g, b))])
    return values[len(values) // 2] if values else 1.0
