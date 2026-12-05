# AI Council · estado del proyecto

Última actualización: 21-nov-2026 · Proyecto padre en Linear: **SEB-23** (`docs/hitos.md` solo cita SEB-27 a SEB-30).

## 1. Qué es

Seis mascotas, cada una con un trabajo en una línea de producción de IA. Aprenden del usuario con minijuegos y formularios, y producen newsletters, sugerencias de búsqueda y mini-apps. Deciden en grupo (estilo AI Council), suben de nivel como en un juego y usan modelos pequeños con RAG propio por nodo. El **lobby** (web) muestra el estado de todos; si un nodo cae, su mascota aparece dormida o con glitch y un error descriptivo ("rotura de la cuarta pared").

| Mascota | Rol | Equipo | Modelo | Nombre de host |
|---|---|---|---|---|
| Lobby | recepción, estado, datos | Raspberry Pi 2 B v1.1 (32 bits, 1 GB, **sin Wi-Fi**: cable) | no ejecuta modelos | `lobby` |
| Ocelote | Constructor | Raspberry Pi 4 B Rev 1.4 (4 GB) | qwen3:1.7b (medido) | `ocelote` |
| Búho | Investigador | Galaxy A21s (Termux) *(por confirmar)* | qwen3:0.6b (sugerido) | `buho` (hoy `qwen-a21s`) |
| Erizo | Crítico | Raspberry Pi 3 B v1.2 | qwen3:0.6b (sugerido) | `erizo` |
| Panda rojo | Anfitrión | Raspberry Pi 3 B v1.2 | qwen3:0.6b (sugerido) | `panda` |
| Kakapo | Archivista | Galaxy A03s (Termux) *(por confirmar; el plan original decía A12)* | qwen3-embedding:0.6b (sugerido) | `kakapo` (hoy `qwen-a03s`) |
| Armiño | *bloqueado* hasta nivel 5 del Consejo | por definir (¿Pi Zero 2 W?) | – | `armino` |

## 2. Qué está hecho

**Hecho y probado** (58 pruebas pytest + e2e con Playwright, contra un Ollama falso):

- Backend: alta/edición/baja de mascotas, catálogo de especies, validación (nombre único, host/puerto, presupuesto de puntos de rama), **ciclo de conexión** con histéresis y eventos, saludo con prompt de personalidad, SSE.
- Front: tablero en vivo con sprites según estado (idle/think/sleep/glitch/error) y panel de alta/edición (personaje, nombre, host + puerto + modelo con "PROBAR CONEXIÓN", personalidad con vista previa del prompt, estadísticas iniciales). Horizontal y vertical (escritorio 1152×648 y móvil 390×844).
- Instalación: `deploy/setup_pi.sh`, `setup_termux.sh`, `deploy_lobby.sh`, `inventario_nodo.sh`.
- **Ciclo día/noche (parte 1):** horario del usuario (despertar/dormir, zona horaria) guardado en `settings`; fases NOCHE / AMANECER / DÍA / ATARDECER (`cycle.py`); aviso en el registro en cada cambio; `GET/PUT /api/cycle` y `cycle` en la instantánea y el SSE. En el tablero: sol o luna con la fase y la hora en la cabecera (abre los ajustes), barra de avance de la fase, tinte y estrellas de noche, y las mascotas duermen de día («DESCANSA») y quedan «DE GUARDIA» de noche. Ver especificación §2b.
- **Encomiendas nocturnas:** se encargan de día a una mascota (título + encargo); el ejecutor solo las trabaja de NOCHE, una a la vez por nodo y solo con el nodo en línea; reintenta con espera y marca fallidas al tercer intento; al AMANECER la mascota celebra su entrega. Hoja ENCOMIENDAS (botón con un paquete en la cabecera) con entregas, cola y fallidas. El registro nunca guarda el texto encargado.

**Solo prototipo** (datos simulados, en `prototype/`): CONSEJO, ROADMAP, MASCOTAS, BUSCAR. Son la especificación visual de los hitos 3–7.

## 3. H1 en curso: primer contacto con hardware

Sondeado desde el portátil de desarrollo, que está en la misma tailnet (`council.probe` y `curl` contra `http://<nodo>:11434`).

