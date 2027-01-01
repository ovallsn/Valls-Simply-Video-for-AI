"""Spanish is the source language. Keep user input and extracted evidence verbatim."""
import re
import json
from functools import lru_cache
from pathlib import Path

from .language_options import LANGUAGES
from .runtime import install_dir

# Spanish | English | French
_CATALOG = """
Resumen automático|Automatic summary|Résumé automatique
Resume los cambios visibles y relaciona cada tramo con sus imágenes.|Summarize what changes on screen and link each section to its frames.|Résumez les changements à l’écran et associez chaque passage à ses images.
Sugiere una descripción para cada imagen. Puedes editarla antes de exportar.|Suggest a caption for each image. Edit it before exporting.|Proposez une légende pour chaque image. Vous pouvez la modifier avant l’export.
Cambiar vídeo|Change video|Changer de vidéo
1 captura|1 frame|1 image
Mueve el cursor para ver el vídeo. Haz clic para fijar el instante.|Hover to preview. Click to hold a frame.|Survolez pour prévisualiser. Cliquez pour figer l’image.
Buscar actualizaciones|Check for updates|Rechercher des mises à jour
Buscando actualizaciones…|Checking for updates…|Recherche de mises à jour…
Actualizar|Update|Mettre à jour
Tiempo restante|Time remaining|Temps restant
Verificando el paquete…|Verifying the package…|Vérification du paquet…
Reiniciando la aplicación…|Restarting the app…|Redémarrage de l’application…
La aplicación se reiniciará tras verificar la descarga.|The app will restart after verifying the download.|L’application redémarrera après vérification du téléchargement.
Actualización disponible|Update available|Mise à jour disponible
Versión {} disponible|Version {} is available|La version {} est disponible
Actualizar ahora|Update now|Mettre à jour
Más tarde|Later|Plus tard
Descarga de GitHub de {} MB. La aplicación se reiniciará al terminar.|Download {} MB from GitHub. The app will restart when the update is complete.|Téléchargement de {} Mo depuis GitHub. L’application redémarrera ensuite.
Actualizar a {}|Update to {}|Passer à la version {}
Ya tienes la última versión.|You have the latest version.|Vous avez la dernière version.
No se pudo consultar GitHub. Inténtalo más tarde.|Could not reach GitHub. Try again later.|GitHub est inaccessible. Réessayez plus tard.
Guarda el análisis antes de actualizar.|Save your analysis before updating.|Enregistrez votre analyse avant la mise à jour.
Descargando actualización…|Downloading update…|Téléchargement de la mise à jour…
¿Descargar la versión {} ({} MB) de GitHub? La aplicación se reiniciará tras verificarla.|Download version {} ({} MB) from GitHub? The app will restart after verification.|Télécharger la version {} ({} Mo) depuis GitHub ? L’application redémarrera après vérification.
Descargar modelo visual · 3,33 GB|Download visual model · 3.33 GB|Télécharger le modèle visuel · 3,33 Go
Se descargarán 3,33 GB de Hugging Face. El análisis se hará en este equipo sin subir vídeos. ¿Continuar?|Download 3.33 GB from Hugging Face? Analysis runs on this computer without uploading videos.|Télécharger 3,33 Go depuis Hugging Face ? L’analyse se fait sur cet ordinateur sans envoyer de vidéos.
Descargando modelo visual…|Downloading visual model…|Téléchargement du modèle visuel…
Modelo visual listo.|Visual model ready.|Modèle visuel prêt.
Interpretación automática. Comprueba los detalles en las imágenes.|Automatic interpretation. Check details against the images.|Interprétation automatique. Vérifiez les détails sur les images.
Automático|Automatic|Automatique
Lado máximo|Longest side|Côté maximal
Máximo en el ZIP para IA|AI ZIP limit|Limite du ZIP pour IA
Número de capturas|Frame count|Nombre d’images
Por intervalo|By interval|Par intervalle
Imagen completa|Full image|Image entière
Parte superior|Upper section|Partie supérieure
Zona de la imagen|Image area|Zone de l’image
Describe los objetos y su posición.|Describe the objects and their positions.|Décris les objets et leur position.
Instrucción para el modelo|Model prompt|Consigne du modèle
Revisa las sugerencias antes de incluirlas en el ZIP.|Review suggestions before adding them to the ZIP.|Vérifie les suggestions avant de les inclure dans le ZIP.
Describir imagen|Describe image|Décrire l’image
Revisar sugerencia…|Review suggestion…|Vérifier la suggestion…
Sin descripción fiable.|No reliable description.|Aucune description fiable.
Elige el objetivo antes de pegar el enlace. La descarga empieza al pegarlo.|Choose a task first. Paste a link to start the download.|Choisissez d’abord l’objectif. Le téléchargement démarre dès que vous collez le lien.
La descarga empieza al pegar el enlace.|Paste a link to start the download.|Collez le lien pour lancer le téléchargement.
Elige qué quieres que haga la IA con el vídeo. Puedes editar el texto.|Choose what you want the AI to do with the video. You can edit the text.|Choisissez ce que l’IA doit faire avec la vidéo. Vous pouvez modifier le texte.
Selecciona un objetivo para empezar. Para usar el actual, pulsa Analizar vídeo.|Choose a task to start, or click Analyze video.|Choisissez un objectif ou cliquez sur Analyser la vidéo pour utiliser l’objectif actuel.
Al terminar, abre el resultado y comparte el ZIP con tu IA.|Share the ZIP from the output folder.|À la fin, ouvrez le résultat et partagez le ZIP avec votre IA.
En Revisión, pulsa Exportar… para guardar el resultado.|In Review, click Export… to save the result.|Dans Révision, cliquez sur Exporter… pour enregistrer le résultat.
En Revisión, pulsa Guardar carpeta para crear el ZIP.|Choose the frames in Review, then save the ZIP.|Dans Révision, cliquez sur Enregistrer le dossier pour créer le ZIP.
Pulsa Analizar vídeo para empezar.|Click Analyze video to start.|Cliquez sur Analyser la vidéo pour commencer.
Idioma|Language|Langue
Contenido de la carpeta|Folder contents|Contenu du dossier
Resumen|Summary|Résumé
Índice|Index|Index
Detectar idioma del texto|Detect text language|Détecter la langue du texte
Detectando idioma del texto…|Detecting text language…|Détection de la langue du texte…
Preparar|Prepare|Préparer
Ajustes|Settings|Réglages
Revisión|Review|Révision
Nuevo análisis|New analysis|Nouvelle analyse
Importa una referencia y define lo que quieres que tu IA haga con ella.|Import a video and tell your AI what to do with it.|Importez une vidéo et indiquez à votre IA ce que vous souhaitez obtenir.
Importar vídeo|Import video|Importer une vidéo
Desde un archivo local o un enlace de vídeo.|From a local file or a video link.|Depuis un fichier local ou un lien vidéo.
Preparar entrega|Export options|Options d’export
Personaliza el objetivo y el formato de salida.|Choose the goal and output format.|Définissez l’objectif et le format de sortie.
Ajustes de análisis|Analysis settings|Réglages de l’analyse
Controla la calidad de las capturas y el procesamiento local.|Adjust frame quality and local processing.|Réglez la qualité des captures et le traitement local.
Capturas|Frames|Captures
Define cómo se seleccionan y guardan los fotogramas.|Choose how frames are selected and saved.|Choisissez comment sélectionner et enregistrer les images.
Texto y audio|Text and audio|Texte et audio
El texto visible y la voz se procesan en este equipo.|Text and speech are processed on this computer.|Le texte et la voix sont traités sur cet ordinateur.
Arrastra tu vídeo|Drop your video here|Déposez votre vidéo ici
MP4, MOV, MKV, WebM y otros formatos|MP4, MOV, MKV, WebM and other formats|MP4, MOV, MKV, WebM et autres formats
Seleccionar archivo|Choose file|Choisir un fichier
Importar desde una URL|Import from a URL|Importer depuis une URL
Pega el enlace de un vídeo…|Paste a video link…|Collez un lien vidéo…
Importar|Import|Importer
Enlace de TikTok, YouTube, Instagram o Facebook|TikTok, YouTube, Instagram or Facebook link|Lien TikTok, YouTube, Instagram ou Facebook
Pega un enlace de TikTok, YouTube, Instagram o Facebook para guardar el MP4 y preparar la referencia.|Paste a TikTok, YouTube, Instagram or Facebook link to download the MP4 and prepare your reference.|Collez un lien TikTok, YouTube, Instagram ou Facebook pour télécharger le MP4 et préparer votre dossier.
TikTok, YouTube, Instagram y Facebook · Descarga MP4|TikTok, YouTube, Instagram and Facebook · MP4 download|TikTok, YouTube, Instagram et Facebook · Téléchargement MP4
Editar ajustes|Sampling settings|Réglages de capture
Método de extracción|Extraction method|Méthode d’extraction
Modo de extracción|Extraction mode|Mode d’extraction
Rápido|Quick|Rapide
Diseño web|Web design|Design web
Intervalo fijo|Fixed interval|Intervalle fixe
Todos los fotogramas|All frames|Toutes les images
Todos los fotogramas · avanzado|All frames · advanced|Toutes les images · avancé
Intervalo|Interval|Intervalle
Intervalo fijo en segundos|Fixed interval in seconds|Intervalle fixe en secondes
Intervalo en tomas largas|Interval for long shots|Intervalle des plans longs
Recorte superior|Crop from top|Recadrage supérieur
Recorte superior para ocultar la barra del navegador|Crop out the browser bar|Masquer la barre du navigateur
Recorta la parte superior de la captura, por ejemplo para quitar las pestañas y la barra de direcciones.|Crop the top of the frame to remove browser tabs and the address bar.|Rognez le haut de l’image pour masquer les onglets et la barre d’adresse.
Incluir el final de cada escena|Include the end of each scene|Inclure la fin de chaque scène
Omitir pantallas de carga vacías|Skip blank loading screens|Ignorer les écrans de chargement vides
Guardar también a resolución completa|Also save at full resolution|Enregistrer aussi en pleine résolution
Reconocimiento de contenido|Content recognition|Reconnaissance du contenu
Reconocimiento de texto|Text recognition|Reconnaissance du texte
OCR en español e inglés|Spanish and English OCR|OCR en espagnol et en anglais
Transcribir el audio|Transcribe audio|Transcrire l’audio
Idioma del audio|Audio language|Langue de l’audio
Idioma de la transcripción|Transcription language|Langue de transcription
Detectar idioma del audio|Detect audio language|Détecter la langue de l’audio
Audio en español|Spanish audio|Audio en espagnol
Audio en inglés|English audio|Audio en anglais
Audio en francés|French audio|Audio en français
Formato de salida|Output format|Format de sortie
Carpeta para ChatGPT y Codex|Folder for ChatGPT and Codex|Dossier pour ChatGPT et Codex
Exportación detallada|Detailed export|Export détaillé
Objetivo de la IA|What should the AI do?|Objectif de l’IA
Objetivo del brief|Brief objective|Objectif du brief
Explicar cómo funciona|Explain the steps|Expliquer les étapes
Reproducir el funcionamiento|Recreate the workflow|Reproduire le fonctionnement
Construir una web de referencia|Build a reference website|Créer un site de référence
Qué quieres conseguir con este vídeo|What you want to achieve with this video|Votre objectif pour cette vidéo
Edita el objetivo si lo necesitas|You can edit this prompt.|Modifiez la demande avant l’analyse.
Guardar en|Save to|Enregistrer dans
Carpeta de salida seleccionada|Selected output folder|Dossier de sortie sélectionné
Cambiar|Change|Changer
Autoanalizar|Auto-analyze|Analyse auto
Guardar al final|Save when done|Enregistrer à la fin
Con un enlace, analiza el MP4 en cuanto se descarga usando el objetivo actual. Con un archivo local, elige el objetivo para empezar. Desactívalo para hacerlo manualmente.|Analyze downloaded videos with the current goal. For local files, choose a goal to start. Turn off for manual analysis.|Analysez les vidéos téléchargées avec l’objectif actuel. Pour un fichier local, choisissez un objectif. Désactivez pour lancer l’analyse manuellement.
Crea automáticamente la carpeta y el ZIP al terminar el análisis.|Create the folder and ZIP automatically after analysis.|Créer automatiquement le dossier et le ZIP après l’analyse.
Revisión de capturas|Frame review|Révision des captures
Vídeo de referencia|Reference video|Vidéo de référence
Sin fotogramas|No frames|Aucune image
Texto visible|Visible text|Texte visible
Copiar|Copy|Copier
Texto reconocido del fotograma seleccionado|Recognized text in the selected frame|Texte reconnu dans l’image sélectionnée
Selecciona una captura para revisar el OCR.|Select a frame to review the OCR.|Choisissez une capture pour examiner le texte.
Marcar texto en la imagen|Highlight text in the image|Surligner le texte dans l’image
Incluir en la exportación|Include in export|Inclure dans l’export
Añadir descripción…|Add description…|Ajouter une description…
Editar descripción…|Edit description…|Modifier la description…
Fotogramas por escena y marca de tiempo|Frames by scene and timestamp|Images par scène et horodatage
Línea de tiempo de capturas|Frame timeline|Chronologie des captures
Línea de tiempo|Timeline|Chronologie
Lista de capturas|Frame list|Liste des captures
Selecciona un fotograma para verlo en el visor.|Select a frame to preview it.|Sélectionnez une image pour la visualiser.
Filtrar por número de escena, cero muestra todas|Filter by scene number, zero shows all|Filtrer par scène, zéro affiche toutes les scènes
Todas|All|Toutes
Escena|Scene|Scène
Tiempo|Time|Temps
Muestra|Sample|Échantillon
Texto|Text|Texte
Excluida|Excluded|Exclue
Inicio|Start|Début
Centro|Middle|Milieu
Final|End|Fin
Fotograma|Frame|Image
Añadido|Added|Ajoutée
Pantalla|Screen|Écran
Quitar del ZIP|Remove from ZIP|Retirer du ZIP
Elegir capturas…|Choose frames…|Choisir des images…
ZIP actualizado|ZIP updated|ZIP mis à jour
Actualizando ZIP…|Updating ZIP…|Mise à jour du ZIP…
Tamaño estimado|Estimated size|Taille estimée
Resolución completa|Full resolution|Pleine résolution
Añadir al ZIP|Add to ZIP|Ajouter au ZIP
Añadir por tiempo…|Add by time…|Ajouter par temps…
Ampliar imagen|Enlarge image|Agrandir l’image
Imagen|Image|Image
Progreso de la tarea|Task progress|Progression
Listo para seleccionar un vídeo.|Ready to select a video.|Sélectionnez une vidéo pour commencer.
Abrir resultado|Open result|Ouvrir le résultat
Analizar vídeo|Analyze video|Analyser la vidéo
Cancelar|Cancel|Annuler
Exportar|Export|Exporter
Exportar…|Export…|Exporter…
Guardar carpeta|Save ZIP|Enregistrer le ZIP
Cerrar|Close|Fermer
Visor de fotogramas|Frame viewer|Visionneuse
Ver a tamaño real|Actual size|Taille réelle
No se pudo abrir el fotograma|Could not open frame|Impossible d’ouvrir l’image
Exportar análisis|Export analysis|Exporter l’analyse
Las fichas reúnen la imagen y su contexto. Elige qué incluir en el paquete para compartir.|Cards combine images with context. Choose what to share.|Les fiches réunissent les images et leur contexte. Choisissez les éléments à partager.
Crear fichas JPG con captura, tiempo y texto|Create JPG cards with image, time and text|Créer des fiches JPG avec image, horodatage et texte
Incluir audio transcrito en las fichas y el ZIP|Include transcript in cards and ZIP|Inclure la transcription dans les fiches et le ZIP
Crear package.zip con resumen, índices y storyboard|Create package.zip with summary, indexes and storyboard|Créer package.zip avec résumé, index et storyboard
Fotogramas individuales optimizados|Optimized individual frames|Images individuelles optimisées
Fotogramas individuales a resolución completa|Full-resolution individual frames|Images individuelles en pleine résolution
Muestreo en tomas largas|Long-shot sampling|Échantillonnage des plans longs
Inicio y centro de cada escena. Las tomas largas añaden muestras espaciadas.|Start and middle of each scene, with extra samples for long shots.|Début et milieu de chaque scène, avec des captures supplémentaires pour les plans longs.
Intervalo entre muestras|Sample interval|Intervalle entre captures
Un fotograma real por intervalo.|One original frame per interval.|Une image originale par intervalle.
Muestras periódicas y tras los cortes. Usa el recorte para quitar la barra del navegador.|Samples at intervals and after cuts. Crop to hide the browser bar.|Captures régulières et après chaque coupe. Recadrez pour masquer la barre du navigateur.
Muestreo del storyboard|Storyboard sampling|Échantillonnage du storyboard
Puede ocupar mucho espacio. El storyboard usa una selección.|May take up a lot of space. The storyboard uses a subset.|Peut occuper beaucoup d’espace. Le storyboard utilise une sélection.
Selecciona una carpeta de salida|Choose an output folder|Choisissez un dossier de sortie
Selecciona un vídeo|Choose a video|Choisissez une vidéo
Vídeos|Videos|Vidéos
Todos los archivos|All files|Tous les fichiers
Con audio|With audio|Avec audio
Sin audio|No audio|Sans audio
FPS desconocido|Unknown FPS|IPS inconnues
Una imagen por fotograma|One image per frame|Une image par trame
No se encontró texto legible en esta captura.|No readable text in this frame.|Aucun texte lisible dans cette capture.
El OCR estaba desactivado en este análisis.|OCR was disabled for this analysis.|L’OCR était désactivé pour cette analyse.
Descripción de la captura|Frame description|Description de la capture
Texto de la captura copiado.|Frame text copied.|Texte de la capture copié.
Añadir un fotograma al storyboard|Add a frame to the storyboard|Ajouter une image au storyboard
Tiempo en segundos desde el inicio del vídeo|Seconds from the start of the video|Secondes depuis le début de la vidéo
Procesando vídeo…|Processing video…|Traitement de la vidéo…
Vídeo preparado|Video ready|Vidéo prête
Consulta el progreso de la tarea en la barra inferior.|Track progress in the bottom bar.|Suivez la progression dans la barre inférieure.
Selecciona el objetivo o pulsa Analizar vídeo.|Choose a task or click Analyze video.|Choisissez un objectif ou cliquez sur Analyser la vidéo.
De vídeo a contexto.|From video to context.|De la vidéo au contexte.
Vídeo|Video|Vidéo
ZIP para IA|AI ZIP|ZIP pour IA
Abrir archivo|Open file|Ouvrir un fichier
Pegar enlace|Paste link|Coller le lien
"""

