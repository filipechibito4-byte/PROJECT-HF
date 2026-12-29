"""Conversão dos pedidos de vídeo para os parâmetros do Wan 2.2 TI2V 5B."""
from math import sqrt

MODEL_ID = "wan2_2_ti2v_5b"
FPS = 24  # Igual ao fps do nó CreateVideo no workflow.
SIZE_STEP = 32  # O nó Wan22ImageToVideoLatent só aceita múltiplos de 32.

# Área em píxeis de cada resolução. O modelo só suporta 720p (1280x704 ou 704x1280):
# a 480x288 os vídeos saíram distorcidos, sem qualquer erro no ComfyUI.
AREAS = {"720p": 1280 * 704}


def video_params(duration: int, resolution: str, aspect_ratio: str) -> dict[str, int]:
    ratio_w, ratio_h = map(int, aspect_ratio.split(":"))
    ratio = ratio_w / ratio_h
    area = AREAS[resolution]
    return {
        "width": _round_to_step(sqrt(area * ratio)),
        "height": _round_to_step(sqrt(area / ratio)),
        # O modelo pede 4n+1 fotogramas; 24 fps garante-o para segundos inteiros.
        "length": duration * FPS + 1,
    }


def _round_to_step(value: float) -> int:
    return round(value / SIZE_STEP) * SIZE_STEP
