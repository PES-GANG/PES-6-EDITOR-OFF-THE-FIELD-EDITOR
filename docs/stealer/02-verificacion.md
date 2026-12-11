# Verificación contra PES Editor (Java)

La versión 0.0.2 (Python) se comprobó contra la 0.0.1 (Java, que usa el código de PES Editor AIo) con una copia del option file de The Den Patch 2026-27:

- Leer y guardar sin cambios: archivo idéntico byte a byte al que guarda PES Editor.
- Robar plantillas (con "Keep players" y "Update their abilities"): archivo idéntico byte a byte en 11 casos (Colo-Colo, Boca, U. de Chile, Real Madrid, Palestino, River, Barcelona, Argentina, una selección y clubes sin jugadores en común).
- `map.txt` de faces (UTF-8 con BOM y tildes), hair (cp1252) y boots (ASCII): idénticos salvo la hora del comentario.

Cómo repetirlo: compilar la 0.0.1 (código Java en el proyecto "PES 6 Modder wannabe", `codigo/stealer/`) junto con PES Editor AIo, correr su `editor.FL` y `tools/probe.py` con los mismos argumentos y comparar con `cmp`.

Trampas del port:
- `String.trim/split` de Java no son `strip/split` de Python (`steal.jtrim`, `steal.jsplit`).
- `Math.round(float)` = `floor(x + 0.5)` (`steal.jround`).
- El orden de escritura de los campos importa: varios comparten bytes.
