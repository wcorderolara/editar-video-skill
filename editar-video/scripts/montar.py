"""Monta el corte base a partir de edit/edl.json, exacto al fotograma, y prepara lo que necesitan gráficos y sonido.

Cómo corta (lo que lo hace fiable):
1. Las palabras que Whisper alarga hasta tragarse un silencio («¿Qué» de 4 s) se ajustan a la voz real del audio.
2. Con --apretar, los silencios dentro de cada tramo se acortan partiendo el tramo en límites de palabra.
3. Cada borde se mueve al silencio real más cercano medido en el audio (Whisper marca tarde algunos inicios y el
   corte se comería la primera sílaba). Nunca invade la palabra vecina.
4. Cada tramo se redondea a fotogramas enteros y su audio se recorta a esas mismas muestras. Todo sale en UNA pasada
   de FFmpeg, así que el corte dura exactamente la suma de los tramos y voz, subtítulos y gráficos no se separan.
   Fundido de 30 ms en cada borde (sin chasquidos) y paso a SDR si el bruto es HDR (HLG o PQ).

Escribe:
    edit/corte.mp4            vídeo cortado con su voz, sin normalizar
    edit/corte-palabras.json  palabras en el tiempo del corte (subtítulos y anclas de gráficos)
    edit/corte.srt            subtítulos en frases cortas
    edit/voz.wav              voz del corte a 48 kHz, misma duración exacta que el vídeo
    edit/edl-montado.json     la EDL real con los bordes ajustados
    edit/bordes.md            energía en cada borde (⚠ si un corte empieza o acaba con voz) y pausas
    graficos/assets/          corte.mp4 y transcript.json para HyperFrames

La EDL sigue el formato de video-use. Los tramos van en el ORDEN DE SALIDA: mover una frase (por una orden hablada)
es solo cambiar su posición en la lista. edit/correcciones.json ({"CloudEcode": "Claude Code"}) corrige el texto
mostrado, nunca los tiempos.

Uso:
    python montar.py <proyecto> [--apretar 0.3] [--borrador] [--fps 60]
"""
from __future__ import annotations

import argparse
import json
import math
import re
import shutil
import subprocess
from fractions import Fraction
from pathlib import Path

import numpy as np

SR_ANALISIS = 16000
HDR = {"arib-std-b67", "smpte2084"}
TONEMAP = ("zscale=t=linear:npl=100,format=gbrpf32le,zscale=p=bt709,tonemap=tonemap=hable:desat=0,"
           "zscale=t=bt709:m=bt709:r=tv,format=yuv420p")


def probe(src: Path) -> dict:
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                          "stream=r_frame_rate,color_transfer,width,height", "-of", "json", str(src)],
                         capture_output=True, text=True, check=True).stdout
    return json.loads(out)["streams"][0]


def audio_mono(src: Path) -> np.ndarray:
    pcm = subprocess.run(["ffmpeg", "-v", "error", "-i", str(src), "-map", "0:a:0", "-ac", "1", "-ar",
                          str(SR_ANALISIS), "-f", "s16le", "-"], capture_output=True, check=True).stdout
    return np.frombuffer(pcm, np.int16).astype(np.float32) / 32768


class Energia:
    """RMS en ventanas de 10 ms y umbral de silencio relativo al pico de la voz."""

    def __init__(self, x: np.ndarray):
        blk = SR_ANALISIS // 100
        n = len(x) // blk * blk
        self.db = 20 * np.log10(np.sqrt((x[:n].reshape(-1, blk) ** 2).mean(axis=1)) + 1e-9)
        self.silencio = max(float(np.percentile(self.db, 99)) - 38, float(np.percentile(self.db, 5)) + 6)

    def en(self, t: float) -> float:
        i = int(t * 100)
        return float(self.db[min(max(i, 0), len(self.db) - 1)])

    def callado(self, t: float) -> bool:
        return self.en(t) < self.silencio


def palabras(trans: dict) -> list[dict]:
    return [w for w in trans["words"] if w.get("type") == "word"]


