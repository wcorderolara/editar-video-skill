"""Masteriza una pieza terminada (reel, Short, sección suelta): normaliza el audio en dos pasadas con loudnorm lineal
sin recodificar el vídeo, y verifica el resultado antes de entregarlo.

Comprueba: resolución, fps y códecs; sonoridad integrada y pico (ebur128); decodificación completa sin errores; y que
el átomo moov va antes de mdat (faststart, para que empiece a verse mientras carga). Opcionalmente, que ciertas
palabras NO se oyen (para piezas que no deben revelar algo): transcribe el audio con faster-whisper.

Uso:
    python masterizar.py <entrada.mp4> <salida.mp4> [--lufs -14] [--tp -1.5] [--kbps 320]
                         [--prohibidas "Nombre,ganador"] [--desde 20]
Sale con código 1 si algo no cumple (y escribe REVISAR).
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path


def ff(args: list[str]) -> str:
    return subprocess.run(["ffmpeg", "-hide_banner", *args], capture_output=True, text=True).stderr


def medir_loudnorm(entrada: Path, lufs: float, tp: float) -> dict:
    err = ff(["-i", str(entrada), "-af", f"loudnorm=I={lufs}:TP={tp}:LRA=11:print_format=json", "-f", "null", "-"])
    m = re.search(r"\{[^{}]*\"input_i\"[^{}]*\}", err, re.S)
    if not m:
        sys.exit("no se pudo medir la sonoridad (¿la entrada tiene audio?)")
    return json.loads(m.group(0))


def ebur128(f: Path) -> tuple[float, float]:
    err = ff(["-i", str(f), "-af", "ebur128=peak=true", "-f", "null", "-"])
    i = re.findall(r"I:\s+(-?[\d.]+) LUFS", err)
    p = re.findall(r"Peak:\s+(-?[\d.]+) dBFS", err)
    return float(i[-1]), float(p[-1])


def probe(f: Path) -> dict:
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries",
                          "stream=codec_type,codec_name,width,height,avg_frame_rate:format=duration",
                          "-of", "json", str(f)], capture_output=True, text=True).stdout
    return json.loads(out)


def faststart(f: Path) -> bool:
    d = f.read_bytes()[:8_000_000]
    moov, mdat = d.find(b"moov"), d.find(b"mdat")
    return moov != -1 and (mdat == -1 or moov < mdat)


def palabras_prohibidas(f: Path, prohibidas: list[str], desde: float) -> list[str]:
    try:
        from faster_whisper import WhisperModel
    except ImportError:
        return ["(no se comprobó: falta faster-whisper)"]
    with tempfile.TemporaryDirectory() as tmp:
        wav = Path(tmp) / "a.wav"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", str(desde), "-i", str(f), "-vn", "-ac", "1",
                        "-ar", "16000", str(wav)], check=True)
        modelo = WhisperModel("mobiuslabsgmbh/faster-whisper-large-v3-turbo", compute_type="int8")
        segs, _ = modelo.transcribe(str(wav), language="es", word_timestamps=True)
        texto = " ".join(w.word for s in segs for w in (s.words or []))
    print(f"transcripción desde {desde:.1f} s: {texto.strip()}")
    bajo = texto.lower()
    return [p for p in prohibidas if p.lower() in bajo]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("entrada", type=Path)
    ap.add_argument("salida", type=Path)
    ap.add_argument("--lufs", type=float, default=-14.0)
    ap.add_argument("--tp", type=float, default=-1.5)
    ap.add_argument("--kbps", type=int, default=320)
    ap.add_argument("--prohibidas", default="", help="palabras que no deben oírse, separadas por comas")
    ap.add_argument("--desde", type=float, default=0.0, help="segundo desde el que transcribir para --prohibidas")
    a = ap.parse_args()

    j = medir_loudnorm(a.entrada, a.lufs, a.tp)
    filtro = (f"loudnorm=I={a.lufs}:TP={a.tp}:LRA=11:measured_I={j['input_i']}:measured_TP={j['input_tp']}:"
              f"measured_LRA={j['input_lra']}:measured_thresh={j['input_thresh']}:offset={j['target_offset']}:"
              f"linear=true,aresample=48000")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(a.entrada), "-c:v", "copy", "-af", filtro,
                    "-c:a", "aac", "-b:a", f"{a.kbps}k", "-movflags", "+faststart", str(a.salida)], check=True)

    avisos = []
    info = probe(a.salida)
    for s in info["streams"]:
        if s["codec_type"] == "video":
            print(f"vídeo: {s['codec_name']} {s['width']}x{s['height']} a {s['avg_frame_rate']} fps")
        else:
            print(f"audio: {s['codec_name']}")
    print(f"duración: {float(info['format']['duration']):.2f} s")
    i, pico = ebur128(a.salida)
    print(f"sonoridad: {i:.1f} LUFS, pico {pico:.1f} dBFS")
    if abs(i - a.lufs) > 0.5:
        avisos.append(f"la sonoridad quedó en {i:.1f} LUFS (objetivo {a.lufs})")
    if pico > a.tp + 0.3:
        avisos.append(f"el pico ({pico:.1f}) pasa del límite ({a.tp})")
    errores = subprocess.run(["ffmpeg", "-v", "error", "-i", str(a.salida), "-f", "null", "-"],
                             capture_output=True, text=True).stderr.strip()
    print("decodificación:", "sin errores" if not errores else errores[:400])
    if errores:
        avisos.append("errores al decodificar")
    ok_fs = faststart(a.salida)
    print("faststart (moov antes de mdat):", ok_fs)
    if not ok_fs:
        avisos.append("no tiene faststart")
    if a.prohibidas:
        oidas = palabras_prohibidas(a.salida, [p.strip() for p in a.prohibidas.split(",") if p.strip()], a.desde)
        if oidas:
            avisos.append(f"se oye: {', '.join(oidas)}")
    for av in avisos:
        print("REVISAR:", av)
    print(f"{'OK' if not avisos else 'REVISAR'}: {a.salida}")
    sys.exit(1 if avisos else 0)


if __name__ == "__main__":
    main()
