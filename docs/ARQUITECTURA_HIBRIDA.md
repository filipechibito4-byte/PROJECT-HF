# PROJECT HF — Arquitectura híbrida

## Objectivo

Construir uma plataforma web e uma API próprias para criação e gestão de vídeo por IA. A aplicação não depende da API da Higgsfield. A Higgsfield serve apenas como referência funcional e pode existir, futuramente, como um adaptador externo opcional.

## Princípios

- API pública independente dos motores de geração.
- Interface única para texto-para-vídeo e imagem-para-vídeo.
- Adaptadores substituíveis: motor local/remoto e fornecedores externos.
- Tarefas assíncronas com estados normalizados, histórico e cancelamento.
- Ficheiros e resultados sob controlo do PROJECT HF.
- Nenhuma chave de fornecedor no frontend.
- Não implementar chamadas a endpoints privados nem contornar controlos de acesso de terceiros.

## Arquitectura

```text
React / TypeScript
       |
       v
PROJECT HF API (FastAPI)
  | autenticação e validação
  | catálogo de modelos/capacidades
  | tarefas, fila e histórico
  | armazenamento de assets
  |
  +---- Provider Registry
          |
          +---- ComfyUI adapter (local ou servidor GPU remoto)
          |       + workflows versionados por modelo
          |       + fila / progresso / outputs
          |
          +---- External provider adapters (opcionais)
                  + fornecedor A
                  + fornecedor B
```

## Contrato normalizado de geração

Pedido:

```json
{
  "model": "wan2_2_ti2v_5b",
  "mode": "text_to_video",
  "prompt": "Descrição da cena",
  "settings": {
    "duration_seconds": 5,
    "resolution": "720p",
    "aspect_ratio": "16:9",
    "seed": null
  }
}
```

Estados internos: `queued`, `processing`, `completed`, `failed`, `canceled`.

Resposta inicial:

```json
{
  "generation_id": "id-interno-project-hf",
  "status": "queued",
  "provider": "comfyui"
}
```

O ID interno nunca precisa de ser o ID do motor subjacente.

## Motores

### ComfyUI

O ComfyUI é o primeiro motor a integrar. A API oficial permite submeter workflows em `/prompt`, consultar `/history/{prompt_id}`, consultar `/queue`, carregar imagens em `/upload/image` e receber eventos em `/ws`.

Cada modelo terá um workflow JSON versionado e validado. Não assumir que um workflow serve para todos os modelos: os nós e os parâmetros dependem do modelo e da versão dos custom nodes.

### Fornecedores externos

Cada fornecedor implementa a mesma interface interna. A aplicação não expõe credenciais ao browser. O adaptador da Higgsfield existente passa a ser opcional e não é requisito para iniciar o PROJECT HF.

## Hardware e execução

O computador do utilizador pode executar a interface e a API. A geração local de vídeo exige memória gráfica significativa; por isso, a primeira implementação deve suportar ComfyUI num computador com GPU adequada ou num servidor GPU remoto. O computador pessoal pode funcionar apenas como cliente/servidor de controlo.

## Fases de desenvolvimento

1. Separar a API pública dos fornecedores e normalizar pedidos/estados.
2. Criar o adaptador ComfyUI e o registo de motores.
3. Integrar um workflow de Wan 2.2 TI2V-5B (texto + imagem) após validar hardware e workflow.
4. Implementar upload de imagens e modo imagem-para-vídeo.
5. Adicionar fila, progresso em tempo real, cancelamento e gestão de assets.
6. Adicionar adaptadores externos opcionais e controlo de custos.
7. Endurecer autenticação, permissões, limites e deployment.

## Decisões ainda por validar

- Onde vai correr o ComfyUI: máquina local ou servidor GPU remoto.
- GPU disponível e memória VRAM.
- Workflow e versão exacta do Wan a utilizar.
- Licenças e condições de utilização dos pesos e componentes de cada modelo.