def palabras_de(ws: list[dict], a: float, b: float) -> list[dict]:
    return [w for w in ws if w["start"] >= a - 0.02 and w["end"] <= b + 0.02]


def ajustar_palabras_largas(ws: list[dict], e: Energia) -> None:
    for k, w in enumerate(ws):
        if w["end"] - w["start"] <= 0.7:
            continue
        i0, i1 = int(w["start"] * 100), int(w["end"] * 100)
        voz = np.nonzero(e.db[i0:i1] > e.silencio)[0]
        if not len(voz):
            continue
        tramos, ini = [], voz[0]
        for a_, b_ in zip(voz, voz[1:]):
            if b_ - a_ > 8:
                tramos.append((ini, a_)); ini = b_
        tramos.append((ini, voz[-1]))
        sig = ws[k + 1]["start"] if k + 1 < len(ws) else 1e9
        t0, t1 = tramos[-1] if sig - w["end"] < 0.15 else tramos[0]
        w["start"] = round(max(w["start"], (i0 + t0) / 100 - 0.03), 3)
        w["end"] = round(min(w["end"], (i0 + t1 + 1) / 100 + 0.03), 3)


def borde_inicio(t: float, limite: float, e: Energia) -> float:
    """Retrocede desde t hasta encontrar silencio (máx. 0,25 s y nunca antes de `limite`, fin de la palabra previa)."""
    x = t
    while x > max(limite, t - 0.25):
        if e.callado(x) and e.callado(x - 0.01):
            return round(max(limite, x - 0.02), 3)
        x -= 0.01
    return round(max(limite, x), 3)


def borde_fin(t: float, limite: float, e: Energia) -> float:
    x = t
    while x < min(limite, t + 0.25):
        if e.callado(x) and e.callado(x + 0.01):
            return round(min(limite, x + 0.03), 3)
        x += 0.01
    return round(min(limite, x), 3)


def corregir(texto: str, corr: dict[str, str]) -> str:
    for mal, bien in corr.items():
        if " " not in mal:
            texto = re.sub(rf"\b{re.escape(mal)}\b", bien, texto, flags=re.I)
    return texto


