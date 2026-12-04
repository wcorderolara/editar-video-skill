---
name: editar-video
description: Edita vídeos de YouTube, Shorts, Reels o clases a partir de los brutos, de principio a fin. Crea la carpeta del proyecto, carga tu design system como referencia de marca, transcribe en local con Whisper, entiende las órdenes que das hablando mientras grabas («esto lo cortas», «esta frase ponla antes»), elige las mejores tomas, anima con HyperFrames (con editor en localhost), genera música y efectos por código y exporta comprobado para la plataforma. Úsala para «edita este vídeo», «monta el bruto», «hazme el hook», «saca un Short», «quita los repetimos» o cualquier edición de vídeo hablado. También monta vídeos largos por secciones con ensamble final y saca reels, Shorts y teasers promocionales de un vídeo ya aprobado («hazme reels para promocionarlo»).
---

# editar-video

**Versión 2.0** (2026-12-04). Cambios en `CHANGELOG.md`.

Una skill de herramientas, no de gustos. Junta lo que mejor funcionó en una prueba real de cinco skills de edición
(video-use, HyperFrames, Herk Edit Kit, OpenMotion y ffmpeg-skill, ver `CREDITOS.md`): el corte de video-use, la
animación y el editor de HyperFrames, la música por código de Herk, la caja de herramientas de ffmpeg-skill y dos
piezas nuevas, **las órdenes habladas** y **la marca importada**. El estilo visual lo deciden la marca del proyecto, sus
referencias y el usuario, nunca la skill.

Rutas: los scripts están en `scripts/` y las herramientas de terceros en `vendor/`, relativas a la carpeta de este
archivo (`<skill>`). Cada script tiene su `--help`.

## Reglas duras (corrección de producción; lo demás es criterio)

1. **Los brutos no se tocan.** Se enlazan en `brutos/` y todo lo generado va al proyecto.
2. **Nunca se corta dentro de una palabra.** Cada corte cae en un límite de palabra de la transcripción, con 30-200 ms
   de margen. Fundido de 30 ms en cada tramo (lo hace `montar.py`).
3. **Transcripción palabra a palabra y en caché.** Nunca se vuelve a transcribir un bruto que no ha cambiado.
4. **Plan antes de cortar.** Se presenta la estrategia (tomas, orden, órdenes habladas aplicadas, gráficos, música) en
   lenguaje llano y se espera el visto bueno, salvo que el usuario haya dicho que se haga sin preguntar.
5. **Las órdenes habladas se cumplen y nunca se oyen.** Ver abajo.
6. **La marca manda.** Si hay `marca/`, sus colores, fuentes y logos son la referencia primaria. Nada de estilo por
   defecto encima.
7. **Cada gráfico entra con la palabra que lo nombra.** El aterrizaje de la animación cae entre 0,2 s después y 1,8 s
   antes de esa palabra, y sale cuando acaba la idea (lo comprueba `validate-beat-sync.mjs`).
8. **Las fuentes web fallan en silencio.** Se comprueba que cargan antes de renderizar.
9. **No puedes oír.** El sonido se mide (LUFS, pico, nivel por tramo) y se dice que no se ha escuchado.
10. **Verificar antes de enseñar.** Fotogramas en cada corte y en cada gráfico, sonoridad y `check.py` de la
    plataforma. Lo no verificado se dice.
11. **Ningún texto ni elemento estático tapa la cabeza.** Ni la cara ni de la frente para arriba. `cara.py` la sigue
    en todo el corte y `escenas.py` coloca y escala cada escena para quedar fuera (o la pasa a pantalla partida).
    La única excepción es un elemento que **sigue** la cabeza a propósito (`sobre_cabeza`): solo si el usuario lo
    pide, si lo trae el vídeo de referencia o si es orgánico para lo que se dice.
12. **Lo que se deja ver, se deja leer.** Texto medido con su fuente (nada se sale de su caja), cajas ajustadas a su
    contenido con márgenes iguales, y pastillas y sellos al menos 1,3 s en pantalla.
