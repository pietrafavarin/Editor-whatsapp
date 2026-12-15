#!/usr/bin/env python3
"""Interface web: python app.py  ->  abra http://localhost:5000"""
import json
import os
import threading
import traceback
import uuid

from flask import Flask, abort, jsonify, request, send_from_directory

from editor.pipeline import processar
from editor.render import FORMATOS

BASE = os.path.dirname(os.path.abspath(__file__))
JOBS_DIR = os.path.join(BASE, "trabalhos")
os.makedirs(JOBS_DIR, exist_ok=True)

app = Flask(__name__, static_folder=None)
app.config["MAX_CONTENT_LENGTH"] = 2 * 1024 ** 3  # 2 GB
jobs: dict[str, dict] = {}
fila = threading.Semaphore(1)  # um vídeo por vez (CPU)


def _rodar(job_id, entrada, opcoes):
    job = jobs[job_id]
    pasta = os.path.join(JOBS_DIR, job_id)
    try:
        job.update(etapa="Na fila", pct=0)
        with fila:
            rel = processar(entrada, pasta, progresso=lambda e, p: job.update(etapa=e, pct=p), **opcoes)
        job.update(status="pronto", relatorio=rel)
    except Exception as e:  # noqa: BLE001
        traceback.print_exc()
        job.update(status="erro", erro=str(e)[-800:])


@app.get("/")
def index():
    return send_from_directory(os.path.join(BASE, "web"), "index.html")


@app.get("/api/formatos")
def formatos():
    return jsonify({k: v["nome"] for k, v in FORMATOS.items()})


@app.post("/api/processar")
def criar():
    video = request.files.get("video")
    if not video or not video.filename:
        return jsonify(erro="Envie um vídeo."), 400
    job_id = uuid.uuid4().hex[:12]
    pasta = os.path.join(JOBS_DIR, job_id)
    os.makedirs(pasta)
    ext = os.path.splitext(video.filename)[1].lower() or ".mp4"
    entrada = os.path.join(pasta, "bruto" + ext)
    video.save(entrada)

    f = request.form
    formatos_sel = [x for x in f.getlist("formatos") if x in FORMATOS] or list(FORMATOS)
    opcoes = dict(
        formatos=formatos_sel,
        titulo=(f.get("titulo") or "").strip() or None,
        pausa_max=float(f.get("pausa_max", 0.35)),
        cortar_vicios=f.get("cortar_vicios") == "on",
        zoom=1.12 if f.get("zoom") == "on" else 1.0,
        destaque=f.get("cor", "amarelo"),
        maiusculas=f.get("maiusculas") == "on",
        legenda=f.get("legenda") == "on",
        foco_x=float(f.get("foco_x", 0.5)),
        modo=f.get("modo", "auto"),
        modelo=f.get("modelo", "small"),
    )
    musica = request.files.get("musica")
    if musica and musica.filename:
        caminho = os.path.join(pasta, "musica" + (os.path.splitext(musica.filename)[1] or ".mp3"))
        musica.save(caminho)
        opcoes["musica"] = caminho

    jobs[job_id] = {"status": "processando", "etapa": "Enviado", "pct": 0}
    threading.Thread(target=_rodar, args=(job_id, entrada, opcoes), daemon=True).start()
    return jsonify(id=job_id)


@app.get("/api/status/<job_id>")
def status(job_id):
    job = jobs.get(job_id)
    if job is None:
        rel = os.path.join(JOBS_DIR, job_id, "relatorio.json")
        if os.path.exists(rel):
            with open(rel, encoding="utf-8") as fh:
                return jsonify(status="pronto", pct=100, relatorio=json.load(fh))
        abort(404)
    return jsonify(job)


@app.get("/arquivos/<job_id>/<path:nome>")
def arquivo(job_id, nome):
    if not job_id.isalnum():
        abort(404)
    download = request.args.get("baixar") == "1"
    return send_from_directory(os.path.join(JOBS_DIR, job_id), nome, as_attachment=download)


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)), debug=False, threaded=True)
