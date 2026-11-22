"""Kit de escenas animadas para HyperFrames: convierte graficos/plan.json en la composición completa del vídeo.

Cada escena se ancla a una frase de la transcripción del corte (entra con la palabra que la nombra) y se viste con
los «roles» de la marca. Lo visual parte de lo que mejor funcionó en la prueba de las cinco skills (HyperFrames y
Herk Edit Kit) y de las reglas que salieron de la revisión:

  * Ningún texto ni elemento estático pisa la cabeza. Se lee edit/cara.json (cara.py) y, con el zoom y la pantalla
    partida de cada momento, cada escena se coloca y se escala para quedar fuera. Si en pantalla completa no cabe
    sin encogerse demasiado, pasa sola a pantalla partida. Solo "sobre_cabeza" puede ir encima, siguiendo la cabeza.
  * El texto se mide con la fuente real (Pillow), así las cajas se ajustan a su contenido y nada se sale.
  * Pantalla partida con la cara centrada en su panel y, detrás, el propio vídeo desenfocado y oscurecido (nada de
    bloques negros). En pantalla completa, degradado oscuro a la izquierda solo hasta donde llega el contenido.
  * Pastillas, sellos y elementos sueltos se quedan al menos 1,3 s en pantalla.
  * Subtítulos centrados en el hueco libre: en pantalla partida, en el lado de los gráficos; en completa, se apartan
    si fueran a pisar la barbilla.

Qué genera en graficos/:
    index.html              composición raíz: fondo, cámara (completa ↔ partida, zoom por tramo, golpes de zoom),
                            escenas y subtítulos
    compositions/<id>.html  una subcomposición por escena, con data-anchor para validate-beat-sync.mjs
    assets/fonts/           las fuentes de la marca
y en edit/: sfx.json (efectos para sonido.py) y composicion.md (modo, escala y distancia a la cabeza de cada escena).

Tipos de escena (todas aceptan "id", "ancla", "hasta" o "dur", "adelanto", "cola", "modo": "partida" | "completa"):
    titular      palabras grandes que aparecen con su voz: "lineas": [["ya","no","edito"],["*mis","*vídeos"]]
                 (* = acento), "etiqueta", "pastilla": {"texto","en"}, "tamano"
    cifra        contador: "valor", "unidad", "etiqueta", "sub"
    lista        ventana con casillas que se marcan: "archivo", "items": [{"texto","en"}], "total": {"texto","en"}
    comparar     barras antes/ahora: "titulo", "antes"/"ahora": {"etiqueta","texto","en"}, "sello", "nota"
    terminal     comando que se teclea y pasos con ✓: "ruta", "comando", "pasos": [{"texto","en"}]
    decisiones   tarjeta de decisiones: "filas": [{"etiqueta","tipo": "tomas"|"deslizador"|"tachar","opciones",
                 "elegida","valor","en"}], "final": {"lineas","en"}
    repos        tarjetas de repositorios apiladas con captura y estrellas: "items": [{"nombre","captura",
                 "estrellas","licencia"}], "etiqueta"
    vinetas      viñetas ladeadas en columna que se funden en una tarjeta: "fichas": [{"nombre","estrellas"}],
                 "fichas_en", "titulo", "titulo_en", "etiqueta", "sello": {"texto","en"}, "pastilla": {"texto","en"}
    cta          cierre: "lineas", "pastilla", "sello": {"texto","en"}
    sobre_cabeza pastilla que flota sobre la cabeza y sigue su movimiento: "texto". Solo si se pide, si lo trae
                 la referencia o si es orgánico; es lo único que puede ir encima de la cabeza.
Opcional en plan.json: "zooms": [{"en": "frase", "escala": 1.15, "dur": 1.0}] golpes de zoom hacia la cara.
"en" y "ancla" son frases exactas del corte (edit/corte-palabras.json). Una escena no pisa a la siguiente.

Uso:
    python escenas.py <proyecto>            (lee graficos/plan.json y edit/cara.json)
"""
from __future__ import annotations

import html
import json
import re
import shutil
import sys
from pathlib import Path

from PIL import ImageFont

ESC = html.escape
W, H = 1920, 1080
ZONA_Y = (80, 860)          # banda vertical libre para gráficos (debajo van los subtítulos)
MARGEN_CARA = 56            # distancia mínima de cualquier elemento estático a la cabeza
PANEL = (1176, 24, 1896, 1056)  # panel de la cámara en pantalla partida
X_COMPLETA, X_PARTIDA = 104, 92
ESCALA_MIN = 0.66           # por debajo, la escena pasa a pantalla partida
SOSTENER = 1.3              # segundos mínimos en pantalla de pastillas y sellos
PARTIBLES = {"cifra", "lista", "comparar", "decisiones", "repos", "vinetas", "titular", "cta", "terminal"}


def norm(t: str) -> str:
    return re.sub(r"[^\w]", "", t.lower())


class Tiempos:
    def __init__(self, words):
        self.w = words

    def frase(self, texto: str, desde: float = 0.0) -> tuple[float, float]:
        # Sin espacios ni signos, así «Claude Code» encaja con una palabra fundida «Claude Code,».
        meta = norm(texto)
        for i, w in enumerate(self.w):
            if w["start"] < desde - 0.05:
                continue
            acc, j = "", i
            while j < len(self.w) and len(acc) < len(meta):
                acc += norm(self.w[j]["text"]); j += 1
            if acc == meta:
                return w["start"], self.w[j - 1]["end"]
        raise SystemExit(f"plan.json: no encuentro «{texto}» a partir de {desde:.2f} s en el corte")

    def ini(self, texto, desde=0.0):
        return self.frase(texto, desde)[0]

    def fin(self, texto, desde=0.0):
        return self.frase(texto, desde)[1]


class Medidor:
    """Ancho real del texto con las fuentes de la marca (las mismas que carga el navegador)."""

    def __init__(self, rutas: dict[str, str]):
        self.rutas, self.cache, self.mono = rutas, {}, None

    def fuente(self, fam: str, size: int, peso: int):
        k = (fam, size, peso)
        if k not in self.cache:
            ruta = self.rutas.get(fam) or ("C:/Windows/Fonts/consolab.ttf" if peso >= 600 else "C:/Windows/Fonts/consola.ttf")
            try:
                f = ImageFont.truetype(ruta, size)
            except OSError:
                f = ImageFont.truetype("arial.ttf", size)
            try:
                ejes = f.get_variation_axes()
                f.set_variation_by_axes([peso if b"eight" in a["name"] else
                                         min(a["maximum"], max(a["minimum"], size)) if b"ptical" in a["name"] else
                                         a["default"] for a in ejes])
            except Exception:
                pass
            self.cache[k] = f
        return self.cache[k]

    def ancho(self, texto: str, fam: str, size: float, peso: int = 400, tracking: float = 0.0) -> float:
        f = self.fuente(fam, max(1, int(round(size))), peso)
        w = f.getlength(texto) + tracking * size * max(0, len(texto) - 1)
        if fam not in self.rutas and self.mono == fam:
            # Monoespaciada sin archivo en la marca: el navegador del render puede usar otra (DejaVu, Menlo...),
            # algo más ancha que Consolas. Se mide con el peor caso para que nada se corte.
            w = max(w, .62 * size * len(texto))
        return w


