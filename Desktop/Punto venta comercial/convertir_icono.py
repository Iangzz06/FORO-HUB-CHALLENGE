# -*- coding: utf-8 -*-
"""Genera logo.png, logo_panel.png, icono.png e icono.ico a partir de mi_logo.png"""
from pathlib import Path
from PIL import Image

AQUI = Path(__file__).resolve().parent
origen = AQUI / "mi_logo.png"
if not origen.exists():
    raise SystemExit("No encuentro mi_logo.png junto a este script.")

im = Image.open(origen).convert("RGBA")
bbox = im.split()[3].getbbox()          # recorta bordes transparentes
if bbox:
    im = im.crop(bbox)
lado = max(im.size)                      # lo deja cuadrado, sin deformar
cuadro = Image.new("RGBA", (lado, lado), (0, 0, 0, 0))
cuadro.paste(im, ((lado - im.width) // 2, (lado - im.height) // 2), im)

for nombre, px in (("logo.png", 600), ("logo_panel.png", 600), ("icono.png", 256)):
    cuadro.resize((px, px), Image.LANCZOS).save(AQUI / nombre, "PNG")

cuadro.resize((256, 256), Image.LANCZOS).save(
    AQUI / "icono.ico", format="ICO",
    sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
print("Listo: logo.png, logo_panel.png, icono.png e icono.ico creados.")
