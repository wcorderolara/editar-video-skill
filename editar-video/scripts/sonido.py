"""Música de fondo y efectos de sonido generados por código (sin archivos de terceros ni derechos) y mezcla final.

Subcomandos:
    musica  <proyecto> [--estilo lofi|tech|cine|energia] [--bpm N] [--semilla N]
            → audio/musica.wav con la duración de edit/voz.wav
    sfx     <proyecto>
            → audio/sfx.wav a partir de edit/sfx.json: {"sfx": [{"t": 3.2, "tipo": "whoosh"}, ...]}
              tipos: whoosh, swish, pop, tick, tap, sello, golpe, subida, tecleo, ding
              (pon cada efecto en el fotograma en que algo aparece o aterriza; menos es más)
    mezclar <proyecto> [--musica-db -12] [--lufs -14]
            → audio/mezcla.wav: voz + música con ducking bajo la voz + efectos, normalizado a dos pasadas

Requiere numpy. La música se genera determinista (misma semilla, mismo resultado). Las ideas de síntesis vienen del
mezclador que Claude escribió durante la prueba con Herk Edit Kit; ver CREDITOS.md.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import wave
from pathlib import Path

import numpy as np

SR = 48000


def leer(p: Path) -> np.ndarray:
    w = wave.open(str(p))
    a = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float64) / 32768
    a = a.reshape(-1, w.getnchannels())
    if w.getframerate() != SR:
        raise SystemExit(f"{p} debe ir a {SR} Hz")
    return a if a.shape[1] == 2 else np.repeat(a, 2, axis=1)


def escribir(p: Path, x: np.ndarray) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    x = np.clip(x, -1, 1)
    w = wave.open(str(p), "wb")
    w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
    w.writeframes((x * 32767).astype(np.int16).tobytes()); w.close()


def filtro(x, lo=None, hi=None, orden=2):
    n = len(x); X = np.fft.rfft(x, axis=0); f = np.fft.rfftfreq(n, 1 / SR)
    g = np.ones_like(f)
    if hi: g /= np.sqrt(1 + (f / hi) ** (2 * orden))
    if lo: g *= 1 / np.sqrt(1 + (lo / np.maximum(f, 1e-3)) ** (2 * orden))
    return np.fft.irfft(X * (g[:, None] if x.ndim == 2 else g), n=n, axis=0)


midi = lambda m: 440 * 2 ** ((m - 69) / 12)

ESTILOS = {
    # acordes (MIDI), raíces del bajo, bpm, ganancias (pad, piano, bajo, bombo, hat, arpegio), corte de agudos
    "lofi": dict(acordes=[[57, 60, 64, 67, 71], [53, 57, 60, 64, 67], [48, 52, 55, 59, 64], [55, 59, 62, 64, 69]],
                 raices=[45, 41, 48, 43], bpm=88, g=(0.018, 0.020, 0.09, 0.12, 0.012, 0.0), hi=5200),
    "tech": dict(acordes=[[62, 65, 69, 72], [58, 62, 65, 69], [60, 64, 67, 71], [57, 60, 64, 67]],
                 raices=[38, 34, 36, 33], bpm=110, g=(0.012, 0.0, 0.08, 0.14, 0.016, 0.016), hi=7000),
    "cine": dict(acordes=[[50, 57, 62, 65], [46, 53, 58, 62], [48, 55, 60, 64], [45, 52, 57, 61]],
                 raices=[38, 34, 36, 33], bpm=70, g=(0.03, 0.0, 0.07, 0.05, 0.0, 0.010), hi=4000),
    "energia": dict(acordes=[[64, 67, 71, 74], [60, 64, 67, 71], [62, 66, 69, 72], [59, 62, 66, 69]],
                    raices=[40, 36, 38, 35], bpm=124, g=(0.010, 0.014, 0.09, 0.16, 0.02, 0.012), hi=8000),
}


def musica(dur: float, estilo: str, bpm: int | None, semilla: int) -> np.ndarray:
    e = ESTILOS[estilo]
    rng = np.random.default_rng(semilla)
    bpm = bpm or e["bpm"]; beat = 60 / bpm; bar = 4 * beat
    N = int(dur * SR); m = np.zeros((N, 2)); gp, ge, gb, gk, gh, ga = e["g"]

    def add(sig, st, pan=(1, 1)):
        i0 = int(st * SR)
        if i0 >= N: return
        s = sig[: N - i0]; m[i0:i0 + len(s), 0] += s * pan[0]; m[i0:i0 + len(s), 1] += s * pan[1]

    for b in range(int(dur / bar) + 2):
        st = b * bar; ch = e["acordes"][b % 4]; raiz = e["raices"][b % 4]
        L = int((bar + 0.6) * SR); tt = np.arange(L) / SR
        env = np.minimum(1, tt / 0.6) * np.minimum(1, np.maximum(0, (bar + 0.6 - tt) / 0.6))
        pad = sum(np.sin(2 * np.pi * midi(n) * (1 + d) * tt + ph) for n in ch for d, ph in ((-0.0025, 0), (0.0025, 1.3)))
        add(pad * env * gp, st, (1.0, 0.85))
        if ge:
            for off, vel in ((0, 1.0), (1.5 * beat, 0.7), (3 * beat, 0.55)):
                tp = np.arange(int(1.6 * SR)) / SR
                en = np.exp(-tp / 0.55) * np.minimum(1, tp / 0.004)
                ep = sum(np.sin(2 * np.pi * midi(n) * tp) + 0.25 * np.sin(4 * np.pi * midi(n) * tp) * np.exp(-tp / 0.15)
                         for n in ch[1:])
                add(ep * en * ge * vel, st + off, (0.85, 1.0))
        if ga:
            for k in range(8):
                tp = np.arange(int(0.4 * SR)) / SR
                n = ch[k % len(ch)] + 12
                add(np.sin(2 * np.pi * midi(n) * tp) * np.exp(-tp / 0.12) * ga, st + k * beat / 2,
                    ((0.6, 1.0), (1.0, 0.6))[k % 2])
        for off in (0, 2 * beat, 3.5 * beat):
            tb = np.arange(int(0.9 * SR)) / SR
            add(np.sin(2 * np.pi * midi(raiz) * tb) * np.exp(-tb / 0.35) * np.minimum(1, tb / 0.01) * gb, st + off)
        if gk:
            for off in ((0, beat, 2 * beat, 3 * beat) if bpm >= 105 else (0, 2 * beat)):
                tk = np.arange(int(0.25 * SR)) / SR
                f = 48 + 50 * np.exp(-tk / 0.03)
                add(np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-tk / 0.09) * gk, st + off)
        if gh:
            for k in range(4):
                th = np.arange(int(0.06 * SR)) / SR
                add(rng.standard_normal(len(th)) * np.exp(-th / 0.012) * gh, st + k * beat + beat / 2, (0.7, 1.0))

    m = filtro(m, lo=40, hi=e["hi"])
    irL = int(1.4 * SR); ti = np.arange(irL) / SR
    ir = rng.standard_normal((irL, 2)) * np.exp(-ti / 0.35)[:, None]; ir[0] = 0
    ir = filtro(ir, hi=4000) * 0.012
    nfft = 1 << int(np.ceil(np.log2(N + irL)))
    wet = np.fft.irfft(np.fft.rfft(m, nfft, axis=0) * np.fft.rfft(ir, nfft, axis=0), nfft, axis=0)[:N]
    m = m + wet * 0.6
    t = np.arange(N) / SR
    m *= (np.clip(t / 1.5, 0, 1) * np.clip((dur - t) / 1.2, 0, 1))[:, None]
    return m


def efecto(tipo: str, semilla: int) -> np.ndarray:
    r = np.random.default_rng(semilla)

    def tt(s): return np.arange(int(s * SR)) / SR

    if tipo in ("whoosh", "swish"):
        t = tt(0.42 if tipo == "whoosh" else 0.22); n = r.standard_normal(len(t)); x = t / t[-1]
        k = np.sin(np.pi * x)
        return (filtro(n, hi=700) * (1 - k) + filtro(n, lo=1800, hi=7000) * k * 0.55) * np.sin(np.pi * x) ** 2
    if tipo == "pop":
        t = tt(0.12); f = 600 + 900 * np.exp(-t / 0.02)
        return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / 0.03)
    if tipo == "tick":
        t = tt(0.05); return np.sin(2 * np.pi * (1700 + 150 * (semilla % 3)) * t) * np.exp(-t / 0.008)
    if tipo == "tap":
        t = tt(0.25)
        return np.sin(2 * np.pi * 190 * t) * np.exp(-t / 0.06) + 0.35 * np.sin(2 * np.pi * 950 * t) * np.exp(-t / 0.02)
    if tipo == "sello":
        t = tt(0.45); f = 42 + 60 * np.exp(-t / 0.04)
        return (np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / 0.14)
                + filtro(r.standard_normal(len(t)), lo=900, hi=5000) * np.exp(-t / 0.03) * 0.5)
    if tipo == "golpe":
        t = tt(0.8); f = 50 + 40 * np.exp(-t / 0.06)
        return (np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / 0.3)
                + filtro(r.standard_normal(len(t)), hi=2500) * np.exp(-t / 0.05) * 0.3)
    if tipo == "subida":
        t = tt(1.2); x = t / t[-1]; f = 200 + 1800 * x ** 2
        return (filtro(r.standard_normal(len(t)), lo=800, hi=6000) * x ** 2 * 0.5
                + np.sin(2 * np.pi * np.cumsum(f) / SR) * x ** 3 * 0.25)
    if tipo == "tecleo":
        out = np.zeros(int(0.9 * SR))
        for k in range(9):
            t = tt(0.03); c = filtro(r.standard_normal(len(t)), lo=2000, hi=8000) * np.exp(-t / 0.006)
            i = int((k * 0.1 + r.uniform(0, 0.03)) * SR); out[i:i + len(c)] += c * r.uniform(0.6, 1)
        return out
    if tipo == "ding":
        t = tt(0.9)
        return sum(np.sin(2 * np.pi * f * t) * np.exp(-t / d) * g for f, d, g in ((1318, 0.35, 1), (2637, 0.2, 0.4)))
    raise SystemExit(f"tipo de efecto desconocido: {tipo}")


GANANCIA = {"whoosh": 0.10, "swish": 0.08, "pop": 0.10, "tick": 0.035, "tap": 0.12, "sello": 0.28, "golpe": 0.22,
            "subida": 0.12, "tecleo": 0.06, "ding": 0.07}
ADELANTO = {"whoosh": 0.12, "swish": 0.08, "subida": 1.1}  # el pico del efecto cae en el fotograma, no su inicio


def cmd_musica(p: Path, a) -> None:
    voz = leer(p / "edit" / "voz.wav")
    escribir(p / "audio" / "musica.wav", musica(len(voz) / SR, a.estilo, a.bpm, a.semilla))
    print(f"audio/musica.wav ({a.estilo}, {len(voz) / SR:.1f} s)")


def biblioteca_sfx() -> Path | None:
    """Efectos de la skill media-use de HyperFrames (licencia Pixabay, se instalan con HyperFrames; no se copian aquí).
    Orden de búsqueda: EDITAR_VIDEO_SFX, ~/.claude/skills, ~/.agents/skills y ~/.codex/skills."""
    cand = [os.environ.get("EDITAR_VIDEO_SFX", "")]
    for base in (Path.home() / ".claude" / "skills", Path.home() / ".agents" / "skills", Path.home() / ".codex" / "skills"):
        cand.append(str(base / "media-use" / "audio" / "assets" / "sfx"))
    for c in cand:
        if c and (Path(c) / "manifest.json").exists():
            return Path(c)
    return None


def leer_mp3(p: Path) -> np.ndarray:
    pcm = subprocess.run(["ffmpeg", "-v", "error", "-i", str(p), "-ac", "2", "-ar", str(SR), "-f", "s16le", "-"],
                         capture_output=True, check=True).stdout
    return np.frombuffer(pcm, np.int16).astype(np.float64).reshape(-1, 2) / 32768


# Si no hay biblioteca, cada efecto de HyperFrames se sustituye por uno sintetizado parecido.
SUSTITUTO = {"whoosh": "whoosh", "whoosh-short": "swish", "whoosh-cinematic": "whoosh", "click": "tick",
             "click-soft": "tick", "pop": "pop", "impact-bass-1": "golpe", "impact-bass-2": "golpe", "riser": "subida",
             "typing": "tecleo", "key-press": "tick", "chime": "ding", "ping": "ding", "sparkle": "ding"}


def cmd_sfx(p: Path, a) -> None:
    voz = leer(p / "edit" / "voz.wav"); N = len(voz); out = np.zeros((N, 2))
    eventos = json.loads((p / "edit" / "sfx.json").read_text(encoding="utf-8"))["sfx"]
    lib = biblioteca_sfx()
    print(f"biblioteca de efectos: {lib or 'no encontrada, se sintetizan'}")
    for i, ev in enumerate(eventos):
        if "archivo" in ev and lib and (lib / f"{ev['archivo']}.mp3").exists():
            s = leer_mp3(lib / f"{ev['archivo']}.mp3")
            pico = int(np.argmax(np.abs(s).max(axis=1)))  # el golpe del efecto cae en el fotograma, no su inicio
            s = s * ev.get("vol", 0.4) * 0.5
            i0 = int(ev["t"] * SR) - pico
            if i0 < 0: s = s[-i0:]; i0 = 0
            s = s[: N - i0]; out[i0:i0 + len(s)] += s
            continue
        tipo = SUSTITUTO.get(ev.get("archivo", ""), ev.get("tipo", "pop"))
        s = efecto(tipo, 100 + i) * GANANCIA[tipo] * ev.get("ganancia", 1.0)
        i0 = int((ev["t"] - ADELANTO.get(tipo, 0)) * SR)
        if i0 < 0: s = s[-i0:]; i0 = 0
        s = s[: N - i0]; pan = ev.get("pan", (-0.3, 0.3)[i % 2] if tipo in ("whoosh", "swish") else 0)
        out[i0:i0 + len(s), 0] += s * (1 - pan) ** 0.5; out[i0:i0 + len(s), 1] += s * (1 + pan) ** 0.5
    escribir(p / "audio" / "sfx.wav", out)
    print(f"audio/sfx.wav ({len(eventos)} efectos)")


def nivel(x):
    y = filtro(x, lo=100)
    return 20 * np.log10(np.sqrt((y ** 2).mean()) + 1e-12)


def cmd_mezclar(p: Path, a) -> None:
    voz = leer(p / "edit" / "voz.wav"); N = len(voz)
    mus = leer(p / "audio" / "musica.wav")[:N] if (p / "audio" / "musica.wav").exists() else np.zeros((N, 2))
    sfx = leer(p / "audio" / "sfx.wav")[:N] if (p / "audio" / "sfx.wav").exists() else np.zeros((N, 2))
    mus = np.pad(mus, ((0, N - len(mus)), (0, 0))); sfx = np.pad(sfx, ((0, N - len(sfx)), (0, 0)))
    v = voz.mean(axis=1); blk = int(0.01 * SR); nb = N // blk + 1
    rms = np.array([np.sqrt((v[i * blk:(i + 1) * blk] ** 2).mean()) if i * blk < N else 0 for i in range(nb)])
    act = (rms > 10 ** (-40 / 20)).astype(float); eb = np.zeros(nb); cur = 0.0
    ku, kd = 1 - np.exp(-0.01 / 0.04), 1 - np.exp(-0.01 / 0.35)
    for i, x in enumerate(act):
        cur += (x - cur) * (ku if x > cur else kd); eb[i] = cur
    env = np.interp(np.arange(N), np.arange(nb) * blk + blk / 2, eb)
    if np.abs(mus).max() > 0:
        hablado = np.repeat(act, blk)[:N] > 0
        mus *= 10 ** ((nivel(voz[hablado]) + a.musica_db - nivel(mus)) / 20)
        mus *= (10 ** (-(3.0 * env) / 20))[:, None]
    pre = voz + mus + sfx
    pre *= min(1.0, 0.98 / max(np.abs(pre).max(), 1e-9))
    tmp = p / "audio" / "premezcla.wav"; escribir(tmp, pre)
    meta = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(tmp), "-af",
                           f"loudnorm=I={a.lufs}:TP=-1.5:LRA=11:print_format=json", "-f", "null", "-"],
                          capture_output=True, text=True).stderr
    j = json.loads(re.findall(r"\{[^{}]*\}", meta)[-1])
    filt = (f"loudnorm=I={a.lufs}:TP=-1.5:LRA=11:measured_I={j['input_i']}:measured_TP={j['input_tp']}:"
            f"measured_LRA={j['input_lra']}:measured_thresh={j['input_thresh']}:offset={j['target_offset']}:linear=true")
    subprocess.run(["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-i", str(tmp), "-af", filt, "-ar", str(SR),
                    "-c:a", "pcm_s16le", str(p / "audio" / "mezcla.wav")], check=True)
    print(f"audio/mezcla.wav (música {a.musica_db} dB bajo la voz, objetivo {a.lufs} LUFS)")


def main() -> None:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    m = sub.add_parser("musica"); m.add_argument("proyecto", type=Path)
    m.add_argument("--estilo", choices=list(ESTILOS), default="lofi"); m.add_argument("--bpm", type=int)
    m.add_argument("--semilla", type=int, default=7)
    s = sub.add_parser("sfx"); s.add_argument("proyecto", type=Path)
    x = sub.add_parser("mezclar"); x.add_argument("proyecto", type=Path)
    x.add_argument("--musica-db", type=float, default=-12.0); x.add_argument("--lufs", type=float, default=-14.0)
    a = ap.parse_args()
    {"musica": cmd_musica, "sfx": cmd_sfx, "mezclar": cmd_mezclar}[a.cmd](a.proyecto.resolve(), a)


if __name__ == "__main__":
    main()
