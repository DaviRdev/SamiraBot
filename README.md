# SamiraBot
Assistente desktop especialista em GameMaker (GML) com IA local, mascote flutuante, voz neural e RAG (Python + Ollama + AnythingLLM).



# 🤖 SamiraBot — Assistente Desktop de GML com IA Local (RAG)

Assistente desktop personalizada especialista em **GameMaker Studio (GML moderno)**, construída em Python com interface estilo chat moderno, mascote flutuante transparente com 9 expressões reativas, voz feminina neural e cérebro local via **Ollama + AnythingLLM**.

![Preview da SamiraBot](preview.png)

## ✨ Funcionalidades

- **Mascote flutuante na Área de Trabalho:** janela transparente arrastável com 9 expressões que reagem ao contexto da conversa (`parada`, `pensando`, `animada`, `joinha`, `irritada`, `triste`, `assustada`, `abraço` e `coração`).
- **Interface de chat moderna (Tkinter + Win32):** barra escura nativa do Windows, barra lateral com múltiplas conversas, streaming em tempo real, botão **Parar**, cronômetro de resposta e botão **Topo ON/OFF**.
- **Cards de código GML:** destaque de sintaxe para GML, botão **Copiar** por bloco e **Copiar tudo**, além de anexo de scripts `.gml`/`.txt`.
- **Cérebro especialista em GameMaker (RAG):** integrada ao AnythingLLM com regras fixadas e exibição das fontes consultadas (`📚 Fontes`) em cada resposta.
- **Voz feminina:** síntese neural (`pt-BR-FranciscaNeural` via `edge-tts`) com fallback automático para voz offline do Windows (SAPI).

## 🛠️ Tecnologias Utilizadas

- **Python 3.11+**, Tkinter, Pillow (PIL), API Win32 (`ctypes`)
- **Ollama** (`qwen2.5-coder:7b` + `bge-m3`)
- **AnythingLLM Desktop** (API REST + Streaming SSE)
- **edge-tts** + Windows SAPI / MCI

---

## 📦 Programas necessários (Setup idêntico)

Instale os 3 programas gratuitos abaixo (Windows 10/11):

1. **[Python 3.11+](https://www.python.org/downloads/)** — marque **"Add Python to PATH"** durante a instalação.
2. **[Ollama](https://ollama.com/download)** — executa os modelos de IA localmente.
3. **[AnythingLLM Desktop](https://anythingllm.com/download)** — gerencia o banco vetorial (RAG), regras fixadas e a API local.

> **Hardware recomendado:** 16 GB de RAM (ou GPU com 6–8 GB de VRAM). Em PCs com 8 GB de RAM, utilize `qwen2.5-coder:3b` no lugar do `7b`.

---

## 🧠 Passo 1: Baixar os modelos no Ollama

Abra o **Prompt de Comando** ou **PowerShell** e execute:

```bash
ollama pull qwen2.5-coder:7b
ollama pull bge-m3
```

**Dica de desempenho:** nas variáveis de ambiente do Windows, crie `OLLAMA_MAX_LOADED_MODELS` com valor `2` e reinicie o Ollama para manter os dois modelos carregados sem lentidão.

---

## 📚 Passo 2: Configurar o cérebro no AnythingLLM

1. Abra o **AnythingLLM Desktop** e defina:
   - **LLM:** Ollama → `qwen2.5-coder:7b`
   - **Embedder:** Ollama → `bge-m3`
2. Crie um workspace chamado **`SamiraBot`**.
3. Clique no ícone de **Upload** do workspace e envie os arquivos da pasta `cerebro/` deste repositório (suas regras e sistemas GML).
   - Clique em **Move to Workspace** → **Save and Embed**.
   - Clique no **Alfinete (Pin)** ao lado do arquivo de regras para mantê-lo sempre ativo.
4. Na **Engrenagem** do workspace `SamiraBot`:
   - **Chat Settings → Prompt:** cole o conteúdo de `cerebro/prompt_samirabot.txt`.
   - **Chat Settings → Chat History:** `4` a `6`.
   - **Vector Database → Max Context Snippets:** `3` ou `4`.
   - **Vector Database → Document Similarity Threshold:** `0.50`.
   - Clique em **Update Workspace**.
5. Gere uma chave em **Configurações → Ferramentas → API de Desenvolvedor → Generate New API Key**.

---

## 🚀 Passo 3: Instalar e rodar a SamiraBot

1. Baixe o projeto clicando em **Code → Download ZIP** (ou via Git):
   ```bash
   git clone [https://github.com/DaviRdev/SamiraBot.git](https://github.com/DaviRdev/SamiraBot.git)
   cd SamiraBot
   ```
2. Instale as dependências:
   ```bash
   py -m pip install -r requirements.txt
   ```
3. Abra o `mascote_samira.py`, localize `API_KEY` no topo e cole a chave gerada no AnythingLLM.
4. Com o **AnythingLLM aberto**, execute:
   ```bash
   py mascote_samira.py
   ```



---

## 🖥️ Passo 4 (Opcional): Criar Atalho com Ícone na Área de Trabalho

Para abrir a SamiraBot com dois cliques — **sem precisar do VS Code e sem abrir a janela preta do terminal**:

### 1. Gerar o ícone (`.ico`) a partir da sprite
Abra o terminal dentro da pasta `SamiraBot` e execute:

```bash
py -c "from PIL import Image; Image.open('sprites/02_piscando.png').convert('RGBA').save('samira.ico', format='ICO', sizes=[(256,256),(64,64),(48,48),(32,32),(16,16)])"
```

### 2. Criar o atalho no Windows
1. Clique com o botão direito em um espaço vazio da **Área de Trabalho** → **Novo** → **Atalho**.
2. Em **Digite o local do item**, cole o comando abaixo trocando pelo caminho real da sua pasta:
   ```text
   pyw "C:\Caminho\Para\SamiraBot\mascote_samira.py"
   ```
3. Clique em **Avançar**, digite **`SamiraBot`** e clique em **Concluir**.

### 3. Aplicar o ícone da SamiraBot
1. Clique com o botão direito no atalho **`SamiraBot`** → **Propriedades**.
2. Em **Iniciar em**, coloque o caminho da pasta do projeto (ex.: `C:\Caminho\Para\SamiraBot`).
3. Clique em **Alterar Ícone...** → **Procurar...**, escolha o arquivo **`samira.ico`** gerado no passo 1 e confirme em **OK** duas vezes.

> **Bônus (iniciar junto com o PC):** aperte `Win + R`, digite `shell:startup`, aperte **Enter** e cole uma cópia desse atalho lá dentro.

   
