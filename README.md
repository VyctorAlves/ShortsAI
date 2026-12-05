# ShortsAI — v0.2 (sem modelo de linguagem)

Estúdio local para transformar vídeos autorizados com fala em Shorts. FastAPI, HTML/CSS/JS, SQLite, faster-whisper CPU INT8 e FFmpeg. A seleção de trechos usa um algoritmo Python local: não depende de Ollama, Llama, Qwen, Node.js nem de APIs pagas. O link do YouTube é uma referência; importe o arquivo original autorizado. Não é um downloader de YouTube.

## Atualizando a v0.1

Encerre o servidor antigo com Ctrl+C. Extraia esta versão em outra pasta (recomendado), ou copie seus arquivos sobre a v0.1 sem apagar `storage` nem `.venv`. Se mantiver o ambiente virtual anterior e suas dependências estiverem instaladas, basta executar `iniciar.bat`. Se copiar uma instalação inteira para outra pasta, recrie o ambiente virtual com `instalar.bat`. Os projetos da versão anterior permanecem na pasta de armazenamento original.

## Windows 10/11 (64 bits)

1. Extraia o ZIP em uma pasta de trabalho, preferencialmente num HD com espaço livre.
2. Instale Python 3.12 x64, caso ainda não tenha: https://www.python.org/downloads/ (inclua o Python Launcher).
3. Instale FFmpeg com libx264 e libass. Uma opção: `winget install --id Gyan.FFmpeg -e`. Se não funcionar, siga https://ffmpeg.org/download.html e adicione a pasta bin ao PATH. Em novo terminal, confirme `ffmpeg -version` e `ffprobe -version`.
4. Abra a pasta do projeto no VS Code (Arquivo > Abrir Pasta). Execute `instalar.bat` (ou `cmd /c instalar.bat` no terminal PowerShell). Se pip perder a conexão, tente novamente: a instalação usa cache e tentativas adicionais.
5. Execute `iniciar.bat` (ou `cmd /c iniciar.bat`). Abra http://127.0.0.1:8000.
6. Importe um vídeo de 1–3 minutos com fala, escolha a duração e gere Shorts. No primeiro processamento o Whisper baixa o modelo `base` automaticamente, se ainda não estiver em cache. Esse modelo é menor que o `small` da v0.1. Depois de instalado e com o modelo em cache, o fluxo não precisa de internet.

O dashboard mostra FFmpeg, presença da biblioteca Whisper (não comprova que os pesos do modelo já foram baixados), modelo configurado e algoritmo local. Se os downloads falharem, tente outra conexão, sem desativar a validação de certificados. A transcrição usa CPU INT8 e a renderização usa CPU, evitando dependência de CUDA na RX 7600.

## Diretórios e configuração

- `backend/main.py`: API, SQLite, fila de um trabalhador.
- `backend/pipeline.py`: transcrição, análise de energia RMS, legendas ASS e renderização.
- `backend/ranking.py`: seleção de janelas de fala, pontuação e metadados extraídos da transcrição.
- `backend/static/`: interface.
- `storage/jobs/`: originais, transcrições e saídas MP4. Excluir um projeto apaga seus arquivos.
- `storage/models/`: cache Whisper.

Variáveis opcionais para definir na sessão PowerShell antes de iniciar:

```powershell
$env:SHORTSAI_STORAGE = 'D:\ShortsAI-storage'
$env:SHORTSAI_WHISPER = 'tiny'
cmd /c iniciar.bat
```

Use `tiny` para um download ainda menor, com menor precisão; `base` é o padrão; `small` é uma opção mais precisa e maior. Se já baixou o `small` da v0.1, selecione-o para reaproveitar o cache no mesmo armazenamento. `SHORTSAI_WHISPER` também pode apontar para uma pasta local de um modelo Whisper já convertido para CTranslate2, com todos os arquivos necessários. Um arquivo GGUF de LLM não serve. A instalação das dependências Python e o primeiro download do Whisper ainda exigem internet, salvo se os arquivos já estiverem disponíveis localmente.

Não exponha a API na internet; foi feita para uso individual em localhost.

## Como a seleção funciona

O algoritmo avalia janelas delimitadas pelos timestamps da transcrição: duração, densidade de fala, abertura com perguntas ou palavras de gancho, marcadores narrativos, vocabulário emocional, pontuação final, palavras de preenchimento, diversidade lexical e energia do áudio relativa à mediana do vídeo, quando medida. Evita trechos muito sobrepostos e cria títulos a partir de frases reais e hashtags a partir de termos presentes no conteúdo. O suporte textual é principalmente português e inglês.

A nota de 0 a 100 é uma heurística editorial, não uma previsão de viralização. Intensidade sonora não é reconhecimento de emoção, risada ou mudança de cena. A seleção não possui compreensão semântica de um modelo de linguagem. Revise os cortes antes de publicar.

## Limitações

- Importação manual de arquivo autorizado; link opcional guardado no histórico. Não baixa vídeos do YouTube e não publica automaticamente.
- Pode gerar menos cortes que o solicitado, dependendo da duração e dos trechos de fala. Não garante limites de frases perfeitos.
- Enquadramento central ou preservação com barras pretas; rastreamento de rostos e locutor não implementado.
- Não inclui editor de timeline, publicação OAuth, analytics, detecção de cenas, remoção automática de silêncios ou aceleração FFmpeg por GPU.
- Legendas por palavras com realce; precisão depende do Whisper. A transcrição é armazenada localmente. O áudio intermediário é removido ao fim da transcrição. Não há retomada de tarefas interrompidas nem cancelamento nesta versão.
- Para vídeos grandes, reserve espaço para importação, áudio, modelos e saídas. Limite de 8 GiB por arquivo.

## Testes

Instale pytest e httpx no ambiente virtual para executar `python -m pytest -q`. Os testes de lógica, API e FFmpeg usam dados sintéticos; não verificam a qualidade do Whisper nem a instalação Windows.