_CATALOG += r"""
Importa un vídeo para convertirlo en capturas, texto\ny una referencia lista para tu IA.|Import a video to create frames, text and an AI reference.|Importez une vidéo pour créer des captures, du texte et un dossier pour votre IA.
Faltan archivos de vídeo. Reinstala la aplicación.|Video tools missing. Reinstall the app.|Outils vidéo manquants. Réinstallez l’application.
Faltan datos de OCR en la instalación.|OCR data missing.|Données OCR manquantes.
Faltan archivos de transcripción en la instalación.|Transcription files missing.|Fichiers de transcription manquants.
El vídeo no tiene audio.|This video has no audio.|Cette vidéo ne contient pas d’audio.
El vídeo no tiene audio|No audio track|Aucune piste audio
Desactivada|Disabled|Désactivée
Desactivado|Disabled|Désactivé
Completado|Complete|Terminé
Completada|Complete|Terminée
Completada sin segmentos de voz|Complete, no speech detected|Terminée, aucune voix détectée
Incluye las opciones de imágenes, storyboard y audio.|Includes image, storyboard and audio options.|Inclut les options d’images, de storyboard et d’audio.
Guarda el brief, hasta {} capturas numeradas y un ZIP para compartir.|Save the brief, up to {} numbered frames and a ZIP to share.|Enregistre le brief, jusqu’à {} captures numérotées et un ZIP à partager.
Unas {} imágenes.|About {} images.|Environ {} images.
Unas {} imágenes · {} orientativos. El storyboard usa una selección.|About {} images · estimated size {}. The storyboard uses a subset.|Environ {} images · taille estimée {}. Le storyboard utilise une sélection.
{} imágenes aproximadamente|About {} images|Environ {} images
Este modo guardará {}. Puede tardar y ocupar mucho espacio. ¿Continuar?|This mode will save {}. It may take time and use substantial space. Continue?|Ce mode enregistrera {}. Cela peut prendre du temps et beaucoup d’espace. Continuer ?
{} capturas|{} frames|{} captures
{} vacías omitidas|{} blank frames skipped|{} captures vides ignorées
Preparando la descarga de {}…|Preparing download from {}…|Préparation du téléchargement depuis {}…
MP4 guardado. Preparando la referencia para IA…|MP4 saved. Preparing the AI reference…|MP4 enregistré. Préparation du dossier pour l’IA…
MP4 guardado y listo para analizar.|MP4 saved and ready for analysis.|MP4 enregistré et prêt à analyser.
Elige el objetivo para iniciar el análisis.|Choose a goal to start analysis.|Choisissez un objectif pour lancer l’analyse.
Vídeo listo para analizar.|Video ready for analysis.|Vidéo prête à analyser.
Leyendo información del vídeo…|Reading video details…|Lecture des informations vidéo…
Análisis listo. Revisa los fotogramas si quieres ajustar la selección.|Analysis complete. Review frames to adjust the selection.|Analyse terminée. Vérifiez les images pour ajuster la sélection.
Preparando el análisis…|Preparing analysis…|Préparation de l’analyse…
Fotograma disponible en el storyboard · {}.|Frame added to the storyboard · {}.|Image ajoutée au storyboard · {}.
Buscando el fotograma más cercano…|Finding the nearest frame…|Recherche de l’image la plus proche…
No se encontró la imagen del fotograma.|Frame image not found.|Image introuvable.
Windows no pudo abrir el archivo o la carpeta.|Windows could not open the file or folder.|Windows n’a pas pu ouvrir le fichier ou le dossier.
Carpeta y ZIP listos para ChatGPT y Codex|Folder and ZIP ready for ChatGPT and Codex|Dossier et ZIP prêts pour ChatGPT et Codex
Exportación completada|Export complete|Export terminé
Preparando la exportación…|Preparing export…|Préparation de l’export…
Tarea cancelada.|Task canceled.|Tâche annulée.
Cancelando y limpiando archivos temporales…|Canceling and cleaning temporary files…|Annulation et nettoyage des fichiers temporaires…
Cerrando y limpiando borradores…|Closing and cleaning drafts…|Fermeture et nettoyage des brouillons…
Windows denegó el acceso. Revisa el archivo y los permisos de la carpeta de salida.|Access denied. Check the file and output folder permissions.|Accès refusé. Vérifiez les autorisations du fichier et du dossier de sortie.
Espacio insuficiente. Selecciona una unidad con más espacio libre.|Not enough space. Choose a drive with more space.|Espace insuffisant. Choisissez un disque avec plus d’espace libre.
Espacio insuficiente en la unidad de salida.|Not enough space on the output drive.|Espace insuffisant sur le disque de sortie.
Espacio insuficiente en la carpeta de salida. Libera espacio o elige otra unidad.|Free up space or choose another output drive.|Libérez de l’espace ou choisissez un autre disque.
Introduce el enlace HTTPS de un vídeo de TikTok, YouTube, Instagram o Facebook.|Enter an HTTPS video link from TikTok, YouTube, Instagram or Facebook.|Saisissez un lien vidéo HTTPS de TikTok, YouTube, Instagram ou Facebook.
Falta el motor de descarga. Reinstala la aplicación.|Download tool missing. Reinstall the app.|Outil de téléchargement manquant. Réinstallez l’application.
Falta el motor de JavaScript necesario para YouTube. Reinstala la aplicación.|JavaScript runtime missing for YouTube. Reinstall the app.|Moteur JavaScript manquant pour YouTube. Réinstallez l’application.
Conectando con {}…|Connecting to {}…|Connexion à {}…
Descargando vídeo de {}…|Downloading from {}…|Téléchargement depuis {}…
{} no devolvió un vídeo descargado.|{} did not return a video.|{} n’a fourni aucune vidéo.
No se encontró el vídeo descargado.|Downloaded video not found.|Vidéo téléchargée introuvable.
Comprobando el archivo descargado…|Checking the downloaded file…|Vérification du fichier téléchargé…
Preparando el archivo MP4…|Preparing MP4…|Préparation du MP4…
MP4 descargado y listo.|MP4 downloaded and ready.|MP4 téléchargé et prêt.
Detectando cortes y leyendo tiempos…|Detecting cuts and reading timestamps…|Détection des coupes et lecture des horodatages…
Extrayendo fotogramas|Extracting frames|Extraction des images
Preparando imágenes para la revisión|Preparing images for review|Préparation des images
Leyendo texto visible|Reading visible text|Lecture du texte visible
Preparando la pista de audio local…|Preparing the local audio track…|Préparation de la piste audio locale…
Transcribiendo audio en el equipo…|Transcribing audio on this computer…|Transcription locale de l’audio…
Seleccionando las capturas de referencia…|Selecting reference frames…|Sélection des captures de référence…
Guardando capturas|Saving frames|Enregistrement des captures
Creando el ZIP para compartir con la IA…|Creating the AI ZIP…|Création du ZIP pour l’IA…
Guardando imágenes|Saving images|Enregistrement des images
Generando fichas|Creating cards|Création des fiches
Escribiendo el resumen y los índices…|Writing summary and indexes…|Rédaction du résumé et des index…
Creando storyboard · página|Creating storyboard · page|Création du storyboard · page
Empaquetando {}…|Packaging {}…|Compression de {}…
Incluye al menos una captura para preparar la carpeta.|Include at least one frame to create the folder.|Incluez au moins une capture pour créer le dossier.
Elige un archivo o una carpeta en una unidad local.|Choose a file or folder on a local drive.|Choisissez un fichier ou un dossier sur un disque local.
Selecciona un archivo de vídeo válido.|Choose a valid video file.|Choisissez un fichier vidéo valide.
Este archivo no contiene una pista de vídeo compatible.|No supported video track found.|Aucune piste vidéo compatible.
FFprobe no pudo determinar la duración del vídeo.|FFprobe could not determine the video duration.|FFprobe n’a pas pu déterminer la durée de la vidéo.
No se pudieron leer fotogramas del vídeo.|Could not read video frames.|Impossible de lire les images de la vidéo.
El vídeo contiene marcas de tiempo fuera de orden.|Video timestamps are out of order.|Les horodatages de la vidéo sont désordonnés.
Faltan archivos de vídeo de la aplicación. Reinstala el paquete completo.|Missing video tools. Reinstall the full package.|Outils vidéo manquants. Réinstallez le paquet complet.
Faltan archivos de transcripción incluidos en la aplicación|Missing transcription files|Fichiers de transcription manquants
Faltan los datos de OCR incluidos en la aplicación|Missing OCR data|Données OCR manquantes
No se pudo iniciar el motor de OCR de la aplicación|Could not start OCR|Impossible de démarrer l’OCR
El índice de fotogramas de FFmpeg es incoherente.|Inconsistent FFmpeg frame index.|Index des images FFmpeg incohérent.
El número de imágenes extraídas no coincide con el índice del vídeo.|Frame count does not match the video index.|Le nombre d’images ne correspond pas à l’index vidéo.
Explícame paso a paso lo que se demuestra en el vídeo. Identifica las piezas, acciones y resultados que se puedan comprobar y señala los pasos que faltan.|Walk me through the process. For each step, tell me what changes and point to the frame that shows it.|Explique-moi étape par étape la démonstration. Identifie les éléments, les actions et les résultats observables, puis signale les étapes manquantes.
Quiero reproducir el funcionamiento que se muestra. Describe el flujo, sus estados o etapas, qué hace falta y cómo comprobar que el resultado se comporta igual.|Help me recreate this workflow. List what I need, what happens at each step and how to check the result.|Je veux reproduire le fonctionnement montré. Décris le déroulement, ses états ou étapes, les prérequis et la manière de vérifier le résultat.
Construye una web funcional inspirada en el diseño y el recorrido del vídeo. Usa recursos originales y conserva la jerarquía y las interacciones que se ven.|Build a functional website inspired by the design and flow in the video. Use original assets and preserve the visible hierarchy and interactions.|Crée un site fonctionnel inspiré du design et du parcours de la vidéo. Utilise des ressources originales et conserve la hiérarchie et les interactions visibles.
FFmpeg no pudo leer el vídeo. Revisa si el formato es compatible o el archivo está dañado.|FFmpeg could not read the file. Check its format and integrity.|FFmpeg n’a pas pu lire la vidéo. Vérifiez le format et l’intégrité du fichier.
OCR incompleto.|Incomplete OCR.|OCR incomplet.
Transcripción incompleta.|Incomplete transcription.|Transcription incomplète.
Abrir análisis…|Open analysis…|Ouvrir une analyse…
Copiar mensaje|Copy message|Copier le message
Mensaje copiado|Message copied|Message copié
Revisar dudas|Review uncertainties|Vérifier les incertitudes
Confirmar y continuar|Confirm and continue|Confirmer et continuer
Texto revisado|Reviewed text|Texte vérifié
[?] Comprueba la lectura o la descripción en la imagen indicada.|[?] Check the text or description against the indicated image.|[?] Vérifiez le texte ou la description sur l’image indiquée.
Selecciona la carpeta que contiene 00_BRIEF.md y 01_IMAGES.|Select the folder containing 00_BRIEF.md and 01_IMAGES.|Sélectionnez le dossier contenant 00_BRIEF.md et 01_IMAGES.
Las imágenes de la carpeta no coinciden con el brief.|The images in this folder do not match the brief.|Les images du dossier ne correspondent pas au brief.
El brief es demasiado grande.|The brief is too large.|Le brief est trop volumineux.
Lee 00_BRIEF.md y consulta las imágenes de 01_IMAGES en orden. Cita las capturas y sus tiempos. Señala las dudas sin inventar detalles.|Read 00_BRIEF.md and inspect the images in 01_IMAGES in order. Cite the frames and timestamps. Flag any uncertainty and avoid guessing.|Lisez 00_BRIEF.md et consultez les images de 01_IMAGES dans l’ordre. Citez les images et leurs horodatages. Signalez les incertitudes sans inventer de détails.
"""
_TRANSLATIONS = {key: {"en": en, "fr": fr} for key, en, fr in
                 (line.replace(r"\n", "\n").split("|") for line in _CATALOG.splitlines() if line)}


