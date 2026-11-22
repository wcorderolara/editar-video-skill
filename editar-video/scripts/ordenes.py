"""Detecta las órdenes de edición que el creador dice en voz alta mientras graba.

Ejemplos que reconoce (español e inglés):
- Repetir o cortar:  «repetimos», «otra vez», «corta esto», «esta frase la quitas», «no me ha gustado», «cut that».
- Mover:             «esto lo pones al principio», «esta frase va antes de la anterior», «lo que voy a grabar ahora
                     ponlo antes de lo de la carpeta», «put this before ...».
- Elegir toma:       «esta es la buena», «me gusta más esta», «quédate con la segunda».
- Pedir un recurso:  «aquí pon un gráfico de...», «mete un zoom», «aquí va la captura de...».
- Nota al editor:    «nota para la edición...», «Claude, aquí...», «para el editor...».

El script NO decide: marca candidatos con su contexto (frases de antes y de después, porque muchas órdenes se
refieren a lo que viene, como «lo que voy a grabar ahora...») y el modelo interpreta cada una al montar la EDL.
La frase de la orden nunca entra en el montaje.

Salida: <proyecto>/edit/frases.md (todas las frases con id y tiempos), ordenes.json y ordenes.md.
Uso:
    python ordenes.py <proyecto> [--pausa 0.5] [--contexto 3]
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

PATRONES = [
    ("repetir", r"\b(repetimos|repito|repetir|repite|otra vez|de nuevo|desde el principio|vuelvo a (decir|empezar|grabar)"
                r"|la vuelvo a decir|una vez m[aá]s|no me ha gustado|me he equivocado|me he liado|me he trabado"
                r"|let'?s (redo|do (that|it) again)|one more time|again|take two)\b"),
    ("cortar", r"\b(c[oó]rta(lo|la|me)?( esto| eso| esta| esa)?|esto (lo )?(cortas|quitas|fuera|sobra)|esta (frase|parte|toma) "
               r"(la |lo )?(quitas|cortas|fuera|sobra|no (la |lo )?pongas)|eso no (lo )?pongas|esto no (lo )?pongas"
               r"|esto tampoco lo voy a poner|qu[ií]talo|qu[ií]tala|cut (this|that)|remove (this|that))\b"),
    ("mover", r"\b((lo|la|esto|esta frase|esta parte|eso|lo que acabo de decir|lo que voy a (decir|grabar)( ahora)?"
              r"|lo siguiente)\b.{0,40}?\b(pones|pon|ponlo|ponla|va|vaya|colocas|metes|mueves|muevas|llevas)\b.{0,30}?"
              r"\b(al principio|al inicio|antes|despu[eé]s|delante|detr[aá]s|al final|primero)\b"
              r"|\b(ponlo|ponla|esto va|esta va|mu[eé]velo|mu[eé]vela) (antes|despu[eé]s|al principio|al final|delante|detr[aá]s)\b"
              r"|\b(put|move) (this|that|it)( part| line)? (before|after|to the (start|beginning|end)|first)\b)"),
    ("elegir", r"\b(esta es la buena|esta (toma )?(es la que )?vale|me gusta m[aá]s (esta|lo que|la)|qu[eé]date con (esta|la)"
               r"|la buena es|usa (esta|la (primera|segunda|tercera|[uú]ltima))|this (one|take) is (good|the one)|keep this one)\b"),
    ("recurso", r"\b(aqu[ií] (pon|pones|mete|metes|a[ñn]ade|a[ñn]ades|va|iria|ir[ií]a)( un| una| el| la)?"
                r"|pon(ed|me)? (un|una) (gr[aá]fico|zoom|captura|texto|r[oó]tulo|b-?roll|imagen|animaci[oó]n|efecto)"
                r"|mete (un|una) (gr[aá]fico|zoom|captura|texto|r[oó]tulo|imagen|animaci[oó]n|efecto)"
                r"|(add|put) (a|an) (graphic|zoom|screenshot|title|b-?roll|image|animation) here)\b"),
    ("nota", r"\b(nota para (el editor|la edici[oó]n|claude|edici[oó]n)|para el editor|para la edici[oó]n"
             r"|note for (the )?edit(or)?)\b|^\W*(editor|claude)\s*,"),
]
RE = [(t, re.compile(p, re.I)) for t, p in PATRONES]


def frases(transcript: dict, pausa: float) -> list[dict]:
    words = [w for w in transcript["words"] if w.get("type") == "word"]
    out, cur = [], []
    for w in words:
        if cur and w["start"] - cur[-1]["end"] >= pausa:
            out.append(cur)
            cur = []
        cur.append(w)
    if cur:
        out.append(cur)
    return [{"start": c[0]["start"], "end": c[-1]["end"], "texto": " ".join(w["text"] for w in c),
             "palabras": c} for c in out]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("proyecto", type=Path)
    ap.add_argument("--pausa", type=float, default=0.5)
    ap.add_argument("--contexto", type=int, default=3)
    a = ap.parse_args()
    edit = a.proyecto.resolve() / "edit"
    trans = sorted((edit / "transcripts").glob("*.json"))
    if not trans:
        raise SystemExit("no hay transcripciones en edit/transcripts (lanza antes transcribir.py)")

    todas, ordenes = [], []
    for t in trans:
        fr = frases(json.loads(t.read_text(encoding="utf-8")), a.pausa)
        for i, f in enumerate(fr):
            f["id"] = f"{t.stem}#P{i + 1:03d}"
            f["fuente"] = t.stem
        todas.append((t.stem, fr))
        for i, f in enumerate(fr):
            tipos = []
            for tipo, rx in RE:
                m = rx.search(f["texto"])
                if m:
                    # Tiempo exacto de la orden: primera palabra que encaja con el inicio de la coincidencia.
                    pref = len(f["texto"][:m.start()].split())
                    w = f["palabras"][min(pref, len(f["palabras"]) - 1)]
                    tipos.append({"tipo": tipo, "texto": m.group(0), "t": w["start"]})
            if tipos:
                ordenes.append({
                    "id": f["id"], "fuente": t.stem, "frase": f["texto"], "start": f["start"], "end": f["end"],
                    "coincidencias": tipos,
                    "antes": [{"id": x["id"], "start": x["start"], "end": x["end"], "texto": x["texto"]}
                              for x in fr[max(0, i - a.contexto):i]],
                    "despues": [{"id": x["id"], "start": x["start"], "end": x["end"], "texto": x["texto"]}
                                for x in fr[i + 1:i + 1 + a.contexto]],
                    "decision": None,
                })

    md = ["# Frases de todos los brutos", "", "Id, tiempo en el bruto y texto. Las marcadas con ⚑ contienen una orden.", ""]
    marcadas = {o["id"] for o in ordenes}
    for fuente, fr in todas:
        md += [f"## {fuente}", ""]
        md += [f"- {'⚑ ' if f['id'] in marcadas else ''}`{f['id']}` [{f['start']:.2f}-{f['end']:.2f}] {f['texto']}" for f in fr]
        md.append("")
    (edit / "frases.md").write_text("\n".join(md), encoding="utf-8")

    (edit / "ordenes.json").write_text(json.dumps(ordenes, ensure_ascii=False, indent=1), encoding="utf-8")
    om = ["# Órdenes habladas detectadas", "",
          "Revisar cada una con su contexto y anotar en `decision` qué se ha hecho (cortar la toma anterior, mover la",
          "frase X antes de Y, poner un recurso, ignorar si era parte del discurso). La frase de la orden nunca entra.", ""]
    for o in ordenes:
        tipos = ", ".join(f"{c['tipo']} («{c['texto']}» en {c['t']:.2f})" for c in o["coincidencias"])
        om.append(f"## `{o['id']}` [{o['start']:.2f}-{o['end']:.2f}] {tipos}")
        om += [f"    antes  `{x['id']}` {x['texto']}" for x in o["antes"]]
        om.append(f"  → ORDEN  {o['frase']}")
        om += [f"    después `{x['id']}` {x['texto']}" for x in o["despues"]]
        om.append("")
    (edit / "ordenes.md").write_text("\n".join(om), encoding="utf-8")
    cuenta = {}
    for o in ordenes:
        for c in o["coincidencias"]:
            cuenta[c["tipo"]] = cuenta.get(c["tipo"], 0) + 1
    n = sum(len(fr) for _, fr in todas)
    print(f"{n} frases, {len(ordenes)} con orden {cuenta} → edit/ordenes.md, edit/frases.md")


if __name__ == "__main__":
    main()
