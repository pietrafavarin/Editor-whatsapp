# Pronto: editor automático de vídeos pelo WhatsApp

> *Grave. Tá pronto.* Identidade visual (logo, cores e fontes) na pasta `marca/` e `fontes/`.

Transforma um vídeo bruto (você falando para a câmera) em vídeos prontos para postar:

- **Corta silêncios** e pausas longas
- **Corta vícios de linguagem** ("hã", "é,", "tipo,", "né,", "então,")
- **Zoom alternado** a cada corte, para disfarçar o corte
- **Legenda animada** com a palavra falada em destaque, no estilo Reels/TikTok
- **Texto de gancho** nos 3 primeiros segundos
- **4 formatos de uma vez:** 9:16 (Reels, TikTok, Shorts, Stories), 4:5 (feed), 1:1 e 16:9 (YouTube, LinkedIn)
- Reenquadramento automático: corta as bordas ou usa fundo desfocado, conforme o caso
- **Música de fundo** que abaixa sozinha quando você fala
- Áudio normalizado no volume padrão das redes (-14 LUFS)
- Também gera a legenda `.srt` e a transcrição em texto

Tudo roda no computador, sem custo por vídeo.

## Instalação

Requisitos: Python 3.10+ e ffmpeg (`brew install ffmpeg` no Mac; `sudo apt install ffmpeg` no Linux).

```bash
pip install -r requirements.txt
```

Na primeira execução, o modelo de transcrição (Whisper, cerca de 500 MB) é baixado automaticamente.

## Uso pelo navegador

```bash
python app.py
```

Abra http://localhost:5000, arraste o vídeo, escolha as opções e clique em **Gerar vídeos**.

## Uso pela linha de comando

```bash
python editar.py meu_video.mp4 --titulo "3 erros que todo mundo comete" --saida pronto
python editar.py meu_video.mp4 --formatos reels,youtube --cor verde --pausa-max 0.6 --musica fundo.mp3
python editar.py --help   # todas as opções
```

## Estrutura

| Arquivo | Função |
|---|---|
| `editor/transcribe.py` | Fala para texto, com o tempo de cada palavra |
| `editor/cortes.py` | Decide o que cortar (silêncios, vícios) |
| `editor/legendas.py` | Legenda animada (.ass) e .srt |
| `editor/render.py` | ffmpeg: montagem, zoom, formatos, música |
| `editor/pipeline.py` | Junta tudo |
| `app.py`, `web/index.html` | Interface web |

## Próximos passos

1. Enquadramento que segue o rosto (detecção facial) no lugar da posição fixa
2. Roteiro e legenda do post gerados por IA no seu tom
3. Clone de voz e avatar via API (ElevenLabs, HeyGen etc.) para gerar vídeos sem gravar
4. Cortes automáticos de vídeos longos em vários clipes curtos
5. B-roll e emojis automáticos; agendamento de posts
