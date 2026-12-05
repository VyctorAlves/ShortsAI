# ShortsAI

![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-backend-009688?logo=fastapi&logoColor=white)
![FFmpeg](https://img.shields.io/badge/FFmpeg-v%C3%ADdeo-007808?logo=ffmpeg&logoColor=white)
![Windows](https://img.shields.io/badge/Windows-10%20%2F%2011-0078D4)

**Ferramenta local para transformar vídeos longos em Shorts verticais com transcrição automática, seleção de trechos e legendas sincronizadas.**

O ShortsAI foi concebido como um projeto de uso pessoal e aprendizado em processamento audiovisual, reconhecimento de fala e desenvolvimento web. O objetivo é reduzir o trabalho manual de edição utilizando modelos de transcrição já existentes e um algoritmo de seleção de cortes em Python.

Não exige Ollama, Llama, Qwen, hospedagem externa ou APIs pagas de IA.

## Índice

- [Funcionalidades](#funcionalidades)
- [Arquitetura](#arquitetura)
- [Requisitos](#requisitos)
- [Instalação no Windows](#instalação-no-windows)
- [Configuração do modelo Whisper](#configuração-do-modelo-whisper)
- [Como utilizar](#como-utilizar)
- [Estrutura do projeto](#estrutura-do-projeto)
- [Solução de problemas](#solução-de-problemas)
- [Limitações e próximos passos](#limitações-e-próximos-passos)
- [Uso responsável e créditos](#uso-responsável-e-créditos)

## Funcionalidades

- Importação de vídeos autorizados por link individual do YouTube ou arquivo local.
- Transcrição local com Faster Whisper (português, inglês ou detecção automática).
- Seleção automática de trechos com base em transcrição, palavras-chave, ganchos, continuidade e energia do áudio.
- Configuração da quantidade de cortes (1 a 10) e da duração (10 a 180 segundos).
- Pontuação editorial, títulos sugeridos e hashtags extraídas do conteúdo.
- Renderização vertical em MP4, 1080 × 1920 (9:16).
- Enquadramento central ou preservação da imagem com barras pretas.
- Legendas sincronizadas com destaque de palavras.
- Histórico, pré-visualização e download dos resultados na interface web.
- Processamento local por CPU e fila de tarefas.

A pontuação dos cortes é uma heurística editorial, não uma previsão de visualizações ou garantia de viralização.

## Arquitetura

```mermaid
flowchart TD
    A[Link autorizado ou arquivo local] --> B[FastAPI e fila de processamento]
    B --> C[Importação por yt-dlp quando necessário]
    C --> D[FFmpeg: extração do áudio]
    D --> E[Faster Whisper: transcrição e timestamps]
    E --> F[Algoritmo Python: seleção de trechos]
    F --> G[FFmpeg: renderização e legendas ASS]
    G --> H[Pré-visualização e download de MP4]
    B --> I[(SQLite: histórico e estado)]
```

| Tecnologia | Responsabilidade |
| --- | --- |
| HTML, CSS e JavaScript | Interface web |
| Python | Lógica e processamento |
| FastAPI e Uvicorn | API REST e servidor local |
| Faster Whisper / CTranslate2 | Reconhecimento automático de fala |
| FFmpeg e FFprobe | Extração, inspeção e edição audiovisual |
| yt-dlp | Importação autorizada por link |
| SQLite | Histórico de projetos |

A seleção de cortes não usa um modelo de linguagem. O algoritmo avalia janelas de fala, densidade de palavras, ganchos, marcadores narrativos, pontuação, diversidade lexical e energia relativa do áudio, evitando trechos excessivamente sobrepostos.

## Requisitos

- Windows 10 ou 11 de 64 bits (procedimento documentado para Windows).
- Python 3.12 x64, com o Python Launcher (`py`).
- FFmpeg e FFprobe disponíveis no PATH, com suporte a `libx264` e `libass`.
- Espaço livre para o modelo, os vídeos temporários e os cortes gerados.
- Conexão com a internet para instalar dependências, baixar modelos e importar vídeos por link.
- Git, se desejar clonar o repositório; VS Code é opcional.

Como referência, recomenda-se 8 GB de RAM ou mais, preferencialmente 16 GB para vídeos longos e modelos maiores. Não se trata de um requisito mínimo aferido por benchmark. A versão foi utilizada em um computador com Ryzen 5 5500, RX 7600 e 24 GB de RAM. O pipeline atual utiliza CPU, inclusive em computadores com GPU AMD ou NVIDIA.

## Instalação no Windows

### 1. Obter o código

Na página do repositório, clique em **Code → Download ZIP** e extraia os arquivos. Alternativamente, copie a URL HTTPS em **Code** e execute:

```powershell
git clone URL_DO_REPOSITORIO
cd ShortsAI
```

Substitua `URL_DO_REPOSITORIO` pelo endereço real. Se usar o ZIP, abra a pasta que contém `requirements.txt`, `instalar.bat` e `iniciar.bat` no VS Code ou PowerShell.

### 2. Instalar o Python

Baixe o Python 3.12 de 64 bits em [python.org](https://www.python.org/downloads/). Inclua o Python Launcher durante a instalação. Abra um novo terminal e confirme:

```powershell
py -3.12 --version
```

### 3. Instalar o FFmpeg

Baixe uma build Essentials para Windows em [Gyan.dev](https://www.gyan.dev/ffmpeg/builds/) (indicado na [página oficial do FFmpeg](https://ffmpeg.org/download.html)). Extraia o arquivo e localize a pasta `bin`, que contém `ffmpeg.exe` e `ffprobe.exe`.

1. Pesquise no Windows por **Editar as variáveis de ambiente da sua conta**.
2. Selecione a variável de usuário `Path` e clique em **Editar → Novo**.
3. Adicione o caminho completo da pasta `bin`.
4. Feche e abra novamente o terminal e o VS Code.

Verifique:

```powershell
ffmpeg -version
ffprobe -version
```

### 4. Criar o ambiente virtual e instalar as bibliotecas

Na raiz do projeto, execute os comandos abaixo no PowerShell. A restrição de PyAV evita uma incompatibilidade conhecida do Faster Whisper 1.2.1 com PyAV 19; veja a seção de solução de problemas.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt "av<19"
.\.venv\Scripts\python.exe -m pip check
```

O arquivo `instalar.bat` também cria o ambiente virtual e instala as dependências de `requirements.txt`. Se utilizar esse script, certifique-se de que `av<19` consta em `requirements.txt` enquanto o Faster Whisper utilizado exigir o argumento `metadata_errors`.

Não é necessário ativar o ambiente virtual nem alterar a política de execução do PowerShell. Em uma instalação já funcional, não recrie o ambiente sem necessidade.

## Configuração do modelo Whisper

### Opção A — Download automático

O modelo padrão é `base`. Na primeira transcrição, os arquivos são baixados e armazenados em `storage/models/` (considerando a configuração padrão de armazenamento).

É possível escolher outro modelo no terminal antes de iniciar o servidor:

```powershell
$env:SHORTSAI_WHISPER = 'base'
```

| Modelo multilíngue | Tamanho aproximado dos pesos | Característica |
| --- | ---: | --- |
| tiny | 75 MB | Menor consumo e precisão inferior |
| base | 145 MB | Padrão do projeto |
| small | 465 MB | Alternativa para melhorar as legendas |
| medium | 1,5 GB | Mais pesado, potencialmente mais preciso |

Os tamanhos são aproximados e não incluem todos os arquivos auxiliares. A qualidade depende do áudio, idioma e modelo. Um modelo maior pode exigir mais memória e tempo de processamento.

### Opção B — Download manual (conexão instável)

O modelo precisa estar no formato Faster Whisper/CTranslate2, não no formato `.pt` do Whisper original ou `.gguf` de modelos de linguagem.

Crie a pasta `models/whisper-base` dentro do projeto. Baixe os quatro arquivos do [repositório Systran/faster-whisper-base](https://huggingface.co/Systran/faster-whisper-base/tree/main):

- [model.bin](https://huggingface.co/Systran/faster-whisper-base/resolve/main/model.bin)
- [config.json](https://huggingface.co/Systran/faster-whisper-base/resolve/main/config.json)
- [tokenizer.json](https://huggingface.co/Systran/faster-whisper-base/resolve/main/tokenizer.json)
- [vocabulary.txt](https://huggingface.co/Systran/faster-whisper-base/resolve/main/vocabulary.txt)

Salve com os nomes exatos, sem extensões duplicadas como `config.json.txt`. A pasta deve ficar assim:

```text
models/
└── whisper-base/
    ├── model.bin
    ├── config.json
    ├── tokenizer.json
    └── vocabulary.txt
```

Na raiz do projeto, configure o caminho e teste o carregamento offline:

```powershell
$env:SHORTSAI_WHISPER = (Resolve-Path '.\models\whisper-base').Path
.\.venv\Scripts\python.exe -c "import os; from faster_whisper import WhisperModel; WhisperModel(os.environ['SHORTSAI_WHISPER'], device='cpu', compute_type='int8', local_files_only=True); print('Modelo carregado com sucesso!')"
```

Para salvar a configuração no perfil do usuário Windows (opcional):

```powershell
[Environment]::SetEnvironmentVariable('SHORTSAI_WHISPER', $env:SHORTSAI_WHISPER, 'User')
```

Se guardar o modelo em outra pasta, ajuste o caminho de acordo com a localização real dos arquivos. Não é necessário enviar os pesos do Whisper ao GitHub.

### 5. Iniciar o servidor

No mesmo terminal em que configurou o modelo:

```powershell
.\iniciar.bat
```

Alternativamente:

```powershell
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

Abra [http://127.0.0.1:8000](http://127.0.0.1:8000) no navegador. Para encerrar o servidor, pressione `Ctrl+C` no terminal.

## Como utilizar

1. Cole um link individual do YouTube cuja obtenção e edição sejam autorizadas, ou selecione um arquivo local com vídeo e áudio.
2. Escolha a quantidade de Shorts, duração mínima e máxima, idioma, enquadramento e opção de legendas.
3. Confirme que possui autorização para utilizar o conteúdo.
4. Clique no botão de geração e acompanhe o processamento.
5. Revise os cortes e as legendas; baixe os MP4 desejados.

Para o primeiro teste, utilize um vídeo curto (2 a 5 minutos) com falas claras e configure, por exemplo, 3 cortes de 20 a 60 segundos. Em vídeos longos, a importação, transcrição e renderização podem levar mais tempo. Um projeto pode produzir menos cortes do que o solicitado.

O vídeo obtido por link é armazenado temporariamente e removido após processamento bem-sucedido; em caso de erro, pode permanecer no disco. Arquivos locais importados, transcrições e resultados são mantidos no armazenamento do projeto. Excluir um projeto pela interface também apaga seus arquivos. Depois de instalar as bibliotecas e o modelo, vídeos locais podem ser processados offline.

## Estrutura do projeto

```text
ShortsAI/
├── backend/
│   ├── __init__.py
│   ├── main.py              # API, fila de tarefas e histórico SQLite
│   ├── pipeline.py          # Transcrição, legendas e renderização
│   ├── ranking.py           # Algoritmo de seleção de cortes
│   ├── youtube_import.py    # Importação por link
│   └── static/
│       ├── index.html
│       ├── style.css
│       └── app.js
├── tests/
├── models/                  # Opcional: modelos baixados manualmente
├── storage/                 # Gerado em execução; não versionar
├── .venv/                   # Ambiente virtual; não versionar
├── .gitignore
├── requirements.txt
├── instalar.bat
├── iniciar.bat
└── README.md
```

### Configurações opcionais

| Variável de ambiente | Finalidade |
| --- | --- |
| `SHORTSAI_WHISPER` | Nome do modelo ou caminho de uma pasta local |
| `SHORTSAI_STORAGE` | Diretório de armazenamento (padrão: `storage/`) |
| `SHORTSAI_FFMPEG` | Nome ou caminho do executável FFmpeg |
| `SHORTSAI_FFPROBE` | Nome ou caminho do executável FFprobe |

## Solução de problemas

| Erro ou sintoma | Orientação |
| --- | --- |
| `ffmpeg` não reconhecido | Confira o PATH e abra novamente o terminal. |
| `python.exe` do `.venv` não encontrado | Abra a raiz correta e crie o ambiente virtual. |
| `DECRYPTION_FAILED_OR_BAD_RECORD_MAC` | Teste outra conexão ou faça o download manual do modelo. Não desative a verificação TLS. |
| `CAS Client Error` / `error decoding response body` | Teste `$env:HF_HUB_DISABLE_XET = '1'` antes de iniciar ou use o modelo local. |
| `open() got an unexpected keyword argument 'metadata_errors'` | Com Faster Whisper 1.2.1, use PyAV anterior à versão 19. |
| `Nenhuma fala reconhecida` | Confira o áudio e idioma; verifique a configuração de VAD e se há cache de transcrição vazio. |
| `Failed to fetch` | Confirme que o servidor está ativo e verifique o terminal. |
| Importação do YouTube falha | Confira a autorização, o link, a conexão e a versão de yt-dlp. Alguns vídeos não podem ser importados. |
| Legendas com palavras incorretas | Selecione o idioma correto, teste modelo maior e revise os resultados antes de publicar. |

Para corrigir a incompatibilidade de PyAV em um ambiente novo ou que apresente o erro correspondente:

```powershell
.\.venv\Scripts\python.exe -m pip install "av<19"
```

Referência: [Faster Whisper — issue #1589](https://github.com/SYSTRAN/faster-whisper/issues/1589). A restrição é uma medida de compatibilidade documentada, não um teste de instalação limpa deste repositório. Não é necessário alterar bibliotecas dentro de `.venv` em uma instalação nova com versões compatíveis.

Na versão corrigida do `backend/pipeline.py`, o filtro `vad_filter` foi desativado porque descartava todas as falas no teste realizado. A função `process()` também foi ajustada para ignorar transcrições vazias e salvar o cache somente quando há segmentos. Confirme que essas correções estão presentes no código publicado. Para experimentar maior precisão, ajuste `beam_size` de 3 para 5 em `model.transcribe`; o resultado varia e o processamento pode ficar mais lento.

Caso faça alterações no pipeline, verifique a sintaxe antes de reiniciar:

```powershell
.\.venv\Scripts\python.exe -m py_compile backend/pipeline.py
```

## Testes

Os testes existentes cobrem partes da lógica de seleção, renderização e API. Para executá-los (dependências adicionais de desenvolvimento):

```powershell
.\.venv\Scripts\python.exe -m pip install pytest httpx
.\.venv\Scripts\python.exe -m pytest -q
```

O fluxo principal foi validado em uso local no Windows, após ajustes de dependências e transcrição. A instalação limpa com todas as versões mais recentes, outros sistemas operacionais e todos os tipos de vídeo não foi validada. Os testes sintéticos não medem a precisão da transcrição real.

## Limitações e próximos passos

- [x] Importação por arquivo e link autorizado.
- [x] Transcrição local e seleção heurística de cortes.
- [x] Renderização vertical e legendas automáticas.
- [ ] Melhorar a precisão das legendas e permitir correção manual.
- [ ] Rastreamento de rostos e enquadramento do locutor.
- [ ] Aceleração de processamento por GPU.
- [ ] Editor integrado e remoção opcional de silêncios.
- [ ] Publicação e agendamento pelo YouTube Data API.

A importação por link usa resolução de até 720p, enquanto a saída é renderizada em 1080 × 1920; aumentar a resolução de saída não recupera detalhes ausentes na fonte. Não há garantia de funcionamento de todos os links, precisão perfeita das legendas, identificação de emoções ou viralização. A ferramenta não publica vídeos automaticamente nesta versão.

## Uso responsável e créditos

Utilize apenas vídeos próprios ou conteúdos cuja obtenção, edição e publicação sejam permitidas, observando direitos autorais, licenças e os [Termos de Serviço do YouTube](https://www.youtube.com/t/terms). O uso pessoal não dispensa essas condições. Revise os cortes antes de publicar para preservar o contexto das falas.

O ShortsAI foi criado para execução local e não possui autenticação de usuários. Não exponha o servidor diretamente à internet. Não publique modelos, vídeos, transcrições, dados pessoais, credenciais, bancos de dados ou ambientes virtuais no repositório.

### Declaração de uso de inteligência artificial

A concepção do ShortsAI, a definição de seus objetivos e funcionalidades, a configuração do ambiente e a validação prática do sistema foram conduzidas pelo responsável pelo projeto. Ferramentas de inteligência artificial generativa foram utilizadas como apoio ao desenvolvimento da interface (HTML, CSS). O projeto também integra o modelo de reconhecimento de fala Whisper como parte de seu funcionamento.

### Tecnologias de terceiros

- [Faster Whisper](https://github.com/SYSTRAN/faster-whisper)
- [Whisper](https://github.com/openai/whisper)
- [FFmpeg](https://ffmpeg.org/)
- [yt-dlp](https://github.com/yt-dlp/yt-dlp)
- [FastAPI](https://fastapi.tiangolo.com/)

Cada dependência segue sua própria licença. A licença do código do ShortsAI deve ser definida pelo responsável pelo repositório antes de autorizar sua reutilização ou redistribuição.
