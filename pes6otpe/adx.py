"""CRI ADX (type 3) pure-Python decoder, read-only AFS reader, and safe afs2fs writer for PES 6.

CRITICAL PES 6 RULE: Never modify .afs archives in-place. All audio overrides are written
exclusively to Kitserver's afs2fs folder: <kitserver>/dat/<archive>.afs/unknow_NNNNN.adx.
"""

from __future__ import annotations

import datetime
import io
import math
import os
import shutil
import struct
import tempfile
import wave
from pathlib import Path

from pes6stealer.gdb import child

# Standard 72-byte silent ADX header+frame used by PES 6 for empty sound entries
SILENT_ADX_72 = (
    b"\x80\x00\x00\x2c\x03\x12\x04\x01\x00\x00\x5d\xc0\x00\x00\x00\x20"
    b"\x01\xf4\x03\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00"
    b"\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00(c)CRI"
    + b"\x00" * 24
)


def is_silent_adx(data: bytes | None) -> bool:
    if not data or len(data) <= 80:
        return True
    return False


def decode_adx_to_wav_bytes(data: bytes) -> bytes:
    """Decode a CRI ADX (encoding type 3, 4-bit ADPCM) buffer into 16-bit PCM WAV bytes."""
    if len(data) < 32 or data[0] != 0x80 or data[1] != 0x00:
        raise ValueError("Not a valid CRI ADX stream")
    data_offset = struct.unpack_from(">H", data, 2)[0] + 4
    encoding = data[4]
    block_size = data[5]
    sample_bitdepth = data[6]
    channels = data[7]
    sample_rate = struct.unpack_from(">I", data, 8)[0]
    total_samples = struct.unpack_from(">I", data, 12)[0]
    highpass_freq = struct.unpack_from(">H", data, 16)[0]

    if encoding != 3 or sample_bitdepth != 4 or channels not in (1, 2) or block_size < 3:
        raise ValueError(f"Unsupported ADX format (enc={encoding}, bits={sample_bitdepth}, ch={channels})")

    # CRI ADX type 3 LPC coefficients
    a = math.sqrt(2.0) - math.cos(2.0 * math.pi * highpass_freq / max(sample_rate, 1))
    b = math.sqrt(2.0) - 1.0
    c = (a - math.sqrt(max(0.0, (a + b) * (a - b)))) / b
    coef1 = int(round(c * 2.0 * 4096.0))
    coef2 = int(round(-(c * c) * 4096.0))

    samples_per_block = (block_size - 2) * 2
    hist1 = [0] * channels
    hist2 = [0] * channels

    pos = data_offset
    out_frames: list[int] = []
    remaining = total_samples

    while remaining > 0 and pos + block_size * channels <= len(data):
        ch_buf = []
        for ch in range(channels):
            scale = struct.unpack_from(">H", data, pos)[0] + 1
            pos += 2
            s1, s2 = hist1[ch], hist2[ch]
            block_out = []
            for _ in range(block_size - 2):
                byte = data[pos]
                pos += 1
                for nib in ((byte >> 4) & 0x0F, byte & 0x0F):
                    if nib >= 8:
                        nib -= 16
                    sample = (nib * scale) + ((coef1 * s1 + coef2 * s2) >> 12)
                    if sample > 32767:
                        sample = 32767
                    elif sample < -32768:
                        sample = -32768
                    s2, s1 = s1, sample
                    block_out.append(sample)
            hist1[ch], hist2[ch] = s1, s2
            ch_buf.append(block_out)

        take = min(samples_per_block, remaining)
        if channels == 1:
            out_frames.extend(ch_buf[0][:take])
        else:
            c0, c1 = ch_buf[0], ch_buf[1]
            for i in range(take):
                out_frames.append(c0[i])
                out_frames.append(c1[i])
        remaining -= take

    pcm = struct.pack(f"<{len(out_frames)}h", *out_frames)
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(channels)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(pcm)
    return buf.getvalue()


