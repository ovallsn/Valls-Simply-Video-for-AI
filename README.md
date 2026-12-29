# Valls Simplify Video AI

Aplicación de escritorio en 18 idiomas para Windows de 64 bits. Convierte el vídeo en un storyboard, imágenes individuales y un paquete de contexto para otra IA. El análisis local funciona sin conexión ni programas que instalar por separado.

## Instalación en Windows 10 y 11 de 64 bits

En **Releases**, descarga `VallsSimplifyVideoAI-0.29.0-Setup-x64.exe` y ejecútalo. El instalador es por usuario y está sin firma digital. Abre Valls Simplify Video AI desde el menú Inicio. Incluye Python, Qt, FFmpeg, OCR, Whisper Base, el descargador y el motor visual. El análisis local funciona sin conexión. Para importar una URL sí hace falta Internet.

En **Ajustes → Descargar modelo visual** puedes activar el resumen automático. La aplicación pide confirmación antes de descargar 3,33 GB de Hugging Face, verifica los dos archivos y los guarda en `%LOCALAPPDATA%\VallsSimplifyVideoAI\visual`. La descarga solo solicita los pesos. Los vídeos se procesan localmente. Los modelos quedan disponibles para próximas versiones.

## Interfaz

La barra superior permite cambiar entre **Preparar**, **Revisión** y **Ajustes**. En ventanas estrechas muestra iconos con ayuda al pasar el cursor. La zona de importación muestra una captura real después del análisis. En ventanas estrechas, al importar un vídeo local la vista se desplaza al objetivo. Para usar el objetivo actual, pulsa **Analizar vídeo**. Al pegar un enlace válido empieza la descarga, así que elige antes el objetivo si tienes **Autoanalizar** activado. En Ajustes puedes cambiar el intervalo con el deslizador o el campo numérico. Con Intervalo fijo, elige un número de capturas entre 1 y 10.000 para distribuirlas por el vídeo o vuelve a Por intervalo. La cantidad se limita a los fotogramas disponibles. El lado máximo de las imágenes se puede ajustar entre 480 y 7680 px, sin ampliar el original. El tamaño en disco es una estimación. La escala muestra las muestras previstas en los primeros diez segundos.

En **Revisión → ZIP para IA**, selecciona una imagen y pulsa **Quitar del ZIP** o Supr. Debe quedar al menos una. Para recuperar imágenes o añadir varias, abre **Elegir capturas…** y usa Ctrl o Mayús para seleccionar. También puedes fijar un instante en la regla y pulsar **Añadir al ZIP**. La primera edición crea el paquete si aún no existe, incluso con **Guardar al final** desactivado. Las siguientes actualizan el mismo ZIP, las imágenes y el brief mientras dure el análisis y mantengas el destino. La barra inferior indica el número de imágenes y el tamaño real al terminar.

En **Exportación detallada**, la columna derecha muestra el método, el intervalo, las capturas previstas, la resolución, los idiomas y una estimación del espacio para las imágenes. Sin vídeo, el cálculo por intervalo usa 60 segundos. En **Ajustes**, pasa el cursor por los iconos de información o pulsa uno para consultar un ejemplo en el idioma seleccionado.

## Idioma

El selector superior derecho cambia la interfaz y las instrucciones del paquete compacto sin reiniciar. La preferencia se guarda en Windows. El idioma del audio se puede elegir por separado en Ajustes o detectar automáticamente. El OCR detecta por defecto el idioma predominante a partir de hasta ocho capturas distribuidas por el vídeo. Si no hay suficiente texto fiable, usa español, inglés y francés juntos. En Ajustes puedes elegir cualquiera de los 22 modelos de texto incluidos. La transcripción dispone de 99 idiomas y detección automática. El selector superior también determina el idioma del resumen, las instrucciones, las fichas y el storyboard, tanto en la carpeta como en el ZIP. Se conservan el texto original del vídeo, las notas y los nombres de archivos. Las traducciones adicionales son automáticas y pueden requerir revisión.

## Abrir en este equipo