13. **Un asset a la vez, y lo aprobado no se pisa.**
    - Cada pieza (sección, reel) pasa por borrador vNN, aprobación del usuario y máster `final-v01`.
    - Un cambio posterior es una versión nueva.
    - En los documentos se distingue APROBADO, PENDIENTE, PROPUESTA y VERIFICADO EN DISCO, y una propuesta nunca se
      cuenta como hecho.
14. **Solo datos verificados y ningún juicio inventado.**
    - Las cifras en pantalla salen de su fuente.
    - Los textos nuevos que no dice la voz son PROPUESTA hasta que el usuario los aprueba.
    - La calidad de lo que se compara la juzga el creador, nunca la skill.
15. **No se quema el clímax.** Las piezas promocionales no revelan el resultado del vídeo, ni de forma directa ni por
    descarte. Se corta en el silencio medido antes de la palabra y se comprueba transcribiendo el render.
16. **Privacidad en pantalla.** De las capturas se recortan la barra del navegador (foto de perfil), la barra de
    estado del editor (el autor de git blame), las notificaciones y los correos.
17. **No se borra sin permiso.**
    - Los borradores se quedan hasta que el usuario diga, y entonces van a la Papelera (`trash`), no a `rm`.
    - Los assets se enlazan con `ln`; un archivo enlazado y compartido (como un `CREDITS.md`) no se edita.

## Dependencias (se comprueban al empezar, no se reinstalan cada vez)

- FFmpeg y ffprobe en el PATH. Python 3.10+ con numpy, Pillow y OpenCV (`pip install numpy pillow opencv-python-headless`).
- Whisper en local: `pip install whisperx` (mejor, con GPU) o `pip install faster-whisper`. Sin claves ni pagos.
- Node.js 22+ y HyperFrames: `npx hyperframes skills update` instala sus skills (`/hyperframes`, `/hyperframes-cli`,
  `/hyperframes-registry`, `/media-use`). **Cárgalas antes de escribir cualquier composición**: su contrato manda.
- En Windows, lanzar Python con `PYTHONUTF8=1` (si no, fallan los print con tildes).

## El proceso

### 1. Proyecto

```
python <skill>/scripts/nuevo_proyecto.py <carpeta-padre> "<nombre>" --brutos <archivos> [--marca <design system>]
```

Crea `brutos/ marca/ referencias/ recursos/ edit/ graficos/ audio/ salida/` y `proyecto.md` (memoria del proyecto: se
lee al empezar cada sesión y se le añade lo decidido al acabar). Probe con ffprobe de cada bruto: resolución, fps,
HDR (si es HLG o PQ, el corte lo pasa a SDR), rotación y audio. Si hay cámara y pantalla grabadas a la vez, se
sincronizan por audio con `vendor/ffmpeg-skill/scripts/sync.py` (con corrección de deriva).

**Entrega a los fps de la cámara.** Lo que manda es la cara: si la cámara graba a 60, se entrega a 60 aunque la
pantalla venga a 30, y si graba a 30, se entrega a 30 (subir a 60 solo duplica fotogramas). Nunca se baja el montaje
a los fps de la pantalla ni del primer bruto: `montar.py --fps <cámara>` y el render va con
`--fps <cámara>`. La resolución depende del destino: YouTube en 4K (3840x2160), Instagram, Shorts y TikTok en 1080x1920.
Si todo el material es 1080p y el usuario no pide 4K, se puede entregar a 1080 (`exportar.py --sin-escalar`): se pregunta.
Solo el borrador de revisión puede ir a 30 para ahorrar tiempo.

### 2. Marca y referencias

- **Pregunta siempre qué design system usar** antes de importar nada: el usuario puede tener varios (el suyo, el de
  su empresa, el de un cliente) y para cada vídeo elige. Nunca se escoge uno por tu cuenta. Los que tiene guardados
  están en la biblioteca `<skill>/disenos/` (o en `$EDITAR_VIDEO_DISENOS`), uno por subcarpeta:
  `python <skill>/scripts/nuevo_proyecto.py --disenos` los lista, y `--marca <nombre>` usa uno de ellos. La skill no
  trae ningún design system: si la biblioteca está vacía, pide la ruta o el artifact y ofrece guardarlo ahí.
