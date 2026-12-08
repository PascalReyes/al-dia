"""Genera los íconos de la app (icons/icono-192.png e icons/icono-512.png).

Diseño: fondo azul con un check blanco ("Estás al día"). El check queda dentro
de la zona segura central, así sirve también como ícono "maskable" de Android.
Solo usa la librería estándar. Uso: python scripts/generar_iconos.py
"""
import struct
import zlib
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
FONDO = (29, 78, 216)       # azul (#1d4ed8), el acento de la app
TRAZO = (255, 255, 255)
# Check en coordenadas relativas (0 a 1), dentro del 60 % central
PUNTOS = [(0.30, 0.52), (0.44, 0.66), (0.71, 0.37)]
GROSOR = 0.085
MUESTRAS = 3                 # suavizado de bordes (3x3 muestras por píxel)


def distancia_a_segmento(px, py, ax, ay, bx, by):
    dx, dy = bx - ax, by - ay
    t = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / (dx * dx + dy * dy)))
    return ((px - ax - t * dx) ** 2 + (py - ay - t * dy) ** 2) ** 0.5


def cobertura(x, y, lado):
    """Fracción del píxel cubierta por el check (0 a 1)."""
    dentro = 0
    for i in range(MUESTRAS):
        for j in range(MUESTRAS):
            px = (x + (i + 0.5) / MUESTRAS) / lado
            py = (y + (j + 0.5) / MUESTRAS) / lado
            d = min(distancia_a_segmento(px, py, *PUNTOS[k], *PUNTOS[k + 1]) for k in range(len(PUNTOS) - 1))
            dentro += d <= GROSOR / 2
    return dentro / MUESTRAS ** 2


def png(lado):
    filas = bytearray()
    for y in range(lado):
        filas.append(0)  # sin filtro
        for x in range(lado):
            a = cobertura(x, y, lado)
            filas.extend(round(f * (1 - a) + t * a) for f, t in zip(FONDO, TRAZO))

    def bloque(tipo, datos):
        return struct.pack(">I", len(datos)) + tipo + datos + struct.pack(">I", zlib.crc32(tipo + datos))

    cabecera = struct.pack(">IIBBBBB", lado, lado, 8, 2, 0, 0, 0)  # RGB de 8 bits
    return (b"\x89PNG\r\n\x1a\n" + bloque(b"IHDR", cabecera)
            + bloque(b"IDAT", zlib.compress(bytes(filas), 9)) + bloque(b"IEND", b""))


if __name__ == "__main__":
    carpeta = RAIZ / "icons"
    carpeta.mkdir(exist_ok=True)
    for lado in (192, 512):
        (carpeta / f"icono-{lado}.png").write_bytes(png(lado))
        print(f"icons/icono-{lado}.png")
