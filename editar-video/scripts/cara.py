"""Sigue la cara del corte para que ningún elemento estático la tape.

Detecta la cara 10 veces por segundo en edit/corte.mp4 con YuNet (OpenCV), suaviza el recorrido y escribe
edit/cara.json con dos cajas por muestra, en píxeles del lienzo (1920x1080, antes de zoom y pantalla partida):
    cara    la cara detectada
    cabeza  la cara ampliada hacia arriba (pelo) y a los lados: la zona que no puede pisar ningún texto ni
            elemento estático. escenas.py aplica encima el zoom y la pantalla partida de cada momento.
Los elementos que siguen la cabeza a propósito (tipo "sobre_cabeza" en plan.json) usan esta misma pista.

Modelo: face_detection_yunet_2023mar.onnx (opencv_zoo, MIT). Se busca en $EDITAR_VIDEO_YUNET o en
~/.cache/video-editor/yunet.onnx; si no está, se descarga allí.

Uso:
    python cara.py <proyecto> [--fps 10]
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import urllib.request
from pathlib import Path

import numpy as np

URL = "https://github.com/opencv/opencv_zoo/raw/main/models/face_detection_yunet/face_detection_yunet_2023mar.onnx"
W, H = 1920, 1080
ESC = 2  # se analiza a 960x540


def modelo() -> str:
    ruta = Path(os.environ.get("EDITAR_VIDEO_YUNET", Path.home() / ".cache" / "video-editor" / "yunet.onnx"))
    if not ruta.exists():
        ruta.parent.mkdir(parents=True, exist_ok=True)
        print(f"descargando YuNet en {ruta}")
        urllib.request.urlretrieve(URL, ruta)
    return str(ruta)


def main() -> None:
    import cv2

    ap = argparse.ArgumentParser()
    ap.add_argument("proyecto")
    ap.add_argument("--fps", type=float, default=10)
    a = ap.parse_args()
    p = Path(a.proyecto).resolve()
    video = p / "edit" / "corte.mp4"
    w, h = W // ESC, H // ESC
    det = cv2.FaceDetectorYN.create(modelo(), "", (w, h), 0.6, 0.3, 5)
    proc = subprocess.Popen(["ffmpeg", "-v", "error", "-i", str(video), "-vf", f"fps={a.fps},scale={w}:{h}",
                             "-f", "rawvideo", "-pix_fmt", "bgr24", "-"], stdout=subprocess.PIPE)
    cajas = []
    while True:
        buf = proc.stdout.read(w * h * 3)
        if len(buf) < w * h * 3:
            break
        img = np.frombuffer(buf, np.uint8).reshape(h, w, 3)
        _, caras = det.detect(img)
        if caras is None or not len(caras):
            cajas.append(None)
            continue
        c = max(caras, key=lambda f: f[2] * f[3])
        cajas.append([float(v) * ESC for v in c[:4]])
    proc.wait()
    n = len(cajas)
    ok = [i for i, c in enumerate(cajas) if c]
    if not ok:
        raise SystemExit("no se ha detectado ninguna cara en el corte")
    arr = np.array([cajas[i] for i in ok])
    # Huecos sin cara: se rellenan interpolando; luego mediana móvil para quitar saltos de la detección.
    full = np.stack([np.interp(range(n), ok, arr[:, k]) for k in range(4)], 1)
    k = 2
    suave = np.array([np.median(full[max(0, i - k):i + k + 1], 0) for i in range(n)])
    muestras = []
    for i, (x, y, fw, fh) in enumerate(suave):
        cabeza = [x - .15 * fw, y - .4 * fh, fw * 1.3, fh * 1.5]  # pelo arriba, orejas a los lados, hasta la barbilla
        muestras.append({"t": round(i / a.fps, 2), "cara": [round(v) for v in (x, y, fw, fh)],
                         "cabeza": [round(v) for v in cabeza]})
    out = {"fps": a.fps, "ancho": W, "alto": H, "sin_cara": n - len(ok), "muestras": muestras}
    (p / "edit" / "cara.json").write_text(json.dumps(out), encoding="utf-8")
    xs = suave[:, 0] + suave[:, 2] / 2
    print(f"{n} muestras, {n - len(ok)} sin cara; centro x {xs.min():.0f}-{xs.max():.0f}, "
          f"ancho medio {suave[:, 2].mean():.0f}px")


if __name__ == "__main__":
    main()
