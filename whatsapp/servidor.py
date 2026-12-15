"""Servidor do robô.  Rodar:  python -m whatsapp.servidor   (porta 8000)

Endereços:
  GET/POST /webhook/whatsapp     – cadastrar na Meta (WhatsApp > Configuração > Webhook)
  POST     /webhook/mercadopago  – avisos de pagamento
  GET      /simular-pagamento    – só no modo de simulação
"""
import hashlib
import hmac
import os

from flask import Flask, abort, request

from . import bot, config, db, pagamentos
from .planos import PLANOS

app = Flask(__name__)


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


def _avisar_ativacao(res):
    if res:
        tel, plano = res
        s = db.situacao(tel)
        bot.wa.texto(tel, f"✅ Pagamento confirmado! Plano {PLANOS[plano]['nome']} ativo até "
                          f"{bot._data(s['ativo_ate'])}. Pode mandar seus vídeos. 🎬")


@app.post("/webhook/mercadopago")
def mercadopago():
    d = request.get_json(silent=True) or {}
    tipo = d.get("type") or request.args.get("type") or request.args.get("topic")
    pid = (d.get("data") or {}).get("id") or request.args.get("data.id") or request.args.get("id")
    if tipo == "payment" and pid:
        _avisar_ativacao(pagamentos.confirmar(pagamentos.consultar(str(pid))))
    return "ok"


@app.get("/simular-pagamento")
def simular_pagamento():
    if config.MODO == "real":
        abort(404)
    ref = request.args["ref"]
    plano = ref.split("|")[1]
    _avisar_ativacao(pagamentos.confirmar({"id": "sim-" + ref.split("|")[2], "status": "approved",
                                           "ref": ref, "valor": PLANOS[plano]["preco"]}))
    return "Pagamento simulado aprovado. Pode fechar esta página."


def criar_app():
    db.iniciar()
    bot.iniciar_trabalhador()
    return app


if __name__ == "__main__":
    criar_app().run(host="0.0.0.0", port=int(os.environ.get("PORT", 8000)))
