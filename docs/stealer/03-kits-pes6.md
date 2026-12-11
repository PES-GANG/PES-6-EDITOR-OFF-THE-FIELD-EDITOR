# Kits: de Football Life (PES 2021) a PES 6 (kitserver)

Dos conversores (se elige en la ventana de kits):
- **Mapeo de PES Master** (`pes6stealer/pesmaster.py`, desde la 0.0.5): el programa lo baja de pesmaster.com (o lo lee de una copia del script del conversor que guardó el usuario) a `%APPDATA%\PES6Stealer\pesmaster`. No va en el repositorio.
- **Mapeo propio** (`pes6stealer/kitconv.py`): todos los números en `kitconv.TEMPLATE`.

### Cómo funciona el conversor web de PES Master (`dist/index.*.js`)
- Lista de juegos `{name, gameName, finish, overlay, model, settings, uvs, ratio}`; "PES 6": `finish_pes6.png`, `overlay_pes6.png` (512×512; opción "Tight": `overlay_pes6_tight.png`), `ratio 1` (salida cuadrada, 512/1024/2048). "PES 6 (Legacy)" usa recortes de rectángulos en vez de UV.
- Tabla UV: texto, una línea por vértice `x y u v` (2.667 líneas = 889 triángulos sin índice): `x, y` = posición en la textura PES 6 (0–1, y hacia arriba), `u, v` = punto de la textura PES 2021 (0–1, v hacia arriba). Se dibuja con three.js en una cámara ortográfica.
- Después: 10 pasadas rellenando pixeles vacíos con el promedio de sus vecinos; fondo = color de la textura PES 2021 en (0,641; 0,89) (bajo el cuello); overlay multiplicado; finish encima (alfa).

## Dónde están los kits en FL
- Config por equipo: `common/character0/model/character/uniform/team/<id>/<id>_DEF_<1st|2nd|3rd|GK1st>_realUni.bin` (120 B). Nombres de textura (16 B ASCII): +40 kit, +56 `_back` (números de la espalda, 2048×256, 10 dígitos), +72 `_chest` (números del pecho), +88 `_leg` (**números del short**, no las medias), +104 `_name` (letras A–Z y punto, 2048×512, 2 filas de 14). Config de 96 B = kit de color liso sin textura.
- Textura: `Asset/model/character/uniform/texture/#windx11/<nombre>.ftex` (2048×2048, DXT5).
- Escudo: `common/render/symbol/flag/e_<id de 6 dígitos>_r_ll.png` (512×512), `_r_l`, `_r` (en `Data/dt15_x64.cpk`).

## Plantilla PES 2021 (2048×2048), medida en kits de FL
| Parte | Zona (px) | Orientación |
|---|---|---|
| Frente de la camiseta | x 610–1440, y 930 (hombros) – 1860 (ruedo) | derecho |
| Espalda | x 666–1382, y 13 (ruedo) – 930 (hombros) | girada 180° |
| Mangas | x 0–666 (izq.) y 1382–2048 (der.), y 154–589 | puño en el borde exterior; la línea de arriba de la manga al medio (y ≈ 371) |
| Medias | x 0–461 y 1587–2048, y 1160 (arriba) – 590 (pie) | al revés |
| Short | x 0–600 y 1448–2048, y 1165–1920 | cintura hacia el centro, ruedo en el borde exterior; costado exterior en y ≈ 1565, frente hacia +y |
| Cuello | x 640–1400, y 1870–2048 | |
| Arriba a la izquierda / derecha | muestras de color / marca de PES Master | no se usan |

## Plantilla PES 6 "pes6" (512×256 unidades; all.png 1024×1024 = u×2, v×4)
Fuentes: máscaras de kitserver 6 (`GDB/uni/masks/pes6_nobadge.png`, `pes6_badge.png`), tablas de mini-kits de kserv (`src/kserv_std.cpp`, mismas que `KitRender.java` del editor) y el kit de ejemplo del manual (`docs/kit_badge.jpg`, AC Milan).

| Parte | Zona | Orientación |
|---|---|---|
| Cuerpo | v 0–90, u 0–512 | banda alrededor del cuerpo: frente centrado en u 157,5, espalda en u 413,5; v 0 hombros, v 90 ruedo |
| Short | v 90–160 | dos piernas de 228 (0–228, 228–456); costado exterior en +42, logos frente-exterior; cintura v 90, ruedo v 160 |
| Mangas | v 160–256, u 0–195 y 195–389 | axila en los bordes, arriba de la manga al centro; puño en v 160 |
| Medias (sin parche) | u 389–512, v 160–256 | arriba en u 512, pie hacia u 389; contorno a lo largo de v (dos copias, 160–208 y 208–256) |
| Medias (modelos con parche) | u 389–453 | u 453–512 = parche de la manga |
| u 482–512, v 90–132 | camiseta (máscara roja) | |

config.txt que se escribe: `description`, `model = 33`, `collar = yes`, `name.location = top`, `radar.color`, `shorts.color` (medianas de camiseta y short).

## Pendiente de verificar en el juego
- División frente/espalda y la línea de los hombros; dirección de las medias; qué pierna del short es cuál.
- Calibrar con kits reales del parche (`Kitserver\GDB\uni\<equipo>\pa\all.png`): comparar el all.png convertido con uno hecho a mano.
- Números y letras (`num_back.png` 256×128 paletizado, `font.png` 256×64): no convertidos.

## Paquete .pes6team (Export squad)
Mismo formato que exporta PES Editor AIo (`TeamTransfer.export`, format 1): `team.properties`, `of/club.bin` (clubes, con el nombre de FL), `of/formation.bin`, `of/slots.bin`, `of/numbers.bin`, `players/<slot>.bin`, `gdb/<categoría>/<ruta>` (+ `.png` compañero) de los jugadores que ya estaban en el option file, `gdb/uni/pa|pb|ga/...` (kits convertidos) y `emblem.png`. Se arma sobre una copia del option file con el plantel aplicado; el original no se toca. Comprobado importándolo con el código del editor 0.0.18 (`Package.read` + `apply`).
