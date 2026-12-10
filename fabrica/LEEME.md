# Fábrica diaria de Shorts de muñequitos

Los Shorts de muñequitos de Dos Caminos se hacen **solos**, todos los días a las **7:00 (hora de España)**,
con el workflow **«Fábrica diaria de Shorts»** (`.github/workflows/fabrica.yml`). No cambia la app ni los documentales.

## Cómo se usa

1. Sube los guiones a **`fabrica/guiones/`**, **un archivo `.txt` por guion** (el mismo formato de la app, ver `MAESTRO.md`),
   con una línea más: **`VOZ_TEXTO:`** = lo que dice la voz, en tercera persona, de **27–28 s** leído a velocidad natural.
   Se hacen por orden de nombre (mejor empezar el nombre con la fecha: `2026-12-11_titulo.txt`).
2. Cada mañana la fábrica coge los **siguientes 3 guiones sin usar** (o menos si no quedan). Si no queda ninguno,
   **no falla**: avisa «No quedan guiones sin usar».
3. Cuando termina, los vídeos están en **Releases** → «Shorts del dd/mm/aaaa» (etiqueta `fabrica-AAAA-MM-DD`):
   - `titulo.mp4` — vídeo vertical 1080x1920, 30 s, 30 fps constantes, con voz, música y subtítulos.
   - `titulo_portada.jpg` — la portada (el mismo dibujo que el fotograma 0).
   - `titulo_textos.txt` — para **Facebook** y **YouTube**: título, descripción, hashtags, pregunta y primeros comentarios.
4. Los guiones hechos se mueven solos a **`fabrica/guiones/usados/`** (para rehacer uno, vuelve a ponerlo en `fabrica/guiones/`).
5. A mano: Actions → «Fábrica diaria de Shorts» → **Run workflow** (se puede elegir cuántos, un guion concreto y si se marca como usado).

## Qué hace con cada guion

1. **Voz (Edge TTS)**: narrador **es-MX-JorgeNeural**; lo que dice **una mujer entre comillas** (si antes sale «ella», «mamá»,
   «abuela», «hija»…) va con **es-MX-DaliaNeural**. Velocidad **natural (+0 %), nunca acelerada**. Si a velocidad natural
   no cabe en 30 s, ese guion **no se hace** y se avisa («acorta el VOZ_TEXTO»); los demás siguen.
2. Con los segundos de cada palabra escribe la línea **`VOZ:`** del guion: así la **app** cambia las escenas y los gestos
   cuando la voz los nombra y dibuja los **subtítulos fijos abajo** (palabra a palabra, la que suena en ámbar).
3. **La app dibuja el vídeo** (`fabrica/pagina.html` + `fabrica/dibujar.js`, Chromium sin pantalla): el mismo código de `js/`,
   fotograma a fotograma (el 0 es la portada), y ffmpeg lo guarda en H.264 a 30 fps constantes. Sin fotogramas negros.
4. **Mezcla**: la voz delante; la **música suave de la app** (y sus efectos) debajo, y baja sola cuando habla la voz.
5. **Comprueba** antes de publicar: 30 s, 900 fotogramas a 30/1, 1080x1920, sin fotogramas negros, con sonido y la voz entera.

## Archivos

| Archivo | Para qué |
|---|---|
| `fabrica/guiones/*.txt` | Guiones sin usar (uno por archivo, con `VOZ_TEXTO:`) |
| `fabrica/guiones/usados/` | Guiones ya hechos |
| `fabrica/fabrica.py` | Voz, línea VOZ, mezcla, comprobación y textos |
| `fabrica/dibujar.js` | Abre la app en Chromium sin pantalla y saca los fotogramas |
| `fabrica/pagina.html` | Página mínima que usa el código de la app (`js/`) para dibujar |

Prueba sin internet (tonos en vez de voz): `python3 fabrica/fabrica.py --salida /tmp/sal --voz-falsa`
