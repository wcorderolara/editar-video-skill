# Cambios

## 2.0 · 2026-12-04

Aprendizajes de una producción completa: un vídeo largo de 40 minutos montado por secciones y sus 5 reels
promocionales.

### Nuevo

- **`guias/piezas-derivadas.md`:** cómo sacar reels, Shorts y teasers de un vídeo aprobado.
  - Layout vertical probado: gráficos arriba, banda de subtítulos en y ≈ 968, cámara abajo.
  - Gancho visible desde el fotograma 0 y tarjeta final común con el CTA «LINK EN PRIMER COMENTARIO ↓».
  - No revelar el clímax, ni de forma directa ni por descarte.
  - Zonas seguras de Reels y Shorts (por la derecha, x ≈ 870) y texto de al menos 28 px.
- **`guias/entrega.md`:**
  - Flujo por secciones: borrador vNN, aprobación y `final-v01`.
  - Ensamble sin recodificar, con la sonoridad igualada por sección.
  - Capítulos de YouTube y verificación del máster.
  - Medir los cortes por RMS en vez de fiarse de Whisper o de los SRT.
  - Privacidad en las capturas e higiene de archivos (enlaces duros, Papelera en vez de `rm`, créditos compartidos).
- **`scripts/masterizar.py`:** normaliza en dos pasadas con `loudnorm` lineal (−14 LUFS, −1,5 dBTP, AAC 320k,
  faststart) y verifica formato, sonoridad, decodificación completa y la posición de `moov`.
  - Con `--prohibidas` transcribe el render y avisa si se oye una palabra que no debía oírse, por ejemplo el nombre
    del ganador en un teaser.
- **`SKILL.md`:**
  - Reglas 13 a 17: un asset a la vez, solo datos verificados, no quemar el clímax, privacidad en pantalla y nada se
    borra sin permiso.
  - Pasos 11 (vídeo largo por secciones) y 12 (piezas derivadas).
  - Trucos de HyperFrames comprobados en producción: subcomposiciones con tiempos absolutos, grado de color animado,
    avisos de overlap y overflow intencionados, y el aviso `drawElement`.
  - Errores típicos de Whisper.

### Cambiado

- **fps:** la entrega va a los fps de la cámara, no a 60 siempre. Si la cámara graba a 30, subir a 60 solo duplica
  fotogramas.
  - `montar.py` y `exportar.py` aceptan `--fps`.
  - `exportar.py` añade `--sin-escalar` para entregar a la resolución nativa (1080p).

## 1.0

Versión original de José Manuel Cañadas (@josemacanbe): <https://github.com/josemacanbe/editar-video>.
