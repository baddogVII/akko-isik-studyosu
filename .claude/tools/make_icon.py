"""Exe simgesini (.ico) Pillow ile çizer: koyu çekirdek ve altın-kehribar korona halkası (Eclypse)."""
import sys

from PIL import Image, ImageDraw, ImageFilter


def draw(s):
    big = s * 4                                    # yumuşak kenarlar için büyük çizip küçült
    im = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    glow = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    g = ImageDraw.Draw(glow)
    c = big / 2
    g.ellipse([c - big * .46, c - big * .46, c + big * .46, c + big * .46], fill=(255, 122, 26, 150))
    glow = glow.filter(ImageFilter.GaussianBlur(big * .05))
    im.alpha_composite(glow)
    d = ImageDraw.Draw(im)
    d.ellipse([c - big * .38, c - big * .38, c + big * .38, c + big * .38], fill=(245, 183, 0, 255))
    d.ellipse([c - big * .35, c - big * .35, c + big * .35, c + big * .35], fill=(255, 214, 102, 255))
    d.ellipse([c - big * .31, c - big * .31, c + big * .31, c + big * .31], fill=(11, 13, 18, 255))
    return im.resize((s, s), Image.LANCZOS)


if __name__ == "__main__":
    draw(256).save(sys.argv[1], format="ICO",
                   sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
