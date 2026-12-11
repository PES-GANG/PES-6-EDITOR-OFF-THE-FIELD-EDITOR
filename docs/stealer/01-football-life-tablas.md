# PES 6 Stealer: Football Life 2026/2027 (base PES 2021) → PES 6

Programa aparte **PES 6 Stealer** (Python): copia plantillas de SP Football Life a un equipo del option file de PES 6, y más adelante kits y caras. Módulos: `fl.py` (tablas de FL), `steal.py` (conversión y escritura en el OF), `optionfile.py` (option file de PES 6, port de PES Editor), `gdb.py` (map.txt de kitserver) y `gui.py` (ventana).

## De dónde salen los datos
- **EDIT00000000 de FL (desde la 0.0.6 se lee, con la clave que da el usuario).** Antes: Usa el cifrado de PES 2016-2021 (pesXdecrypter: cabecera de 320 bytes, Mersenne Twister) pero con **clave maestra propia de FL**: ninguna clave pública (PES16…PES21) lo abre. La clave estaría en `FL_2027.exe` (461 MB). Queda pendiente.
- **Sí de las tablas de la base de datos** (`common/etc/pesdb`) que vienen dentro de los `.cpk` del juego. FL Mod Studio las desempaqueta: *5. Ajustes → Las tablas del juego → Desempaquetar* → `%APPDATA%\FL26ModStudio\tables27\common\etc\pesdb` (FL27; `tables26`/`tables` para FL26). También sirve el `common\etc\pesdb` de un mundo construido (`SiderAddons\livecpk\_FL26...`).
- Desde la 0.0.4 el Stealer las lee directo de los `.cpk` del juego (no hace falta Mod Studio): la base completa está en `download\data_s2627.cpk` (3,4 MB) y las versiones más nuevas de Player/Team/PlayerAssignment en `data_s26271/2`; se toma cada tabla del `.cpk` más nuevo que la tenga (mismo orden que el juego). La carpeta de Mod Studio queda como opción.
- Ojo: son los datos **base** de FL. Lo que se edita dentro del juego (o con herramientas que escriben el EDIT) no está ahí.

## Formato de las tablas
Cada `.bin` es un contenedor WESYS: 4 bytes, `"WESYS"`, tamaño comprimido (u32 LE), tamaño real (u32 LE), datos zlib. Algunos (CompetitionKind, SpecialPlayerAssignment) vienen sin comprimir.

| Tabla | Registro | Campos usados |
|---|---|---|
| Player.bin | 312 B | id u32 @8; 4 nombres UTF-8 de 61 B @68 (0 nombre, 1 y 2 camiseta, 3 nombre); campos de bits (abajo) |
| Team.bin | 1532 B | id u32 @8; nombre UTF-8 70 B @368 |
| PlayerAssignment.bin | 16 B | entry, player id, team id, pack: dorsal−1 = `pack & 1023`, orden = `(pack >> 10) & 63` |
| Country.bin | 1420 B | id = bits 10..18; 9 nombres de 70 B @148 (0 español, 1 italiano, **2 inglés**, …) |
| Competition.bin | 36 B | id = `r[5] | r[7]<<8`; área = `r[3]>>3`; código ASCII @8 (`CHILE_D1_LEAGUE`); área 25 = selecciones |
| CompetitionEntry.bin | 12 B | team u32, rowid u32, cs u32: competición = `(cs&255) | ((cs>>>24)<<8)` |

### Jugador: campos de bits
El registro se lee como un entero little-endian; campo = `(valor >> bit) & ((1<<ancho)-1)` + base.