@lru_cache(maxsize=20)
def catalog(language: str) -> dict[str, str]:
    if language in ("es", "en", "fr") or language not in LANGUAGES:
        return {}
    path = install_dir() / "studio" / "locales" / f"{language}.json"
    return json.loads(path.read_text(encoding="utf-8"))


def translate(language: str, source: str) -> str:
    translated = _TRANSLATIONS.get(source, {})
    fallback = translated.get("en", source) if language not in ("es", "en", "fr") else source
    return catalog(language).get(source, translated.get(language, fallback))


def progress_text(language: str, message: str) -> str:
    if language == "es":
        return message
    for prefix in ("OCR incompleto.", "Transcripción incompleta.", "FFmpeg no pudo leer el vídeo. Revisa si el formato es compatible o el archivo está dañado."):
        if message.startswith(prefix + " "):
            return translate(language, prefix) + message[len(prefix):]
    match = re.fullmatch(r"(.+?) (\d[\d,]*) de (\d[\d,]*)", message)
    if match:
        title, current, total = match.groups()
        return f"{translate(language, title)} {current} / {total}"
    for template in ("Conectando con {}…", "Descargando vídeo de {}…", "Empaquetando {}…",
                     "Preparando la descarga de {}…", "Fotograma disponible en el storyboard · {}.",
                     "{} no devolvió un vídeo descargado.", "Carpeta y ZIP listos para ChatGPT y Codex · {}",
                     "Exportación completada · {}"):
        prefix, suffix = template.split("{}")
        if message.startswith(prefix) and message.endswith(suffix):
            value = message[len(prefix):len(message) - len(suffix)]
            if not suffix:
                return translate(language, prefix.removesuffix(" · ")) + " · " + value
            return translate(language, template).format(value)
    return translate(language, message)

