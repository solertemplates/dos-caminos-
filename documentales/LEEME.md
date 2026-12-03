# Documentales largos de Dos Caminos

Documentales de unos **9 minutos**, en **16:9**, estilo documental estadounidense: gancho de 15 s, intriga, giros y
final con el avance del próximo episodio. Temas de Dos Caminos: dos personas, la misma situación, decisiones
distintas y finales distintos (pareja, madre e hijo, familia, emigración).

Es una parte **aparte** del repositorio: no toca la app de Shorts ni GitHub Pages.
El código está copiado y adaptado de [solertemplates/done-not-perfect](https://github.com/solertemplates/done-not-perfect) (`dnp/doc`).

## Hacer un documental desde el iPhone

1. En github.com (Safari), entra en el repositorio → carpeta `documentales/episodios/`.
2. Abre un guion y pulsa el lápiz (Editar), o crea uno nuevo (**Add file → Create new file**), por ejemplo
   `documentales/episodios/02_mi_historia.txt`. Guarda con **Commit changes**.
3. Ya está: el workflow **Documentales largos** se lanza solo. Tarda unos 10 minutos la prueba de 60 s y
   alrededor de una hora el documental entero.
4. El vídeo aparece en **Releases** (en la página principal del repositorio, a la derecha, o en
   `https://github.com/solertemplates/dos-caminos-/releases`). Toca el `.mp4` para verlo; para guardarlo,
   mantén el dedo sobre el enlace → **Descargar archivo**, y desde Archivos → compartir → **Guardar vídeo**.
   Junto al vídeo están la miniatura (`_miniatura.png`), el texto para YouTube (`_textos.txt`, con los
   capítulos, la pregunta y los créditos de la música) y las muestras de las voces.

`modo: prueba` hace solo los primeros 60 s; cuando te guste, cambia a `modo: completo` y guarda.

También se puede lanzar a mano: **Actions → Documentales largos → Run workflow**.

## Cómo se hace

- **Imagen:** vídeos reales de Pixabay (secret `PIXABAY_API_KEY`), etalonados igual en todo el vídeo, viñeta
  muy suave y franjas finas de cine. Cada objeto que nombra la voz se ve **tal cual** (`objeto: red mug` → una
  taza roja). Si no hay clip exacto, un plano neutro del lugar, nunca otro objeto. Con `pin:` se fija un clip.
  Los personajes se reconocen por lo que hacen y por su objeto, nunca por su cara, su género ni su físico
  (se descartan los clips con caras de cerca).
- **Aspecto propio, distinto de done-not-perfect:**
  - **Clips prohibidos:** solo los 57 clips que done-not-perfect usó de verdad (`clips_prohibidos.txt`; el
    workflow la actualiza sola y se pueden añadir ids a mano). Un clip parecido sí se puede usar: sale distinto
    porque se toma otro momento del vídeo, con otro recorte, otro encuadre y otro color.
  - **Ningún clip se repite** dentro del mismo vídeo (se comprueba antes de montarlo).
  - **Búsquedas concretas:** además de `clip:`, se busca con las palabras de la frase de la voz traducidas
    («madre», «aeropuerto», «cocina», «carta»… → mother, airport, kitchen, letter) y se prefieren los clips
    que enseñan más cosas de las que dice la voz.
  - **Filtro de color de Dos Caminos:** cálido y emotivo (luz de tarde en casa): contraste suave, negros
    color café, medios dorados, altas luces color crema y un toque de sepia; el mismo en todo el vídeo.
- **Voz:** Edge TTS. Un narrador principal y una voz femenina (`voz: mujer`) para los personajes y los
  momentos clave. En español el narrador se elige comparando **es-US-AlonsoNeural** y **es-MX-JorgeNeural** con
  el mismo texto. **Velocidad natural**: nunca se acelera más de un **+5 %**, con pausas reales entre frases
  (0,65 s) y un silencio más largo antes de cada giro (1,2 s). Voz femenina: se graban muestras de
  **es-MX-DaliaNeural, es-US-PalomaNeural y es-ES-ElviraNeural** (`voz_mujer_*.mp3`, junto al vídeo) para
  elegir; la elegida se fija en el guion con `voz_mujer: ...` (si no, Dalia).
- **Música:** Kevin MacLeod (incompetech.com, CC BY 4.0). Solo se genera el texto de créditos (en `_textos.txt`).
  Acompaña lo que pasa: cada sección y cada giro pueden pedir un ambiente (`musica: triste` en el dolor o la
  despedida, `tension` en el suspense, `esperanza` cuando algo sale bien…). **Solo cambia en los giros** (y al
  empezar un capítulo), entrando y saliendo poco a poco, con casi un segundo de respiro. Siempre suave y por
  debajo de la voz.
- **Subtítulos:** **una sola línea centrada, fija abajo y a la misma altura en todo el vídeo**; si la frase es
  larga se parte en trozos (34 letras como mucho) sin mover la posición. Palabra a palabra: `{+verde}` logros y
  hábitos buenos, `{-rojo}` deudas y hábitos malos, `{!amarillo}` riesgos; el resto en blanco.
- **Gancho tremendo (primeros 3 s):** todo a la vez: la primera frase es una pregunta o una afirmación que impacta
  y deja intriga; el plano más fuerte y emotivo con **zoom lento hacia dentro**; la música entra **de golpe**;
  un **golpe grave** y el efecto que pida la frase (`efecto: latido`, `golpe`, `whoosh`, `puerta`, `telefono`,
  `reloj`, `lluvia`).
- **Efectos de sonido:** de Wikimedia Commons, solo dominio público, CC0 o CC BY (sus créditos van solos a la
  descripción). En los giros, un «whoosh» suave (u otro con `efecto:`). Si Commons no responde, el efecto lo
  crea el programa y se avisa.
- **Títulos de capítulo:** letra fina y minimalista (Montserrat Light, estilo Netflix), nunca Arial.
- **Comprobaciones:** 1920x1080, 30 fps constantes, H.264 High, AAC 48 kHz, ningún fotograma negro, nunca en
  silencio, duración (60 s exactos la prueba, 8–10 min el completo), menos de 95 MB.

## Formato del guion

```
id: doc01
modo: prueba                       # prueba (60 s) o completo (~9 min)
idiomas: es                        # es, o «es, en» para hacerlo también en inglés
titulo_es: La llamada del domingo
miniatura_es: UNA LLAMADA. DOS VIDAS.
pregunta_es: ¿Qué decía la carta?
siguiente_es: La carta             # título del próximo episodio (para el avance)

== GANCHO
musica: suspense

es: Uno llamó a su madre {+cada domingo}.
objeto: phone                      # el objeto que nombra la voz, en inglés y tal cual
clip: phone call | hand holding phone
quien: a                           # a, b, ambos o nadie
lugar: casa                        # casa, cocina, ciudad, oficina, tienda o aeropuerto

== CAPITULO 1 | LA DESPEDIDA | AÑO 1
musica: emotivo                    # suspense, intriga, emotivo, tension, esperanza o epico

es: "Llamadme cada domingo."
voz: mujer                         # narrador (por defecto) o mujer
clip: airport waiting area
giro: si                           # aquí hay un giro: cambia la música
grande: si                         # además, el texto grande en pantalla

== AVANCE                          # final con el avance del próximo episodio
...
```

Si algo está mal, la publicación lo explica en «Avisos» (y en Actions sale el motivo).
