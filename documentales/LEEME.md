# Documentales largos de Dos Caminos

Documentales de unos **9 minutos**, en **16:9**, estilo documental estadounidense: gancho de 15 s, intriga, giros y
final con el avance del próximo episodio. Temas de Dos Caminos: dos personas, la misma situación, decisiones
distintas y finales distintos (pareja, madre e hijo, familia, emigración).

Es una parte **aparte** del repositorio: no toca la app de Shorts ni GitHub Pages.
El código está copiado y adaptado de [solertemplates/done-not-perfect](https://github.com/solertemplates/done-not-perfect) (`dnp/doc`).

## REGLAS FIJAS

Estas reglas se cumplen SIEMPRE, en el documental y en los Shorts. El programa comprueba las que puede y, si
algo falla, lo dice en «Avisos» o no publica el vídeo.

### 1. Sin franjas negras
- Cada clip de Pixabay se **amplía y se recorta para llenar TODO el cuadro**: 1920x1080 en el documental y
  1080x1920 en los Shorts. **Nunca** se rellena con negro, ni hay franjas de cine.
- Antes de publicar se comprueba un fotograma por segundo: si un borde sale negro y el centro no, el vídeo **no
  pasa** («Sin franjas negras»).

### 2. Que nadie deje de verlo hasta el final
- **Una pregunta al principio** (la primera frase del gancho y `pregunta_es:`) que **no se responde hasta el
  final**.
- **Cada 15–20 s, un enganche nuevo**: una frase de intriga («pero lo peor aún no había pasado…»), un giro
  (`giro: si`), un cambio de música (`musica:`) o una frase grande (`grande: si`). Si pasan más de 20 s sin
  ninguno, sale un aviso con los segundos exactos.
- **Cambio de plano cada 2–4 s**, sin tiempos muertos (el programa parte cada frase en planos de 4 s como mucho,
  cada uno con un clip distinto).
- **El final paga lo prometido y golpea al corazón** (responde la pregunta del principio). El documental completo
  **termina siempre con == AVANCE** (el avance del próximo episodio); si no, el guion da error.

### 3. Gancho tremendo (primeros 3 s, en el documental y en cada Short)
Todo a la vez: una frase que impacta (pregunta o afirmación) y deja intriga; el plano más fuerte y emotivo con
zoom lento hacia dentro; la música entra de golpe; un golpe grave y el efecto de sonido que pida la frase
(`efecto: latido`, `golpe`, `whoosh`, `puerta`, `telefono`, `reloj`, `lluvia`).

### 4. Voz, música y subtítulos (iguales en el documental y en los Shorts)
- Voz natural: **+5 % como mucho**, pausas reales entre frases y antes de cada giro.
- Música que acompaña lo que pasa (triste, tensa, esperanzadora…), siempre suave y por debajo de la voz; solo
  cambia en los giros, entrando y saliendo poco a poco.
- Subtítulos: **una sola línea centrada, fija abajo, a la misma altura en todo el vídeo**; si la frase es
  larga, se parte en trozos sin mover la posición.
- Lo que dice la voz **se ve tal cual** («carta» → una carta o un sobre).

### 5. Shorts verticales de 60 s (de los documentales, con vídeos reales de Pixabay)
No son los Shorts de muñequitos de la app: son vídeos reales, como el documental.
- **1080x1920 (9:16), 60 s exactos.** De cada documental salen **3 Shorts** automáticamente: uno por cada
  bloque `== SHORT n | título` del guion (si faltan, sale un aviso). En `modo: prueba` se hace solo el primero.
- **Cada Short es una historia COMPLETA**: gancho tremendo en el primer segundo (frase que impacta, plano
  fuerte, golpe de música y efecto de sonido), desarrollo, giro y un final que cierra y emociona.
  **Nunca se corta a mitad de frase**: si el Short no cabe en 60 s, da error y hay que acortarlo.
- La voz del Short se **escribe para que se entienda sola**, sin haber visto el documental (por eso cada bloque
  `== SHORT` lleva sus propias frases).
- **Short suelto**: un guion con `formato: short` en la cabecera es un solo Short vertical de 60 s.
- Mismas reglas de voz, música, subtítulos fijos, efectos y clips que el documental.

### 6. Finales
- El final **siempre va hacia delante**: responde la pregunta del principio y cierra con **una frase que golpea**.
- **Nunca se vuelve a escenas anteriores** (ni el mismo lugar ni planos que recuerden a lo de antes): las últimas
  frases llevan planos nuevos que miran al futuro o al momento presente.

### 7. Guiones de los Shorts
- Los guiones de los Shorts **los escribe la autora** dentro de cada guion de documental (bloques `== SHORT n`).
  Claude no los escribe ni los cambia: solo ajusta los planos (`clip:`, `objeto:`, `pin:`) si se le pide.

### 8. Transición a la tensión (estilo documental estadounidense actual, tipo Netflix)
Cada vez que entra la música tensa (`musica: tension` o `suspense` en mitad del vídeo):
- **Sonido:** 1–2 s antes la música se va apagando y queda un silencio corto con solo un tono grave; suena un
  **«riser»** que sube; **corte seco con un golpe grave («boom»)** y entra la música tensa de golpe.
- **Imagen:** un **destello** justo en el golpe (nunca fotogramas negros) y el primer plano tenso con **zoom lento
  hacia dentro**.

### 9. Voces fijas
- Voz femenina: **es-MX-DaliaNeural** (Dalia), siempre. Narrador: el elegido en la comparación (es-MX-JorgeNeural).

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
  muy suave y **sin franjas negras** (cada clip llena todo el cuadro). Cada objeto que nombra la voz se ve **tal cual** (`objeto: red mug` → una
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

== AVANCE                          # final con el avance del próximo episodio (obligatorio en el completo)
...

== SHORT 1 | La llamada que nunca llegó   # Short vertical de 60 s: historia completa que se entiende sola
es: Durante diez años, una madre esperó una llamada que {-nunca llegó}.
efecto: latido
...
```

Un **Short suelto**: pon `formato: short` en la cabecera y escribe el guion normal (== GANCHO y frases); sale
un solo vídeo vertical de 60 s.

Si algo está mal, la publicación lo explica en «Avisos» (y en Actions sale el motivo).
