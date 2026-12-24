# yt-dlp Studio

Interface gráfica desktop nativa, minimalista e de alto desempenho para Windows, construída em **Python** e **PySide6 (Qt 6)** para operar o [`yt-dlp`](https://github.com/yt-dlp/yt-dlp) e o `FFmpeg` de forma visual, direta e sem poluição de tela.

Projetado especificamente para o fluxo de **vídeo único sob demanda** (`--no-playlist` sempre ativo), com estética escura monocromática (Zinc/Obsidian), barra de título nativa escura do Windows 10/11, pré-visualização assíncrona automática e diálogo nativo **"Salvar como..."** a cada download.

![Interface Principal do yt-dlp Studio](docs/preview-main.png)

---

## Visão Geral e Filosofia

A maioria das interfaces gráficas para `yt-dlp` tenta replicar gerenciadores complexos de filas ou expõe dezenas de flags técnicas na tela principal. O **yt-dlp Studio** segue a abordagem oposta:

1. **Foco em um vídeo por vez:** ignora parâmetros acidentais de playlists (`&list=...`) por padrão, evitando disparos indesejados de centenas de downloads.
2. **Pré-visualização automática sem bloquear sua ação:** ao colar uma URL, o aplicativo consulta os metadados em segundo plano (miniatura 16:9, título, canal, plataforma, duração, resoluções reais e faixas de legenda), mas mantém o botão **Baixar** liberado imediatamente caso você não queira aguardar a inspeção.
3. **Partida acelerada (`--load-info-json`):** quando a pré-visualização já foi carregada, o download reaproveita o manifesto JSON assinado da sessão em memória, evitando repetir consultas ao site, desafios JavaScript e pausas anti-bot antes de iniciar a transferência dos bytes.
4. **Minimalismo profissional:** zero emojis, zero anúncios, zero janelas pretas de terminal piscando (`CREATE_NO_WINDOW` + `pythonw.exe`) e controles secundários recolhidos até que sejam necessários.

![Modo Expandido com Legendas, Tabela de Streams e Progresso](docs/preview-expanded.png)

---

## Funcionalidades Principais

### 1. Seleção Objetiva de Vídeo e Áudio
* **Modo Vídeo:**
  * Resoluções: `Melhor disponível`, `2160p (4K)`, `1440p (QHD)`, `1080p (Full HD)`, `720p (HD)`, `480p` e `360p` — indicando dinamicamente o limite máximo real encontrado no vídeo inspecionado.
  * Contêineres:
    * **`MP4` (Alta compatibilidade):** aplica ordenação inteligente de streams (`-S`) priorizando codecs universalmente compatíveis no Windows (`H.264` + `AAC/M4A` até 1080p, ou maior resolução real 4K/QHD com áudio `M4A` sem perda de definição) e mesclagem/remux via `FFmpeg`.
    * **`MKV` (Original):** preserva os streams de maior taxa de bits nativos (`AV1` / `VP9` + `Opus`) sem transcodificação.
* **Modo Áudio:**
  * Extração direta da melhor faixa de áudio (`-f ba/b -x`) convertida em máxima qualidade (`--audio-quality 0`) para **`MP3`** ou **`M4A`**.

### 2. Painel Técnico Opcional (`Streams`)
* Expansível sob demanda, exibe a tabela completa de streams retornados pelo `yt-dlp` (`ID`, `Tipo`, `Resolução/FPS`, `Extensão`, `Codecs`, `Bitrate` e `Tamanho estimado`).
* Permite combinar manualmente qualquer ID de stream de vídeo com qualquer ID de stream de áudio (ou baixar vídeo mudo `Sem áudio`), bastando clicar na linha desejada da tabela.

### 3. Legendas Integradas
* Ao marcar **Legendas**, lista automaticamente os idiomas reais disponíveis no vídeo, priorizando **Português**, **Inglês** e **Espanhol**, diferenciando faixas manuais e legendas geradas automaticamente (`Auto`).
* Permite escolher entre:
  * **Embutir no vídeo** (`--embed-subs` dentro do contêiner `MP4`/`MKV`).
  * **Arquivo `.srt` separado** (`--convert-subs srt` salvo ao lado do arquivo de mídia).

### 4. Autenticação via Cookies (Vídeos Restritos ou Privados)
* Seletor rápido para reutilizar a sessão autenticada diretamente dos navegadores **`Edge`**, **`Chrome`**, **`Firefox`** ou **`Brave`** (`--cookies-from-browser`), além de suporte a arquivo **`cookies.txt`** no formato Netscape (ideal quando navegadores baseados em Chromium bloqueiam o banco SQLite aberto no Windows).
* Trocar a fonte de cookies com uma URL já preenchida dispara automaticamente uma nova inspeção.

### 5. Resolução Nativa de Desafios JS do YouTube (`EJS` / Deno)
* Versões recentes do `yt-dlp` (`2025.11+` / `2026.x`) exigem um runtime JavaScript externo para resolver desafios dinâmicos de assinatura do YouTube e evitar erros `HTTP 403 Forbidden` em streams HD/4K.
* O **yt-dlp Studio** detecta automaticamente o `deno.exe` portátil em `.\bin\deno.exe` (instalado pelo script `install.ps1`) ou instalações globais de `Deno`, `Node.js` ou `Bun`, injetando `--js-runtimes` de forma transparente.

### 6. Progresso em Tempo Real, Cancelamento Limpo e Autoatualização
* **Streaming binário sem buffer (`bufsize=0` + `PYTHONUNBUFFERED=1`):** elimina o atraso de buffer de pipe do Windows em arquivos longos, atualizando porcentagem, volume transferido (`MB / GB`), velocidade (`MiB/s`) e `ETA` a cada fração de segundo.
* **Cancelamento de árvore de processos:** encerrar um download executa `taskkill /F /T` sobre o `yt-dlp.exe` e eventuais subprocessos filhos do `FFmpeg`, removendo automaticamente resíduos temporários (`.part`, `.ytdl`, `.temp`, `.vtt`).
* **Pós-download imediato:** botões rápidos para **Abrir** o arquivo no player padrão ou **Mostrar na pasta** selecionando o item diretamente no Windows Explorer.
* **Atualização em 1 clique:** botão discreto `Atualizar yt-dlp` no rodapé que executa `yt-dlp.exe -U` sem precisar abrir o terminal.

---

## Arquitetura do Projeto

```mermaid
flowchart LR
    A["app.pyw<br/>Bootstrap & AppUserModelID"] --> B["ui_main.py<br/>MainWindow (PySide6)"]
    B --> C["theme.py<br/>QSS Monocromático & DWM Dark Titlebar"]
    B --> D["config.py<br/>Persistência JSON & Detecção de Binários"]
    B --> E["ytdlp_service.py<br/>QThreads Assíncronas"]
    E --> F["InspectWorker<br/>--dump-single-json"]
    E --> G["DownloadWorker<br/>--load-info-json & Progresso Binário"]
    E --> H["VersionWorker / UpdateWorker<br/>--version & -U"]
    F --> I["yt-dlp.exe + Deno (EJS)"]
    G --> I
    G --> J["FFmpeg<br/>Merge / Remux / Áudio / Legendas"]
```

### Estrutura de Arquivos

| Arquivo | Responsabilidade |
| :--- | :--- |
| `app.pyw` | Ponto de entrada sem console (`pythonw.exe`), proteção de streams `stdout`/`stderr`, registro do `AppUserModelID` na barra de tarefas do Windows e tratamento global de exceções. |
| `ui_main.py` | Construção da interface em `PySide6`, debounce de URL, decodificação de miniaturas `16:9` (com fallback `Pillow` para `WebP`/`AVIF`), redimensionamento dinâmico da janela e diálogo nativo `Salvar como`. |
| `ytdlp_service.py` | Camada de integração com `yt-dlp.exe`: construção de argumentos, cache temporário de `info.json`, parser de streams/legendas, leitura binária em tempo real de `--progress-template`, tradução amigável de erros e limpeza de processos/arquivos parciais. |
| `theme.py` | Folha de estilo QSS escura monocromática e integração com `dwmapi.dll` (`DWMWA_USE_IMMERSIVE_DARK_MODE`) para barra de título nativa escura no Windows 10/11. |
| `config.py` | Persistência automática das preferências do usuário em `settings.json` e descoberta inteligente dos caminhos do `yt-dlp.exe`, `FFmpeg` (incluindo pacotes `WinGet`) e runtime JS (`Deno`/`Node`/`Bun`). |
| `setup_shortcut.py` | Geração vetorial/supersampled do ícone multi-resolução (`assets/app_icon.ico`), ícones SVG de interface (`assets/check.svg`, `assets/chevron_down.svg`), lançador `.bat` relativo e atalho `.lnk` na Área de Trabalho. |
| `install.ps1` | Instalador automatizado em PowerShell (cria `.venv`, instala dependências, baixa `yt-dlp.exe` e `deno.exe` portáteis caso ausentes e cria o atalho na Área de Trabalho). |

---

## Pré-requisitos

* **Sistema Operacional:** Windows 10 (20H1+) ou Windows 11 (x64).
* **Python:** Python `3.10` ou superior (compatível inclusive com Python `3.14`).
* **FFmpeg:** Necessário para mesclar faixas de vídeo + áudio em alta definição, extrair `MP3`/`M4A` e converter/embutir legendas.
  * Caso ainda não tenha o `FFmpeg` instalado no Windows, basta rodar no PowerShell:
    ```powershell
    winget install Gyan.FFmpeg
    ```
* **yt-dlp:** O aplicativo localiza automaticamente `yt-dlp.exe` em `.\bin\yt-dlp.exe`, na raiz do projeto, na sua pasta de usuário (`%USERPROFILE%\yt-dlp.exe`) ou no `PATH` do sistema. O instalador `install.ps1` baixa o binário oficial automaticamente caso nenhum seja encontrado.

---

## Instalação Rápida (Recomendada)

1. Clone ou baixe este repositório:
   ```powershell
   git clone https://github.com/pierini-hard/yt-dlp-studio.git
   cd yt-dlp-studio
   ```
2. Execute o script de configuração automática no PowerShell:
   ```powershell
   powershell -ExecutionPolicy Bypass -File .\install.ps1
   ```

O script criará o ambiente virtual `.venv`, instalará `PySide6` e `Pillow`, garantirá que `yt-dlp.exe` e `deno.exe` estejam disponíveis, gerará o ícone personalizado e criará o atalho **yt-dlp Studio** diretamente na sua Área de Trabalho.

### Instalação Manual (Passo a Passo)

```powershell
# 1. Criar ambiente virtual e instalar pacotes
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt

# 2. Gerar ícones, lançador .bat e atalho na Área de Trabalho
.\.venv\Scripts\python.exe setup_shortcut.py

# 3. Iniciar o aplicativo sem janela de terminal
.\.venv\Scripts\pythonw.exe app.pyw
```

---

## Como Usar

1. Abra o **yt-dlp Studio** pelo atalho na Área de Trabalho (ou por `Abrir yt-dlp Studio.bat`).
2. Clique em **Colar** (ou cole a URL diretamente no campo superior). A miniatura, título, duração e qualidade máxima aparecerão automaticamente.
3. Escolha entre **Vídeo** (resolução + `MP4` ou `MKV`) ou **Áudio** (`MP3` ou `M4A`).
   * *Opcional:* marque **Legendas** para selecionar idioma e modo (embutida ou `.srt`), selecione **Cookies** se o vídeo exigir login, ou clique em **Streams** para escolher IDs específicos da tabela técnica.
4. Clique em **Baixar** (ou pressione `Enter` no campo de URL) — escolha a pasta e o nome final na janela nativa **Salvar como** do Windows.
5. Ao concluir, utilize os botões **Abrir** ou **Mostrar na pasta**.

> **Dica sobre Cookies no Windows:** versões recentes do Chrome e do Edge utilizam *App-Bound Encryption* e travam o arquivo de cookies enquanto o navegador está aberto. Caso precise baixar vídeos restritos por login, dê preferência ao **Firefox** na opção `Cookies` (funciona mesmo aberto), feche o Chrome/Edge antes de iniciar, ou exporte um arquivo `cookies.txt` e selecione `Cookies: Arquivo...`.

---

## Licença

Distribuído sob a licença **MIT**. Consulte o arquivo [LICENSE](LICENSE) para mais informações.
