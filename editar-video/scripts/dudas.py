"""Informe de dudas: dónde había más de una toma posible y por qué se ha elegido la que va en el montaje.

Para cada tramo del montaje (edit/edl.json) busca en edit/frases.md las otras frases que dicen casi lo mismo (otras
tomas) y las lista con su momento en el bruto, su texto y por qué no se han usado (llevan una orden hablada, están
cortadas...). Si el tramo trae un campo "duda" escrito al decidir el montaje, también sale. Así el creador decide
sin ver el bruto entero, y el cambio cuesta poco: se toca el tramo en edl.json y se repite montar → escenas →
estudio (hyperframes preview), sin exportar hasta el final.

Escribe edit/dudas.md.

Uso:
    python dudas.py <proyecto> [--parecido 0.5]
"""
from __future__ import annotations

import argparse
import json
import re
from difflib import SequenceMatcher
from pathlib import Path

RE_FRASE = re.compile(r"^- (⚑ )?`([^`]+)` \[([\d.]+)-([\d.]+)\] (.*)$")


def palabras(t: str) -> list[str]:
    return re.findall(r"\w+", t.lower())


def parecido(a: str, b: str) -> float:
    """El mayor parecido entre las frases completas o entre dos de sus oraciones (las tomas suelen compartir el
    arranque y luego cambiar)."""
    mejor = SequenceMatcher(None, palabras(a), palabras(b)).ratio()
    oa = [o for o in re.split(r"[.?!]+", a) if len(palabras(o)) >= 4]
    ob = [o for o in re.split(r"[.?!]+", b) if len(palabras(o)) >= 4]
    for x in oa:
        for y in ob:
            mejor = max(mejor, SequenceMatcher(None, palabras(x), palabras(y)).ratio())
    return mejor


def mmss(t: float) -> str:
    return f"{int(t // 60)}:{t % 60:04.1f}"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("proyecto")
    ap.add_argument("--parecido", type=float, default=0.5)
    a = ap.parse_args()
    p = Path(a.proyecto).resolve()
    frases = []
    for ln in (p / "edit" / "frases.md").read_text(encoding="utf-8").splitlines():
        m = RE_FRASE.match(ln)
        if m:
            frases.append({"id": m[2], "orden": bool(m[1]), "start": float(m[3]), "end": float(m[4]), "texto": m[5]})
    por_id = {f["id"]: f for f in frases}
    edl = json.loads((p / "edit" / "edl.json").read_text(encoding="utf-8"))
    montado = p / "edit" / "edl-montado.json"
    salidas = [r.get("out_start") for r in json.loads(montado.read_text(encoding="utf-8"))["ranges"]] if montado.exists() else []
    usadas = set()
    for r in edl["ranges"]:
        for f in frases:
            if f["start"] < r["end"] and f["end"] > r["start"] and f["id"].startswith(r["source"] + "#"):
                usadas.add(f["id"])

    bloques, n = [], 0
    for i, r in enumerate(edl["ranges"]):
        fid = f'{r["source"]}#{r["orden"]}' if r.get("orden") else None
        elegida = por_id.get(fid) or next((f for f in frases if f["start"] < r["end"] and f["end"] > r["start"]), None)
        if not elegida:
            continue
        otras = []
        for f in frases:
            if f["id"] in usadas or f["id"] == elegida["id"]:
                continue
            sim = parecido(elegida["texto"], f["texto"])
            if sim >= a.parecido:
                k = frases.index(f)
                sig = frases[k + 1] if k + 1 < len(frases) else None
                if f["orden"]:
                    motivo = "lleva una orden hablada (repetir, cortar...)"
                elif sig and sig["orden"] and sig["start"] - f["end"] < 12:
                    motivo = f"la descarta la orden que va después (`{sig['id']}`)"
                elif False:
                    motivo = "lleva una orden hablada (repetir, cortar...)"
                elif f["texto"].rstrip().endswith(("...", "…")):
                    motivo = "se queda a medias"
                elif len(palabras(f["texto"])) < len(palabras(elegida["texto"])) * .7:
                    motivo = "más corta, dice menos"
                else:
                    motivo = "toma válida: aquí es donde de verdad hay que decidir"
                otras.append((sim, f, motivo))
        if not otras and not r.get("duda"):
            continue
        otras.sort(key=lambda x: x[1]["start"])
        validas = sum(1 for o in otras if o[2].startswith("toma válida"))
        sal = f" · en el vídeo a {mmss(salidas[i])}" if i < len(salidas) and salidas[i] is not None else ""
        txt = [f"## «{elegida['texto'][:70]}{'…' if len(elegida['texto']) > 70 else ''}»{sal}",
               "",
               f"- **Elegida:** `{elegida['id']}` [{mmss(elegida['start'])}] {elegida['texto']}",
               f"- **Por qué:** {r.get('reason', 'sin anotar')}"]
        if r.get("duda"):
            txt.append(f"- **Duda al montar:** {r['duda']}")
        txt.append(f"- **Otras tomas ({len(otras)}, {validas} válidas):**")
        for sim, f, motivo in otras:
            txt.append(f"  - `{f['id']}` [{mmss(f['start'])}] parecido {sim:.0%}, {motivo}. «{f['texto']}»")
        bloques.append((validas, "\n".join(txt)))

    bloques.sort(key=lambda b: -b[0])  # primero donde hay más tomas válidas
    n = len(bloques)
    bloques = [(v, t.replace("## «", f"## {i + 1}. «", 1)) for i, (v, t) in enumerate(bloques)]
    cab = ["# Dudas del montaje", "",
           "Puntos donde había más de una toma posible. Para cambiar una: en `edit/edl.json` se cambia el tramo por el "
           "de la otra toma (start, end y orden) y se repite `montar.py` → `escenas.py` → estudio. Exportar, solo al final.",
           "", f"{n} puntos con alternativas, ordenados por número de tomas válidas.", "", ""]
    (p / "edit" / "dudas.md").write_text("\n".join(cab) + "\n\n".join(b for _, b in bloques) + "\n", encoding="utf-8")
    print(f"{n} puntos con alternativas en edit/dudas.md")


if __name__ == "__main__":
    main()