| Nodo | Tailscale | Ollama | Modelos | Resultado |
|---|---|---|---|---|
| ocelote (Pi 4, 4 GB) | 100.126.26.11 | 0.40.16 | qwen3:1.7b | sondeo 32 ms; saludo OK, **3,3 tok/s**, carga del modelo ≈35 s, primer saludo 49 s. Inventario: 3796 MB de RAM, 2 GB de swap, 48 GB libres, 38,5 °C, `throttled=0x0`; benchmark 3,2 tok/s de generación, ≈8–9 tok/s de lectura del prompt |
| qwen-a21s (Galaxy A21s) | 100.104.48.53 | 0.31.1 | qwen2.5:0.5b, qwen2.5:1.5b | saludo OK con qwen2.5:0.5b, **15,7 tok/s**, 12 s; lectura del prompt ≈30 tok/s |
| qwen-a03s (Galaxy A03s) | 100.123.66.1 | 0.31.1 | qwen2.5:0.5b | saludo OK con qwen2.5:0.5b, **15,2 tok/s**, 15 s |
| lobby, panda, erizo | 100.68.15.108 · 100.68.253.40 · 100.81.114.43 | – | – | apagados (`ETIMEDOUT`) |

**Confirmado contra Ollama real:** `/api/version` → `{"version"}`; `/api/tags` → `models[].name` (además trae `details` y `capabilities`); `/api/chat` con `think:false` devuelve `message.content` sin `<think>` y con `eval_count`/`eval_duration`. En Ocelote, `keep_alive` efectivo = 10 min y contexto por defecto = 2048 (vía `/api/ps`). Al generar sin el modelo, Ollama responde HTTP 404 `model '…' not found` → se clasifica como `MODEL_MISSING`.

**Pendiente / no verificado:**
- `/api/embed` con un modelo de embeddings real (ningún nodo lo tiene aún).
- Los celulares usan **qwen2.5** y Ollama 0.31.1, no qwen3, y aún no se les ha pasado `setup_termux.sh`. Falta confirmar qué celular es cada mascota y renombrarlos en Tailscale.
- Pi 3 (Panda, Erizo) y el lobby en la Pi 2 B: sin probar (apagados). Rendimiento de Flask/SSE en la Pi 2 B: sin medir.
- Los scripts de `deploy/` se escribieron de memoria; solo `setup_pi.sh` en Ocelote está comprobado por su resultado.
- El panel se probó solo en Chromium (Playwright). Falta Safari/Firefox y un teléfono real.
- **Encomienda real (21-nov-2026):** el ejecutor (`Runner.work`, sin pasar por la ventana nocturna) completó una encomienda en el A21s con `qwen2.5:0.5b`: 184 tokens a 12,8 tok/s, 27 s, sin cortar. El resultado fue flojo (no agrupó la compra por tipo de alimento): la calidad la limita el modelo de 0.5B. El mismo intento contra Ocelote dio `ETIMEDOUT` (el nodo dejó de responder) y la encomienda volvió a la cola con un intento contado, como se espera cuando el fallo ocurre ya en marcha.
- Encomiendas: el estado «TRABAJANDO» del tablero no aparece en la e2e (el Ollama falso responde al instante); está cubierto por pytest. Sin probar una noche entera con varios nodos reales ni el tiempo de espera de 900 s en un celular.
- Ciclo día/noche: probado con zona fija y con cambio de hora (Nueva York); la zona del lobby real (enlace `/etc/localtime` en la Pi) y el selector de hora en un teléfono real, sin probar. En el móvil vertical los botones de la cabecera se compactan (paquete y «+») para que quepa la hora.

**Distribución del código:** cada nodo clona el repo (`git clone --depth 1 … ~/ai-council`; el lobby en `/opt/council/app`) y se actualiza con `git pull --ff-only`. En los nodos no se edita nada.

## 4. Evaluaciones

### Pi (agente de programación) junto al modelo de cada nodo — no recomendado por ahora (21-nov-2026)

Se reprodujo lo que Pi 1.6.0 (`@earendil-works/pi-coding-agent`) envía a Ollama: su prompt de sistema por defecto + las 4 herramientas (read, bash, edit, write), sin ejecutar ninguna herramienta. Misma tarea ("¿cuántos `.sh` hay en `deploy/`?"), `think:false`, `num_ctx 2048`:

| Nodo · modelo | Formato del Consejo | Pi (turno 1) | Pi (turno 2, con resultado de la herramienta) |
|---|---|---|---|
| Ocelote · qwen3:1.7b | 101 tok de prompt, 22 s en total | **1215 tok de prompt, 155 s solo en leerlo**; llamada válida a `bash` | 1316 tok (caché de prefijo), 58 s; cuenta mal (incluye el `.md`) |
| A21s · qwen2.5:0.5b | 93 tok, 16 s | 1207 tok, 61 s; **no llama a ninguna herramienta** | – |

Conclusiones: Pi no acelera el modelo; añade ≈1100 tokens fijos por conversación (≈2,5 min de lectura en la Pi 4 cada vez que se pierde la caché) y deja ≈700 tokens libres de 2048 tras una sola ronda de herramienta. qwen2.5:0.5b no usa herramientas; qwen3:1.7b sí, pero razona mal el resultado. Además exige Node ≥ 22.19 y su herramienta `bash` no tiene permisos: un modelo pequeño ejecutaría órdenes sin control en el nodo. RAM de Node en la Pi: sin medir.

### Turnos sobre un contexto compartido (pizarra) — recomendado (25-nov-2026)

Idea: que las mascotas se turnen leyendo un contexto general del proyecto, incluso varias veces en el mismo nodo, para exprimir cada equipo con buena planificación. Medido en el A21s (`qwen2.5:0.5b`, contexto común de 909 tokens, dos roles seguidos):

| Orden del prompt | 1.er turno (Búho) | 2.º turno (Erizo), mismo nodo |
|---|---|---|
| contexto común primero, rol después | 30,2 s de lectura | **1,2 s** (Ollama reutiliza el prefijo en caché) |
| personalidad primero (orden actual) | 30,4 s | 31,0 s (no reutiliza nada) |

Capacidad por noche de 8 h con turnos de 900 tokens de contexto + 400 de respuesta, a partir de las velocidades medidas: **Ocelote** ≈125 turnos en frío y ≈220 con el contexto en caché *(est.: la mejora de la caché solo se midió en el A21s)*; **A21s** ≈470 en frío y ≈890 en caché. Conclusión: de noche sobra capacidad para varias pasadas (borrador → crítica → revisión); el límite es la calidad de los modelos, no el tiempo.

Reglas que se derivan para el ejecutor (pendientes de implementar):
- Poner la pizarra del proyecto **al principio** y la personalidad/rol y la tarea **después**, para que el prefijo sea idéntico entre turnos.
- Encadenar en el mismo nodo los turnos que comparten pizarra, sin intercalar otras peticiones: con `OLLAMA_NUM_PARALLEL=1` cualquier otra conversación (p. ej. un saludo) vacía la caché, y también se vacía al expirar `keep_alive` (10 min).
- La caché no se comparte entre nodos: cada nodo paga una vez la lectura de la pizarra. Conviene que el nodo que lee más rápido (los celulares leen ≈30 tok/s; la Pi 4, ≈8–9) resuma la pizarra para los lentos.

### Modelos MoE (mezcla de expertos) en los nodos — prometedor solo en Ocelote, sin medir (25-nov-2026)

Un MoE solo activa una parte de sus parámetros por token, así que genera más rápido que un modelo denso del mismo tamaño total, pero **necesita todo el modelo en RAM**, y en nuestros nodos el límite es la RAM. Lo que hay en la biblioteca de Ollama (consultada el 25-nov-2026):

| Modelo | Descarga | ¿Cabe? |
|---|---|---|
| `granite3.1-moe:1b` / `:3b` | 1,4 GB / 2,0 GB | sí en Ocelote (4 GB) y probablemente en los celulares; no en las Pi 3 (1 GB) |
| `qwen3:30b` (30B, 3B activos) | 19 GB | no |
| `lfm2:24b` (24B, 2B activos) | 14 GB | no |
| `granite4` 7b-a1b-h | sin tamaño publicado | dudoso en 4 GB |

Sin verificar: los parámetros activos de `granite3.1-moe` (la página no los da), su calidad en español y si sigue bien las instrucciones de encomienda. Un MoE no reduce el coste fijo del prompt de Pi (sigue ocupando ~1200 de 2048 tokens), así que no cambia esa evaluación.