def play_adx_bytes(data: bytes) -> None:
    """Decode ADX to WAV and play asynchronously (Windows winsound)."""
    wav_bytes = decode_adx_to_wav_bytes(data)
    if os.name == "nt":
        import winsound

        winsound.PlaySound(None, 0)
        winsound.PlaySound(wav_bytes, winsound.SND_MEMORY | winsound.SND_ASYNC)
    else:
        tmp = os.path.join(tempfile.gettempdir(), "pes6_misc_preview.wav")
        with open(tmp, "wb") as fh:
            fh.write(wav_bytes)


def stop_playback() -> None:
    if os.name == "nt":
        import winsound

        winsound.PlaySound(None, 0)


# --- Read-only AFS & safe afs2fs ---


def afs_count(afs_path: str | Path) -> int:
    p = Path(afs_path)
    if not p.is_file():
        return 0
    with p.open("rb") as fh:
        hdr = fh.read(8)
    if len(hdr) < 8 or hdr[:4] != b"AFS\x00":
        return 0
    return struct.unpack_from("<I", hdr, 4)[0]


def afs_entry(afs_path: str | Path, idx: int) -> bytes | None:
    """Read entry `idx` from a PES 6 .afs archive (strictly read-only)."""
    p = Path(afs_path)
    if idx < 0 or not p.is_file():
        return None
    with p.open("rb") as fh:
        hdr = fh.read(8)
        if len(hdr) < 8 or hdr[:4] != b"AFS\x00":
            return None
        count = struct.unpack_from("<I", hdr, 4)[0]
        if idx >= count:
            return None
        fh.seek(8 + idx * 8)
        off, size = struct.unpack("<II", fh.read(8))
        if off == 0 or size == 0:
            return None
        fh.seek(off)
        return fh.read(size)


def kitserver_dir(game_dir: str) -> str | None:
    return child(game_dir, "kitserver")


def afs2fs_entry_path(game_dir: str, afs_name: str, idx: int) -> Path | None:
    ks = kitserver_dir(game_dir)
    if not ks:
        return None
    dat = child(ks, "dat") or os.path.join(ks, "dat")
    afs_dir = child(dat, afs_name) or os.path.join(dat, afs_name)
    return Path(afs_dir) / f"unknow_{idx:05d}.adx"


def read_sound_entry(game_dir: str, afs_name: str, idx: int) -> tuple[bytes | None, str]:
    """Read audio entry `idx` preferring afs2fs override, falling back to dat/<afs_name>."""
    ks = kitserver_dir(game_dir)
    if ks:
        dat = child(ks, "dat")
        if dat:
            afs_dir = child(dat, afs_name)
            if afs_dir:
                for ext in (".adx", ".bin"):
                    cand = os.path.join(afs_dir, f"unknow_{idx:05d}{ext}")
                    if os.path.isfile(cand):
                        return Path(cand).read_bytes(), "afs2fs"
    dat_dir = child(game_dir, "dat")
    if dat_dir:
        afs_path = os.path.join(dat_dir, afs_name)
        if os.path.isfile(afs_path):
            raw = afs_entry(afs_path, idx)
            if raw is not None:
                return raw, "afs"
    return None, "missing"


def write_afs2fs_adx(game_dir: str, afs_name: str, idx: int, data: bytes) -> Path:
    """Safely write an ADX override into kitserver/dat/<afs_name>/unknow_NNNNN.adx with backup."""
    ks = kitserver_dir(game_dir)
    if not ks:
        raise ValueError(f"Kitserver folder not found inside {game_dir}")
    dat = child(ks, "dat") or os.path.join(ks, "dat")
    afs_dir = child(dat, afs_name) or os.path.join(dat, afs_name)
    os.makedirs(afs_dir, exist_ok=True)
    target = Path(afs_dir) / f"unknow_{idx:05d}.adx"
    if target.exists():
        stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
        shutil.copy2(target, target.with_name(f"{target.name}.bak-{stamp}"))
    target.write_bytes(data)
    return target
