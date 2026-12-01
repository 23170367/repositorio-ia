# ==============================================================================
# portarretrato.py — Pipeline automático de retratos animados (FLUX + LivePortrait)
# ==============================================================================
import os
os.environ["HF_HUB_DISABLE_XET"] = "1"  # Evita fallos de descarga con Xet en Windows

import gc
import subprocess
import sys
import time
from pathlib import Path

import torch
from PIL import Image, ImageOps
from huggingface_hub import snapshot_download
from diffusers import Flux2KleinPipeline

# ------------------------------------------------------------------------------
# Configuración general
# ------------------------------------------------------------------------------
BASE_DIR = Path(__file__).resolve().parent
CARPETA_ENTRADA = BASE_DIR / "fotos_entrada"
CARPETA_SALIDA = BASE_DIR / "videos_salida"
RUTA_LP = BASE_DIR / "LivePortrait"
PESO_VERIFICACION = RUTA_LP / "pretrained_weights/liveportrait/base_models/spade_generator.pth"

EXTENSIONES = {".jpg", ".jpeg", ".png", ".webp", ".bmp"}
LADO_MAX = 768

MODELO_IMG2IMG = "black-forest-labs/FLUX.2-klein-4B"
PROMPT_ESTILO = (
    "Enhance and restore this portrait with natural lighting, subtle film grain, "
    "and balanced depth of field. Strictly preserve the person's exact facial "
    "features, identity, expression, clothing, and background composition."
)

VIDEO_GUIA = RUTA_LP / "assets/examples/driving/d3.mp4"


# ------------------------------------------------------------------------------
# Utilidades
# ------------------------------------------------------------------------------
def limpiar_vram() -> None:
    """Libera la memoria de la GPU entre modelos."""
    gc.collect()
    torch.cuda.empty_cache()
    torch.cuda.ipc_collect()


def preparar_imagen(ruta: Path, lado_max: int = LADO_MAX) -> Image.Image:
    """Corrige orientación EXIF y ajusta a múltiplos de 32 sin deformar."""
    with Image.open(ruta) as f:
        img = ImageOps.exif_transpose(f).convert("RGB")
    w, h = img.size
    escala = lado_max / max(w, h)
    nuevo_w = max(256, round((w * escala) / 32) * 32)
    nuevo_h = max(256, round((h * escala) / 32) * 32)
    return ImageOps.fit(img, (nuevo_w, nuevo_h), method=Image.Resampling.LANCZOS)


def asegurar_liveportrait() -> None:
    """Clona LivePortrait y descarga los pesos solo la primera vez."""
    if not (RUTA_LP / "inference.py").exists():
        print("Clonando LivePortrait...")
        subprocess.run(
            ["git", "clone", "--depth", "1", "https://github.com/KwaiVGI/LivePortrait.git", str(RUTA_LP)],
            check=True,
        )

    if not PESO_VERIFICACION.exists():
        print("Descargando pesos de LivePortrait...")
        snapshot_download(
            repo_id="KwaiVGI/LivePortrait",
            local_dir=str(RUTA_LP / "pretrained_weights"),
            ignore_patterns=["*.git*", "README.md", "docs/*", "liveportrait_animals/*"],
        )


# ------------------------------------------------------------------------------
# Fase 1: Estilización y mejora con FLUX
# ------------------------------------------------------------------------------
def estilizar_fotos(fotos: list[Path]) -> list[tuple[Path, Path]]:
    """Carga FLUX una sola vez, estiliza todas las fotos y guarda temporales."""
    print(f"\n[Fase 1/2] Cargando {MODELO_IMG2IMG}...")
    pipe_img = Flux2KleinPipeline.from_pretrained(MODELO_IMG2IMG, dtype=torch.bfloat16)
    pipe_img.enable_model_cpu_offload()

    imagenes_tmp = []
    for foto in fotos:
        t0 = time.perf_counter()
        img_original = preparar_imagen(foto)
        img_estilizada = pipe_img(
            image=img_original,
            prompt=PROMPT_ESTILO,
            width=img_original.width,
            height=img_original.height,
            num_inference_steps=4,
            guidance_scale=1.0,
            generator=torch.Generator("cpu").manual_seed(42),
        ).images[0]

        ruta_tmp = CARPETA_SALIDA / f"_tmp_{foto.stem}.png"
        img_estilizada.save(ruta_tmp)
        imagenes_tmp.append((foto, ruta_tmp))
        print(f"  - {foto.name} estilizada ({img_original.size[0]}x{img_original.size[1]}) en {time.perf_counter() - t0:.1f}s")

    # Libera la VRAM por completo antes de iniciar LivePortrait
    del pipe_img
    limpiar_vram()
    return imagenes_tmp


# ------------------------------------------------------------------------------
# Fase 2: Animación facial con LivePortrait
# ------------------------------------------------------------------------------
def animar_fotos(imagenes_tmp: list[tuple[Path, Path]], video_guia: Path) -> None:
    """Anima cada imagen estilizada y guarda el resultado limpio en videos_salida/."""
    print(f"\n[Fase 2/2] Animando retratos con {video_guia.name}...")
    for foto, ruta_tmp in imagenes_tmp:
        t0 = time.perf_counter()
        env_utf8 = {**os.environ, "PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8"}
        res = subprocess.run(
            [
                sys.executable,
                "inference.py",
                "-s", str(ruta_tmp.resolve()),
                "-d", str(video_guia.resolve()),
                "-o", str(CARPETA_SALIDA.resolve()),
            ],
            cwd=RUTA_LP,
            capture_output=True,
            text=True,
            env=env_utf8,
            encoding="utf-8",
            errors="replace"
        )

        # Limpia la imagen temporal sin importar si hubo error
        ruta_tmp.unlink(missing_ok=True)

        if res.returncode != 0:
            print(f"  - Error en {foto.name}:\n{res.stderr or res.stdout}")
            continue

        base = f"{ruta_tmp.stem}--{video_guia.stem}"
        (CARPETA_SALIDA / f"{base}_concat.mp4").unlink(missing_ok=True)

        ruta_generada = CARPETA_SALIDA / f"{base}.mp4"
        ruta_final = CARPETA_SALIDA / f"{foto.stem}.mp4"
        if ruta_generada.exists():
            ruta_generada.replace(ruta_final)
            print(f"  - {ruta_final.name} listo en {time.perf_counter() - t0:.1f}s")
        else:
            print(f"  - No se encontró la salida esperada para {foto.name}: {ruta_generada}")


# ------------------------------------------------------------------------------
# Punto de entrada
# ------------------------------------------------------------------------------
def main() -> None:
    assert torch.cuda.is_available(), "Se requiere una GPU NVIDIA con CUDA."
    print(f"GPU activa: {torch.cuda.get_device_name(0)}")

    CARPETA_ENTRADA.mkdir(exist_ok=True)
    CARPETA_SALIDA.mkdir(exist_ok=True)

    fotos = sorted(p for p in CARPETA_ENTRADA.iterdir() if p.suffix.lower() in EXTENSIONES)
    assert fotos, f"Coloca al menos una imagen en '{CARPETA_ENTRADA}/'."
    print(f"Fotos encontradas: {len(fotos)}")

    t_inicio = time.perf_counter()
    imagenes_tmp = estilizar_fotos(fotos)
    asegurar_liveportrait()
    animar_fotos(imagenes_tmp, VIDEO_GUIA)

    print(f"\nProceso terminado en {time.perf_counter() - t_inicio:.1f}s. Videos en '{CARPETA_SALIDA}/'.")


if __name__ == "__main__":
    main()