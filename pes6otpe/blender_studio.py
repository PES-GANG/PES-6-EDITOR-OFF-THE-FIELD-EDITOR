"""Blender Kit Studio launcher and live file-sync helper for PES 6: OTPE."""

from __future__ import annotations

import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Optional, Tuple

from PIL import Image

from .kit_transformer import build_blender_template_from_pes6


def find_blender_executable() -> Optional[Path]:
    """Locate Blender 4.x/5.x executable on Windows or PATH."""
    on_path = shutil.which("blender")
    if on_path:
        return Path(on_path)

    roots = [
        Path("C:/Program Files/Blender Foundation"),
        Path.home() / "AppData/Local/Programs/Blender Foundation",
    ]
    candidates = []
    for root in roots:
        if root.exists():
            for exe in root.glob("Blender*/blender.exe"):
                candidates.append(exe)
    if candidates:
        candidates.sort(key=lambda p: p.parent.name, reverse=True)
        return candidates[0]
    return None


def launch_blender_kit_studio(
    all_png: Image.Image,
    slot_code: str,
    sleeve_length: str = "short",
    focus_part: str = "PES6_Polera",
    blender_exe: Optional[Path] = None,
) -> Tuple[subprocess.Popen, Path]:
    """Export current all.png to a session file and launch Blender in simplified Kit Studio mode."""
    exe = blender_exe or find_blender_executable()
    if exe is None or not exe.exists():
        raise FileNotFoundError("No se encontró blender.exe en el sistema.")

    work_dir = Path(tempfile.gettempdir()) / "pes6otpe_blender"
    work_dir.mkdir(parents=True, exist_ok=True)
    tex_path = work_dir / f"{slot_code}_{focus_part}.png"
    tpl_img = build_blender_template_from_pes6(all_png.convert("RGB"), focus_part=focus_part)
    tpl_img.save(tex_path, format="PNG")

    addon_path = Path(__file__).resolve().parent / "blender_kit_studio_addon.py"
    if not addon_path.exists():
        raise FileNotFoundError(f"No se encontró el script de Blender: {addon_path}")

    proc = subprocess.Popen(
        [str(exe), "--python", str(addon_path), "--", str(tex_path), sleeve_length, focus_part],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    return proc, tex_path