### Inkling 2 Mini (Thinking Machines, 20-nov-2026) — no cabe en ningún nodo (25-nov-2026)

Según su anuncio y su ficha de Ollama: transformer «en bucle» (12 de sus 24 capas se ejecutan tres veces por token) con MoE de 128 expertos por capa; 26,4B parámetros en total y 5,4B activos por token; contexto de 1M; Apache 2.0. Las etiquetas de Ollama pesan **18–20 GB** y piden un Mac de 32 GB o más; Linux/ARM y Android no se mencionan (hay GGUF de Unsloth para llama.cpp). No hay variantes más pequeñas. El español no se menciona.

- **En los nodos (máx. 3,8 GB de RAM en Ocelote):** no se puede cargar. Ollama rechaza un modelo que no cabe en memoria. Con llama.cpp y lectura desde disco (`mmap`) sería teóricamente posible, pero cada token leería unos 3 GB de pesos activos desde la SD (≈50 MB/s): del orden de un minuto por token *(est.)*, y no consta que su arquitectura funcione en ARM. No lo recomiendo ni con 12 h de noche.
- **Fuera de los nodos:** el portátil de desarrollo tiene 31 GiB de RAM (25 ocupados en el momento de medir). Podría ejecutarlo de noche como un nodo grande, quizá el del Armiño (pregunta abierta 5), si se deja encendido y no es un equipo de trabajo con restricciones. Sin probar.

### Varios modelos por nodo, cargados según la tarea — recomendado (25-nov-2026)

Ollama guarda varios modelos en disco y carga el que se pide; con `OLLAMA_MAX_LOADED_MODELS=1` (lo que configuran los scripts) cambiar de modelo descarga el anterior. Medido en Ocelote: cargar `qwen3:1.7b` tarda **≈35 s** desde la SD la primera vez y **4,2 s** si sigue en la caché del sistema. Con una noche de 8–12 h, una docena de cambios cuesta minutos: el tiempo deja de ser el límite y lo son la RAM (un modelo a la vez; en las Pi 3, solo de ≤0,6B) y el disco (Ocelote tiene 48 GB libres; el resto, sin medir).

Consecuencias:
- ~~Con tiempo de sobra, Ocelote puede usar `qwen3:4b` de noche para la calidad.~~ Medido el 2-dic-2026: 1,2–1,4 tok/s y 2,9 GB, y razona aunque se le pida que no (ver «Ollama frente a llama.cpp»). El candidato para Ocelote es LFM3-1.7B.
- El ejecutor debería **agrupar los turnos por nodo, modelo y pizarra**: cada cambio de modelo vacía la caché de prefijo (ver «Turnos sobre un contexto compartido»).
- Patrón posible: borrador con el modelo pequeño, crítica y revisión con el grande, todo en la misma noche y en el mismo nodo.

Sin medir: el cambio de modelo en los celulares. La prueba se cortó porque Android desconectó el A21s a mitad (Termux/Tailscale en segundo plano, ver `deploy/README_instalacion.md` §3).

### Modelos pequeños recientes (≤ 4B) — LFM3-1.7B, medido en Ocelote: el mejor candidato (2-dic-2026)

Verificado en fichas oficiales (Liquid AI, Ollama) salvo donde se indica. Lo que importa aquí es RAM, velocidad en CPU ARM, español y seguir instrucciones/herramientas:

| Modelo | Tamaño a 4 bits | Español | Notas | Encaje |
|---|---|---|---|---|
| **LFM3-1.7B** (Liquid AI, 27-oct-2026) | ≈1 GB | sí | denso híbrido: 13 capas de convolución corta + 11 de atención (5 de ventana deslizante); 256K de contexto; herramientas nativas; Liquid dice que decodifica 1,8–2,8× más rápido que el siguiente modelo (medido por ellos, llama.cpp Q4_0); razonamiento activado por defecto y desactivarlo «puede ser inconsistente»; requiere llama.cpp b11960 o posterior; licencia LFM Open v1.0 (gratis por debajo de 10 M$ de ingresos, según fuentes secundarias) | **Ocelote y celulares**; no en Pi 3 |
| Qwen3.5 0.8b / 2b / 4b | 1,2–1,3 / 2,7–3,1 / 3,3–4,0 GB en Ollama | 201 idiomas (no nombra el español) | incluyen visión, por eso pesan más que Qwen3 | 0.8b quizá en celulares; peor relación tamaño/beneficio que lo actual |
| Gemma 4 E2B | 4,6–7,5 GB en Ollama (5,1B con embeddings) | no lo dice | ≈2,5 tok/s en Pi 4 con llama.cpp según un blog: más lento que qwen3:1.7b (3,2 medido) | no aporta |
| LFM2.5-350M / -230M, granite4:350m (708 MB) | < 0,7 GB | sin verificar | | **alternativas para las Pi 3 (1 GB)**, frente a qwen3:0.6b (523 MB) |

