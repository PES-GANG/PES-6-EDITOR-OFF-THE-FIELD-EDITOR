# Guía de Creación Automática de Kits para PES 6 (`PES 6: OTPE`)

Esta guía está pensada para que **cualquier asistente/chat o script** pueda generar kits completos de **Pro Evolution Soccer 6 (Kitserver 6 / `kserv`)** sin errores gráficos in-game, usando el motor de `pes6otpe`.

---

## 1. Reglas Críticas de Kitserver 6 (Obligatorias)

Si no se cumplen estas 3 reglas, PES 6 mostrará **errores gráficos** aunque el kit se vea bien en el editor:

1. **`all.png` debe ser 32-bit `RGBA` (`1024×1024` HD o `512×256`):**
   - **Nunca** guardar `all.png` en 24-bit `RGB` sin canal alfa. Si se guarda sin canal alfa, `kserv` lo dibuja **completamente negro** en la pantalla de Selección de Uniforme.
2. **`font.png`, `num_back.png` y `num_shorts.png` deben ser PNG indexado de 4 bits (`bit_depth=4`, `color_type=3`, paleta de 16 colores `PLTE` + `tRNS` de 16 bytes, índice `0` transparente):**
   - `font.png`: `256×64`, grilla de **2 filas × 14 columnas** (`ABCDEFGHIJKLMNOPQRSTUVWXYZ. `).
   - `num_back.png`: `256×128`, grilla de **2 filas × 5 columnas** (`01234` arriba, `56789` abajo).
   - `num_shorts.png`: `256×128`, misma grilla `0-9` con rampa de alfa canónica en los 16 índices (`0..1` transparente, `2..15` alfa `21..255`) para `shorts.num-pal.<slot>`.
   - **Nunca** guardarlos como 32-bit `RGBA` ni como PNG de 8 bits con 255 colores: `kserv.dll` (`ApplyDIBTo4Bit` / `ApplyPalFromDIB`) solo copia las primeras **16 entradas de paleta** (`0x40` bytes) y trunca índices de 8 bits con `idx & 0x0F`, lo que corrompe o hace desaparecer los dorsales in-game.
   - `pes6otpe.kit_builder.export_kit_folder()` ya aplica `_save_pes6_mono_ramp_png()` (font/num_back) y `_save_pes6_shorts_pal_png()` automáticamente.
3. **Grillas de glifos (verificado con kits reales del PECH y Den Patch y con el código de `kitserver6`):**
   - `num_back.png` / `num_shorts.png`: celdas de **32×64**; `0-4` en la fila de arriba y `5-9` en la de abajo, **solo en `x = 0..160`** (la mitad derecha queda vacía). Si se reparten los 5 dígitos en los 256 px, el juego lee celdas vacías y el dorsal no aparece o sale otro número.
   - `font.png`: 14 columnas × 2 filas (`≈18,3 × 32` px), letras de ~21 px alineadas abajo.
   - Los glifos deben llenar la celda y contrastar con el color de la camiseta (un dorsal blanco sobre camiseta blanca "no existe").
   - **`font.png` y `num_back.png` = UN solo color + rampa de 16 alfas** (índice `0` transparente, `1..15` el mismo RGB con alfa creciente hasta `255`). Así son **todos** los kits reales del PECH revisados (Vélez, River, Independiente, Unión, Platense…). **Nunca** contorno de otro color: con solo 16 entradas el contorno y los bordes se mezclan en tonos sueltos y el nombre sale como manchas ilegibles (caso Brujas de Salamanca: blanco con borde verde oscuro; Colchagua: negro con borde blanco).
   - Todas las letras con la misma altura de mayúscula (una `J` o `Q` con descendente no debe sobresalir).
   - `kserv` **no tiene clave `font`**: carga `font.png` por nombre fijo. `shirt.number.location` es el número **frontal**: en **clubes va `off`** (todos los kits reales del PECH); `center|topright` solo para selecciones.
