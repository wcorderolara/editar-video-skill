# editar-video · la súper skill para editar vídeos con Claude Code

Lo mejor de cinco skills de edición (video-use, HyperFrames, Herk Edit Kit, OpenMotion y ffmpeg-skill) en una sola,
más dos cosas que no tenía ninguna:

- **Órdenes habladas.** Mientras grabas, dile al editor lo que quieres: «repetimos», «esto lo cortas», «esta frase
  ponla al principio», «lo que voy a grabar ahora va antes de lo del chat». La skill lo cumple y no se oye.
- **Tu marca.** Carga tu design system (de Claude Design, de tu web o un ZIP de tokens) y el vídeo sale con tus
  fuentes, tus colores y tus logos.

Y además: carpetas de proyecto automáticas, transcripción gratis en tu ordenador con Whisper, corte por la mejor toma,
pausas apretadas para dar ritmo, animaciones con HyperFrames y su editor en localhost, música y efectos generados por
código (sin derechos de terceros) y comprobación final para YouTube, Shorts, Reels o TikTok.

## Instalación

1. Descarga el repositorio (`git clone https://github.com/josemacanbe/editar-video` o el botón **Code → Download ZIP**)
   y copia la carpeta `editar-video/` en `~/.claude/skills/` (global) o en `.claude/skills/` de tu proyecto.
2. Dependencias:
   - FFmpeg en el PATH.
   - Python 3.10+ con `pip install numpy pillow opencv-python-headless` y uno de estos: `pip install whisperx` (mejor, con GPU) o
     `pip install faster-whisper`.
   - Node.js 22+ y las skills de HyperFrames: `npx hyperframes skills update`.
3. En Windows, define `PYTHONUTF8=1` (en `.claude/settings.local.json`, sección `env`).

## Novedades de la 2.0

Aprendizajes de una producción real (un vídeo de 40 minutos por secciones y sus reels promocionales). Detalle en
[editar-video/CHANGELOG.md](editar-video/CHANGELOG.md).

- **Piezas derivadas:** reels, Shorts y teasers de un vídeo ya aprobado, con layout vertical, CTA final y sin
  revelar el clímax (`guias/piezas-derivadas.md`).
- **Vídeos largos por secciones:** borrador, aprobación y máster por sección, ensamble sin recodificar, sonoridad
  igualada y capítulos de YouTube (`guias/entrega.md`).
- **`masterizar.py`:** normaliza a −14 LUFS y verifica el máster. Puede comprobar transcribiendo que una palabra no se
  oye.
- **fps de la cámara:** la entrega respeta los fps de la cámara (30 o 60), en vez de forzar siempre 60.

## Tus design systems

La skill no trae ninguna marca. Pon las tuyas en `editar-video/disenos/`, una por subcarpeta (lo que exportes de
Claude Design, el CSS de tu web, un ZIP de tokens o un `marca.md` a mano). Al empezar cada vídeo te pregunta cuál
usar. Más detalle en `editar-video/disenos/LEEME.md`.

## Uso

Abre Claude Code en la carpeta donde quieras tus proyectos y pide, por ejemplo:

> Edita C:\grabaciones\bruto.mp4 como un vídeo de YouTube. Mi marca está en C:\marca\design-system.zip.

La skill crea el proyecto, te enseña el plan (tomas, órdenes que ha entendido, gráficos y música) y, con tu visto
bueno, monta, anima, mezcla y exporta a `salida/`.

## Créditos

Ver [CREDITOS.md](CREDITOS.md). Licencia MIT; los componentes de `editar-video/vendor/` mantienen la suya.
