"""Importa un design system (de Claude Design, una web, Figma exportado o a mano) a la carpeta marca/ del proyecto.

Acepta una carpeta, un ZIP o un archivo suelto (.css, .html, .json, .md). Busca:
- variables CSS (--color-..., --font-...) y tokens JSON (formato W3C con $value o plano),
- familias tipográficas, @import de Google Fonts y archivos de fuente (.woff2, .woff, .ttf, .otf),
- logos e imágenes (.svg, .png, .jpg, .webp),
- documentos de marca (.md).

Escribe en <destino>/:
    marca.json   tokens normalizados (colores, fuentes, otros, archivos)
    tokens.css   :root con todas las variables, listo para enlazar desde HyperFrames
    MARCA.md     resumen legible para el modelo (qué usar y dónde)
    fuentes/, imagenes/, docs/   copias de los archivos encontrados

Uso:
    python importar_marca.py <origen> <destino>
"""
from __future__ import annotations

import json
import re
import shutil
import sys
import tempfile
import zipfile
from pathlib import Path

EXT_FUENTE = {".woff2", ".woff", ".ttf", ".otf"}
EXT_IMAGEN = {".svg", ".png", ".jpg", ".jpeg", ".webp"}
EXT_TEXTO = {".css", ".scss", ".html", ".htm", ".md", ".json", ".txt"}
IGNORAR = {"node_modules", ".git", "__pycache__", "dist", "build", ".next"}

RE_VAR = re.compile(r"(--[\w-]+)\s*:\s*([^;}{]+?)\s*(?:;|})")
RE_COLOR = re.compile(r"^(#[0-9a-fA-F]{3,8}|(?:rgb|rgba|hsl|hsla|oklch|oklab|lab|lch|color)\([^)]*\))$")
RE_FAMILIA = re.compile(r"font-family\s*:\s*([^;}{]+)", re.I)
RE_GFONTS = re.compile(r"https://fonts\.googleapis\.com/css2?\?[^\"')\s]+")


def archivos(origen: Path):
    if origen.is_file():
        yield origen
        return
    for p in origen.rglob("*"):
        if p.is_file() and not any(part in IGNORAR for part in p.parts):
            yield p


def aplanar_json(d, prefijo=""):
    """Tokens W3C ({"$value": ...}) o diccionarios planos → {"--a-b": valor}."""
    out = {}
    if isinstance(d, dict):
        if "$value" in d or "value" in d and not isinstance(d.get("value"), (dict, list)):
            v = d.get("$value", d.get("value"))
            if isinstance(v, (str, int, float)):
                out["--" + prefijo.strip("-")] = str(v)
            return out
        for k, v in d.items():
            if str(k).startswith("$"):
                continue
            out.update(aplanar_json(v, f"{prefijo}{k}-"))
    elif isinstance(d, (str, int, float)) and prefijo:
        out["--" + prefijo.strip("-")] = str(d)
    return out


def clasificar(variables: dict[str, str]):
    colores, fuentes, otros = {}, {}, {}
    for k, v in variables.items():
        nombre = k.lower()
        if RE_COLOR.match(v.strip()):
            colores[k] = v.strip()
        elif "font" in nombre or "family" in nombre or "typeface" in nombre:
            fuentes[k] = v.strip()
        else:
            otros[k] = v.strip()
    return colores, fuentes, otros