- **Design system** (de Claude Design, de una web, de Figma o hecho a mano; carpeta, ZIP, CSS, JSON o MD):
  `python <skill>/scripts/importar_marca.py <origen> <proyecto>/marca`. Deja `marca.json`, `tokens.css` y `MARCA.md`.
  Lee `MARCA.md` y los documentos que lista antes de diseñar nada. Si el design system está publicado como artifact
  de Claude, léelo con la herramienta de artifacts y guarda sus archivos en una carpeta antes de importarlo. Más
  detalle en `guias/marca.md`.
- **Vídeo de referencia de estilo** (opcional): `python <skill>/scripts/analizar_referencia.py <proyecto> <video>`.
  Mira `hoja.jpg` y `paleta.png` y escribe `referencias/estilo.md`. La referencia aporta ritmo, encuadre y tipo de
  animación. Colores y fuentes, de la marca.
- Si no hay ni marca ni referencia, propón una paleta y una tipografía y confírmalas antes de construir.

### 3. Transcribir

```
python <skill>/scripts/transcribir.py <proyecto>
```

Caché en `edit/transcripts/<bruto>.json`. Si Whisper escribe mal un nombre propio («CloudEcode»), no se corrige la
transcripción: se añade a `edit/correcciones.json` ({"CloudEcode": "Claude Code"}) y se corrige solo en pantalla.

**Los tiempos de Whisper no sirven para cortar.**
- Marcan los bordes con 0,1 a 0,4 s de error, y dos pasadas sobre el mismo audio no coinciden.
- Los SRT exportados fallan en los bordes.
- La palabra se ubica con la transcripción, pero el corte va al silencio medido por RMS en ventanas de 40 ms.

**Errores típicos de Whisper:**
- inventa «Gracias» en las respiraciones;
- cambia la concordancia («la gente» por «el agente»): si hay duda, se le pregunta al creador.

Detalle en `guias/entrega.md`.

### 4. Órdenes habladas

```
python <skill>/scripts/ordenes.py <proyecto>
```

Lee `edit/ordenes.md` (cada orden con sus frases de antes y de después) y `edit/frases.md` (todas las frases con id).
Interpreta cada orden según `guias/ordenes-habladas.md` y anota en `edit/ordenes.json` la decisión de cada una.
En resumen:

- **Repetir o cortar** («repetimos», «corta esto», «no me ha gustado»): fuera la toma fallida y la propia orden.
- **Mover** («esta frase ponla al principio», «lo que voy a grabar ahora va antes de lo del chat»): el tramo cambia
  de sitio en la EDL. Si mueve imagen de pantalla, se mueve con su audio.
- **Elegir** («esta es la buena»): esa toma gana aunque otra suene más limpia.
- **Recurso** («aquí pon un gráfico de...», «mete un zoom»): entra en el plan de gráficos en ese momento.
- **Nota** («nota para la edición...»): se cumple si es razonable; si no, se pregunta.

Una frase marcada puede ser discurso normal («vamos a repetir el experimento»): si no es una orden, se ignora y se
anota por qué. Las órdenes que no se puedan cumplir se dicen en el plan, nunca se ignoran en silencio.

### 5. Plan y EDL

Con `frases.md`, las decisiones de las órdenes y lo que pide el usuario, elige la mejor toma de cada idea y ordénalas
por la estructura del vídeo (gancho, problema, solución, prueba, llamada; o la que pida el material), no por el orden
de grabación. Presenta el plan (regla 4). Escribe `edit/edl.json` en el formato de video-use, con los tramos en el
orden de salida:

```json
{"version": 1, "sources": {"bruto": "C:/.../brutos/bruto.mp4"},
 "ranges": [{"source": "bruto", "start": 5.74, "end": 11.68, "beat": "GANCHO", "quote": "...", "reason": "toma limpia",
             "orden": "bruto#P011"}],
 "grade": "none"}
```

Margen por defecto 50 ms antes de la primera palabra y 80 ms después de la última. El ritmo (cuánto aire entre
frases) lo decide el usuario o su perfil. Para un ritmo dinámico, la mayoría de pausas por debajo de 0,30 s.

