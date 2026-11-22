# Marca: design system como referencia primaria

Quien tiene web, canal o empresa usa siempre las mismas fuentes, colores, logos e imágenes. El vídeo debe parecer
suyo, no de la skill. Por eso la marca se importa al proyecto y manda sobre todo lo demás.

## Orden de prioridad

1. Lo que el usuario pida en la conversación para este vídeo.
2. `marca/` (design system importado).
3. `referencias/estilo.md` (lo aprendido de un vídeo de referencia): ritmo, encuadre, tipo de animación.
4. Propuesta tuya, confirmada antes de construir.

## De dónde puede venir

- **Claude Design / design system publicado como artifact:** lee el artifact con la herramienta de artifacts, guarda
  sus archivos (CSS de tokens, fuentes, logos, README o DESIGN.md) en una carpeta y pásala a `importar_marca.py`.
- **Carpeta o ZIP exportado** (Figma Tokens, Style Dictionary, un kit de marca): directo a `importar_marca.py`.
- **La web del usuario:** guarda su CSS principal (y los logos) en una carpeta e impórtala. Las variables
  `--color-*` y `--font-*` salen solas; las fuentes de Google Fonts quedan enlazadas.
- **A mano:** un `marca.md` con colores en hexadecimal y nombres de fuente también vale.

## Qué deja `importar_marca.py`

| Archivo | Para qué |
|---|---|
| `marca.json` | Tokens normalizados: colores, fuentes, Google Fonts, otros tokens, logos, imágenes |
| `tokens.css` | `:root` con todas las variables y `@font-face`/`@import`. Se enlaza desde las composiciones de HyperFrames |
| `MARCA.md` | Resumen legible. Léelo antes de diseñar |
| `fuentes/`, `imagenes/`, `docs/` | Copias de los archivos encontrados |

## Cómo se usa en el vídeo

- Colores de texto, acentos, fondos de tarjeta y subtítulos salen de los tokens, por nombre (`var(--color-accent)`),
  no copiando el valor.
- Fuente de titulares y de texto, las de la marca. Comprueba que cargan (`document.fonts.check`) antes del render.
- Logo: solo donde aporta (cierre, marca de agua si lo pide). Nunca deformado ni recoloreado.
- Si a la marca le falta algo para vídeo (por ejemplo, no hay fuente condensada para titulares grandes), propón una
  compatible y pide el visto bueno.