| Campo | bit | ancho | base |
|---|---|---|---|
| Posición registrada (GK CB LB RB DMF CMF LMF RMF AMF LWF RWF SS CF) | 434 | 4 | 0 |
| Ratings por posición (0 no, 1 puede, 2 natural), en ese orden | 350, 468, 318, 474, 414, 456, 466, 460, 464, 472, 476, 478, 470 | 2 | 0 |
| Altura cm / Peso kg / Edad | 216 / 256 / 408 | 7 / 7 / 6 | 100 / 30 / 15 |
| Nacionalidad (id de Country.bin) | 233 | 9 | 0 |
| Pie (0 derecho, 1 zurdo) | 514 | 1 | 0 |
| Uso / precisión pie malo (0-3) | 454 / 462 | 2 | 0 |
| Forma (0-7) / Resistencia a lesiones (0-2) / Estilo (0-31) | 438 / 458 / 155 | 3 / 2 / 5 | 0 |
| 25 habilidades | ver `fl.ABIL_BIT` | 6 | **40** |
| 48 habilidades especiales | ver `fl.SKILL_BIT` | 1 | 0 |

Verificado con los datos: alturas y edades reales, Messi/Salah/Di María/Robben/Haaland zurdos, el dorsal = valor+1 (Vidal 23, Correa 9).

**El orden de plantilla de FL va por puestos (arqueros primero), no es la alineación.** Por eso el once se elige para la formación del equipo de PES 6.

Crédito: los offsets del registro de jugador y de las tablas de competición se tomaron de **FL Mod Studio** (Matozanato y el FL Mod Studio team; licencia libre, partes MIT), que los documenta en su herramienta `playeredit`/`pesdb`, y se comprobaron contra los datos.

## Conversión a PES 6 (`steal.py`)
- **Once titular**: algoritmo húngaro sobre 11 puestos (código de puesto de la formación, alt 0) × jugadores; costo = 100 − nivel + penalización (0 natural, 6 puede jugar, 30 no; 200 arquero fuera del arco o jugador de campo al arco). Puestos 0 GK, 1-7 CB/líbero, 8/15 LB/LWB, 9/16 RB/RWB, 10-14 DM, 17-21 CM, 22 LM, 23 RM, 24-28 AM, 29 LW, 30 RW, 31-35 SS, 36-40 CF.
- **Banco**: primero un arquero, luego por nivel. Si no caben (32 clubes / 23 selecciones), los arqueros después del tercero quedan al final; el resto se informa como "did not fit".
- **Dorsales**: los de FL; si se repiten, el primero libre.
- **Jugadores que ya están en el OF** (opción, por defecto sí): conservan id, cara, pelo, botines y sus selecciones; si estaban en otro club salen de él (entra el primer suplente si era titular). Reglas de coincidencia:
  1. Nombre normalizado (sin tildes ni signos): completo, inicial+apellido, nombre+apellido, apellido solo. Dentro del propio equipo vale cualquiera; fuera, nombre completo con edad ±2, o forma corta con edad ±1, misma nacionalidad y misma línea (arquero/defensa/medio/ataque).
  2. Solo apellido dentro del equipo: nombre de PES 6 de una palabra o misma inicial; edad ±4 (los parches tienen edades atrasadas).
  3. Última pasada dentro del equipo: camiseta casi igual (≤2 letras), o mismo apellido con misma inicial o mismo dorsal, o "gemelo" (mismo dorsal, edad ±1, altura ±3, mismo pie, nacionalidad y línea).
  - Si el apellido no aparece en su nombre/camiseta, se **renombra** al de FL (ej. "J. Fernández" → "Dylan Glaby").