### 6. Montar el corte

```
python <skill>/scripts/montar.py <proyecto> [--apretar 0.3] [--borrador]
```

`--apretar` acorta los silencios dentro de cada tramo a ese máximo, partiendo en límites de palabra (0,3 da un ritmo
dinámico; sin él se respetan las pausas). Antes, las palabras que Whisper alarga hasta tragarse un silencio (un «¿Qué»
de 4 s) se ajustan a la voz real medida en el audio, para que ese silencio también se vea y se recorte. Deja `edit/corte.mp4`, las palabras en el tiempo del corte (`corte-palabras.json`, también en
`graficos/assets/transcript.json`), `corte.srt`, `voz.wav` y `pausas.md`. Revisa `pausas.md` y los fotogramas de cada
corte (`vendor/video-use/timeline_view.py <video> <inicio> <fin>`). Corrige la EDL y vuelve a montar hasta que no haya
saltos ni palabras comidas. Máximo tres pasadas; lo que quede se dice.

El montaje es exacto al fotograma: cada borde se mueve al silencio real medido en el audio (Whisper marca tarde
algunos inicios), cada tramo se redondea a fotogramas enteros con su audio recortado a las mismas muestras y todo sale
en una sola pasada. `edit/bordes.md` dice si algún corte empieza o acaba con voz (⚠) y la duración calculada frente a
la real: tienen que coincidir. Si no, voz, subtítulos y gráficos se separan y la última palabra se pierde.

### 7. Gráficos y subtítulos con HyperFrames

Primero, la pista de la cabeza (unos 15 s para un minuto de vídeo):

```
python <skill>/scripts/cara.py <proyecto>
```

Deja `edit/cara.json` (cara y cabeza 10 veces por segundo, con YuNet de OpenCV: `pip install opencv-python-headless`;
el modelo se descarga solo la primera vez).

Carga `/hyperframes` y `/hyperframes-cli` antes de escribir una sola composición. **El listón visual son los vídeos
de HyperFrames y Herk Edit Kit de la prueba**: algo animado cada pocos segundos, la cámara entrando y saliendo de
pantalla partida, zoom lento en cada tramo, texto que se escribe, contadores, barras, sellos que caen, tarjetas que se
apilan y subtítulos en caja con la palabra clave resaltada. Unos rótulos fijos sobre la cara no son un vídeo: si el
resultado parece una presentación, está mal y se rehace.

La herramienta para conseguirlo es `scripts/escenas.py` (el kit de escenas, sacado de lo mejor de HyperFrames y Herk):

1. En `<proyecto>/graficos/`, `npx hyperframes init . --non-interactive` si no existe el proyecto.
2. Escribe `graficos/plan.json`: los **roles** de la marca (acento, fondo, superficie, borde, texto, apagado, fuentes
   de titulares y de texto, caja de los titulares y archivos de fuente, sacados de `marca/MARCA.md`) y la lista de
   escenas, cada una anclada a una frase exacta del corte. Tipos: `titular`, `cifra`, `lista`, `comparar`,
   `terminal`, `decisiones`, `repos`, `vinetas`, `cta` y `sobre_cabeza` (detalles y campos en el docstring del
   script). Mezcla tipos para que no se repita. Más gráfico que texto: una escena que solo es texto grande es la
   excepción, no la norma. Golpes de zoom (`"zooms"`) solo donde lo que se dice lo pide.
   Encuadres: pantalla completa con degradado oscuro a la izquierda (hasta donde llega el contenido) o pantalla
   partida con la cara centrada en su panel y el propio vídeo desenfocado detrás. Nunca un bloque negro.
3. `python <skill>/scripts/escenas.py <proyecto>` genera `index.html`, las subcomposiciones, los subtítulos, la cámara
   y `edit/sfx.json`. Mira `edit/composicion.md`: modo, escala y distancia a la cabeza de cada escena, y avisos. Si hace falta algo que el kit no tiene (un gráfico de datos, un mapa, un logo animado), se
   construye como subcomposición nueva con el contrato de `/hyperframes` o con un bloque del registro
   (`/hyperframes-registry`), y si gusta se añade al kit.
