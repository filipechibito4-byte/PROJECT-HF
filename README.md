# PROJECT HF

Plataforma própria de geração de conteúdos com inteligência artificial, construída sobre modelos open-source e ComfyUI.

**Versão:** 0.3.0  
**Estado:** Em desenvolvimento

## Objectivo

O PROJECT HF pretende disponibilizar uma plataforma própria para gerir e executar gerações de imagem e vídeo através de motores locais e remotos, sem depender obrigatoriamente de APIs comerciais.

## Arquitectura

- **Backend:** Python e FastAPI.
- **Frontend:** React, TypeScript e Vite.
- **Motor de geração:** ComfyUI.
- **Base de dados:** SQLite.
- **Roteamento:** suporte para motores locais e remotos.
- **Modelos:** integração com modelos open-source.

## Funcionalidades

### Geração de imagens

- Integração com Stable Diffusion 1.5.
- Geração através do ComfyUI local.
- Submissão de prompts através da API própria.
- Consulta do estado das gerações.
- Acesso às imagens geradas.

### Arquitectura híbrida

- Configuração de motores locais e remotos.
- Verificação de disponibilidade dos motores.
- Roteamento `local_first` e `remote_first`.
- Histórico de gerações.

### Geração de vídeo

- Workflow experimental para Wan 2.2 TI2V 5B.
- Integração na plataforma ainda em desenvolvimento.
- Não considerada funcional nesta versão.

## Requisitos

- Windows 10/11.
- Python 3.11 ou superior.
- Node.js 20 ou superior.
- ComfyUI instalado e configurado.
- Modelos compatíveis com o hardware disponível.

## Instalação

### 1. Backend

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
Copy-Item .env.example .env
```

O último comando cria o ficheiro `backend/.env`. Os valores de exemplo servem para usar o ComfyUI no mesmo computador; para usar também um servidor GPU remoto, preenche `REMOTE_COMFYUI_URL`.

Se o PowerShell recusar executar `Activate.ps1`, autoriza os scripts só nessa janela e repete o comando:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy RemoteSigned
```

### 2. Frontend

A partir da raiz do repositório:

```powershell
cd frontend
npm ci
```

### 3. ComfyUI

O workflow incluído (`backend/workflows/sd15_text_to_image.json`) precisa do ficheiro `v1-5-pruned-emaonly-fp16.safetensors` na pasta `models/checkpoints` do ComfyUI. Os modelos não estão incluídos neste repositório.

## Arranque

São precisos três programas a correr ao mesmo tempo. Usa uma janela de terminal para cada um dos dois últimos.

**1. ComfyUI.** Inicia-o como habitualmente e confirma que responde em `http://127.0.0.1:8188`. Se usar outro endereço, altera `LOCAL_COMFYUI_URL` em `backend/.env`.

**2. Backend**, a partir da raiz do repositório:

```powershell
cd backend
.\.venv\Scripts\Activate.ps1
uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

Executa o comando dentro da pasta `backend`, porque os caminhos do `.env` são relativos a ela. Mantém a porta 8000, porque o frontend usa esse endereço.

**3. Frontend**, a partir da raiz do repositório:

```powershell
cd frontend
npm run dev
```

Abre `http://127.0.0.1:5173` no navegador.

### Confirmar que está a funcionar

- `http://127.0.0.1:8000/api/health` mostra o estado da API. `local_online` só fica `true` quando o ComfyUI está a responder.
- `http://127.0.0.1:8000/docs` mostra a documentação interactiva da API.

O backend e o frontend arrancam sem o ComfyUI, mas pedir uma imagem devolve o erro 503 até ele estar disponível.

## Testes

Os testes usam um ComfyUI simulado, por isso não precisam de GPU nem de modelos. A partir da raiz do repositório, com o ambiente virtual activado:

```powershell
cd backend
pip install -r requirements-dev.txt
python -m pytest
```

Para verificar os tipos e compilar o frontend, a partir da raiz do repositório:

```powershell
cd frontend
npm run build
```

O GitHub Actions executa os testes e a compilação em cada pull request e em cada alteração ao ramo `main`.
