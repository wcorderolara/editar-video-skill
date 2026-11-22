# Órdenes habladas: cómo se interpretan

Mientras graba, el creador le habla al editor: «repetimos», «esto lo cortas», «esta frase la pones al principio»,
«lo que voy a grabar ahora va antes de lo del chat». Son instrucciones de montaje que luego no recordará. La skill las
cumple todas y ninguna se oye en el vídeo final.

`ordenes.py` solo encuentra candidatas por patrón. La decisión es tuya, leyendo el contexto.

## Tipos y qué hacer

| Tipo | Ejemplos | Qué se hace en la EDL |
|---|---|---|
| repetir | «repetimos», «otra vez», «repito porque no me ha gustado», «me he liado» | Se descarta la toma fallida que va justo antes de la orden (desde su inicio hasta la orden) y la orden. La toma buena es la siguiente que dice lo mismo completo |
| cortar | «corta esto», «esta frase la quitas», «esto tampoco lo voy a poner» | Fuera lo que señala (normalmente la frase anterior o la que sigue, según diga «esto que acabo de decir» o «lo siguiente») |
| mover | «esta frase ponla al principio», «ponlo antes de la anterior», «lo que voy a grabar ahora va antes de lo del chat» | El tramo señalado cambia de posición en `ranges`. «Lo que voy a grabar ahora» abarca desde el final de la orden hasta la siguiente pausa larga, el siguiente cambio de tema o la siguiente orden |
| elegir | «esta es la buena», «me gusta más esta», «quédate con la segunda» | Esa toma gana aunque otra suene más limpia. Si dice «la segunda», se cuenta entre las tomas de la misma frase |
| recurso | «aquí pon un gráfico de las estrellas», «mete un zoom», «aquí va la captura» | Entra en el plan de gráficos anclado a la palabra siguiente a la orden. Si falta el material (la captura), se pide |
| nota | «nota para la edición», «Claude, aquí...» | Se cumple si es razonable y concreta; si es ambigua, se pregunta en el plan |

## Cómo resolver a qué se refiere

1. **Hacia atrás por defecto.** «Repetimos», «corta esto», «esta frase» se refieren a lo último dicho antes de la orden.
2. **Hacia delante si lo dice.** «Lo siguiente», «lo que voy a decir», «lo que voy a grabar ahora» apuntan a lo que viene.
3. **Por contenido si lo nombra.** «Antes de lo del chat de Claude Code», «después de la parte de la carpeta»: busca en
   `frases.md` la frase que habla de eso, en cualquier bruto. Si hay varias, la toma que acaba usándose en la EDL.
4. **Varios brutos.** Una orden en el bruto 3 puede mover algo al lugar de un tramo del bruto 1. Las EDL de video-use
   aceptan varias fuentes; si la imagen es de otra grabación (pantalla), se mueve con su par sincronizado.
5. **Duda real.** Si hay dos lecturas razonables, elige la más probable, dilo en el plan («he entendido que...») y
   pregúntalo. No pares el montaje por una duda que se arregla moviendo un tramo.

## Falsos positivos

El patrón también salta con discurso normal («vamos a repetir el experimento», «corta el pelo», «pon un ejemplo»).
Si la frase forma parte de lo que se cuenta al espectador, no es una orden: se anota `"decision": "no es orden: ..."`.

## Comprobación

Al acabar el montaje, lee `corte-palabras.json` y confirma que no queda ninguna frase de orden («repetimos», «corta»,
«ponla antes»...) ni ninguna toma fallida a medias. En el plan y en `proyecto.md`, lista cada orden con lo que se hizo.

## Registro en `edit/ordenes.json`

Cada candidata tiene un campo `decision`. Ejemplos:

```json
"decision": "repetir: fuera P006 (toma fallida 55.31-60.45) y la orden; buena P007"
"decision": "mover: P031-P033 (enseño la carpeta) pasan antes de P020 (chat de Claude Code), como pidió en P030"
"decision": "no es orden: forma parte del discurso"
```