class Camara:
    """Modelo de la cámara (el mismo que se escribe en GSAP) para saber dónde está la cabeza en cada instante."""

    def __init__(self, cortes, total, foco, cara):
        self.cortes, self.total, self.foco, self.cara = cortes, total, foco, cara
        self.golpes: list[tuple[float, float, float, tuple[float, float]]] = []  # t0, t1, escala, origen
        self.bloques: list[list[float]] = []  # [a, b, dx]

    def zoom(self, t):
        i = max(k for k, c in enumerate(self.cortes) if c <= t + 1e-6) if t >= self.cortes[0] else 0
        c = self.cortes[i]
        d = (self.cortes[i + 1] if i + 1 < len(self.cortes) else self.total) - c
        z0 = 1.0 if i % 2 == 0 else 1.1
        return z0 + .035 * min(1, max(0, (t - c) / d))

    def golpe(self, t):
        for t0, t1, k, o in self.golpes:
            if t0 <= t <= t1 + .35:
                if t < t0 + .25:
                    f = (t - t0) / .25
                elif t > t1:
                    f = 1 - (t - t1) / .35
                else:
                    f = 1
                return 1 + (k - 1) * f, o
        return 1.0, (0, 0)

    def cabeza(self, t, sin_partida=False, clave="cabeza"):
        """Caja de la cabeza (o de la cara, clave="cara") en pantalla [x0, y0, x1, y1] en el instante t."""
        m = self.cara[min(len(self.cara) - 1, max(0, int(round(t * 10))))][clave]
        x0, y0, x1, y1 = m[0], m[1], m[0] + m[2], m[1] + m[3]
        z = self.zoom(t); fx, fy = self.foco
        pts = [(fx + (x - fx) * z, fy + (y - fy) * z) for x, y in ((x0, y0), (x1, y1))]
        k, (ox, oy) = self.golpe(t)
        pts = [(ox + (x - ox) * k, oy + (y - oy) * k) for x, y in pts]
        (x0, y0), (x1, y1) = pts
        if not sin_partida:
            for a, b, dx in self.bloques:
                if a <= t <= b + .2:
                    x0, x1 = max(PANEL[0], x0 + dx), min(PANEL[2], x1 + dx)
        return [x0, max(0, y0), x1, min(H, y1)]

    def centro_cara(self, t):
        m = self.cara[min(len(self.cara) - 1, max(0, int(round(t * 10))))]["cara"]
        z = self.zoom(t); fx, fy = self.foco
        cx, cy = m[0] + m[2] / 2, m[1] + m[3] / 2
        return fx + (cx - fx) * z, fy + (cy - fy) * z

    def en_partida(self, t, margen=0.0):
        return any(a + margen <= t <= b - margen for a, b, _ in self.bloques)


