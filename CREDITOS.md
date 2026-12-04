# Créditos y licencias

`editar-video` nace de una prueba real con cinco skills de edición de vídeo para Claude Code (noviembre de 2026).
Lo que se incluye de cada una conserva su licencia y su aviso de copyright, en `editar-video/vendor/<nombre>/`.

| Proyecto | Licencia | Qué se usa | Cómo |
|---|---|---|---|
| [video-use](https://github.com/browser-use/video-use) · Browser Use | MIT | `render.py` (de referencia: el corte ahora lo hace `montar.py` en una pasada), `pack_transcripts.py`, `timeline_view.py`, `grade.py`, su cadena de mapeo de tono HDR, el formato de EDL y sus reglas de corte (nunca dentro de una palabra, márgenes, caché de transcripción, verificación antes de enseñar) | Copiado en `vendor/video-use/` sin cambios; reglas reescritas en `SKILL.md` |
| [ffmpeg-skill](https://github.com/kajisho5/ffmpeg-skill) · kajisho5 | MIT | Las 42 herramientas de `scripts/` (check por plataforma, loudness, sync multicámara, scenes, crop, fit...) | Copiado en `vendor/ffmpeg-skill/` sin cambios |
| [Herk Edit Kit](https://github.com/nateherkai/herk-edit-kit) · Nate Herk | MIT + permiso de uso del kit | `validate-beat-sync.mjs` (sincronía de gráficos con la palabra) y la idea de música y efectos sintetizados por código | Validador copiado en `vendor/herk-edit-kit/` con su licencia; síntesis reescrita en `scripts/sonido.py` |
| [HyperFrames](https://github.com/heygen-com/hyperframes) · HeyGen | Apache-2.0 | Motor de animación, render, lint, snapshot y el editor en localhost (`hyperframes preview`); biblioteca de efectos de `/media-use` (Pixabay) | Dependencia: se instala con `npx hyperframes skills update`; no se copia nada |
| [YuNet](https://github.com/opencv/opencv_zoo/tree/main/models/face_detection_yunet) · OpenCV Zoo | MIT | Detector de caras para seguir la cabeza y que ningún elemento estático la tape | Dependencia: `cara.py` descarga el modelo la primera vez; no se copia |
| [OpenMotion](https://github.com/nexu-io/openmotion) · nexu-io | Apache-2.0 | La idea de analizar un vídeo de referencia para imitar su estilo | Reescrito desde cero en `scripts/analizar_referencia.py` |

Los efectos de sonido que trae HyperFrames (Pixabay) no se redistribuyen: se usan desde la instalación de HyperFrames
y, si no está, se sintetizan por código. El kit de escenas (`scripts/escenas.py`) parte de las composiciones que
Claude escribió con HyperFrames y Herk Edit Kit durante la prueba (pantalla partida, zoom por tramo, tarjetas,
contadores, sellos, subtítulos en caja) y las convierte en escenas ancladas a la transcripción y vestidas con la marca. Las fuentes que cargue cada proyecto mantienen la licencia de su autor.

Lo propio de esta skill (órdenes habladas, importación de marca, estructura de proyecto, apretado de pausas, ajuste de
palabras largas de Whisper, montaje exacto al fotograma con bordes en silencio, kit de escenas con zona de la cabeza y texto medido, informe de dudas, transcripción local, mezcla y exportación) es de José Manuel Cañadas (@josemacanbe), MIT.


## Versión 2.0

Las mejoras de la versión 2.0 (`guias/entrega.md`, `guias/piezas-derivadas.md`, `scripts/masterizar.py`, y los ajustes de fps y las reglas 13 a 17 en `SKILL.md`) salen de la edición real de un vídeo comparativo de más de 40 minutos y de sus cinco reels promocionales (diciembre de 2026). Se publican con la misma licencia MIT.
