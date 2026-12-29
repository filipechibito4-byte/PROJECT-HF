# Workflows ComfyUI

Coloca aqui workflows exportados em **API format** e respectivos mapas `.mapping.json`.

Cada modelo necessita de dois ficheiros:
- `<model_id>.json`: workflow ComfyUI API format.
- `<model_id>.mapping.json`: mapeamento dos campos normalizados para os nós/inputs do workflow.

## Wan 2.2 TI2V 5B (`wan2_2_ti2v_5b`)

Convertido de `video_wan2_2_5B_ti2v.json` (formato do editor), sem o nó de imagem inicial, que estava desligado. Ficheiros a descarregar para a pasta `models` do ComfyUI:

| Ficheiro | Pasta | Tamanho |
| --- | --- | --- |
| [wan2.2_ti2v_5B_fp16.safetensors](https://huggingface.co/Comfy-Org/Wan_2.2_ComfyUI_Repackaged/resolve/main/split_files/diffusion_models/wan2.2_ti2v_5B_fp16.safetensors) | `diffusion_models` | 9,31 GB |
| [umt5_xxl_fp8_e4m3fn_scaled.safetensors](https://huggingface.co/Comfy-Org/Wan_2.1_ComfyUI_repackaged/resolve/main/split_files/text_encoders/umt5_xxl_fp8_e4m3fn_scaled.safetensors) | `text_encoders` | 6,27 GB |
| [wan2.2_vae.safetensors](https://huggingface.co/Comfy-Org/Wan_2.2_ComfyUI_Repackaged/resolve/main/split_files/vae/wan2.2_vae.safetensors) | `vae` | 1,31 GB |

Ainda não foi testado a 720p com uma geração real. O modelo só suporta 720p (1280×704 ou 704×1280) a 24 fps, por isso a API recusa outras resoluções.

**Vídeo distorcido, com cores saturadas e sem erro no ComfyUI:** confirma a largura e a altura no nó `Wan22ImageToVideoLatent`. Sete gerações a 480×288 saíram assim, mesmo mudando os passos, o CFG, o sampler e o ficheiro do modelo. Para gastar menos memória ou tempo, reduz a duração (`length`), não a resolução.

Não foram incluídos workflows fictícios. Só activar um modelo depois de importar, validar e testar o workflow na instalação ComfyUI escolhida.