El razonamiento activado por defecto (LFM3, Qwen3.5) gasta el contexto de 2048 tokens aunque el tiempo sobre: hay que comprobar que se puede apagar.

Medido en Ocelote el 2-dic-2026 (detalle en «Ollama frente a llama.cpp»): **LFM3-1.7B** Q4_K_M ocupa 1234 MB y genera a 3,0–3,2 tok/s, frente a 1696 MB y 2,5–3,0 tok/s de qwen3:1.7b. Con `enable_thinking: false` **no razonó** y contestó en español natural. Misma petición de prueba (lista de la compra para tres cenas, agrupada por tipo de alimento):
- qwen3:1.7b: listas sin sentido («pasta de dente», «ensalada de brócoli»).
- LFM3-1.7B: cantidades razonables y bien redactadas, pero agrupó por plato y no por tipo de alimento, y cambió la tortilla de patatas por «tortillas de maíz».

Es una sola respuesta, no una evaluación de calidad; antes de cambiar el modelo de Ocelote hay que probarlo con encomiendas reales.

### Ollama frente a llama.cpp en los nodos — recomendado migrar, medido en Ocelote (2-dic-2026)

Medido en Ocelote (Pi 4, 4 hilos, llama.cpp `02227e8`, Ollama 0.40.16) con `deploy/bench_motor.py`: mismo GGUF de qwen3:1.7b en los dos motores, prompt de ≈490 tokens, `num_ctx 2048`, temperatura 0. Sin fallos en ningún paso; la Pi pasó de 41,8 °C a 68,6 °C en 1 h 18 min sin frenarse (`throttled=0x0`).

| Motor · modelo | Lectura (tok/s) | Generación (tok/s) | Prompt en frío → con caché | RAM |
|---|---|---|---|---|
| Ollama · qwen3:1.7b | 8,8 | 2,65 | 55,8 s → 1,9 s | ≈1,7 GB (memoria disponible: 3557 → 1883 MB) |
| llama-server · qwen3:1.7b | 8,2 | 2,53 (llama-bench: 2,97) | 60,0 s → 2,0 s | 1696 MB |
| llama-server · qwen3:1.7b, caché KV q8_0 | 7,9 | 2,75 | – | 1567 MB (−129 MB) |
| llama-server · **LFM3-1.7B** Q4_K_M | 8,4 | **3,04** (llama-bench: 3,21) | – | **1234 MB** |
| llama-server · qwen3:4b | 3,3 | 1,19 (llama-bench: 1,43) | – | 2885 MB |
| + borrador qwen3:0.6b (1.7b / 4b) | – | 2,53 / 1,19 | – | 1743 / 2908 MB |

**Guardar y restaurar la caché** (`--slot-save-path`, `POST /slots/0?action=save|restore`): 620 tokens de pizarra → archivo de 67 MB, guardado en 142 ms y restaurado en 81 ms, **después de reiniciar el servidor**; la siguiente petición solo leyó 13 tokens nuevos (2,0 s en vez de 60 s). Esto no existe en Ollama, donde la caché se pierde al cambiar de modelo, al atender otra petición o a los 10 min.