4. Revisa fotogramas antes del render: `npx hyperframes snapshot . --at <t1>,<t2>,...` en el momento central de cada
   escena (unos 40 s para 16 fotogramas). Nada tapa la cabeza, nada se sale de su caja y cada escena se lee.
5. **Editor en localhost:** `npx hyperframes preview` (en segundo plano) abre el estudio en el navegador para revisar y
   retocar a mano. Díselo al usuario con la URL.

**Iterar rápido.** Un cambio pequeño nunca cuesta un render completo: se toca `plan.json` (o la EDL y `montar.py`),
se repite `escenas.py` y se revisa con `snapshot` o en el estudio, que se actualiza al momento. Si hace falta verlo
en movimiento con sonido, borrador: `npx hyperframes render . -o renders/borrador.mp4 --quality draft --fps 30`.
El render final, una sola vez cuando todo está aprobado.
6. Comprueba `npx hyperframes lint` y `node <skill>/vendor/herk-edit-kit/validate-beat-sync.mjs .`.
7. Render: `npx hyperframes render . -o renders/graficos.mp4 --fps <cámara> --quality delivery`. Sin `--fps`,
   HyperFrames renderiza a 30.

Trucos de HyperFrames comprobados en producción:

- **Subcomposiciones con tiempos absolutos.** Si el host va con `data-start="0"` y dura lo mismo que la raíz, cada
  subcomposición usa los tiempos del vídeo, así que las anclas de la transcripción se copian sin restar nada.
- **Subtítulos en grupos `[id, entra, sale]`.** Cada grupo termina con un `tl.set(id, {visibility: "hidden"})` para
  que dos grupos nunca se vean a la vez.
- **Gris u otro grado de color solo en un momento** (un eco, un recuerdo): `data-color-grading` en el `<video>`,
  arrancando con `style="--hf-color-grading-intensity: 0"`, y se anima esa variable a 1 y de vuelta a 0.
- **Lo que se tapa a propósito se marca, no se ignora.** Un sello sobre un titular lleva `data-layout-allow-overlap`
  y la cámara ampliada, `data-layout-allow-overflow`.
- **El aviso `drawElement self-verify failed` durante el render es normal:** el render se repite en modo captura y
  termina bien. Se comprueba la duración.
- **El aviso de uso** (`hyperframes events`) es telemetría y no se envía sin el visto bueno del usuario.

Para muchas animaciones independientes, un subagente por animación en paralelo, cada uno con un encargo completo
(archivo de salida, duración, ancla, tokens de marca, qué no hacer).

### 8. Sonido

```
python <skill>/scripts/sonido.py musica <proyecto> --estilo lofi|tech|cine|energia
python <skill>/scripts/sonido.py sfx <proyecto>        # lee edit/sfx.json
python <skill>/scripts/sonido.py mezclar <proyecto>    # voz + música con ducking + efectos, -14 LUFS
```

Los efectos salen de la biblioteca de la skill `/media-use` de HyperFrames (se instala con HyperFrames, licencia de
Pixabay; no se redistribuye aquí). `sonido.py` la busca en `~/.claude/skills`, `~/.agents/skills` o en la variable
`EDITAR_VIDEO_SFX`, y coloca el golpe de cada efecto en su fotograma. Si no la encuentra, sintetiza uno parecido.
La música se genera por código, sin derechos de terceros. Si el usuario trae su música,
se copia a `audio/musica.wav` (48 kHz) y se salta el primer paso. Cada efecto va atado a algo visible (un gráfico que
aterriza, un sello, un corte) y su pico cae en ese fotograma. Pocos y bien puestos. Ofrece dos estilos de música
contrastados: el gusto es del usuario.

### 9. Exportar y comprobar

```
python <skill>/scripts/exportar.py <proyecto> <proyecto>/graficos/renders/graficos.mp4 --plataforma youtube --nombre <pieza>
```