Abre **Iniciar.cmd** en este workspace para usar la edición portable. Si compilas el instalador, puedes ejecutar **VallsSimplifyVideoAI-0.29.0-Setup-x64.exe** en `.release\` para instalar la aplicación en Windows. El instalador agrega un acceso al menú Inicio y una entrada para desinstalarla desde Configuración. La instalación es por usuario. Los resultados de análisis quedan en la carpeta que elijas.

La edición portable vive en `dist\current\VallsSimplifyVideoAI\`. Para moverla, copia la carpeta completa. Cierra la aplicación antes de compilar. El script comprueba la nueva edición y sustituye automáticamente la anterior en la misma ruta. Si se añaden archivos a la distribución, la actualización se detiene. Guarda los modelos adicionales en `.vendor/visual/` y las exportaciones fuera de `dist/`. El instalador y la edición portable llevan Python, Qt, los motores y los datos que usa la aplicación. El instalador se genera sin firma.

Arrastra un vídeo a la ventana o pulsa **Seleccionar archivo**. Elige el modo desde **Ajustes** y la carpeta de salida desde **Preparar**. Tras analizar, la aplicación cambia automáticamente a **Revisión**. Mueve el cursor sobre la regla de tiempo para ver fotogramas reales. Haz clic o arrastra para fijar el instante. Con la regla enfocada, ← y → avanzan de uno en uno. **Añadir al ZIP** marca la imagen en ámbar y la incorpora al paquete. Las capturas manuales pueden superar las 20 automáticas. Para editar el paquete directamente, utiliza la pestaña **ZIP para IA**.

La primera previsualización de un tramo puede tardar mientras se decodifica. Los vídeos de hasta 1800 fotogramas se preparan en segundo plano. Los más largos conservan hasta cinco bloques de 36 imágenes. **Lista de capturas** ofrece la vista tabular. El selector **Escena** filtra la tabla por número. **Añadir por tiempo…** busca el fotograma real más próximo al segundo indicado. Haz doble clic en una fila o pulsa **Abrir imagen** para verla ampliada en la propia aplicación, con opción de tamaño real.

Cuando pegas un enlace HTTPS de TikTok, YouTube (incluidos Shorts) o Instagram (Reels o publicaciones de vídeo), la descarga comienza automáticamente. También puedes escribirlo y pulsar **Importar** o Intro. La aplicación identifica la plataforma y guarda un archivo MP4 en una subcarpeta `TikTok`, `YouTube` o `Instagram` de la carpeta de salida. Si el origen usa otro contenedor, lo convierte localmente a MP4. La descarga utiliza Internet y los motores suministrados con la aplicación. Elige el objetivo antes de pegar el enlace: con **Autoanalizar** y **Guardar al final** activados, la app descarga el MP4, lo analiza y crea la carpeta de referencia para IA. Si prefieres elegir el objetivo después de descargar, desactiva **Autoanalizar**. Los enlaces a perfiles, listas de reproducción completas y emisiones en directo no se descargan. Las publicaciones privadas o con restricciones de acceso pueden devolver un error de la plataforma.

La salida inicial es **Carpeta para ChatGPT y Codex**, con **Autoanalizar** y **Guardar al final** activados. Carga el vídeo y selecciona **Explicar cómo funciona**, **Reproducir el funcionamiento** o **Construir una web de referencia**. La app rellena la instrucción, inicia el análisis y guarda `00_BRIEF.md` junto con hasta 20 JPG numerados en los modos de muestreo y `PAQUETE_PARA_IA.zip`. Puedes seleccionar de nuevo la opción que ya aparece si ese es el objetivo que quieres usar. Si quieres modificar la instrucción primero, desactiva **Autoanalizar**, edita el texto y pulsa **Analizar vídeo**.

El brief incluye tu objetivo, los tiempos, notas y fragmentos de OCR. Si activas **Transcribir el audio** para explicar o reproducir un funcionamiento, el audio reconocido se añade con sus tiempos al propio brief. La misma carpeta incluye los archivos `transcript.txt` y `transcript.srt` cuando hay transcripción. El ZIP contiene todos estos archivos y puedes compartirlo como un único archivo. Si tu IA no puede abrir ZIP, extrae el contenido y adjunta el brief y los JPG; también puedes pasar la carpeta a Codex.

Si quieres revisar la selección antes de guardarla, desactiva **Guardar al final** y, después del análisis, pulsa **Guardar carpeta**. Puedes excluir capturas, añadirlas por tiempo o anotar su descripción desde el visor. Cada salida se guarda en una carpeta nueva. En **Rápido** y **Diseño web**, la opción **Omitir pantallas de carga vacías** descarta capturas casi uniformes. Puedes recuperar un instante con **Añadir por tiempo…**.

Selecciona **Exportación detallada** para generar el storyboard, informes, fichas, subtítulos o ZIP del flujo completo. Si cambias a ese formato después de un análisis compacto y quieres obtener audio o resolución completa, vuelve a analizar con las opciones correspondientes activadas.

## Ejecutar desde el código

Desde PowerShell, dentro de `VideoStoryboardStudio`, con [uv](https://docs.astral.sh/uv/getting-started/installation/) disponible:

```powershell
uv venv --python 3.14
uv pip install -r requirements.txt
.\.venv\Scripts\python.exe .\packaging\build.py --prepare-only
.\.venv\Scripts\python.exe .\run.py
```

El comando explícito de preparación es para desarrollar o crear un paquete nuevo. Descarga los binarios, los datos de OCR y un modelo Whisper Base multilingüe de 148 MB, verifica los SHA-256 fijados en `packaging/runtime-lock.json` y guarda los recursos en `.vendor\`. La edición instalada y la portable se ejecutan con sus propias copias locales. También puedes pasar una ruta de vídeo local entre comillas a `run.py`.

## Modos de extracción

| Modo | Qué guarda |
| --- | --- |
| **Rápido** | Inicio y centro de cada escena, final opcional y muestras adicionales en tomas largas. Si los puntos coinciden en un solo fotograma, se guarda una imagen. Las muestras adicionales casi idénticas a imágenes recientes de la misma escena se omiten. |
| **Diseño web** | Capturas periódicas y después de cada corte detectado. Omite imágenes casi idénticas y conserva hasta 1920 px en el lado largo. El recorte superior es opcional y sirve para quitar la barra del navegador. El informe guía la revisión de la composición y de los cambios de estado que se ven. |
| **Intervalo fijo** | El primer fotograma real disponible al alcanzar cada intervalo programado entre 0,5 y 5 s. Se omiten ticks que saltarían al mismo fotograma o caen después del último. La cifra previa es orientativa. |
| **Todos los fotogramas** | Un JPEG por fotograma decodificado, con advertencia previa y estimación aproximada de espacio. El ZIP de ambos formatos incluye todas las imágenes por defecto. Puedes excluir imágenes en Revisión o cambiar las opciones de la exportación detallada. El storyboard muestra inicios, centros y muestras espaciadas. Puedes añadir una imagen concreta al storyboard con **Añadir por tiempo…**. |

Todos los modos detectan cortes. Los tiempos se obtienen del PTS del fotograma con una resolución de microsegundos en el índice. El storyboard y las etiquetas de la interfaz los muestran al milisegundo. Se evita forzar una frecuencia constante. Las imágenes conservan la orientación que aplica FFmpeg y la proporción de presentación de la zona seleccionada. El JPEG optimizado usa un máximo de 1280 px en el lado largo en los demás modos. La opción de resolución completa añade JPEG sin ese límite en `frames_full/`, con corrección de proporción de píxel si procede.

## OCR y audio locales

- **OCR.** El motor integrado Tesseract usa un modelo elegido automáticamente según el texto visible. En Ajustes puedes fijar un idioma o combinar español, inglés y francés. Los rótulos cortos, los vídeos multilingües y la escritura decorativa pueden dificultar la detección. En Todos los fotogramas, analiza el storyboard y una muestra periódica. Puedes leer otra imagen desde Revisión con **Reconocer texto (OCR)**. El campo ocr_checked indica si se intentó leer esa imagen. Usa la copia de mayor resolución cuando está disponible. El panel **Texto visible** permite copiar el resultado o marcar las líneas sobre la captura. `analysis.json` incluye el texto, las cajas normalizadas y la confianza estimada del motor. Comprueba el texto pequeño, decorativo o parcialmente visible sobre el fotograma.
- **Transcripción.** El motor incluido whisper.cpp usa el modelo multilingüe Base y procesa la primera pista de audio. Por defecto detecta el idioma. Puedes fijarlo en cualquiera de los 99 idiomas del selector. La aplicación elimina el WAV de trabajo al terminar o cancelar.
- **Resumen visual.** El resumen reúne datos medidos y texto extraído. Las descripciones semánticas quedan para la IA que reciba el storyboard.

OCR y transcripción vienen activados. Puedes desmarcarlos y se respetará tu elección en el siguiente inicio. Si el vídeo carece de audio o una etapa opcional falla, puedes exportar el resto del análisis. El análisis de archivos locales no requiere descargas.

## Archivos generados

```text
nombre-del-video_analysis_<fecha>_<id>/
  summary.md
  prompt_for_ai.md
  analysis.json
  manifest.csv
  storyboard/storyboard_001.jpg
  fichas/001_scene_0001_start_00-00-00.000_f0000001.jpg
  frames/scene_0001_start_00-00-00.000_f0000001.jpg
  frames_full/                  según selección
  transcript/transcript.txt    si hay resultado local
  transcript/transcript.srt
  package.zip                   opcional
