"""Analiza un vídeo de referencia de estilo para poder imitarlo: ritmo de cortes, paleta y una hoja de fotogramas.

Escribe en <proyecto>/referencias/analisis-<nombre>/:
    escenas.json   cortes de plano (scenes.py de ffmpeg-skill)
    hoja.jpg       un fotograma cada N segundos con su tiempo, para mirarlo
    paleta.png     los 16 colores dominantes
    analisis.md    duración, cortes por minuto, plano medio y qué mirar en la hoja

El modelo mira hoja.jpg y paleta.png y escribe referencias/estilo.md (tipografía, colores, cómo entran los textos,
encuadre de la cara, densidad de gráficos). Si hay marca/, la marca manda en colores y fuentes y la referencia solo
aporta ritmo, encuadre y tipo de animación.

Uso:
    python analizar_referencia.py <proyecto> <video> [--cada 2]
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

SCENES = Path(__file__).resolve().parent.parent / "vendor" / "ffmpeg-skill" / "scripts" / "scenes.py"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("proyecto", type=Path)
    ap.add_argument("video", type=Path)
    ap.add_argument("--cada", type=float, default=2.0)
    a = ap.parse_args()
    v = a.video.resolve()
    out = a.proyecto.resolve() / "referencias" / f"analisis-{v.stem}"
    out.mkdir(parents=True, exist_ok=True)

    dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(v)],
                               capture_output=True, text=True, check=True).stdout)
    r = subprocess.run([sys.executable, str(SCENES), str(v)], capture_output=True, text=True)
    escenas = []
    try:
        data = json.loads(r.stdout)
        (out / "escenas.json").write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
        escenas = data.get("scenes") or data.get("cuts") or []
    except json.JSONDecodeError:
        (out / "escenas.json").write_text(r.stdout or r.stderr, encoding="utf-8")

    n = max(1, int(dur / a.cada))
    filas = (min(n, 48) + 3) // 4
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(v), "-vf",
                    f"fps=1/{a.cada},scale=480:-1,tile=4x{filas}", "-frames:v", "1", str(out / "hoja.jpg")], check=True)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(v), "-vf",
                    "fps=1,scale=320:-1,palettegen=max_colors=16:stats_mode=full", str(out / "paleta.png")], check=True)
    cortes = max(0, len(escenas) - 1)
    md = f"""# Análisis de referencia · {v.name}

- Duración {dur:.1f} s · {cortes} cortes de plano · {cortes / dur * 60:.1f} cortes por minuto ·
  plano medio {dur / max(1, len(escenas)):.1f} s.
- Hoja de fotogramas cada {a.cada:g} s en `hoja.jpg` y paleta dominante en `paleta.png`.

## Qué mirar en la hoja (y anotar en referencias/estilo.md)

1. Encuadre de la cara: pantalla completa, partida, en tarjeta, recortada.
2. Dónde y cómo entran los textos: tamaño, peso, mayúsculas, si repiten el subtítulo o solo la idea clave.
3. Subtítulos: posición, palabras por línea, palabra resaltada, color.
4. Densidad: cuántos segundos hay sin gráfico; si los gráficos tapan la cara.
5. Transiciones y movimiento: cortes secos, zooms, deslizamientos, sellos.
6. Colores y tipografía (solo si el proyecto no tiene marca/).
"""
    (out / "analisis.md").write_text(md, encoding="utf-8")
    print(f"análisis en {out} ({cortes} cortes, {cortes / dur * 60:.1f}/min)")


if __name__ == "__main__":
    main()
