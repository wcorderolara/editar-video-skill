"""Crea la carpeta de un proyecto de vídeo con su estructura y su memoria.

Uso:
    python nuevo_proyecto.py <carpeta-padre> <nombre> [--brutos ARCHIVO ...] [--marca RUTA]

Los brutos se enlazan (enlace duro si se puede, copia si no) y nunca se modifican.
Con --marca se llama a importar_marca.py para cargar el design system. Vale una ruta o el nombre de una
subcarpeta de la biblioteca de design systems (<skill>/disenos/ o $EDITAR_VIDEO_DISENOS). Con --disenos se
lista la biblioteca y se sale.
"""
from __future__ import annotations

import argparse
import datetime as dt
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent
DISENOS = Path(os.environ.get("EDITAR_VIDEO_DISENOS") or AQUI.parent / "disenos")


def biblioteca() -> list[Path]:
    """Design systems disponibles: cada subcarpeta (o ZIP) de la biblioteca."""
    if not DISENOS.is_dir():
        return []
    return sorted(d for d in DISENOS.iterdir() if (d.is_dir() and not d.name.startswith((".", "_"))) or d.suffix == ".zip")


def resolver_marca(m: Path) -> Path:
    if m.exists():
        return m
    for d in biblioteca():
        if d.name == str(m) or d.stem == str(m):
            return d
    nombres = ", ".join(d.name for d in biblioteca()) or "ninguno"
    sys.exit(f"no encuentro el design system «{m}». En {DISENOS} hay: {nombres}")

CARPETAS = {
    "brutos": "Grabaciones originales. Solo lectura: nunca se mueven, recortan ni sobrescriben.",
    "marca": "Design system: tokens de color y fuente, logos e imágenes. Es la referencia primaria de estilo.",
    "referencias": "Vídeos o capturas de estilo que hay que imitar (opcional).",
    "recursos": "Material para usar en el vídeo: capturas, b-roll, datos (por ejemplo, estrellas de GitHub).",
    "edit": "Trabajo intermedio: transcripciones, órdenes habladas, EDL y corte base.",
    "graficos": "Proyecto de HyperFrames con las animaciones, los subtítulos y el editor en localhost.",
    "audio": "Música y efectos generados por código, y la mezcla.",
    "salida": "Entregables finales versionados (v01, v02...).",
}


def slug(texto: str) -> str:
    s = re.sub(r"[^\w\s-]", "", texto.lower(), flags=re.UNICODE)
    return re.sub(r"[\s_]+", "-", s).strip("-") or "video"


def enlazar(origen: Path, destino: Path) -> str:
    if destino.exists():
        return "ya estaba"
    try:
        os.link(origen, destino)
        return "enlace duro"
    except OSError:
        shutil.copy2(origen, destino)
        return "copia"


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("padre", type=Path, nargs="?")
    ap.add_argument("nombre", nargs="?")
    ap.add_argument("--brutos", nargs="*", type=Path, default=[])
    ap.add_argument("--marca", type=Path, default=None, help="Ruta o nombre en disenos/ del design system")
    ap.add_argument("--disenos", action="store_true", help="Lista los design systems de la biblioteca y sale")
    args = ap.parse_args()
    if args.disenos:
        print(f"biblioteca: {DISENOS}")
        for d in biblioteca():
            print(f"  {d.name}")
        if not biblioteca():
            print("  (vacía: cada uno pone aquí sus design systems, ver disenos/LEEME.md)")
        return
    if not args.padre or not args.nombre:
        ap.error("faltan la carpeta padre y el nombre del proyecto")

    raiz = (args.padre / slug(args.nombre)).resolve()
    raiz.mkdir(parents=True, exist_ok=True)
    for nombre, uso in CARPETAS.items():
        (raiz / nombre).mkdir(exist_ok=True)
        leeme = raiz / nombre / "LEEME.md"
        if not leeme.exists():
            leeme.write_text(f"# {nombre}/\n\n{uso}\n", encoding="utf-8")
    (raiz / "edit" / "transcripts").mkdir(exist_ok=True)

    for b in args.brutos:
        b = b.resolve()
        if not b.exists():
            sys.exit(f"no existe el bruto: {b}")
        print(f"bruto {b.name}: {enlazar(b, raiz / 'brutos' / b.name)}")

    proyecto = raiz / "proyecto.md"
    if not proyecto.exists():
        hoy = dt.date.today().isoformat()
        proyecto.write_text(
            f"# {args.nombre}\n\nCreado: {hoy}\n\n"
            "## Encargo\n\n(qué vídeo es, para qué plataforma, duración y formato objetivo)\n\n"
            "## Decisiones\n\n(tomas, órdenes habladas aplicadas, estilo, música: con el porqué)\n\n"
            "## Sesiones\n\n",
            encoding="utf-8",
        )

    if args.marca:
        subprocess.run([sys.executable, str(AQUI / "importar_marca.py"), str(resolver_marca(args.marca)), str(raiz / "marca")],
                       check=True)

    print(f"proyecto listo: {raiz}")


if __name__ == "__main__":
    main()
