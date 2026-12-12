"""Exe simgesini (.ico) Pillow ile çizer: koyu tuş üstünde üç parlayan çubuk."""
import sys

from PIL import Image, ImageDraw


def draw(s):
    im = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([s * .04, s * .04, s * .96, s * .96], radius=s * .2, fill=(36, 33, 58, 255),
                        outline=(70, 66, 104, 255), width=max(1, s // 32))
    for i, (h, col) in enumerate(((.38, (255, 92, 147)), (.62, (255, 138, 92)), (.48, (255, 209, 102)))):
        x0 = s * (.2 + i * .22)
        d.rounded_rectangle([x0, s * (.8 - h), x0 + s * .16, s * .8], radius=s * .05, fill=col + (255,))
    return im


if __name__ == "__main__":
    draw(256).save(sys.argv[1], format="ICO",
                   sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