- **Nuevos**: ids libres en este orden: jugadores del propio equipo que se van (solo ids `< 4784`), jugadores sin equipo (`< firstML` = 4414: primero casillas vacías, después copias repetidas de jugadores que ya están en un plantel, después los más débiles) y, solo si no queda otro, ids sin uso (`firstUnused..total` = 4784–4999). Desde la 0.0.13: en la Liga Master los jugadores con id 4784–4999 aparecen con stats en 0/1 (ver `docs/06-lecciones-y-trampas.md` de PES Editor AIo). Sus líneas en `faces/hair/boots/skins map.txt` se comentan (respaldo `map.txt.bak-<fecha>`) para que no hereden la cara del dueño anterior del id.
- **Datos**: nombre (≤15, si no "N. Apellido"), camiseta ASCII mayúsculas, posiciones (≥1 → habilitada; WB si es lateral y también volante o tiene resistencia ≥80), altura (148-211), peso, edad (15-46), nacionalidad (inglés de Country.bin contra `Stats.nation`, con alias Korea/USA/Cabo Verde/Congo DR/North Macedonia/Serbia; si no existe, Free Nationality), pie, lado (lateral/extremo: su lado; volantes ofensivos y delanteros: ambos), pie malo 0-3 → 3/5/7/8, constancia = forma, condición 5, lesiones C/B/A.
- **Habilidades** (aproximadas):

| PES 6 | desde PES 2021 |
|---|---|
| Attack / Defence | Offensive / Defensive Awareness (arquero: ataque ≤35, defensa = media de GK Awareness, Reflexes, Reach) |
| Balance | media(Balance, Physical Contact) |
| Stamina, Speed, Accel | Stamina, Speed, Acceleration |
| Response | media(max(OA,DA), Acceleration, Balance); arquero: media(GK Reflexes, GK Awareness) |
| Agility | media(Balance, Tight Possession, Acceleration) |
| Drib Acc / Drib Spe | Dribbling / media(Dribbling, Speed) |
| S Pass Acc / Spe | Low Pass / (2·Low Pass + Kicking Power)/3 |
| L Pass Acc / Spe | Lofted Pass / media(Lofted Pass, Kicking Power) |
| Shot Acc / Power / Tech | Finishing / Kicking Power / media(Finishing, Ball Control, Curl) |
| FK, Swerve, Heading, Jump, Tech | Place Kicking, Curl, Heading, Jump, Ball Control |
| Aggression | media(Offensive Awareness, Aggression) |
| Mentality | media(Ball Winning, Physical Contact, Aggression) |
| GK | media de las 5 de arquero; jugadores de campo 50 |
| Team Work | media(Low Pass, Stamina, max(OA,DA)) |

- **Especiales** desde skills y umbrales (Dribbling ≥85, Tight Possession ≥85, Finishing ≥84 en delanteros, etc.; ver `steal.specials`).
- Opción **renombrar el equipo** (solo clubes): nombre ASCII y abreviatura de 3 letras.

## Kits de FL
- **Configuración por equipo**: `common/character0/model/character/uniform/team/<id>/<id>_DEF_<kit>_realUni.bin` (120 B), kits `1st`, `2nd`, `3rd`, `GK1st`; `ACL_` = copas continentales; sin `_realUni` (96 B) = kit genérico de colores sin textura. Nombres de textura (16 B, ASCII) en 40 (kit), 56 (`_back`), 72 (`_chest`), 88 (`_leg`), 104 (`_name`). Ej. Singapur (1027): `u1027p1`, `u1027p2`, `u1027g1`.
- **Textura**: `Asset/model/character/uniform/texture/#windx11/<nombre>.ftex`. Kit 2048×2048 (layout PES 2021, el que aceptan los conversores como el de PES Master), `_back`/`_chest` 2048×256, `_leg` 4096×512, `_name` 2048×512.
- **FTEX**: `FTEX`, formato u16 @8 (4 = DXT5 en los kits), ancho @10, alto @12, nº de mips @16; tabla de mips @64 (16 B: offset, tamaño real, tamaño comprimido, índice, nº ftexs, nº de chunks). Cada mip empieza con una entrada de 8 B por chunk (comprimido u16, real u16, offset u32 relativo al mip; bit alto = sin comprimir) y luego los chunks zlib.
- **Dónde están**: actualizaciones en `download\data_s2627*.cpk` (data_s26271 trae 3.444 configs de uniforme y algunas texturas), el grueso en `download\01_smkdb_fa1..6.cpk` (6,7 GB c/u) y `Data\dt*.cpk`. Orden de búsqueda del Stealer: carpetas `cpk.root` de `sider.ini`, `download\data_s*` (más nueva primero), resto de `download`, `Data` (de mayor a menor). Los `.cpk` de FL no vienen comprimidos (sin CRILAYLA).
- Mod Studio guarda la carpeta del juego en `%APPDATA%\FL26ModStudio\settings.json` (`"game"`) y una lista de texturas de kits en `tables27\kit-textures.txt` (2.471).
- **Conversión a PES 6**: por ahora con el conversor web de PES Master (PES 5, PES 6, PES 6 legacy; 512/1024/2048). Usa una tabla de UV propia y un overlay/finish; no copiar su código.