```

Cada ficha JPG incluye la captura y, debajo, su tiempo, el OCR, la descripción visual que revisaste y el segmento de audio transcrito activo en ese instante, cuando estén disponibles. La propia imagen es la referencia visual. El programa no genera descripciones semánticas por su cuenta. El ZIP permite excluir la transcripción del paquete, incluidas las fichas, así como los JPEG originales a resolución completa u optimizados. La carpeta local mantiene los subtítulos y los informes completos. Para compartirlo, adjunta `prompt_for_ai.md` y las imágenes o las páginas del storyboard. Si la IA admite archivos ZIP, puedes pasarle directamente `package.zip`. La tabla del prompt y del resumen relaciona cada frase con una captura y conserva los tiempos originales de la voz. La imagen asociada puede ser anterior o posterior a la frase. En paquetes de más de 120 imágenes, los documentos destacan una selección. El índice `manifest.csv` conserva la relación completa de imágenes y tiempos. En el formato compacto, `00_BRIEF.md` contiene la petición y la tabla, y los nombres de las imágenes incluyen el tiempo.

## Privacidad y límites

- El procesamiento se ejecuta con trabajadores locales. La aplicación usa sus copias privadas de FFmpeg y whisper.cpp como procesos de Windows y llama a Tesseract como biblioteca. La aplicación no usa APIs remotas, telemetría, ni servicios web. FFmpeg solo recibe rutas de archivo y se limita a protocolos locales y contenedores de vídeo compatibles. Evita usar una carpeta sincronizada si quieres impedir que otra aplicación suba los resultados.
- La detección se basa en cambios visuales bruscos, con filtro para cortes separados por al menos 0,25 s. Puede omitir fundidos o detectar falsos cortes. El OCR y el audio pueden contener errores.
- Se decodifica el vídeo para detectar escenas y se realiza otra pasada para extraer las imágenes. Las imágenes se escriben a disco por separado. El cálculo de espacio es orientativo y hay que reservar capacidad adicional para el borrador y la exportación.
- Los borradores temporales viven en la carpeta de salida y se limpian al cancelar o cerrar normalmente. Si Windows interrumpe el programa, pueden quedar carpetas propias con prefijo `.valls-borrador-` o `.valls-export-`.
- Los vídeos largos, las resoluciones altas o la transcripción local pueden requerir más tiempo y disco. El ajuste **Todos los fotogramas** conserva las imágenes que entrega el decodificador. Los archivos dañados o con marcas incoherentes generan un error.

## Verificar y compilar en Windows

```powershell
uv pip install "pyinstaller==6.22.3"
.\.venv\Scripts\python.exe .\packaging\build.py
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