def main() -> None:
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    p = Path(sys.argv[1]).resolve()
    g = p / "graficos"
    plan = json.loads((g / "plan.json").read_text(encoding="utf-8"))
    tr = json.loads((g / "assets" / "transcript.json").read_text(encoding="utf-8"))
    words, TOTAL = tr["words"], tr["duracion"]
    cortes = [r["out_start"] for r in json.loads((p / "edit" / "edl-montado.json").read_text(encoding="utf-8"))["ranges"]]
    ruta_cara = p / "edit" / "cara.json"
    if not ruta_cara.exists():
        sys.exit("falta edit/cara.json: ejecuta antes cara.py <proyecto>")
    cara = json.loads(ruta_cara.read_text(encoding="utf-8"))["muestras"]
    T = Tiempos(words)
    R = plan["roles"]
    A, BG, SURF, BORDER, FG, MUTED = R["acento"], R["fondo"], R["superficie"], R["borde"], R["texto"], R["apagado"]
    INK = R.get("texto_sobre_acento", BG)
    DISP, BODY, MONO = R["fuente_titulares"], R["fuente_texto"], R.get("fuente_mono", "Consolas")
    caja = R.get("caja_titulares", "none")
    tt = {"lower": "lowercase", "upper": "uppercase"}.get(caja, "none")
    cj = (lambda s: s.lower()) if caja == "lower" else (lambda s: s.upper()) if caja == "upper" else (lambda s: s)

    (g / "compositions").mkdir(exist_ok=True)
    # Fondo de la pantalla partida: el propio corte en pequeño (se desenfoca en CSS); archivo aparte y ligero.
    corte, fondo = g / "assets" / "corte.mp4", g / "assets" / "fondo.mp4"
    if not fondo.exists() or fondo.stat().st_mtime < corte.stat().st_mtime:
        import subprocess
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(corte), "-vf", "scale=480:270", "-an", "-c:v", "libx264",
                        "-crf", "30", "-preset", "veryfast", str(fondo)], check=True)
    fuentes_css, rutas = "", {}
    for f in R.get("archivos_fuente", []):
        src = (p / "marca" / f["archivo"]).resolve()
        rutas[f["familia"]] = str(src)
        dst = g / "assets" / "fonts" / src.name
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
        fuentes_css += (f"@font-face{{font-family:'{f['familia']}';src:url('../assets/fonts/{src.name}');"
                        f"font-weight:{f.get('peso', '100 900')};font-style:normal;}}\n")
    raiz_css = fuentes_css.replace("../assets/", "assets/")
    M = Medidor(rutas); M.mono = MONO

    def ad(texto, size, tr_=-.02):  # ancho de un titular
        return M.ancho(cj(texto), DISP, size, 400, tr_)

    def ab(texto, size, peso=700, tr_=0.0):  # ancho de texto normal
        return M.ancho(texto, BODY, size, peso, tr_)

    def am(texto, size, peso=700):
        return M.ancho(texto, MONO, size, peso)

    def alabel(texto, size=26):
        return M.ancho(texto.upper(), BODY, size, 600, .18)

    xs = sorted(m["cara"][0] + m["cara"][2] / 2 for m in cara)
    ys = sorted(m["cara"][1] + m["cara"][3] / 2 for m in cara)
    foco = (xs[len(xs) // 2], ys[len(ys) // 2])
    cam = Camara(cortes, TOTAL, foco, cara)

    BASE = f"""{fuentes_css}
#root{{position:absolute;inset:0;overflow:visible;font-family:'{BODY}',sans-serif;color:{FG};}}
.disp{{font-family:'{DISP}',sans-serif;text-transform:{tt};line-height:1;letter-spacing:-.02em;white-space:nowrap;}}
.mono{{font-family:'{MONO}',monospace;white-space:nowrap;}}
.o{{color:{A};}}
.abs{{position:absolute;}}
.pill{{display:inline-block;background:{A};color:{INK};font-weight:800;font-size:28px;letter-spacing:.06em;padding:10px 24px;
  border-radius:999px;text-transform:uppercase;white-space:nowrap;line-height:1.2;}}
.pill.ghost{{background:rgba(0,0,0,.35);color:{A};border:2px solid {A};}}
.label{{font-weight:600;font-size:26px;letter-spacing:.18em;color:{A};text-transform:uppercase;white-space:nowrap;line-height:1.2;}}
.card{{position:absolute;background:{SURF};border:2px solid {BORDER};border-radius:26px;box-shadow:0 30px 80px rgba(0,0,0,.55);}}
.stamp{{position:absolute;font-family:'{DISP}',sans-serif;text-transform:{tt};color:{INK};background:{A};border-radius:16px;
  padding:.06em 28px .2em;box-shadow:0 18px 50px rgba(0,0,0,.45);white-space:nowrap;line-height:1.05;}}
.dots span{{display:inline-block;width:16px;height:16px;border-radius:50%;margin-right:10px;}}
"""

    def pop(sel, t, d=.5, frm="y:50, scale:.9", ease="back.out(1.7)"):
        return (f'    tl.fromTo("{sel}",{{opacity:0,{frm}}},{{opacity:1,x:0,y:0,scale:1,rotation:0,duration:{d},'
                f'ease:"{ease}"}},{max(0.0, t):.3f});\n')

    def pop_rot(sel, t, rot, d=.55, frm="x:-160"):
        return (f'    tl.fromTo("{sel}",{{opacity:0,{frm},rotation:{rot * 4:.1f}}},{{opacity:1,x:0,y:0,rotation:{rot},'
                f'duration:{d},ease:"back.out(1.5)"}},{max(0.0, t):.3f});\n')

    def dots():
        return (f'<span class="dots"><span style="background:#FF5F57"></span><span style="background:#FEBC2E"></span>'
                f'<span style="background:#28C840"></span></span>')

    escenas = plan["escenas"]

    # ---------- 1. tiempos: entra antes de su ancla y acaba con "hasta" (+cola); pastillas y sellos se sostienen ----------
    tiempos = []
    for sc in escenas:
        a0 = T.ini(sc["ancla"], sc.get("desde", tiempos[-1][1] - 1 if tiempos else 0))
        s = max(0.05, a0 - sc.get("adelanto", 0.35))
        e = T.fin(sc["hasta"], a0) + sc.get("cola", 0.3) if "hasta" in sc else s + sc.get("dur", 3.0)
        for clave in ("pastilla", "sello", "total"):
            if isinstance(sc.get(clave), dict) and sc[clave].get("en"):
                e = max(e, T.ini(sc[clave]["en"], s - .5) + SOSTENER)
        tiempos.append([s, e, a0])
    avisos = []
    for i in range(len(tiempos) - 1):
        if tiempos[i][1] > tiempos[i + 1][0] - 0.02:
            tiempos[i][1] = tiempos[i + 1][0] - 0.02
    tiempos[-1][1] = min(tiempos[-1][1], TOTAL)

    # ---------- 2. golpes de zoom hacia la cara ----------
    for z in plan.get("zooms", []):
        t0 = T.ini(z["en"]) - .05
        cam.golpes.append((t0, t0 + z.get("dur", 1.0), z.get("escala", 1.15), cam.centro_cara(t0)))

    # ---------- 3. construir cada escena como un bloque de tamaño conocido ----------
    # Cada constructor devuelve (html, js, ancho, alto, efectos) con coordenadas relativas al bloque.
    def b_titular(sc, s, e, a0, L, en, maxw):
        size = sc.get("tamano", 104)
        lineas = [[w.lstrip("*") for w in ln] for ln in sc["lineas"]]
        anchos = lambda sz: [sum(ad(w, sz) for w in ln) + .2 * sz * (len(ln) - 1) for ln in lineas]
        while max(anchos(size)) > maxw and size > 70:
            size -= 4
        an = anchos(size)
        html_, js, fx, y = "", "", [], 0
        w = max(an)
        if sc.get("etiqueta"):
            html_ += f'<div class="label abs" id="lab" style="left:0;top:0;">{ESC(sc["etiqueta"])}</div>'
            js += pop("#lab", 0.05, .4, "y:16")
            w = max(w, alabel(sc["etiqueta"])); y = 52
        busca = a0 - 0.05
        for li, ln in enumerate(sc["lineas"]):
            x = 0
            for wi, wd in enumerate(ln):
                acc = wd.startswith("*"); wd = wd.lstrip("*")
                t = T.ini(wd, busca); busca = t
                html_ += (f'<div class="disp abs {"o" if acc else ""}" id="w{li}{wi}" style="left:{x:.0f}px;top:{y}px;'
                          f'font-size:{size}px;">{ESC(wd)}</div>')
                js += pop(f"#w{li}{wi}", L(t) - 0.06, .45, "y:60, scale:.85", "back.out(1.8)")
                x += ad(wd, size) + .2 * size
            if any(wd.startswith("*") for wd in ln):  # subrayado que se dibuja bajo la línea de acento
                html_ += (f'<div class="abs" id="u{li}" style="left:0;top:{y + size * 1.02:.0f}px;width:{an[li]:.0f}px;height:10px;'
                          f'background:{A};border-radius:6px;transform-origin:0 50%;"></div>')
                js += f'    tl.fromTo("#u{li}",{{scaleX:0}},{{scaleX:1,duration:.45,ease:"power3.out"}},{L(busca) + .25:.3f});\n'
            y += int(size * 1.08)
        y += 14
        if sc.get("pastilla"):
            pa = sc["pastilla"]; tp = L(en(pa["en"])) if pa.get("en") else 0.6
            html_ += f'<div class="abs" id="pl" style="left:0;top:{y + 14}px;"><span class="pill">{ESC(pa["texto"])}</span></div>'
            js += pop("#pl", tp, .45, "scale:.5", "back.out(2.2)")
            fx.append(("pop", s + tp + .1, .45))
            w = max(w, ab(pa["texto"].upper(), 28, 800, .06) + 52); y += 80
        return html_, js, w, y, fx

    def b_cifra(sc, s, e, a0, L, en, maxw):
        num, uni, sub = f'{sc["valor"]:,}'.replace(",", "."), sc.get("unidad", ""), sc.get("sub", "")
        pad, gap = 56, 26
        ns, us = 250, 110
        wn, wu = ad(num, ns), ad(uni, us)
        inner = max(wn + gap + wu, alabel(sc.get("etiqueta", "")), ab(sub, 34, 600))
        cw, ch = inner + 2 * pad, 2 * pad + 44 + ns * .95 + 54
        html_ = (f'<div class="card" id="cd" style="left:0;top:0;width:{cw:.0f}px;height:{ch:.0f}px;">'
                 f'<div class="label abs" id="lab" style="left:{pad}px;top:{pad}px;">{ESC(sc.get("etiqueta", ""))}</div>'
                 f'<div class="disp o abs" id="num" style="left:{pad}px;top:{pad + 44}px;font-size:{ns}px;width:{wn + 4:.0f}px;">0</div>'
                 f'<div class="disp abs" id="uni" style="left:{pad + wn + gap:.0f}px;top:{pad + 44 + ns * .95 - us:.0f}px;font-size:{us}px;">{ESC(uni)}</div>'
                 f'<div class="abs" id="sub" style="left:{pad}px;top:{pad + 44 + ns * .95 + 6:.0f}px;font-size:34px;font-weight:600;color:{MUTED};white-space:nowrap;">{ESC(sub)}</div></div>')
        js = pop("#cd", 0.1, .55, "x:-120, rotation:-3") + pop("#lab", .3, .4, "y:20")
        js += (f'    const n0={{v:0}}; tl.to(n0,{{v:{sc["valor"]},duration:.7,ease:"power2.out",onUpdate:()=>{{'
               f'document.querySelector("#num").textContent=Math.round(n0.v).toLocaleString("es-ES");}}}},{max(.2, L(a0) - .3):.3f});\n')
        js += pop("#uni", L(a0) - 0.05, .5, "x:40") + pop("#sub", L(a0) + .6, .4, "y:20")
        return html_, js, cw, ch, [("pop", a0, .35)]

    def b_lista(sc, s, e, a0, L, en, maxw):
        pad, fs, fila = 52, 44, 74
        items = sc["items"]
        inner = max([40 + 26 + ab(it["texto"], fs, 700) for it in items] +
                    [am(sc.get("archivo", ""), 24, 400) + 90, am(sc["total"]["texto"], 34) if sc.get("total") else 0])
        cw = inner + 2 * pad
        ch = 64 + pad * .8 + len(items) * fila + (fila + 10 if sc.get("total") else 0) + pad * .6
        html_ = (f'<div class="card" id="cd" style="left:0;top:0;width:{cw:.0f}px;height:{ch:.0f}px;overflow:hidden;">'
                 f'<div class="abs" style="left:0;top:0;right:0;height:64px;border-bottom:2px solid {BORDER};display:flex;align-items:center;padding:0 26px;">'
                 f'{dots()}<span class="mono" style="font-size:24px;color:{MUTED};margin-left:12px;">{ESC(sc.get("archivo", ""))}</span></div>')
        js, fx = pop("#cd", 0.0, .5, "x:-120, rotation:-2"), []
        y = 64 + pad * .8
        for i, it in enumerate(items):
            t = L(en(it["en"])); n = len(it["texto"])
            html_ += (f'<div class="abs" id="r{i}" style="left:{pad}px;top:{y:.0f}px;opacity:0;">'
                      f'<div class="abs" id="b{i}" style="left:0;top:8px;width:40px;height:40px;border:3px solid {MUTED};border-radius:10px;"></div>'
                      f'<div class="abs" id="k{i}" style="left:0;top:8px;width:40px;height:40px;background:{A};border-radius:10px;color:{INK};'
                      f'font-size:30px;font-weight:900;text-align:center;line-height:40px;">✓</div>'
                      f'<div class="abs" id="x{i}" style="left:66px;top:0;font-size:{fs}px;font-weight:700;white-space:nowrap;">{ESC(it["texto"])}</div></div>')
            js += f'    tl.set("#r{i}",{{opacity:1}},{t - .08:.3f});\n'
            js += (f'    tl.fromTo("#x{i}",{{clipPath:"inset(0 100% 0 0)"}},{{clipPath:"inset(0 0% 0 0)",duration:{.03 * n:.3f},'
                   f'ease:"steps({n})"}},{t - .08:.3f});\n')
            js += f'    tl.fromTo("#k{i}",{{scale:0,rotation:-30}},{{scale:1,rotation:0,duration:.35,ease:"back.out(3)"}},{t + .03 * n:.3f});\n'
            fx.append(("click-soft", s + t + .03 * n, .3))
            y += fila
        if sc.get("total"):
            to = sc["total"]; t = L(en(to["en"]))
            html_ += (f'<div class="abs" style="left:{pad}px;right:{pad}px;top:{y + 4:.0f}px;height:2px;background:{BORDER};"></div>'
                      f'<div class="mono o abs" id="tot" style="left:{pad}px;top:{y + 22:.0f}px;font-size:34px;font-weight:800;">{ESC(to["texto"])}</div>')
            js += pop("#tot", t, .45, "x:-30", "back.out(2)")
            fx.append(("pop", s + t + .05, .4))
        html_ += "</div>"
        return html_, js, cw, ch, fx

    def b_comparar(sc, s, e, a0, L, en, maxw):
        an, ah = sc["antes"], sc["ahora"]
        ta, th = L(en(an["en"])), L(en(ah["en"]))
        pad, vs = 54, 92
        inner = max(alabel(sc.get("titulo", "")), *(ab(d["etiqueta"], 30, 700) + 40 + ad(d["texto"], vs) for d in (an, ah)), 620)
        cw = inner + 2 * pad
        ch = pad + 40 + 2 * (vs + 60) + 30 + (70 if sc.get("nota") else 0) + pad * .6
        html_ = (f'<div class="card" id="cd" style="left:0;top:0;width:{cw:.0f}px;height:{ch:.0f}px;">'
                 f'<div class="label abs" style="left:{pad}px;top:{pad}px;">{ESC(sc.get("titulo", ""))}</div>')
        js, fx, y = pop("#cd", 0.05, .55, "x:-120, rotation:-2"), [], pad + 56
        for k, (d, t, col) in enumerate(((an, ta, FG), (ah, th, A))):
            html_ += (f'<div class="abs" id="f{k}" style="left:{pad}px;top:{y:.0f}px;width:{inner:.0f}px;">'
                      f'<div class="abs" style="left:0;top:{vs - 40:.0f}px;font-size:30px;font-weight:700;color:{MUTED if k == 0 else A};white-space:nowrap;">{ESC(d["etiqueta"])}</div>'
                      f'<div class="disp abs {"o" if k else ""}" style="right:0;top:0;font-size:{vs}px;">{ESC(d["texto"])}</div>'
                      f'<div class="abs" style="left:0;top:{vs + 14:.0f}px;width:{inner:.0f}px;height:36px;background:{BORDER};border-radius:10px;">'
                      f'<div id="b{k}" style="height:36px;width:{inner if k == 0 else max(14, inner / 60):.0f}px;background:{col};border-radius:10px;transform-origin:0 50%;"></div></div></div>')
            js += pop(f"#f{k}", t - .3, .35, "x:-30")
            js += f'    tl.fromTo("#b{k}",{{scaleX:0}},{{scaleX:1,duration:{.7 if k == 0 else .3},ease:"power3.out"}},{t - .1:.3f});\n'
            y += vs + 70
        w = cw
        if sc.get("nota"):
            html_ += f'<div class="abs" id="nt" style="left:{pad}px;top:{y:.0f}px;"><span class="pill ghost">{ESC(sc["nota"])}</span></div>'
            js += pop("#nt", th + .7, .4, "scale:.4", "back.out(2.4)")
        html_ += "</div>"
        top = 0
        if sc.get("sello"):
            se = sc["sello"]; t = L(en(se["en"])) if se.get("en") else th + .4
            ss = 84; sw = ad(se["texto"], ss) + 56
            sx = max(0, cw - sw * .8)
            html_ += f'<div class="stamp" id="st" style="left:{sx:.0f}px;top:-70px;font-size:{ss}px;">{ESC(se["texto"])}</div>'
            js += (f'    tl.fromTo("#st",{{opacity:0,y:-200,rotation:-14,scale:1.25}},{{opacity:1,y:0,rotation:-5,scale:1,'
                   f'duration:.6,ease:"bounce.out"}},{t:.3f});\n')
            fx.append(("impact-bass-1", s + t + .3, .35))
            w = max(cw, sx + sw + 20); top = -80
        return html_, js, w, ch, fx, top

    def b_terminal(sc, s, e, a0, L, en, maxw):
        cmd, pad, fs = sc["comando"], 46, 36
        inner = max(am("> " + cmd, fs + 4), *(am("✓  " + it["texto"], fs) for it in sc["pasos"]),
                    am(sc.get("trabajando", ""), 26, 400), am(sc.get("ruta", ""), 24, 400) + 90)
        cw = inner + 2 * pad
        ch = 64 + pad + 50 + 50 + len(sc["pasos"]) * 56 + pad * .6
        html_ = (f'<div class="card" id="cd" style="left:0;top:0;width:{cw:.0f}px;height:{ch:.0f}px;overflow:hidden;background:{BG}F2;">'
                 f'<div class="abs" style="left:0;top:0;right:0;height:64px;background:{SURF};border-bottom:2px solid {BORDER};display:flex;align-items:center;padding:0 26px;">'
                 f'{dots()}<span class="mono" style="font-size:24px;color:{MUTED};margin-left:12px;">{ESC(sc.get("ruta", "claude"))}</span></div>'
                 f'<div class="mono abs" style="left:{pad}px;top:{64 + pad}px;font-size:{fs + 4}px;font-weight:700;">'
                 f'<span class="o">&gt;</span> <span id="cmd" style="display:inline-block;">{ESC(cmd)}</span></div>'
                 f'<div class="mono abs" id="wk" style="left:{pad}px;top:{64 + pad + 62}px;font-size:26px;color:{MUTED};">{ESC(sc.get("trabajando", ""))}</div>')
        js = pop("#cd", 0.0, .5, "x:-120, rotation:-2")
        js += f'    tl.fromTo("#cmd",{{clipPath:"inset(0 100% 0 0)"}},{{clipPath:"inset(0 0% 0 0)",duration:.8,ease:"steps({len(cmd)})"}},0.3);\n'
        js += pop("#wk", 1.2, .3, "x:-20")
        fx = [("typing", s + .3, .45)]
        for i, it in enumerate(sc["pasos"]):
            t = L(en(it["en"]))
            html_ += (f'<div class="mono abs" id="k{i}" style="left:{pad}px;top:{64 + pad + 118 + i * 56}px;font-size:{fs}px;font-weight:600;">'
                      f'<span class="o" style="font-weight:800;">✓</span>&nbsp; {ESC(it["texto"])}</div>')
            js += pop(f"#k{i}", t - .04, .35, "x:-30", "back.out(2)")
            fx.append(("click-soft", s + t, .3))
        return html_ + "</div>", js, cw, ch, fx

    def b_decisiones(sc, s, e, a0, L, en, maxw):
        pad, ls, fila = 54, 60, 104
        filas = sc["filas"]
        col = max(ad(f["etiqueta"], ls) for f in filas) + 44
        def ancho_fila(f):
            if f["tipo"] == "tomas":
                return len(f["opciones"]) * 82
            if f["tipo"] == "deslizador":
                return 440
            return sum(ab(o, 30, 600) + 52 for o in f["opciones"])
        fin = sc.get("final")
        finsz = 88
        finw = sum(ad(w.lstrip("*"), finsz) for w in fin["lineas"]) + .22 * finsz * (len(fin["lineas"]) - 1) if fin else 0
        inner = max(col + max(ancho_fila(f) for f in filas), finw, alabel(sc.get("etiqueta", "")))
        cw = inner + 2 * pad
        ch = pad + (50 if sc.get("etiqueta") else 0) + len(filas) * fila + (finsz + 60 if fin else 0) + pad * .5
        html_ = f'<div class="card" id="cd" style="left:0;top:0;width:{cw:.0f}px;height:{ch:.0f}px;">'
        js, fx = pop("#cd", 0.0, .55, "x:-120, rotation:-2"), []
        y = pad
        if sc.get("etiqueta"):
            html_ += f'<div class="label abs" style="left:{pad}px;top:{y}px;">{ESC(sc["etiqueta"])}</div>'; y += 50
        for i, f in enumerate(filas):
            t = L(en(f["en"]))
            html_ += f'<div class="disp abs" id="e{i}" style="left:{pad}px;top:{y + 18}px;font-size:{ls}px;">{ESC(f["etiqueta"])}</div>'
            js += pop(f"#e{i}", t - .1, .4, "x:-40")
            x0 = pad + col
            if f["tipo"] == "tomas":
                el = f.get("elegida", len(f["opciones"]) - 1)
                for k, o in enumerate(f["opciones"]):
                    html_ += (f'<div class="abs mono" id="o{i}{k}" style="left:{x0 + k * 82}px;top:{y + 16}px;width:66px;height:66px;border:2px solid {BORDER};'
                              f'border-radius:14px;background:{BG};font-size:32px;font-weight:800;text-align:center;line-height:62px;">{ESC(o)}</div>')
                    js += pop(f"#o{i}{k}", t + k * .07, .3, "scale:.4", "back.out(2.5)")
                js += (f'    tl.to("#o{i}{el}",{{backgroundColor:"{A}",borderColor:"{A}",color:"{INK}",scale:1.12,duration:.25,ease:"back.out(3)"}},{t + .55:.3f});\n'
                       f'    tl.set("#o{i}{el}",{{textContent:"{ESC(f["opciones"][el])}✓"}},{t + .55:.3f});\n')
                fx.append(("click-soft", s + t + .55, .35))
            elif f["tipo"] == "deslizador":
                v = f.get("valor", .65)
                html_ += (f'<div class="abs" id="tr{i}" style="left:{x0}px;top:{y + 44}px;width:420px;height:10px;background:{BORDER};border-radius:6px;">'
                          f'<div id="fi{i}" style="width:420px;height:10px;background:{A};border-radius:6px;transform-origin:0 50%;"></div></div>'
                          f'<div class="abs" id="kn{i}" style="left:{x0 - 17}px;top:{y + 32}px;width:34px;height:34px;border-radius:50%;background:{FG};'
                          f'box-shadow:0 6px 18px rgba(0,0,0,.5);"></div>')
                js += pop(f"#tr{i}", t, .3, "x:-30")
                js += f'    tl.fromTo("#kn{i}",{{opacity:0,scale:0}},{{opacity:1,scale:1,duration:.3,ease:"back.out(2.5)"}},{t:.3f});\n'
                js += (f'    tl.fromTo("#fi{i}",{{scaleX:.15}},{{scaleX:{v},duration:.9,ease:"power2.inOut"}},{t + .15:.3f});\n'
                       f'    tl.fromTo("#kn{i}",{{x:{420 * .15:.0f}}},{{x:{420 * v:.0f},duration:.9,ease:"power2.inOut"}},{t + .15:.3f});\n')
                fx.append(("whoosh-short", s + t + .2, .25))
            else:
                x = x0
                for k, o in enumerate(f["opciones"]):
                    ow = ab(o, 30, 600) + 36
                    html_ += (f'<div class="abs" id="o{i}{k}" style="left:{x:.0f}px;top:{y + 22}px;padding:8px 18px;border:2px solid {BORDER};border-radius:12px;'
                              f'font-size:30px;font-weight:600;white-space:nowrap;color:{FG};">{ESC(o)}'
                              f'<div id="s{i}{k}" class="abs" style="left:10px;right:10px;top:50%;height:4px;background:{A};transform-origin:0 50%;"></div></div>')
                    js += pop(f"#o{i}{k}", t + k * .08, .3, "y:20")
                    js += (f'    tl.fromTo("#s{i}{k}",{{scaleX:0}},{{scaleX:1,duration:.25,ease:"power2.out"}},{t + .45 + k * .12:.3f});\n'
                           f'    tl.to("#o{i}{k}",{{color:"{MUTED}",opacity:.7,duration:.2}},{t + .5 + k * .12:.3f});\n')
                    x += ow + 16
                fx.append(("click-soft", s + t + .45, .3))
            y += fila
        if fin:
            t = L(en(fin["en"]))
            html_ += f'<div class="abs" style="left:{pad}px;right:{pad}px;top:{y + 10}px;height:2px;background:{BORDER};"></div>'
            x, busca = pad, s + t - .05
            for k, w in enumerate(fin["lineas"]):
                acc = w.startswith("*"); w = w.lstrip("*")
                tw = L(T.ini(w, busca)); busca = s + tw
                html_ += f'<div class="disp abs {"o" if acc else ""}" id="fw{k}" style="left:{x:.0f}px;top:{y + 40}px;font-size:{finsz}px;">{ESC(w)}</div>'
                js += pop(f"#fw{k}", tw - .06, .4, "y:40, scale:.85", "back.out(1.8)")
                x += ad(w, finsz) + .22 * finsz
            fx.append(("pop", s + t, .45))
        return html_ + "</div>", js, cw, ch, fx

    def b_repos(sc, s, e, a0, L, en, maxw):
        items = sc["items"]
        cw = min(980, maxw - 40); ch = cw * .6
        ventana = (e - s - 1.0) / max(1, len(items))
        dt = max(0.45, min(1.0, ventana))
        html_ = (f'<div class="label abs" id="lab" style="left:0;top:0;">{ESC(sc.get("etiqueta", ""))}</div>'
                 f'<div class="mono abs" id="cnt" style="left:{cw - 90:.0f}px;top:-6px;font-size:32px;font-weight:800;color:{INK};background:{A};'
                 f'border-radius:12px;padding:4px 16px;">1/{len(items)}</div>')
        js = pop("#lab", 0.05, .4, "y:16") + pop("#cnt", 0.3, .4, "scale:.5", "back.out(2.2)")
        fx = []
        for i, k in enumerate(items):
            html_ += (f'<div class="card" id="rc{i}" style="left:0;top:70px;width:{cw:.0f}px;height:{ch:.0f}px;overflow:hidden;z-index:{i + 1};">'
                      f'<div style="height:74px;display:flex;align-items:center;justify-content:space-between;padding:0 28px;border-bottom:2px solid {BORDER};">'
                      f'<span style="font-size:34px;font-weight:800;white-space:nowrap;">{i + 1}. {ESC(k["nombre"])}</span>'
                      f'<span style="font-size:24px;font-weight:700;color:{A};border:2px solid {A};border-radius:999px;padding:3px 14px;">{ESC(k.get("licencia", ""))}</span></div>'
                      f'<div style="margin:10px;height:{ch - 200:.0f}px;overflow:hidden;border-radius:12px;">'
                      f'<img src="assets/repos/{ESC(k["captura"])}" style="width:100%;height:auto;display:block;"></div>'
                      f'<div class="abs" style="left:0;right:0;bottom:0;height:116px;display:flex;align-items:center;justify-content:space-between;padding:0 32px;'
                      f'background:linear-gradient(0deg,{SURF} 70%,rgba(0,0,0,0));">'
                      f'<span style="font-size:28px;font-weight:700;color:{MUTED};">GitHub stars</span>'
                      f'<span class="disp o" style="font-size:88px;">★ <span id="rs{i}">0</span></span></div></div>')
            t = 0.3 + i * dt
            js += (f'    tl.fromTo("#rc{i}",{{opacity:0,x:480,y:40,rotation:5,scale:.9}},{{opacity:1,x:0,y:0,rotation:0,scale:1,'
                   f'duration:.5,ease:"back.out(1.4)"}},{t:.3f});\n')
            js += (f'    const rs{i}={{v:0}}; tl.to(rs{i},{{v:{k["estrellas"]},duration:{max(.4, min(1.0, dt - .1)):.2f},ease:"power2.out",onUpdate:()=>{{'
                   f'document.querySelector("#rs{i}").textContent=Math.round(rs{i}.v).toLocaleString("es-ES");}}}},{t + .2:.3f});\n')
            js += f'    tl.set("#cnt",{{textContent:"{i + 1}/{len(items)}"}},{t:.3f});\n'
            for j in range(i):
                d = i - j
                js += (f'    tl.to("#rc{j}",{{y:{-34 * d},scale:{1 - .05 * d:.2f},opacity:{max(0, 1 - .3 * d):.2f},duration:.4,'
                       f'ease:"power3.out"}},{t:.3f});\n')
            if i:
                fx.append(("click-soft" if i % 2 else "whoosh-short", s + t + .2, .35))
            src = p / "recursos" / k["captura"]
            (g / "assets" / "repos").mkdir(parents=True, exist_ok=True)
            if src.exists():
                shutil.copy2(src, g / "assets" / "repos" / k["captura"])
        return html_, js, cw, 70 + ch, fx

    def b_vinetas(sc, s, e, a0, L, en, maxw):
        fichas = [f if isinstance(f, dict) else {"nombre": f} for f in sc["fichas"]]
        vw, vh, gap = 600, 96, 16
        rots = [-2.5, 2, -1.5, 2.5, -2, 1.5]
        offs = [0, 46, 12, 54, 4, 40]
        tf = L(en(sc["fichas_en"])) if sc.get("fichas_en") else .25
        tc = L(en(sc["titulo_en"])) if sc.get("titulo_en") else tf + 2.0
        colh = len(fichas) * (vh + gap)
        html_, js, fx = "", "", []
        for i, f in enumerate(fichas):
            ini = "".join(w[0] for w in re.split(r"[\s-]+", f["nombre"]) if w)[:2].upper()
            y = i * (vh + gap); x = offs[i % len(offs)]
            estrellas = f'<span class="disp o" style="font-size:40px;">★ {f["estrellas"]:,}</span>'.replace(",", ".") if f.get("estrellas") else ""
            html_ += (f'<div class="card" id="v{i}" style="left:{x}px;top:{y}px;width:{vw}px;height:{vh}px;border-radius:20px;display:flex;'
                      f'align-items:center;gap:20px;padding:0 24px;">'
                      f'<span style="width:60px;height:60px;border-radius:14px;background:{A};color:{INK};font-family:\'{DISP}\';font-size:30px;'
                      f'display:flex;align-items:center;justify-content:center;flex:none;">{ESC(ini)}</span>'
                      f'<span style="font-size:38px;font-weight:800;white-space:nowrap;flex:1;">{ESC(f["nombre"])}</span>{estrellas}</div>')
            js += pop_rot(f"#v{i}", tf + i * .17, rots[i % len(rots)])
            fx.append(("click-soft", s + tf + i * .17 + .1, .28))
        # Tarjeta final, medida para su contenido.
        tsz = 150
        titulo_txt = re.sub("<[^>]+>", "", sc["titulo"])
        tw = ad(titulo_txt, tsz)
        pad = 52
        cw = max(tw, alabel(sc.get("etiqueta", ""))) + 2 * pad
        ch = pad + 44 + tsz * 1.0 + pad * .8
        top = max(0, (colh - ch) / 2 - 40)
        cx = 0
        html_ += (f'<div class="card" id="cd" style="left:{cx}px;top:{top:.0f}px;width:{cw:.0f}px;height:{ch:.0f}px;border-color:{A};">'
                  f'<div class="label abs" style="left:{pad}px;top:{pad}px;">{ESC(sc.get("etiqueta", ""))}</div>'
                  f'<div class="disp abs" style="left:{pad}px;top:{pad + 44}px;font-size:{tsz}px;">{sc["titulo"]}</div></div>')
        for i in range(len(fichas)):
            y = i * (vh + gap)
            js += (f'    tl.to("#v{i}",{{x:{cx + cw / 2 - vw / 2 - offs[i % len(offs)]:.0f},y:{top + ch / 2 - y - vh / 2:.0f},rotation:0,scale:.4,opacity:0,'
                   f'duration:.4,ease:"power3.in"}},{tc - .45 + i * .03:.3f});\n')
        js += pop("#cd", tc - .05, .6, "scale:.4, rotation:-4", "back.out(1.8)")
        fx.append(("pop", s + tc, .5))
        w, h = max(vw + max(offs), cw), max(colh, top + ch)
        if sc.get("sello"):
            se = sc["sello"]; t = L(en(se["en"]))
            ss = 96; sw = ad(se["texto"], ss) + 56
            sx = cw - sw * .55
            html_ += f'<div class="stamp" id="st" style="left:{sx:.0f}px;top:{top - 58:.0f}px;font-size:{ss}px;">{ESC(se["texto"])}</div>'
            js += (f'    tl.fromTo("#st",{{opacity:0,y:-200,rotation:-16,scale:1.3}},{{opacity:1,y:0,rotation:-6,scale:1,duration:.6,'
                   f'ease:"bounce.out"}},{t - .1:.3f});\n')
            fx.append(("impact-bass-1", s + t + .2, .4))
            w = max(w, sx + sw + 20)
        if sc.get("pastilla"):
            pa = sc["pastilla"]; t = L(en(pa["en"]))
            html_ += f'<div class="abs" id="pl" style="left:{pad / 2:.0f}px;top:{top + ch + 30:.0f}px;"><span class="pill ghost">{ESC(pa["texto"])}</span></div>'
            js += pop("#pl", t, .4, "y:30", "back.out(2)")
            h = max(h, top + ch + 100)
        return html_, js, w, h, fx

    def b_cta(sc, s, e, a0, L, en, maxw):
        size = sc.get("tamano", 104)
        textos = [ln.lstrip("*") for ln in sc["lineas"]]
        while max(ad(t, size) for t in textos) > maxw and size > 70:
            size -= 4
        html_, js, fx, busca, y = "", "", [], a0 - .05, 0
        w = max(ad(t, size) for t in textos)
        for li, ln in enumerate(sc["lineas"]):
            t = T.ini(ln.lstrip("*"), busca); busca = t
            html_ += f'<div class="disp abs {"o" if ln.startswith("*") else ""}" id="l{li}" style="left:0;top:{y}px;font-size:{size}px;">{ESC(ln.lstrip("*"))}</div>'
            js += pop(f"#l{li}", L(t) - .06, .45, "y:60, scale:.85", "back.out(1.8)")
            y += int(size * 1.05)
        if sc.get("pastilla"):
            pa = sc["pastilla"]; t = L(en(pa["en"]))
            html_ += f'<div class="abs" id="pl" style="left:0;top:{y + 20}px;"><span class="pill">{ESC(pa["texto"])}</span></div>'
            js += pop("#pl", t, .45, "scale:.4", "back.out(2.4)")
            y += 90
        if sc.get("sello"):
            se = sc["sello"]; t = L(en(se["en"]))
            ss = size * 1.1
            while ad(se["texto"], ss) + 56 > max(w, maxw) and ss > 60:
                ss -= 4
            js += f'    tl.to("[id^=l], #pl",{{opacity:0,y:-40,duration:.2,ease:"power2.in"}},{t - .2:.3f});\n'
            html_ += f'<div class="stamp" id="st" style="left:0;top:{max(0, y / 2 - ss / 2):.0f}px;font-size:{ss:.0f}px;">{ESC(se["texto"])}</div>'
            js += f'    tl.fromTo("#st",{{opacity:0,scale:1.8,rotation:-10}},{{opacity:1,scale:1,rotation:-4,duration:.5,ease:"back.out(1.6)"}},{t - .05:.3f});\n'
            fx.append(("impact-bass-1", s + t, .4))
            w = max(w, ad(se["texto"], ss) + 56)
            plan.setdefault("_final", s + t)
        return html_, js, w, y, fx

    CONSTR = {"titular": b_titular, "cifra": b_cifra, "lista": b_lista, "comparar": b_comparar, "terminal": b_terminal,
              "decisiones": b_decisiones, "repos": b_repos, "vinetas": b_vinetas, "cta": b_cta}
    MODO_DEF = {"cifra": "partida", "lista": "partida", "comparar": "partida", "decisiones": "partida", "repos": "partida",
                "vinetas": "partida", "terminal": "completa", "titular": "completa", "cta": "completa"}

    def muestras(s, e):
        t, out = s + .45, []
        while t < e - .25:
            out.append(t); t += .1
        return out or [(s + e) / 2]

    # Primero se decide el modo de cada escena (con la cámara sin pantalla partida), luego se fijan los bloques
    # de pantalla partida con la cara centrada y por último se colocan y comprueban las escenas.
    decididas = []
    for sc, (s, e, a0) in zip(escenas, tiempos):
        tipo = sc["tipo"]
        if tipo == "sobre_cabeza":
            decididas.append(("cabeza", None)); continue
        if tipo not in CONSTR:
            sys.exit(f"tipo de escena desconocido: {tipo}")
        modo = sc.get("modo", MODO_DEF[tipo])
        L = lambda t, s=s: t - s
        en = lambda txt, s=s: T.ini(txt, s - 0.5)
        hueco = min(cam.cabeza(t, True)[0] for t in muestras(s, e)) - MARGEN_CARA
        if modo == "completa":
            r = CONSTR[tipo](sc, s, e, a0, L, en, hueco - X_COMPLETA)
            w, h = r[2], r[3]
            k = min(1.0, (hueco - X_COMPLETA) / w, (ZONA_Y[1] - ZONA_Y[0]) / h)
            if k < ESCALA_MIN and "modo" not in sc and tipo in PARTIBLES:
                modo = "partida"
                avisos.append(f"{sc['id']}: en pantalla completa tendría que encogerse a {k:.2f}; pasa a partida")
        decididas.append((modo, None))

    partidas = [(s, e) for (modo, _), (s, e, _) in zip(decididas, tiempos) if modo == "partida"]
    for a, b in partidas:
        if cam.bloques and a - cam.bloques[-1][1] < 0.8:
            cam.bloques[-1][1] = b
        else:
            cam.bloques.append([a, b, 0])
    for bl in cam.bloques:
        cxs = [(lambda c: (c[0] + c[2]) / 2)(cam.cabeza(t, True)) for t in muestras(bl[0], bl[1])]
        dx = (PANEL[0] + PANEL[2]) / 2 - sum(cxs) / len(cxs)
        bl[2] = max(-24, min(PANEL[0], dx))

    hosts, sfx, informe = [], [], []

    def ruido(tipo, t, vol=0.4):
        sfx.append({"t": round(t, 3), "archivo": tipo, "vol": vol})

    def escribir(sid, s, e, ancla, body, js):
        dur = e - s
        (g / "compositions" / f"{sid}.html").write_text(f"""<template>
  <style>{BASE}</style>
  <div id="root" data-composition-id="{sid}" data-anchor="{ESC(ancla)}" data-width="1920" data-height="1080">
{body}
  </div>
  <script>
    const tl = gsap.timeline({{ paused: true }});
{js}    tl.to("#root",{{opacity:0,duration:.25,ease:"power2.in"}},{dur - 0.27:.3f});
    window.__timelines["{sid}"] = tl;
  </script>
</template>
""", encoding="utf-8")
        hosts.append(f'      <div id="{sid}" data-composition-id="{sid}" data-composition-src="compositions/{sid}.html" '
                     f'data-start="{s:.3f}" data-duration="{dur:.3f}" data-track-index="1" data-track-kind="graphics" '
                     f'data-width="1920" data-height="1080" style="z-index:20"></div>')

    for sc, (s, e, a0), (modo, _) in zip(escenas, tiempos, decididas):
        sid, tipo = sc["id"], sc["tipo"]
        L = lambda t, s=s: t - s
        en = lambda txt, s=s: T.ini(txt, s - 0.5)

        if modo == "cabeza":  # sigue la cabeza: única excepción a la regla de no pisarla
            texto = sc["texto"]; pw = ab(texto.upper(), 28, 800, .06) + 52
            body = f'    <div class="abs" id="hd" style="left:0;top:0;"><span class="pill">{ESC(texto)}</span></div>\n'
            js = pop("#hd", .05, .4, "scale:.4", "back.out(2.4)")
            t = s
            while t <= e:
                c = cam.cabeza(t)
                x, y = (c[0] + c[2]) / 2 - pw / 2, c[1] - 70
                js += f'    tl.to("#hd",{{left:{x:.0f},top:{max(10, y):.0f},duration:.1,ease:"none"}},{L(t):.3f});\n'
                t += .1
            ruido("pop", s + .1, .4)
            escribir(sid, s, e, sc["ancla"], body, js)
            informe.append(f"| {sid} | sobre la cabeza | - | sigue la cabeza |")
            continue

        X = X_PARTIDA if modo == "partida" else X_COMPLETA
        if modo == "partida":
            hueco = PANEL[0] - MARGEN_CARA
        else:
            hueco = min(cam.cabeza(t)[0] for t in muestras(s, e)) - MARGEN_CARA
        r = CONSTR[tipo](sc, s, e, a0, L, en, hueco - X)
        inner, js, w, h, fx = r[:5]
        arriba = r[5] if len(r) > 5 else 0  # lo que sobresale por encima del bloque (sellos)
        alto = h - arriba
        # En pantalla partida el hueco es grande: las tarjetas pueden crecer hasta 1,3 para llenarlo.
        k = min(1.3 if modo == "partida" else 1.0, (hueco - X) / w, (ZONA_Y[1] - ZONA_Y[0]) / alto)
        Y = ZONA_Y[0] + (ZONA_Y[1] - ZONA_Y[0] - alto * k) / 2 - arriba * k
        for nombre, t, vol in fx:
            ruido(nombre, t, vol)
        body = ""
        if modo == "completa":
            borde = X + w * k
            body += (f'    <div class="abs" id="sc" style="inset:0;background:linear-gradient(90deg,rgba(0,0,0,.84) 0px,'
                     f'rgba(0,0,0,.72) {borde * .55:.0f}px,rgba(0,0,0,.3) {borde + 120:.0f}px,rgba(0,0,0,0) {borde + 320:.0f}px);"></div>\n')
            js = f'    tl.fromTo("#sc",{{opacity:0}},{{opacity:1,duration:.4,ease:"power2.out"}},0);\n' + js
        else:
            ruido("whoosh", s + .25, .4)
        body += (f'    <div class="abs" id="blk" style="left:{X}px;top:{Y:.0f}px;width:{w:.0f}px;height:{h:.0f}px;'
                 f'transform:scale({k:.3f});transform-origin:0 0;">{inner}</div>\n')
        escribir(sid, s, e, sc["ancla"], body, js)
        # Comprobación: distancia mínima del bloque a la cabeza en todo el tiempo que está quieto en pantalla.
        derecha = X + w * k
        holgura = min(cam.cabeza(t)[0] - derecha for t in muestras(s, e))
        if holgura < MARGEN_CARA - 2:
            avisos.append(f"{sid}: a {holgura:.0f} px de la cabeza (mínimo {MARGEN_CARA})")
        informe.append(f"| {sid} | {modo} | {k:.2f} | {holgura:.0f} px |")

    # ---------- subtítulos: grupos de hasta 4 palabras en caja, centrados en el hueco libre ----------
    claves = {norm(x) for x in plan.get("subtitulos", {}).get("claves", [])}
    grupos, cur = [], []
    for i, w in enumerate(words):
        cur.append(w)
        nxt = words[i + 1] if i + 1 < len(words) else None
        if not nxt or re.search(r"[.,?!:]$", w["text"]) or nxt["start"] - w["end"] >= 0.15 or len(cur) >= 4:
            grupos.append(cur); cur = []
    unidos = []
    for gr in grupos:
        if unidos and len(gr) == 1 and len(unidos[-1]) < 4 and gr[0]["start"] - unidos[-1][-1]["end"] < 0.3 \
                and not re.search(r"[.?!]$", unidos[-1][-1]["text"]):
            unidos[-1] += gr
        else:
            unidos.append(gr)
    CS = 52
    SUB_Y = (H - 96 - (CS * 1.25 + 30), H - 96)
    cb, cjs, apartados = [], [], 0
    for gi, gr in enumerate(unidos):
        gs = max(0.05, gr[0]["start"] - 0.06)
        ge = min(unidos[gi + 1][0]["start"] - 0.06 if gi + 1 < len(unidos) else TOTAL, gr[-1]["end"] + 0.35, TOTAL)
        hi = next((k for k, w in enumerate(gr) if norm(w["text"]) in claves), None)
        ancho = sum(ab(w["text"], CS, 800) for w in gr) + .28 * CS * len(gr) + 60
        if cam.en_partida(gs, .3) or cam.en_partida(ge, .3):
            cx = PANEL[0] / 2
        else:
            cx = W / 2
            for t in (gs, (gs + ge) / 2, ge):
                c = cam.cabeza(t, clave="cara")  # la barbilla: el subtítulo solo se aparta si la pisaría
                if c[3] > SUB_Y[0] + 12 and c[0] < cx + ancho / 2 + 20 and c[2] > cx - ancho / 2 - 20:
                    cx = max(ancho / 2 + 40, (c[0] - 40) / 2); apartados += 1
                    break
        spans = " ".join(f'<span class="cw{" hl" if k == hi else ""}">{ESC(w["text"])}</span>' for k, w in enumerate(gr))
        cb.append(f'    <div class="cg" id="cg{gi}" style="left:{cx - 760:.0f}px;"><div class="cbox">{spans}</div></div>')
        cjs.append(f'    tl.fromTo("#cg{gi}",{{opacity:0,y:14}},{{opacity:1,y:0,duration:.14,ease:"power2.out"}},{gs:.3f});\n')
        if hi is not None:
            cjs.append(f'    tl.fromTo("#cg{gi} .hl",{{scale:1}},{{scale:1.06,duration:.12,ease:"back.out(3)"}},{gr[hi]["start"]:.3f});\n')
        cjs.append(f'    tl.to("#cg{gi}",{{opacity:0,duration:.08,ease:"power2.in"}},{max(gs + .15, ge - .08):.3f});\n'
                   f'    tl.set("#cg{gi}",{{opacity:0,visibility:"hidden"}},{ge:.3f});\n')
    cap_css = f"""
.cg{{position:absolute;width:1520px;bottom:96px;text-align:center;opacity:0;}}
.cbox{{display:inline-block;max-width:1100px;background:rgba(0,0,0,.62);border-radius:18px;padding:14px 30px 16px;}}
.cw{{display:inline-block;font-weight:800;font-size:{CS}px;color:{FG};margin:0 .14em;text-shadow:0 3px 14px rgba(0,0,0,.6);}}
.cw.hl{{color:{A};}}
"""
    (g / "compositions" / "subtitulos.html").write_text(f"""<template>
  <style>{BASE}{cap_css}</style>
  <div id="root" data-composition-id="subtitulos" data-anchor="{ESC(words[0]['text'])}" data-width="1920" data-height="1080">
{chr(10).join(cb)}
  </div>
  <script>
    const tl = gsap.timeline({{ paused: true }});
{"".join(cjs)}    tl.set({{}},{{}},{TOTAL:.3f});
    window.__timelines["subtitulos"] = tl;
  </script>
</template>
""", encoding="utf-8")

    # ---------- cámara ----------
    FULL = 'clipPath:"inset(0px 0px 0px 0px round 0px)",x:0'
    camjs = f'    tl.set("#cam",{{{FULL}}},0);\n'
    for a, b, dx in cam.bloques:
        split = f'clipPath:"inset({PANEL[1]}px {W - (PANEL[2] - dx):.0f}px {H - PANEL[3]}px {PANEL[0] - dx:.0f}px round 30px)",x:{dx:.0f}'
        camjs += f'    tl.fromTo("#cam",{{{FULL}}},{{{split},duration:.55,ease:"power3.inOut",immediateRender:false}},{a:.3f});\n'
        camjs += f'    tl.fromTo("#cam",{{{split}}},{{{FULL},duration:.45,ease:"power3.inOut",immediateRender:false}},{b - .12:.3f});\n'
        camjs += f'    tl.to("#bgv",{{opacity:1,duration:.5}},{a:.3f});\n'
        camjs += f'    tl.to("#bgv",{{opacity:0,duration:.4}},{b - .12:.3f});\n'
    for i, c in enumerate(cortes):
        z0 = 1.0 if i % 2 == 0 else 1.1
        d = (cortes[i + 1] if i + 1 < len(cortes) else TOTAL) - c
        camjs += (f'    tl.fromTo("#camzoom",{{scale:{z0}}},{{scale:{z0 + .035:.3f},duration:{d:.3f},ease:"none"'
                  f'{"" if i == 0 else ",immediateRender:false"}}},{c:.4f});\n')
    for t0, t1, kz, (ox, oy) in cam.golpes:
        camjs += (f'    tl.set("#punch",{{transformOrigin:"{ox:.0f}px {oy:.0f}px"}},{t0 - .01:.3f});\n'
                  f'    tl.to("#punch",{{scale:{kz},duration:.25,ease:"power3.out"}},{t0:.3f});\n'
                  f'    tl.to("#punch",{{scale:1,duration:.35,ease:"power2.inOut"}},{t1:.3f});\n')
        ruido("whoosh-short", t0, .3)
    if plan.get("_final"):
        camjs += f'    tl.to("#camzoom",{{scale:1.2,duration:.35,ease:"back.out(2)",overwrite:"auto"}},{plan["_final"]:.3f});\n'

    (g / "index.html").write_text(f"""<!doctype html>
<html lang="es">
  <head>
    <meta charset="UTF-8" />
    <meta name="viewport" content="width=1920, height=1080" />
    <script src="https://cdn.jsdelivr.net/npm/gsap@3.15.0/dist/gsap.min.js"></script>
    <style>
      {raiz_css}
      * {{ margin:0; padding:0; box-sizing:border-box; }}
      html, body {{ width:1920px; height:1080px; overflow:hidden; background:{BG}; }}
      #main {{ position:relative; width:1920px; height:1080px; overflow:hidden; background:{BG}; }}
      #bg {{ position:absolute; inset:0; z-index:0; background:{BG}; }}
      #bgv {{ position:absolute; left:0; top:0; width:480px; height:270px; transform:scale(4.1); transform-origin:0 0; opacity:0; }}
      #fondo {{ width:480px; height:270px; object-fit:cover; filter:blur(7px) brightness(.34) saturate(1.15); }}
      #glow {{ position:absolute; inset:0; background:radial-gradient(800px 520px at 12% 8%, {A}26, transparent 70%),
               linear-gradient(90deg, rgba(0,0,0,.35), rgba(0,0,0,0) 70%); }}
      #cam {{ position:absolute; inset:0; z-index:5; overflow:hidden; }}
      #punch, #camzoom {{ position:absolute; inset:0; }}
      #camzoom {{ transform-origin:{foco[0]:.0f}px {foco[1]:.0f}px; }}
      #corte {{ position:absolute; inset:0; width:1920px; height:1080px; object-fit:cover; }}
    </style>
  </head>
  <body>
    <div id="main" data-composition-id="main" data-start="0" data-duration="{TOTAL:.3f}" data-width="1920" data-height="1080">
      <div id="bg" data-layout-ignore>
        <div id="bgv"><video id="fondo" class="clip" src="assets/fondo.mp4" data-start="0" data-duration="{TOTAL:.3f}" data-track-index="3" muted playsinline data-volume="0"></video></div>
        <div id="glow"></div>
      </div>
      <div id="cam"><div id="punch"><div id="camzoom">
        <video id="corte" class="clip" src="assets/corte.mp4" data-start="0" data-duration="{TOTAL:.3f}" data-track-index="0" muted playsinline data-volume="0"></video>
      </div></div></div>
{chr(10).join(hosts)}
      <div id="subtitulos" data-composition-id="subtitulos" data-composition-src="compositions/subtitulos.html" data-start="0" data-duration="{TOTAL:.3f}" data-track-index="2" data-track-kind="captions" data-width="1920" data-height="1080" style="z-index:40"></div>
    </div>
    <script>
      const tl = gsap.timeline({{ paused: true }});
{camjs}      window.__timelines["main"] = tl;
    </script>
  </body>
</html>
""", encoding="utf-8")
    (p / "edit" / "sfx.json").write_text(json.dumps({"sfx": sorted(sfx, key=lambda x: x["t"])}, indent=1), encoding="utf-8")
    (p / "edit" / "composicion.md").write_text(
        "# Composición\n\nModo de cada escena, escala aplicada para que quepa y distancia mínima a la cabeza "
        f"(mínimo {MARGEN_CARA} px) mientras está en pantalla.\n\n| Escena | Modo | Escala | Distancia a la cabeza |\n|---|---|---|---|\n"
        + "\n".join(informe) + "\n\n## Avisos\n\n" + ("\n".join(f"- {a}" for a in avisos) or "- ninguno")
        + f"\n\nSubtítulos apartados de la barbilla: {apartados}.\n", encoding="utf-8")
    print(f"{len(hosts)} escenas ({len(cam.bloques)} bloques en pantalla partida), {len(unidos)} subtítulos "
          f"({apartados} apartados), {len(sfx)} efectos, {TOTAL:.2f} s")
    for a in avisos:
        print("AVISO", a)


if __name__ == "__main__":
    main()