Deja `salida/<pieza>-vNN.mp4` y el informe de `check.py`. Si el render viene a 1080 con la proporción del destino,
lo sube a la resolución de entrega (`--sin-escalar` para dejarlo nativo) y marca REVISAR si el vídeo no va a los fps
de la cámara (`--fps`) o no mide lo que toca. Antes de enseñarlo: fotogramas del primer y último segundo,
de cada corte y de cada gráfico, y sonoridad por tramo (`vendor/ffmpeg-skill/scripts/loudness.py`). Si es para
publicar, un subagente crítico con el vídeo y la EDL que busque fallos, no que elogie.

Para una pieza ya renderizada con su audio (un reel, una sección suelta), `masterizar.py` hace la normalización y
las comprobaciones de una vez. Con `--prohibidas` transcribe el render y avisa si se oye algo que no debe oírse:

```
python <skill>/scripts/masterizar.py <render.mp4> <final.mp4> [--prohibidas "nombre"] [--desde 20]
```

Normaliza en dos pasadas a −14 LUFS y −1,5 dBTP, en AAC 320k con faststart, y comprueba la decodificación y el
átomo `moov`.

### 10. Dudas y cierre

```
python <skill>/scripts/dudas.py <proyecto>
```

`edit/dudas.md` lista los puntos con más de una toma posible: la elegida, por qué, y las otras con su momento en el
bruto y por qué no se usaron. Al entregar el vídeo, **di siempre dónde has dudado** (y añade un campo `"duda"` al
tramo de la EDL cuando lo hayas hecho al montar) para que el usuario decida. Cambiar de toma: se edita el tramo en
`edl.json` y se repite montar → escenas → estudio, sin exportar hasta el final.

Añade a `proyecto.md` la sesión: estrategia, decisiones (con las órdenes habladas aplicadas), lo verificado y lo
pendiente. Una corrección posterior se aplica solo al tramo pedido.

### 11. Vídeo largo por secciones y ensamble

Cuando el material llega cortado por secciones (hook, intro, rondas, cierre), se trabaja con:

- un proyecto de HyperFrames y un storyboard por sección;
- un borrador por sección, la aprobación del usuario y su máster `final-v01`;
- un ensamble que concatena los másteres sin recodificar e iguala la sonoridad por sección a −14 LUFS;
- capítulos de YouTube sacados de la línea de tiempo real.

Todo el flujo está en `guias/entrega.md`.

### 12. Piezas derivadas (reels, Shorts, teasers)

Con el vídeo largo aprobado, se proponen unas 5 piezas verticales sacadas de la transcripción y se hacen de una en
una. Cada pieza:

- reutiliza los brutos y assets aprobados, enlazados;
- usa el layout vertical probado: gráficos arriba, banda de subtítulos y cámara abajo;
- tiene el gancho en pantalla desde el fotograma 0;
- cierra con una tarjeta común con el CTA «LINK EN PRIMER COMENTARIO ↓»;
- no revela el clímax.

Si el vídeo largo va sin subtítulos, igual se pregunta si las piezas los llevan. Formato, zonas seguras de Reels y
Shorts, textos y entrega: `guias/piezas-derivadas.md`.

Al terminar, si el usuario lo pide: el texto para cada red (YouTube con capítulos y créditos de música y efectos,
Facebook, Instagram), sin revelar el clímax.

## Caja de herramientas (ffmpeg-skill)

`vendor/ffmpeg-skill/scripts/` trae 42 herramientas de FFmpeg con `--help`: `probe`, `check` (plataformas),
`loudness`, `sync` (multicámara), `silence`, `scenes`, `crop` y `fit` (vertical desde horizontal), `caption`,
`denoise`, `stabilize`, `color`, `speedramp`, `freeze`, `redact`, `export` y más. Úsalas para lo que no cubre el
proceso, por ejemplo sacar un Short vertical de un tramo ya montado.

## Formatos

- Horizontal 16:9 para YouTube; vertical 9:16 para Shorts, Reels y TikTok (con `crop.py` o `fit.py` y la cara
  reencuadrada, más gráficos rehechos para vertical, nunca escalados).
- Se respeta la cadencia de la cámara (si graba a 60, se entrega a 60; si graba a 30, a 30) salvo que se pida otra.
