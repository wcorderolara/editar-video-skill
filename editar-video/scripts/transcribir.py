"""Transcribe uno o varios brutos con Whisper en local, palabra a palabra, y guarda la caché del proyecto.

Salida: <proyecto>/edit/transcripts/<nombre>.json con el formato de ElevenLabs Scribe (palabras y espacios con
tiempos), que es el que leen las herramientas de corte de video-use. Si el JSON ya existe y el bruto no ha cambiado,
no se vuelve a transcribir.

Motor: WhisperX si está instalado (mejor alineación), si no faster-whisper. Ninguno necesita clave ni internet tras
la primera descarga del modelo. Para usar un Python concreto (un entorno virtual con GPU, por ejemplo), lanzar este
script con ese Python.

Uso:
    python transcribir.py <proyecto> [brutos ...] [--modelo large-v3-turbo] [--idioma es] [--forzar]
Sin brutos, transcribe todos los vídeos y audios de <proyecto>/brutos/.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import tempfile
from pathlib import Path

EXT = {".mp4", ".mov", ".mkv", ".m4v", ".webm", ".wav", ".mp3", ".m4a", ".flac"}


def extraer_audio(medio: Path, wav: Path) -> None:
    subprocess.run(["ffmpeg", "-y", "-i", str(medio), "-map", "0:a:0", "-vn", "-ac", "1", "-ar", "16000",
                    "-c:a", "pcm_s16le", str(wav)], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def con_whisperx(wav: Path, modelo: str, idioma: str):
    import torch
    import whisperx
    dev = "cuda" if torch.cuda.is_available() else "cpu"
    audio = whisperx.load_audio(str(wav))
    m = whisperx.load_model(modelo, dev, compute_type="float16" if dev == "cuda" else "int8", language=idioma)
    r = m.transcribe(audio, batch_size=8, language=idioma)
    al, meta = whisperx.load_align_model(language_code=idioma, device=dev)
    r = whisperx.align(r["segments"], al, meta, audio, dev)
    return [{"text": w.get("word", "").strip(), "start": w.get("start"), "end": w.get("end")}
            for s in r["segments"] for w in s.get("words", [])], f"whisperx {modelo} ({dev})"


def con_faster_whisper(wav: Path, modelo: str, idioma: str):
    from faster_whisper import WhisperModel
    try:
        m = WhisperModel(modelo, device="cuda", compute_type="float16")
        dev = "cuda"
    except Exception:
        m = WhisperModel(modelo, device="cpu", compute_type="int8")
        dev = "cpu"
    segs, _ = m.transcribe(str(wav), language=idioma, word_timestamps=True, vad_filter=False)
    return [{"text": w.word.strip(), "start": w.start, "end": w.end} for s in segs for w in (s.words or [])], \
        f"faster-whisper {modelo} ({dev})"


def a_scribe(palabras: list[dict], idioma: str, motor: str) -> dict:
    # Palabras sin tiempo (cifras, símbolos): se interpolan con las vecinas.
    for i, w in enumerate(palabras):
        if w["start"] is None or w["end"] is None:
            prev = next((palabras[j]["end"] for j in range(i - 1, -1, -1) if palabras[j]["end"] is not None), 0.0)
            nxt = next((palabras[j]["start"] for j in range(i + 1, len(palabras)) if palabras[j]["start"] is not None), prev)
            w["start"] = prev if w["start"] is None else w["start"]
            w["end"] = max(w["start"], nxt) if w["end"] is None else w["end"]
    out = []
    for i, w in enumerate(palabras):
        if i:
            out.append({"text": " ", "start": palabras[i - 1]["end"], "end": w["start"], "type": "spacing",
                        "speaker_id": "speaker_0"})
        out.append({"text": w["text"], "start": round(w["start"], 3), "end": round(w["end"], 3), "type": "word",
                    "speaker_id": "speaker_0", "logprob": 0.0})
    return {"language_code": idioma, "language_probability": 1.0, "text": " ".join(w["text"] for w in palabras),
            "words": out, "_origen": f"editar-video/transcribir.py · {motor}"}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("proyecto", type=Path)
    ap.add_argument("brutos", nargs="*", type=Path)
    ap.add_argument("--modelo", default="large-v3-turbo")
    ap.add_argument("--idioma", default="es")
    ap.add_argument("--forzar", action="store_true")
    a = ap.parse_args()

    proyecto = a.proyecto.resolve()
    brutos = [b.resolve() for b in a.brutos] or sorted(p for p in (proyecto / "brutos").iterdir()
                                                       if p.suffix.lower() in EXT)
    destino = proyecto / "edit" / "transcripts"
    destino.mkdir(parents=True, exist_ok=True)

    for b in brutos:
        js = destino / f"{b.stem}.json"
        if js.exists() and not a.forzar and js.stat().st_mtime >= b.stat().st_mtime:
            print(f"caché: {js.name} (no se vuelve a transcribir)")
            continue
        with tempfile.TemporaryDirectory() as tmp:
            wav = Path(tmp) / "a.wav"
            extraer_audio(b, wav)
            try:
                palabras, motor = con_whisperx(wav, a.modelo, a.idioma)
            except ImportError:
                try:
                    palabras, motor = con_faster_whisper(wav, a.modelo, a.idioma)
                except ImportError:
                    sys.exit("Falta Whisper. Instala uno de los dos: pip install whisperx  o  pip install faster-whisper")
        data = a_scribe(palabras, a.idioma, motor)
        # ASCII con escapes: así lo leen bien en Windows las herramientas que abren el JSON sin fijar codificación.
        js.write_text(json.dumps(data, ensure_ascii=True, indent=1), encoding="ascii")
        print(f"{b.name}: {len(palabras)} palabras con {motor} → {js}")


if __name__ == "__main__":
    main()
