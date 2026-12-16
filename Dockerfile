FROM python:3.12-slim

# ffmpeg (edição); a fonte da legenda (Bricolage Grotesque) vem na pasta fontes/
RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg fontconfig tzdata \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# baixa o modelo de transcrição na construção, para o primeiro vídeo não demorar
ENV HF_HUB_DISABLE_XET=1 HF_HOME=/opt/modelos
RUN python -c "from faster_whisper import WhisperModel; WhisperModel('small', device='cpu', compute_type='int8')"

COPY editor ./editor
COPY whatsapp ./whatsapp
COPY fontes ./fontes
COPY marca ./marca

# banco de dados, backups e vídeos temporários ficam neste volume
ENV DADOS_DIR=/dados PORT=8000 PYTHONUNBUFFERED=1
VOLUME /dados
EXPOSE 8000
HEALTHCHECK --interval=60s --timeout=5s CMD python -c "import urllib.request,os; urllib.request.urlopen(f'http://localhost:{os.environ[\"PORT\"]}/saude')"
CMD ["python", "-m", "whatsapp.servidor"]