Conclusiones:
- **Velocidad: empate.** Con el mismo modelo, lectura y generación son iguales dentro del ruido (Ollama lleva llama.cpp dentro). La caché de prefijo también funciona igual en los dos (≈2 s en caché frente a ≈56–60 s en frío).
- **La razón para migrar es guardar la caché en disco:** cada mascota puede retomar la pizarra en ≈2 s aunque entre medias se haya cargado otro modelo o se haya reiniciado el nodo. Con turnos de varios modelos por noche, eso evita ≈1 min de lectura por turno en la Pi 4. Coste en disco: ≈110 KB por token de qwen3:1.7b, ≈220 MB una pizarra de 2048 *(est.)*.
- **LFM3-1.7B solo funciona con llama.cpp** (en Ollama, sin verificar) y es mejor que qwen3:1.7b en todo lo medido: −27 % de RAM, +20 % de generación y una respuesta de prueba más coherente (ver «Modelos pequeños recientes»).
- **La caché KV en q8_0** ahorra 129 MB con 2048 de contexto sin perder velocidad apreciable: poco en Ocelote, mucho en las Pi 3 de 1 GB.
- **qwen3:4b no compensa en la Pi 4:** genera a 1,2–1,4 tok/s y en la prueba de chat pensó los 300 tokens aunque se le pidió que no (`enable_thinking: false`) y devolvió el texto vacío. Probablemente la etiqueta `qwen3:4b` de Ollama apunta ya a la versión *Thinking-2507*, que siempre razona *(sin verificar)*. Si se quiere un modelo grande, habría que probar la variante *Instruct-2507*.
- **La decodificación especulativa no sirve tal como se probó:** el servidor cargó el borrador (lo dice su registro), pero los contadores `spec_decode_*` quedaron a 0 (no propuso ningún token) y la generación no mejoró. Causa sin averiguar; con 4 núcleos que comparten borrador y modelo principal, tampoco se espera mucho. Descartada por ahora.
- El tiempo de carga no es comparable: Ollama tardó 63 s leyendo de la SD y llama.cpp 3 s porque el mismo archivo ya estaba en la caché del sistema.

Coste de la migración: `probe.py` habla la API de Ollama (`/api/version`, `/api/tags`, `/api/chat`); `llama-server` expone `/health`, `/v1/models`, `/completion` y chat compatible con OpenAI (`chat_template_kwargs` para apagar el razonamiento). Hace falta un adaptador por mascota (`backend: ollama | llamacpp`) para que convivan durante la migración, y reescribir `deploy/` (compilar llama.cpp en cada Pi, ≈30–40 min en la Pi 4 *(est.)*; en Termux, sin probar) y bajar los GGUF a mano. El lobby (Pi 2 B) no cambia.

Sin medir: llama.cpp en los celulares y en las Pi 3, el modo router (`--models-dir`) y la calidad de LFM3 en encomiendas reales (solo hay una respuesta de prueba).
Script: `deploy/bench_motor.py` (fases `preparar` y `medir`). La RAM de Ollama de esta tabla sale de la memoria disponible: el script contaba solo el proceso llamado `ollama` (dio 41 MB) y ya está corregido para sumar todos los procesos de Ollama y la memoria usada; la corrección no se ha ejecutado en hardware.

### Cuantizaciones (más o menos bits por peso) — pendiente de medir en Ocelote (4-dic-2026)

Todo lo medido hasta ahora iba a 4 bits (Q4_K_M), y la caché KV, en q8_0. En la Pi 4 la generación está limitada por la memoria que se lee por token, así que la velocidad es, a grandes rasgos, inversamente proporcional al tamaño del archivo (Q4_K_M de 1,06 GB → 2,5–3 tok/s, ≈3 GB/s efectivos). De ahí salen dos estrategias según el nodo:
- **Ocelote (4 GB, con tiempo de sobra):** puede compensar **subir** de bits. LFM3 en Q8_0 pesa 1,76 GB y generaría a ≈1,8 tok/s *(est.)*, unos 4 min por respuesta de 400 tokens. En modelos de 1–2B la pérdida de calidad de 4 frente a 8 bits suele notarse más que en modelos grandes *(est.)*.
- **Pi 3 (1 GB):** hay que **bajar**. El qwen3:0.6b de Ollama pesa 523 MB; el Q4_K_M de Unsloth, 378 MB, y el Q3_K_M, 331 MB. Por qué el de Ollama es más grande: sin verificar. Por debajo de 3 bits un modelo tan pequeño suele volverse incoherente *(est.)*.

Disponible en Hugging Face (consultado el 4-dic-2026): LFM3-1.7B en Q4_K_M, Q5_K_M, Q6_K, Q8_0, BF16, NVFP4 (para tarjetas Nvidia, no sirve aquí) y **QAD-Q4_0**. Por el nombre, este último parece entrenado para conservar la calidad a 4 bits; no está comprobado en su ficha. Unsloth publica qwen3 1.7b y 0.6b de IQ1_S a Q8_0.

