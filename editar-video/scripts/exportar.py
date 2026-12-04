"""Junta el vídeo de los gráficos (render de HyperFrames, mudo) con audio/mezcla.wav, guarda la versión en salida/ y la
comprueba con check.py de ffmpeg-skill para la plataforma indicada.

Entrega a los fps de la cámara (60 por defecto; --fps 30 si la cámara grabó a 30: nunca se inventan fotogramas).
YouTube en 4K (3840x2160); Instagram, Shorts y TikTok en 1080x1920. Si el render viene a 1080 con la misma proporción,
se sube a la resolución de entrega (lanczos), salvo --sin-escalar (entrega a la resolución nativa del material).
Si no cumple, sale REVISAR.

Uso:
    python exportar.py <proyecto> <render.mp4> [--plataforma youtube] [--nombre hook] [--fps 60] [--sin-escalar]
Escribe salida/<nombre>-vNN.mp4 (la siguiente versión libre) y salida/<nombre>-vNN.check.txt.
"""
from __future__ import annotations

import argparse
import re
import subprocess
import sys
from pathlib import Path

ENTREGA = {"youtube": (3840, 2160), "reels": (1080, 1920), "shorts": (1080, 1920), "tiktok": (1080, 1920)}
CHECK = Path(__file__).resolve().parent.parent / "vendor" / "ffmpeg-skill" / "scripts" / "check.py"


def medir(video: Path) -> tuple[int, int, float]:
    v = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                        "stream=width,height,avg_frame_rate", "-of", "csv=p=0", str(video)],
                       capture_output=True, text=True).stdout.strip().split(",")
    n, d = v[2].split("/")
    return int(v[0]), int(v[1]), int(n) / int(d or 1)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("proyecto", type=Path)
    ap.add_argument("render", type=Path)
    ap.add_argument("--plataforma", default="youtube")
    ap.add_argument("--nombre", default="video")
    ap.add_argument("--fps", type=float, default=60.0, help="los de la cámara (60 o 30)")
    ap.add_argument("--sin-escalar", action="store_true", help="no subir a la resolución de entrega")
    a = ap.parse_args()
    p = a.proyecto.resolve()
    mezcla = p / "audio" / "mezcla.wav"
    if not mezcla.exists():
        sys.exit("falta audio/mezcla.wav (lanza sonido.py mezclar)")
    sal = p / "salida"
    sal.mkdir(exist_ok=True)
    usadas = [int(m.group(1)) for f in sal.glob(f"{a.nombre}-v*.mp4") if (m := re.search(r"-v(\d+)\.mp4$", f.name))]
    dst = sal / f"{a.nombre}-v{max(usadas, default=0) + 1:02d}.mp4"
    ow, oh = medir(a.render.resolve())[:2]
    meta = ENTREGA.get(a.plataforma)
    if meta and not a.sin_escalar and (ow, oh) != meta and ow * meta[1] == oh * meta[0]:
        # la composición se dibuja a 1080 y se sube a la resolución de entrega (misma proporción)
        video = ["-vf", f"scale={meta[0]}:{meta[1]}:flags=lanczos", "-c:v", "libx264", "-preset", "slow",
                 "-crf", "16", "-pix_fmt", "yuv420p"]
        print(f"escalando {ow}x{oh} -> {meta[0]}x{meta[1]}")
    else:
        video = ["-c:v", "copy"]
    subprocess.run(["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-i", str(a.render.resolve()), "-i", str(mezcla),
                    "-map", "0:v:0", "-map", "1:a:0", *video, "-c:a", "aac", "-b:a", "256k", "-shortest",
                    "-movflags", "+faststart", str(dst)], check=True)
    r = subprocess.run([sys.executable, str(CHECK), str(dst), "--platform", a.plataforma], capture_output=True, text=True)
    (dst.with_suffix(".check.txt")).write_text(r.stdout + r.stderr, encoding="utf-8")
    print(r.stdout)
    w, h, fps = medir(dst)
    avisos = []
    if abs(fps - a.fps) > 0.1:
        avisos.append(f"va a {fps:.2f} fps y la cámara va a {a.fps:g} (montar.py --fps {a.fps:g} y render --fps {a.fps:g})")
    if a.plataforma in ENTREGA and not a.sin_escalar and (w, h) != ENTREGA[a.plataforma]:
        avisos.append(f"mide {w}x{h} y para {a.plataforma} se entrega a {ENTREGA[a.plataforma][0]}x{ENTREGA[a.plataforma][1]}")
    for av in avisos:
        print("ENTREGA:", av)
    print(f"{'OK' if r.returncode == 0 and not avisos else 'REVISAR'}: {dst}")


if __name__ == "__main__":
    main()