def ts(s: float) -> str:
    ms = int(round(max(0.0, s) * 1000))
    return f"{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("proyecto", type=Path)
    ap.add_argument("--apretar", type=float, default=0.0,
                    help="acorta los silencios internos de cada tramo a este máximo (0,3 = dinámico; 0 = no tocar)")
    ap.add_argument("--borrador", action="store_true", help="720p ultrarrápido, solo para revisar cortes")
    ap.add_argument("--fps", default="60", help="los fps de la cámara (60 por defecto; 30 si la cámara grabó a 30). La cámara manda aunque la pantalla venga a otra cadencia")
    a = ap.parse_args()
    p = a.proyecto.resolve()
    edit = p / "edit"
    edl = json.loads((edit / "edl.json").read_text(encoding="utf-8"))
    corr = json.loads((edit / "correcciones.json").read_text(encoding="utf-8")) if (edit / "correcciones.json").exists() else {}

    fuentes = {k: Path(v) for k, v in edl["sources"].items()}
    info = {k: probe(v) for k, v in fuentes.items()}
    fps = Fraction(a.fps)
    fd = 1 / fps
    energia = {k: Energia(audio_mono(v)) for k, v in fuentes.items()}
    trans = {}
    for k in fuentes:
        ws = palabras(json.loads((edit / "transcripts" / f"{k}.json").read_text(encoding="utf-8")))
        ajustar_palabras_largas(ws, energia[k])
        trans[k] = ws

    # 1 · apretar silencios internos
    rangos = []
    for r in edl["ranges"]:
        ws = palabras_de(trans[r["source"]], r["start"], r["end"])
        ini = r["start"]
        if a.apretar:
            for w0, w1 in zip(ws, ws[1:]):
                if w1["start"] - w0["end"] > a.apretar:
                    rangos.append({**r, "start": ini, "end": w0["end"] + 0.05})
                    ini = w1["start"] - 0.03
        rangos.append({**r, "start": ini, "end": r["end"]})

    # 2 · bordes al silencio real, sin invadir la palabra vecina; 3 · redondeo a fotogramas
    montado, out_words, offset = [], [], Fraction(0)
    for r in rangos:
        ws_src = trans[r["source"]]; e = energia[r["source"]]
        dentro = palabras_de(ws_src, r["start"], r["end"])
        if not dentro:
            continue
        prev = [w for w in ws_src if w["end"] <= dentro[0]["start"] - 0.01]
        nxt = [w for w in ws_src if w["start"] >= dentro[-1]["end"] + 0.01]
        lim_i = (prev[-1]["end"] + 0.01) if prev else 0.0
        lim_f = (nxt[0]["start"] - 0.01) if nxt else dentro[-1]["end"] + 0.5
        s = borde_inicio(min(r["start"], dentro[0]["start"]), lim_i, e)
        f = borde_fin(max(r["end"], dentro[-1]["end"]), lim_f, e)
        f0 = math.floor(Fraction(s).limit_denominator(100000) / fd)
        f1 = math.ceil(Fraction(f).limit_denominator(100000) / fd)
        s_q, d_q = f0 * fd, (f1 - f0) * fd
        montado.append({**r, "start": float(s_q), "end": float(s_q + d_q), "frames": f1 - f0,
                        "out_start": float(offset)})
        for w in dentro:
            out_words.append({"text": corregir(w["text"], corr), "start": round(float(w["start"] - s_q + offset), 3),
                              "end": round(float(w["end"] - s_q + offset), 3)})
        offset += d_q
    dur = float(offset)

    # Correcciones de varias palabras («Cloud Decode» → «Claude Code»), fundidas en una
    limpio = lambda t: re.sub(r"[^\w]", "", t.lower())
    for mal, bien in corr.items():
        partes = [limpio(x) for x in mal.split()]
        if len(partes) < 2:
            continue
        i = 0
        while i <= len(out_words) - len(partes):
            if [limpio(out_words[i + k]["text"]) for k in range(len(partes))] == partes:
                cola = re.search(r"[^\w]*$", out_words[i + len(partes) - 1]["text"]).group(0)
                out_words[i] = {**out_words[i], "text": bien + cola, "end": out_words[i + len(partes) - 1]["end"]}
                del out_words[i + 1:i + len(partes)]
            i += 1
    for w in out_words:
        w["word"] = w["text"]

    # 4 · render en una pasada
    entradas, filtros, pares = [], [], []
    ancho, alto = (1280, 720) if a.borrador else (1920, 1080)
    for i, r in enumerate(montado):
        src = fuentes[r["source"]]
        entradas += ["-ss", f"{r['start']:.6f}", "-t", f"{r['end'] - r['start'] + 0.5:.6f}", "-i", str(src)]
        vf = (TONEMAP + "," if info[r["source"]].get("color_transfer") in HDR else "")
        vf += (f"scale={ancho}:{alto}:force_original_aspect_ratio=increase,crop={ancho}:{alto},"
               f"fps={fps.numerator}/{fps.denominator},trim=end_frame={r['frames']},setpts=PTS-STARTPTS,format=yuv420p")
        n_mu = round(r["frames"] * float(fd) * 48000)
        d = r["frames"] * float(fd)
        af = (f"aresample=48000,aformat=channel_layouts=stereo,apad,atrim=end_sample={n_mu},asetpts=PTS-STARTPTS,"
              f"afade=t=in:st=0:d=0.03,afade=t=out:st={max(0, d - 0.03):.4f}:d=0.03")
        filtros += [f"[{i}:v:0]{vf}[v{i}]", f"[{i}:a:0]{af}[a{i}]"]
        pares.append(f"[v{i}][a{i}]")
    filtros.append("".join(pares) + f"concat=n={len(montado)}:v=1:a=1[v][a]")
    graph = edit / "corte-filtro.txt"
    graph.write_text(";\n".join(filtros), encoding="utf-8")
    salida = edit / "corte.mp4"
    calidad = ["-preset", "ultrafast", "-crf", "28"] if a.borrador else ["-preset", "medium", "-crf", "16"]
    subprocess.run(["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", *entradas, "-/filter_complex", str(graph),
                    "-map", "[v]", "-map", "[a]", "-c:v", "libx264", *calidad, "-pix_fmt", "yuv420p",
                    "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709",
                    "-c:a", "pcm_s16le", "-movflags", "+faststart", str(salida.with_suffix(".mov"))], check=True)
    # MOV con PCM para no meter el retardo del AAC; el MP4 final se hace en exportar.py
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(salida.with_suffix(".mov")), "-map", "0:v", "-c:v", "copy",
                    "-map", "0:a", "-c:a", "aac", "-b:a", "256k", str(salida)], check=True)
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(salida.with_suffix(".mov")), "-map", "0:a", "-c:a", "pcm_s16le",
                    str(edit / "voz.wav")], check=True)

    real = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0",
                                 str(edit / "voz.wav")], capture_output=True, text=True).stdout)
    (edit / "edl-montado.json").write_text(json.dumps({**edl, "ranges": montado, "fps": str(fps), "duracion": dur},
                                                      ensure_ascii=False, indent=1), encoding="utf-8")
    (edit / "corte-palabras.json").write_text(json.dumps({"words": out_words, "duracion": round(dur, 3), "fps": str(fps)},
                                                         ensure_ascii=False, indent=1), encoding="utf-8")

    srt, trozo, n = [], [], 0
    for i, w in enumerate(out_words):
        trozo.append(w)
        nxt_t = out_words[i + 1]["start"] if i + 1 < len(out_words) else 1e9
        if len(trozo) >= 5 or re.search(r"[.,;:?!]$", w["text"]) or nxt_t - w["end"] >= 0.3 or i + 1 == len(out_words):
            n += 1
            srt += [str(n), f"{ts(trozo[0]['start'])} --> {ts(trozo[-1]['end'])}", " ".join(x["text"] for x in trozo), ""]
            trozo = []
    (edit / "corte.srt").write_text("\n".join(srt), encoding="utf-8")

    lineas = ["# Bordes y pausas del corte", "",
              f"Duración calculada {dur:.3f} s · voz real {real:.3f} s (deben coincidir). Umbral de silencio por fuente "
              + ", ".join(f"{k} {e.silencio:.0f} dB" for k, e in energia.items()) + ".", "",
              "| # | salida | entra (dB) | sale (dB) | texto |", "|---|---|---|---|---|"]
    malos = 0
    for i, r in enumerate(montado):
        e = energia[r["source"]]
        di, df = e.en(r["start"] + 0.005), e.en(r["end"] - 0.015)
        aviso = di > e.silencio + 6 or df > e.silencio + 6
        malos += aviso
        lineas.append(f"| {i} | {r['out_start']:.2f} | {di:.0f} | {df:.0f} | {'⚠ ' if aviso else ''}{r.get('quote', '')[:40]} |")
    huecos = [(out_words[i - 1]["end"], out_words[i]["start"]) for i in range(1, len(out_words))
              if out_words[i]["start"] - out_words[i - 1]["end"] >= 0.25]
    lineas += ["", f"Pausas ≥ 0,25 s: {len(huecos)}"] + [f"- {x:.2f} → {y:.2f} ({y - x:.2f} s)" for x, y in huecos]
    (edit / "bordes.md").write_text("\n".join(lineas) + "\n", encoding="utf-8")

    assets = p / "graficos" / "assets"
    assets.mkdir(parents=True, exist_ok=True)
    shutil.copy2(salida, assets / "corte.mp4")
    shutil.copy2(edit / "corte-palabras.json", assets / "transcript.json")
    print(f"corte {dur:.3f} s (voz {real:.3f} s), {len(montado)} tramos a {fps}, {len(out_words)} palabras, "
          f"{malos} bordes con voz, {len(huecos)} pausas ≥ 0,25 s → edit/bordes.md")


if __name__ == "__main__":
    main()
