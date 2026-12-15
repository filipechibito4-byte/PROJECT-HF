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
