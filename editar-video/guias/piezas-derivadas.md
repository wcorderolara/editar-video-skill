# Piezas derivadas: reels, Shorts y teasers de un vídeo largo

Cuando el vídeo largo ya está aprobado, se pueden sacar clips verticales para promocionarlo. Cada pieza se trata como
un asset aparte: borrador, aprobación y máster. Se hacen **de una en una**.

## Antes de empezar

- **Propón la lista de piezas** (5 suele bastar) con el gancho de cada una, sacada de la transcripción y no de memoria:
  el hook pasado a vertical, una frase que contradice lo esperado, un dato que sorprende, un teaser del momento
  culminante y el mensaje final del vídeo. El usuario elige el orden.
- **Pregunta por los subtítulos.** La regla del vídeo largo no se hereda: un creador puede no querer subtítulos en el
  largo y sí en los reels, donde mucha gente los ve sin sonido.
- **Las fuentes son los másteres y brutos aprobados**, enlazados con enlaces duros (`ln`) en `assets/`, nunca
  copiados.

## Formato vertical (patrón probado)

1080×1920, a los fps de la cámara.

| Zona | y (px) | Qué va |
|---|---|---|
| Panel superior | 0–1060 | Fondo de la marca y gráficos: neones, tarjetas, bustos, datos, ventana con b-roll |
| Banda de subtítulos | ~968 | Subtítulos de 2 a 3 palabras en caja, con la palabra clave resaltada |
| Cámara | 1060–1920 | Bruto de cámara escalado para que mida 860 px de alto, con la cara centrada en x y un degradado de 150 px arriba para fundirla con el panel |

- Si una pieza junta tomas de la misma toma continua, el salto se disimula con un cambio de encuadre de la cámara
  (escala 1 ↔ 1,1).
- Para dar suspenso se usa un acercamiento lento (1 → 1,12).
- Los datos pueden ocupar el panel a pantalla completa, sin cámara, durante unos segundos.

## Gancho y cierre

- **El gancho ya está en pantalla en el fotograma 0**, nada de entrar desde negro. Con los parpadeos tipo glitch se
  nota vivo desde el primer instante.
- **Tarjeta final común a toda la serie:**
  - una pregunta («¿QUIÉN GANÓ?») o una variante que invite a comentar;
  - los protagonistas;
  - «Mira el video completo en YouTube · <canal>», con el nombre del canal en texto (sin logotipo completo);
  - un **CTA grande** «LINK EN PRIMER COMENTARIO ↓»: botón lleno del color de acento, con flecha y tres pulsos.
- **La tarjeta dura unos 4,5 s**, lo justo para leerla entera. La música sube en ella.

## No quemar el clímax

Si el vídeo largo tiene una revelación (un ganador, un resultado), ninguna pieza la dice:

- **Se corta en el silencio medido justo antes de la palabra que revela**, no en el tiempo que marca Whisper.
- **Se quita también lo que la revela por descarte**, como «¿le habrías dado la victoria a A o a B?».
- **Si una pieza deja deducir el resultado, se avisa al usuario** y se le ofrece una versión más corta que lo evite.
  Si esa versión quita palabras, como un «pero», solo se monta con su permiso.
- **Se verifica en el render:** se transcribe el audio final con Whisper y se comprueba que el nombre no aparece.

## Zonas seguras y legibilidad

- **Se pasa el check con las dos plataformas:**
  ```
  npx hyperframes check . --json --safe-zone reels
  npx hyperframes check . --json --safe-zone shorts
  ```
- **Shorts es más estricto por la derecha:** el texto y los botones no deben pasar de x ≈ 870 en 1080. Un subtítulo
  de más de unas 18 letras a 58 px se parte en dos grupos.
- **El texto de lectura mide al menos 28 px.**
- **Los elementos que se tapan a propósito** (un sello sobre un titular, la cámara ampliada) se marcan con
  `data-layout-allow-overlap` o `data-layout-allow-overflow` en vez de ignorar el aviso.

## Textos y datos

- **Cifras:** solo las verificadas en su fuente (por ejemplo `result.json`). Un cálculo derivado («casi 3× menos») se
  muestra con su operación al usuario.
- **Redacción nueva:** los textos de gancho, neones o tarjetas que no dice la voz se marcan como PROPUESTA hasta que el
  usuario los aprueba.
- **Juicios:** nunca se inventan juicios de calidad. Se resume solo lo que dice el creador.

## Sonido y entrega

- **Música:** la del tramo de origen, baja bajo la voz (≈0,05) y más alta en la tarjeta final (≈0,22).
- **Efectos:** cada uno atado a algo visible.
- **Riser:** se mide su envolvente y se coloca para que el pico caiga en el corte. HyperFrames avisa con
  `audio_clip_silent` si el tramo elegido está en silencio.
- **Máster:** `masterizar.py` a −14 LUFS y −1,5 dBTP, AAC 320k, faststart y verificado (ver `guias/entrega.md`).
- **Nombres:** `PiezaNN-Tema-borrador-vNN.mp4`. Al aprobar, se hace el render `--quality delivery` y queda
  `PiezaNN-Tema-final-v01.mp4`. Los borradores se borran solo si el usuario lo aprueba, y van a la Papelera.
