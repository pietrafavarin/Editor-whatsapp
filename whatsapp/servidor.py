"""Servidor do robô.  Rodar:  python -m whatsapp.servidor   (porta 8000)

Endereços:
  GET/POST /webhook/whatsapp     – cadastrar na Meta (WhatsApp > Configuração > Webhook)
  POST     /webhook/mercadopago  – avisos de pagamento
  GET      /painel               – painel de administração (usuário admin + PAINEL_SENHA)
  GET      /termos               – termos de uso
  GET      /privacidade          – política de privacidade (link pedido pela Meta)
  GET      /saude                – para o serviço de hospedagem saber que está no ar
  GET      /simular-pagamento    – só no modo de simulação
"""
import hashlib
import hmac
import os
import threading
import time
from datetime import datetime

from flask import Flask, abort, request

from . import bot, config, db, pagamentos
from .painel import painel
from .privacidade import privacidade
from .termos import termos

app = Flask(__name__)
app.register_blueprint(painel)
app.register_blueprint(privacidade)
app.register_blueprint(termos)


@app.get("/saude")
def saude():
    return {"ok": True, "fila": bot.fila.qsize()}


@app.get("/webhook/whatsapp")
def verificar():
    # A Meta chama isto uma vez para confirmar que o endereço é seu
    if (request.args.get("hub.mode") == "subscribe"
            and request.args.get("hub.verify_token") == config.WA_VERIFY_TOKEN):
        return request.args.get("hub.challenge", "")
    abort(403)


def _assinatura_ok():
    if not config.WA_APP_SECRET:
        return config.MODO != "real"  # em produção a assinatura é obrigatória
    esperado = "sha256=" + hmac.new(config.WA_APP_SECRET.encode(), request.get_data(),
                                    hashlib.sha256).hexdigest()
    return hmac.compare_digest(esperado, request.headers.get("X-Hub-Signature-256", ""))


@app.post("/webhook/whatsapp")
def receber():
    if not _assinatura_ok():
        abort(403)
    dados = request.get_json(silent=True) or {}
    for entrada in dados.get("entry", []):
        for mudanca in entrada.get("changes", []):
            valor = mudanca.get("value", {})
            nomes = {c.get("wa_id"): c.get("profile", {}).get("name") for c in valor.get("contacts", [])}
            for msg in valor.get("messages", []):
                if db.mensagem_nova(msg["id"], msg["from"]):
                    try:
                        bot.receber(msg, nomes.get(msg["from"]))
                    except Exception as e:  # noqa: BLE001
                        app.logger.exception(e)
    return "ok"  # responder rápido; a edição roda na fila


def _confirmar(pag):
    res = pagamentos.confirmar(pag)
    if res:
        bot.avisar_ativacao(*res)


@app.post("/webhook/mercadopago")
def mercadopago():
    d = request.get_json(silent=True) or {}
    tipo = d.get("type") or request.args.get("type") or request.args.get("topic")
    pid = (d.get("data") or {}).get("id") or request.args.get("data.id") or request.args.get("id")
    if tipo == "payment" and pid:
        # o aviso só diz "algo mudou"; o status real é consultado direto no Mercado Pago
        _confirmar(pagamentos.consultar(str(pid)))
    return "ok"


@app.get("/simular-pagamento")
def simular_pagamento():
    if config.MODO == "real":
        abort(404)
    ref = request.args["ref"]
    preco = pagamentos._produto(ref.split("|")[1])[0]
    _confirmar({"id": "sim-" + ref.split("|")[2], "status": "approved", "ref": ref, "valor": preco})
    return "Pagamento simulado aprovado. Pode fechar esta página."


def _agendador():
    """Roda lembretes, limpeza e backup uma vez por dia, na HORA_ROTINA."""
    ultimo = None
    while True:
        agora = datetime.now()
        if agora.hour == config.HORA_ROTINA and ultimo != agora.date():
            ultimo = agora.date()
            try:
                print("Rotina diária:", bot.rotina_diaria(), flush=True)
            except Exception as e:  # noqa: BLE001
                print("Rotina diária falhou:", e, flush=True)
        time.sleep(300)


def criar_app(agendar=True):
    db.iniciar()
    bot.iniciar_trabalhador()
    if agendar:
        threading.Thread(target=_agendador, daemon=True).start()
    return app


if __name__ == "__main__":
    porta = int(os.environ.get("PORT", 8000))
    try:
        from waitress import serve  # servidor de produção (um processo só: a fila vive nele)
        print(f"Robô no ar na porta {porta} (modo {config.MODO})", flush=True)
        serve(criar_app(), host="0.0.0.0", port=porta, threads=8)
    except ImportError:
        criar_app().run(host="0.0.0.0", port=porta, threaded=True)