def main() -> None:
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    origen, destino = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()
    if not origen.exists():
        sys.exit(f"no existe: {origen}")
    destino.mkdir(parents=True, exist_ok=True)

    tmp = None
    if origen.suffix.lower() == ".zip":
        tmp = tempfile.TemporaryDirectory()
        with zipfile.ZipFile(origen) as z:
            z.extractall(tmp.name)
        raiz = Path(tmp.name)
    else:
        raiz = origen

    variables: dict[str, str] = {}
    familias: set[str] = set()
    gfonts: set[str] = set()
    copiados = {"fuentes": [], "imagenes": [], "docs": []}

    for p in archivos(raiz):
        ext = p.suffix.lower()
        if ext in EXT_FUENTE or ext in EXT_IMAGEN or ext == ".md":
            sub = "fuentes" if ext in EXT_FUENTE else "imagenes" if ext in EXT_IMAGEN else "docs"
            (destino / sub).mkdir(exist_ok=True)
            dst = destino / sub / p.name
            if p.resolve() != dst.resolve():
                shutil.copy2(p, dst)
            copiados[sub].append(f"{sub}/{p.name}")
        if ext not in EXT_TEXTO:
            continue
        texto = p.read_text(encoding="utf-8", errors="ignore")
        if ext == ".json":
            try:
                variables.update(aplanar_json(json.loads(texto)))
            except json.JSONDecodeError:
                pass
        for k, v in RE_VAR.findall(texto):
            variables.setdefault(k, v)
        for f in RE_FAMILIA.findall(texto):
            if "var(" not in f:
                familias.add(f.strip())
        gfonts.update(RE_GFONTS.findall(texto))

    colores, fuentes, otros = clasificar(variables)
    genericas = {"inherit", "initial", "unset", "monospace", "sans-serif", "serif", "system-ui", "cursive", "fantasy"}
    for f in sorted(familias):
        if f.strip().strip("'\"").lower() not in genericas:
            fuentes.setdefault(f"font-family:{len(fuentes)}", f)
    for u in sorted(gfonts):
        for fam in re.findall(r"family=([^:&]+)", u):
            fuentes.setdefault(f"google:{fam.replace('+', ' ')}", fam.replace("+", " "))
    logos = [i for i in copiados["imagenes"] if "logo" in i.lower() or "isotipo" in i.lower() or "mark" in i.lower()]

    marca = {
        "origen": str(origen),
        "colores": colores,
        "fuentes": fuentes,
        "google_fonts": sorted(gfonts),
        "otros_tokens": otros,
        "logos": logos,
        "imagenes": [i for i in copiados["imagenes"] if i not in logos],
        "archivos_fuente": copiados["fuentes"],
        "docs": copiados["docs"],
    }
    (destino / "marca.json").write_text(json.dumps(marca, ensure_ascii=False, indent=2), encoding="utf-8")

    css = ["/* Generado por importar_marca.py. Enlazar desde las composiciones de HyperFrames. */"]
    css += [f"@import url('{u}');" for u in sorted(gfonts)]
    for f in copiados["fuentes"]:
        fam = Path(f).stem.split("-")[0]
        css.append(f"@font-face {{ font-family: '{fam}'; src: url('{f}'); }}")
    css.append(":root {")
    css += [f"  {k}: {v};" for k, v in variables.items()]
    css.append("}")
    (destino / "tokens.css").write_text("\n".join(css) + "\n", encoding="utf-8")

    def lista(d):
        return "\n".join(f"- `{k}`: {v}" for k, v in d.items()) or "- (ninguno)"

    resumen = f"""# Marca del proyecto

Origen: `{origen}`. Esta carpeta es la **referencia primaria** de estilo: manda sobre cualquier estilo por defecto
de la skill y sobre los vídeos de referencia. Si falta algo (por ejemplo, no hay fuente de titulares), se propone y se
confirma con el usuario antes de inventarlo.

## Colores ({len(colores)})
{lista(colores)}

## Tipografía ({len(fuentes)})
{lista(fuentes)}
{"".join(f"{chr(10)}- Google Fonts: {u}" for u in sorted(gfonts))}
{"".join(f"{chr(10)}- Archivo: `{f}`" for f in copiados["fuentes"])}

## Logos
{chr(10).join(f"- `{l}`" for l in logos) or "- (ninguno)"}

## Otras imágenes
{chr(10).join(f"- `{i}`" for i in marca["imagenes"][:40]) or "- (ninguna)"}

## Documentos de marca
{chr(10).join(f"- `{d}` (leer antes de diseñar)" for d in copiados["docs"]) or "- (ninguno)"}

## Otros tokens ({len(otros)})
{lista(dict(list(otros.items())[:40]))}
"""
    (destino / "MARCA.md").write_text(resumen, encoding="utf-8")
    if tmp:
        tmp.cleanup()
    print(f"marca importada en {destino}: {len(colores)} colores, {len(fuentes)} fuentes, "
          f"{len(logos)} logos, {len(marca['imagenes'])} imágenes, {len(copiados['docs'])} docs")


if __name__ == "__main__":
    main()
