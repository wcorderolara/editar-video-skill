# Entrega por secciones, sonoridad y verificación

Esta guía es para vídeos largos que se montan por secciones: hook, introducción, rondas, conclusiones, cierre. También
sirve para cualquier pieza que se entrega como máster.

## Flujo por secciones

1. **Un proyecto de HyperFrames por sección** (`hook/`, `ronda-1/`…), con sus assets enlazados con `ln`. Así una
   corrección solo vuelve a renderizar su sección.
2. **Un storyboard por sección.** Si se ajusta uno que ya existía con tiempos medidos, se guarda como `_v2` y el
   original no se toca. El storyboard dice qué está APROBADO, PENDIENTE, PROPUESTA o VERIFICADO EN DISCO.
3. **Borrador, aprobación y máster.**
   - Los borradores salen con `--quality draft` y se llaman `Seccion-borrador-vNN.mp4`.
   - Con el «aprobado» del usuario se hace el render `--quality delivery`, que queda como `Seccion-final-v01.mp4`.
   - Un máster aprobado nunca se pisa: un cambio posterior es `final-v02`.
4. **Cada sección termina como va a empalmar con la siguiente**: con la tarjeta de título de la siguiente, con un
   corte directo o con un fundido a negro. Así el ensamble es una simple concatenación.
5. **Ensamble final.**
   - El vídeo se concatena sin recodificar: todos los másteres tienen los mismos parámetros de H.264.
   - El audio se iguala por sección a ≈ −14 LUFS, pasa por un limitador, se concatena y sale en AAC 320k.
   - Los capítulos de YouTube se sacan de la línea de tiempo real del ensamble, y el primero va en 0:00.

## Sonoridad

- **No puedes oír: el sonido se mide.**
  - Sonoridad integrada y pico con `ffmpeg -af ebur128=peak=true`.
  - El nivel por tramo, en ventanas de 40 ms, por RMS.
- **La voz de cada grabación viene a un nivel distinto.** Se vieron diferencias de −17 a −23 LUFS entre secciones.
  Música y efectos se escalan para quedar unos 17 dB por debajo de la voz de esa sección.
- **Las secciones no se normalizan una por una.** La sonoridad se iguala en el ensamble.
- **Piezas sueltas** (reels, Shorts): se normalizan en dos pasadas con `loudnorm` lineal, con
  `python <skill>/scripts/masterizar.py <entrada> <salida>`, que deja −14 LUFS y −1,5 dBTP en AAC 320k con faststart.

## Verificar antes de entregar

`masterizar.py` hace todo esto, y también se puede hacer a mano:

- **Formato:** resolución, fps y códecs con `ffprobe`.
- **Sonoridad:** `ebur128`, con la integrada y el pico verdadero.
- **Decodificación completa sin errores:** `ffmpeg -v error -i <f> -f null -` no debe imprimir nada.
- **Faststart:** el átomo `moov` va antes de `mdat`, para que la reproducción empiece mientras carga.
- **Cortes:** fotogramas en cada corte y en cada gráfico (`npx hyperframes snapshot --at …`).
- **Revelaciones:** si la pieza no debe decir algo, se transcribe el render y se comprueba.

## Medir, no fiarse

- **Whisper marca los bordes de las palabras con 0,1 a 0,4 s de error,** y dos transcripciones del mismo audio no
  coinciden.
  - Para elegir dónde cortar se usa la transcripción.
  - Para el corte exacto se usa el silencio medido por RMS en ventanas de 40 ms, el tramo más bajo, típicamente por
    debajo de −45 dB.
- **Los SRT exportados reparten el tiempo por segmentos y fallan en los bordes.** Su texto sí sirve.
- **Errores típicos de Whisper:**
  - inventa «Gracias» en las respiraciones;
  - escribe mal los nombres propios («cloud» por Claude);
  - cambia la concordancia («la gente» por «el agente»).

  Los subtítulos los corrigen siempre, y lo que dude se le pregunta al creador.
- **El render de HyperFrames puede avisar** `drawElement self-verify failed` y repetirse en modo captura. Es
  normal: se comprueba que la duración final es la esperada.

## Privacidad en capturas de pantalla

Antes de usar una grabación de pantalla se recorta lo que no debe verse:

- la barra del navegador (foto de perfil, otras pestañas);
- la barra de estado del editor de código (el autor que muestra git blame);
- las notificaciones;
- los correos.

## Higiene de archivos

- **Los assets van como enlaces duros, no copias.** Un archivo enlazado se comparte entre proyectos: un `CREDITS.md`
  enlazado no se edita, se añade uno nuevo (`CREDITS-<fuente>.md`).
- **No se borra sin aprobación.** Lo aprobado se manda a la Papelera (`trash` en macOS) en vez de `rm`.
- **Créditos:** se pregunta de dónde viene la música (por ejemplo la Biblioteca de audio de YouTube) y se apunta la
  atribución que exija cada pista, junto con los efectos (Pixabay, Freesound CC0…).
- **Telemetría:** los avisos de uso de herramientas de terceros (por ejemplo `hyperframes events`) no se envían sin el
  visto bueno del usuario.
