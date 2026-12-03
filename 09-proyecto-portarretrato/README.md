https://github.com/user-attachments/assets/d0debaf2-478c-43b6-93e0-36070c798ed7

# Portarretrato Digital con IA

Pipeline automático en Python que transforma fotografías estáticas en retratos animados combinando **FLUX.2-klein-4B** (restauración y estilización) con **LivePortrait** (animación facial guiada por video).

## Integrantes del equipo

| Nombre | Número de control |
| :--- | :---: |
| **Angelo Aaron Vergara Jacobo** | `23170367` |
| **Atanacio Alejandro Angulo Aviles** | `23170074` |
| **Diego Francisco Martinez Lopez** | `23170232` |
| **Omar Ernesto Rodriguez Gamez** | `23170309` |

## Cómo funciona (`portarretrato.py`)

El script procesa por lotes todas las imágenes de `fotos_entrada/` en dos fases secuenciales para optimizar el uso de VRAM:

1. **Estilización con FLUX:** Corrige la orientación EXIF, escala cada foto proporcionalmente a múltiplos de 32 (máximo `768 px` por lado) y aplica mejora/estilización con `black-forest-labs/FLUX.2-klein-4B` cargando el modelo una sola vez para todo el lote. Al terminar, libera la memoria de la GPU.
2. **Animación con LivePortrait:** En la primera ejecución clona automáticamente `KwaiVGI/LivePortrait` y descarga sus pesos (~1.5 GB). Luego anima cada retrato usando un video guía, limpia los archivos temporales y guarda los `.mp4` finales en `videos_salida/`.

Al inicio de `portarretrato.py` se pueden ajustar fácilmente `PROMPT_ESTILO`, `LADO_MAX` y `VIDEO_GUIA`.

## Requisitos para ejecutarlo

* **Hardware:** GPU NVIDIA con soporte CUDA.
* **Sistema:** Python 3.10+, `git` y `ffmpeg` disponibles en el `PATH`.
* **Librerías de Python:** `torch` (con CUDA), `diffusers`, `transformers`, `accelerate`, `huggingface_hub`, `pillow`, `opencv-python`, `imageio`, `imageio-ffmpeg`, `pyyaml`, `tqdm`, `scipy`, `scikit-image`, `rich`, `tyro`, `onnxruntime`, `onnx`, `pykalman` y `einops`. *(Para el notebook de prueba también se requiere `matplotlib` e `ipykernel`).*

## Uso

1. Coloca tus fotografías dentro de `fotos_entrada/`.
2. Ejecuta `python portarretrato.py`.
3. Recoge los retratos animados en `videos_salida/`.
4. Miralos en `expositor.py`.

## Otros archivos

* **`expositor.py`:** Reproductor en pantalla completa (Tkinter + OpenCV) que muestra en bucle los videos de `videos_salida/` escalados sobre fondo negro, con botones de pausa, siguiente y salir (`ESC`).
* **`prueba.ipynb`:** Notebook interactivo para probar el flujo paso a paso con una sola fotografía y comparar resultados antes de correr el lote completo.

## Créditos

* [FLUX.2-klein-4B](https://huggingface.co/black-forest-labs/FLUX.2-klein-4B) — Black Forest Labs
* [LivePortrait](https://github.com/KwaiVGI/LivePortrait) — KwaiVGI