Fase añadida a `deploy/bench_motor.py`, `preparar-cuant` y `medir-cuant`: 11 variantes de LFM3-1.7B, qwen3:1.7b y qwen3:0.6b. Las del GGUF de Ollama y el LFM3 Q4_K_M se reutilizan.
- Descarga ≈8,5 GB y comprueba antes el espacio libre.
- Mide cada variante con `llama-bench` (lectura y generación), su RAM y cinco peticiones de calidad sin razonamiento y a temperatura 0. Tres tienen comprobación automática: tres viñetas exactas, JSON `{"need": ...}` válido y una cuenta (5,4 €). Las otras dos se leen a ojo.
- Duración ≈3 h *(est.)*.

Probado en el portátil con un `llama-server` y un Ollama falsos (flujo completo, fallos por archivo ausente, comprobaciones automáticas) y con la API real de Hugging Face (elige el archivo correcto de cada cuantización). Sin ejecutar en la Pi. La velocidad de las variantes de 0.6b en Ocelote no representa a las Pi 3; la calidad sí.

## 5. Decisiones ya tomadas

- **Encomiendas nocturnas:** las tareas se programan y se ejecutan de noche (según el horario del usuario); de día se planifica. Las capacidades de los nodos irán como acciones JSON acotadas que reparte el lobby, no como un agente en cada nodo.

- Un solo servicio Flask en el lobby sirve API + SSE + web estática; SQLite en WAL; sin npm ni bundler.
- Estado de la mascota derivado del sondeo: `glitch` = sin señal, `error` = contesta pero falla. Detalle en `docs/protocolo_conexion.md`.
- Personalidad = 5 rasgos (curiosidad, cautela, locuacidad, orden, humor; 0–100) + una "voz" libre de ≤280 caracteres → prompt de sistema de unos 600 caracteres (`persona.py`).
- Al alta: nivel 1, XP 0, 3 puntos que el usuario reparte entre las 3 ramas (máx. 3 por rama al inicio, 5 en total); los no gastados quedan como `points`.
- Armiño bloqueado (`COUNCIL_UNLOCK_ALL=1` lo desbloquea para desarrollo).
- Tablero: habitaciones del "Borrador A"; cuidado individual/ramas del "C"; planificación del "B"; roadmap nuevo; buscador nuevo (ver `docs/especificacion_lobby_v1.md`).

## 6. Preguntas abiertas

1. **Buscador:** ¿SearXNG propio en la Pi 4 o API de pago (Brave, Tavily)? Bloquea el hito 7.
2. ¿Las búsquedas van en español, inglés o ambos? (los modelos pequeños suelen ir mejor en inglés, *est.*)
3. ¿Quién reasigna una tarea cuando su dueño cae? (hoy: espera.)
4. ¿Cuántos puntos de rama por nivel y por minijuego?
5. Función y equipo del Armiño.
6. ¿El lobby tiene pantalla (kiosco) o solo se abre desde otros equipos? Cambia el hito 8.
7. ~~Contexto/keep-alive de Ollama.~~ Confirmado en Ocelote (2048 y 10 min); falta en los demás nodos.
8. ¿Qué celular es Búho y cuál Kakapo, y qwen3 o qwen2.5 en los celulares?
9. ~~Ciclo día/noche: duración de amanecer/atardecer y horario de fin de semana.~~ Decidido (21-nov-2026): 30 min y un solo horario para toda la semana.

## 7. Entorno de desarrollo

`make dev` levanta el lobby en `http://localhost:8080` y tres Ollama falsos: **11501** (todo bien, modelos `qwen3:0.6b`, `qwen3:1.7b`, `qwen3-embedding:0.6b`), **11502** (sondeo bien, pero el saludo falla con OOM) y **11503** (sin modelos → `MODEL_MISSING`). En el panel, usa host `127.0.0.1` y esos puertos. Un puerto sin servidor (p. ej. 11599) da `ECONNREFUSED` (glitch).

Con hardware real: `deploy/README_instalacion.md`. En el panel, el host es la IP de Tailscale (`100.x.y.z`) o el nombre MagicDNS (`ocelote`), puerto 11434.
