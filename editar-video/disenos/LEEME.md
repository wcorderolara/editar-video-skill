# disenos/

Aquí van **tus** design systems, uno por subcarpeta. La skill no trae ninguno: el vídeo tiene que parecer tuyo.

```
disenos/
  mi-marca/          ← lo que exportes de Claude Design, tu web, Figma o un kit de marca
  empresa/
  cliente-x/
```

Cada subcarpeta puede tener cualquier cosa que entienda `importar_marca.py`: CSS con variables (`--color-*`,
`--font-*`), JSON de tokens, un `README.md` o `DESIGN.md`, fuentes (`.ttf`, `.otf`, `.woff2`), logos e imágenes. Un
ZIP también vale. Si no tienes nada exportado, basta un `marca.md` con los colores en hexadecimal y los nombres de
las fuentes.

Al empezar un vídeo la skill lista lo que hay aquí y te pregunta cuál usar. Luego lo copia al proyecto
(`<proyecto>/marca/`), así que cambiar un design system aquí no toca los vídeos ya hechos.

Si prefieres tenerlos fuera de la skill (para que una actualización no los pise), define la variable de entorno
`EDITAR_VIDEO_DISENOS` con otra carpeta y la skill buscará allí.

Esta carpeta no se comparte: si publicas la skill, publícala sin tus subcarpetas.