Para crear un instalador independiente de la edición portátil, usa [NSIS 3.12](https://sourceforge.net/projects/nsis/files/NSIS%203/3.12/) y ejecuta `.\.venv\Scripts\python.exe .\packaging\build.py --nsis "C:\ruta\a\makensis.exe"`. NSIS solo se usa al compilar. Las pruebas generan vídeos, texto e imágenes y sintetizan una muestra con la voz local de Windows.

## Resumen automático con Qwen3-VL-4B

Activa **Ajustes → Resumen automático** antes de analizar. En Revisión puedes leerlo en el inspector de texto. El modelo agrupa hasta tres capturas consecutivas por tramo sin cruzar cortes. Con intervalo fijo, añade una captura de las escenas breves que queden entre muestras, salvo si has fijado un número exacto. Al seleccionar el ZIP se reserva una imagen por escena cuando el límite lo permite. La selección automática del ZIP determina qué imágenes se analizan, salvo en Todos los fotogramas, que utiliza el storyboard. El resumen general combina los tramos, el OCR y la transcripción disponibles. El modelo puede confundir rótulos o interpretar mal acciones. Sus resultados se identifican como interpretaciones automáticas.

El análisis visual carga Qwen una vez para describir los tramos y reinicia el contexto entre ellos. El resumen general se genera después con las descripciones, el OCR y la transcripción disponibles. Si el motor no devuelve todas las respuestas, se reintenta por tramo.

El resumen se incluye en el brief y en el informe detallado. Los tramos que pierden alguna imagen se excluyen del informe y, si falta un tramo o se excluye el audio utilizado, se omite el resumen general. El motor visual utiliza automáticamente una GPU dedicada compatible con Vulkan si detecta al menos 4400 MiB libres. Si no está disponible o falla la carga, continúa en CPU. El OCR usa DirectML en NVIDIA para inglés con ocho fotogramas o más. La detección del idioma y los demás idiomas usan Tesseract en CPU. Whisper usa CUDA si está disponible. Ambos vuelven a CPU si falla el motor acelerado.

Para compilar con OCR acelerado, instala `requirements-gpu.txt` en el entorno de compilación antes de ejecutar el script. El script prepara los modelos ONNX de RapidOCR PP-OCRv4. Para CUDA, extrae el paquete Windows x64 CUDA 12.4 de [whisper.cpp b5907](https://github.com/ggml-org/whisper.cpp/releases/tag/b5907) en `.vendor/runtime/whisper/cuda/` junto a la carpeta bin. La edición portátil del proyecto usa esa copia compartida. Fuera del workspace, coloca el motor en `runtime/whisper/cuda/` junto al ejecutable de la aplicación. La compilación omite CUDA para evitar duplicar 1,3 GB por versión.

 El tiempo varía según la cantidad de imágenes y la memoria disponible. La aplicación no descarga pesos durante el análisis.

Para configurar manualmente el modelo en el workspace, los archivos locales son `visual/qwen/Qwen3-VL-4B-Instruct-Q4_K_M.gguf` y `visual/qwen/mmproj-F16.gguf`, de [Qwen3-VL-4B-Instruct-GGUF](https://huggingface.co/unsloth/Qwen3-VL-4B-Instruct-GGUF), con `llama-mtmd-cli.exe`, `llama-completion.exe` y las DLL del motor junto a la carpeta qwen. En el workspace se usa `.vendor/visual/`. Para acelerar los modelos visuales, coloca los ejecutables y las DLL del paquete [llama.cpp b13793 para Windows Vulkan x64](https://github.com/ggml-org/llama.cpp/releases/tag/b13793) en la subcarpeta `visual/vulkan/`. Conserva los ejecutables de CPU en `visual/` como alternativa. Se necesitan unos 3,33 GB adicionales.

## Selección, cifras y modelo visual

El ZIP compacto compara zonas de las capturas disponibles. En Ajustes puedes elegir un límite de 1 a 100 imágenes, con 20 por defecto. El límite se aplica a la selección automática. En vídeos verticales distingue los cambios de la parte superior del movimiento de la parte inferior. El modo **Todos los fotogramas** y las selecciones manuales mantienen su cobertura.

El OCR vuelve a leer zonas con números pequeños. En los modos de muestreo utiliza temporalmente la resolución original si supera el tamaño de exportación. La marca `[?]` indica discrepancias entre cifras de capturas próximas o sugerencias del modelo visual que requieren revisión. Los recortes parciales pueden perder dígitos.

**Descripciones de un modelo visual local** se ofrece en Ajustes si se detecta SmolVLM2. Está desactivado por defecto. Puedes elegir de 1 a 20 imágenes (4 de forma predeterminada), la zona de la imagen y la instrucción para el modelo. La instrucción predeterminada está en inglés. En Revisión puedes pedir una descripción de otra captura, corregirla o descartarla. Solo se exporta la descripción que confirmes. Puede interpretar mal objetos, cifras y textos. Revisa las sugerencias contra la imagen antes de utilizarlas. La aplicación no descarga modelos. Para la versión portátil, coloca los archivos del modelo y el motor en `visual/` junto al ejecutable. En el workspace se usa `.vendor/visual/`. Para acelerar los modelos visuales, coloca los ejecutables y las DLL del paquete [llama.cpp b13793 para Windows Vulkan x64](https://github.com/ggml-org/llama.cpp/releases/tag/b13793) en la subcarpeta `visual/vulkan/`. Conserva los ejecutables de CPU en `visual/` como alternativa.

El prototipo utiliza [llama.cpp b13793](https://github.com/ggml-org/llama.cpp/releases/tag/b13793) y [SmolVLM2-500M-Video-Instruct Q8_0](https://huggingface.co/ggml-org/SmolVLM2-500M-Video-Instruct-GGUF), con sus archivos GGUF de modelo y proyector. Para el motor se necesita `llama-mtmd-cli.exe` y las DLL del paquete CPU x64. Los archivos opcionales se mantienen fuera del instalador y del repositorio.

## Preparar el repositorio de GitHub

El repositorio contiene el código y los archivos de compilación. Sube el código de `studio/`, los recursos de `assets/`, los archivos de `packaging/`, las pruebas y las instrucciones. `.gitignore` excluye el entorno, los motores descargados, los modelos, la compilación y los resultados de prueba. Mantén tus vídeos y análisis fuera del repositorio.

Para preparar una publicación, crea una etiqueta `v0.29.0` y adjunta el instalador, `SHA256SUMS.txt` y `FFmpeg-fuentes.zip` desde `.release/`. Usa `RELEASE.md` como descripción. Revisa antes los [avisos de terceros](packaging/THIRD-PARTY.md) y las fuentes de las dependencias incluidas. El instalador se genera en una carpeta temporal sin cambiar la edición portátil activa. La compilación genera `.release/FFmpeg-fuentes.zip` con la fuente exacta de FFmpeg y su receta. Los [avisos de terceros](packaging/THIRD-PARTY.md) identifican las versiones y el material adicional que debes verificar antes de redistribuir el instalador. El proveedor puede retirar sus compilaciones automáticas antiguas. Conserva el archivo exacto de FFmpeg en el caché de compilación o fija una compilación vigente y verifica la licencia y el nuevo SHA-256 al actualizar.

El flujo de revisión se inspira en el patrón [lista y detalle de Windows](https://learn.microsoft.com/en-us/windows/apps/develop/ui/controls/list-details) y en el [monitor de clips de Kdenlive](https://docs.kdenlive.org/en/user_interface/monitors/clip_monitor.html). Se adaptaron el visor persistente y la selección inmediata desde la tabla. Los controles, el diseño y el código se implementaron para este proyecto.