4. **`config.txt` en codificación `windows-1252` con saltos `\r\n`:**
   - Debe incluir:
     ```ini
     description = "Nombre del Uniforme"
     model = 33
     collar = yes
     name.location = top
     name.shape = type1
     shirt.number.location = off      # número FRONTAL: off en clubes; center|topright solo selecciones
     shorts.number.location = left
     radar.color = FFFFFF
     shorts.color = FFFFFF
     numbers = "num_back.png"
     shorts.num-pal.pa = "num_shorts.png"
     ```

---

## 2. Mapa de Coordenadas UV de PES 6 (`512×256` normalizado)

- **Cuerpo Polera:** `v = 0..90`, `u = 0..512` (Frente centrado en `u = 157.5`, Espalda centrada en `u = 413.5`)
- **Short:** `v = 90..160`, `u = 0..456` (Pierna derecha `0..228`, Pierna izquierda `228..456`)
- **Mangas:** `v = 160..256`, `u = 0..195` (izq) y `u = 195..389` (der); puño en `v = 160`, hombro en `v = 252`
- **Medias:** `v = 160..256`, `u = 389..512` (arriba en `u = 512`, pie en `u = 389`)

---

## 3. Cómo generar un kit automáticamente en Python (Plantilla Legible → PES 6)

La forma más limpia y sin distorsiones de construir un kit desde una foto o diseño es dibujar sobre la plantilla legible de `2048×1536` (`SHEET_BOXES`) y transformarla con `transform_sheet_to_pes6` + `export_kit_folder`:

```python
from pathlib import Path
from PIL import Image, ImageDraw
from pes6otpe.kit_builder import QuickKitParams, export_kit_folder
from pes6otpe.kit_transformer import (
    SHEET_BOXES,
    generate_photoshop_template,
    transform_sheet_to_pes6,
)

# 1. Crear hoja base 2048x1536
sheet = generate_photoshop_template(with_subtle_guides=False)
draw = ImageDraw.Draw(sheet)

# 2. Pintar cada prenda dentro de su recuadro en SHEET_BOXES:
#    "front", "back", "sleeve_l", "sleeve_r", "shorts", "socks"
primary = (255, 255, 255)
accent = (20, 40, 140)
for key in ("front", "back", "sleeve_l", "sleeve_r"):
    draw.rectangle(SHEET_BOXES[key], fill=primary)
for key in ("shorts", "socks"):
    draw.rectangle(SHEET_BOXES[key], fill=accent)

# (Aquí puedes pegar escudos, marcas y sponsors RGBA con sheet.paste(..., mask=...))

# 3. Transformar a all.png (1024x1024) y exportar carpeta lista para Kitserver 6
all_png, _ = transform_sheet_to_pes6(sheet, out_w=1024, out_h=1024, seam_blend=8.0)

params = QuickKitParams(
    slot_code="pa",
    slot_label="Mi Equipo (Local)",
    description="Mi Equipo (pa)",
    base_color=primary,
    shorts_color=accent,
    socks_color=accent,
    font_fill_color=accent,
    font_outline_width=0,  # sin contorno: PES 6 usa 1 color + alfa
    generate_font_files=True,
    collar=True,
    model=33,
    name_location="top",
    name_shape="type1",
    shirt_number_location="off",  # clubes sin número adelante
    shorts_number_location="left",
)

export_kit_folder(Path("salida/pa"), all_png, params)
```

Al usar `export_kit_folder()`, obtendrás automáticamente:
- `all.png` (`RGBA 1024×1024`)
- `config.txt` (`windows-1252`)
- `font.png` (`P` 4-bit `256×64`, 1 color + rampa de 16 alfas)
- `num_back.png` (`P` 4-bit `256×128`, 1 color + rampa de 16 alfas)
- `num_shorts.png` (`P` 4-bit `256×128`, 16 colores + `tRNS` rampa de alfa)