## Pruebas
- `tools/probe.py <OF> <carpeta pesdb> <equipo PES6> <equipo FL> [salida]`: plan, aplica y guarda.
- `tools/shot.py`: ventana completa sin pantalla (capturas, robar Colo-Colo y guardar).
- `tools/selftest.py`: sin archivos del juego (lo corre GitHub Actions antes de compilar).
- Con The Den (copia): Colo-Colo 23 de 27 conservados, U. de Chile 23/24, Palestino 26/27, Boca 27/32, River 27/31, Real Madrid 26/32, Barcelona 26/32.

## Formato CPK (para los kits y para no depender de Mod Studio)
- Cabecera `CPK ` + tabla `@UTF` (si no empieza con `@UTF` está ofuscada: XOR con `m=0x655F`, `m=m*0x4115`). `TocOffset` → bloque `TOC ` con tabla `@UTF` de archivos (`DirName`, `FileName`, `FileSize`, `ExtractSize`, `FileOffset`); offset real = `FileOffset + min(TocOffset, ContentOffset)`.
- Archivos comprimidos: `CRILAYLA` (descompresión hacia atrás, prefijo de 0x100 bytes sin comprimir).
- FL 2027: los pesdb principales y las texturas de kits están en `.cpk` de más de 400 MB (dt12/19/30/32/33/34/40/41/44/70/90); dt15 trae miniaturas de kits (`common/render/thumbnail/uniform/uniNNNN.dds`) y escudos; dt35 los modelos de uniforme.

## Pendiente
- Kits → PES 6: ver `03-kits-pes6.md`.
- Importar una liga completa de una vez.
- Caras (FL usa caras 3D de PES 2021: no se convierten directo a PES 6).
- Clave del EDIT de FL.


## Option file de FL (EDIT00000000), desde la 0.0.6
- Cifrado de PES 2016-2021 (pesXdecrypter, dominio público): cabecera de cifrado de 320 B, cabecera de archivo de **208 B**, luego descripción, logo, datos y serial, cada uno con su flujo Mersenne Twister. Clave maestra de 64 B propia de FL: la trae el `decrypter21.exe` modificado "for football life 2027" (en el offset 14080, donde el original tiene la de PES 2021). El Stealer la busca en el archivo que le den y la guarda en `%APPDATA%\PES6Stealer\fl_key.bin`; no va en el repositorio.
- Datos (layout de PES 2021, como 4ccEditor): `0x60` jugadores editados (u16), `0x64` equipos (u16; 745 en FL 2027); jugadores desde `0x7C` (30.000 × 312 B, solo los editados), equipos desde `0x8ED2FC` (588 B: id @0, nombre UTF-8 70 B @104, sigla @174), entrenadores (88 B), plantillas desde `0x9D4648` (284 B: id del equipo, 40 ids de jugador u32, 40 dorsales u16, 40 B), tácticas (0x274 B).
- En el archivo de Javier (29-11-2026) las 745 plantillas son iguales a las de la base; solo 3 equipos genéricos tienen nombre "-". No hay kits en el EDIT.
