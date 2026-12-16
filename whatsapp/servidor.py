"""Servidor do robô.  Rodar:  python -m whatsapp.servidor   (porta 8000)

Endereços:
  GET/POST /webhook/whatsapp     – cadastrar na Meta (WhatsApp > Configuração > Webhook)
  POST     /webhook/mercadopago  – avisos de pagamento
  GET      /painel               – painel de administração (usuário admin + PAINEL_SENHA)
  GET      /termos               – termos de uso
  GET      /privacidade          – política de privacidade (link pedido pela Meta)
  GET      /saude                – para o serviço de hospedagem saber que está no ar
  GET      /obrigado             – página de volta depois de pagar
  GET      /simular-pagamento    – só no modo de simulação (pagamento único)
  GET      /simular-assinatura   – só no modo de simulação (assinatura no cartão)
"""
import hashlib
import hmac
import os
import threading
import time
from datetime import datetime

from flask import Flask, abort, request

from . import bot, config, db, pagamentos
from .marca import CABECA, TOPO, marca
from .painel import painel
from .planos import preco
from .privacidade import privacidade
from .site import site
from .termos import termos

app = Flask(__name__)
app.register_blueprint(marca)
app.register_blueprint(painel)
app.register_blueprint(privacidade)
app.register_blueprint(termos)
app.register_blueprint(site)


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


def _confirmar(pag, conferir_valor=True):
    res = pagamentos.confirmar(pag, conferir_valor)
    if res:
        bot.avisar_ativacao(*res)


def _assinatura_mudou(ass):
    res = pagamentos.atualizar_assinatura(ass)
    if res:
        bot.avisar_assinatura(*res)


@app.post("/webhook/mercadopago")
def mercadopago():
    d = request.get_json(silent=True) or {}
    tipo = d.get("type") or request.args.get("type") or request.args.get("topic")
    pid = (d.get("data") or {}).get("id") or request.args.get("data.id") or request.args.get("id")
    if not pid:
        return "ok"
    pid = str(pid)
    if tipo == "payment":
        _confirmar(pagamentos.consultar(pid))
    elif tipo in ("subscription_preapproval", "preapproval"):
        _assinatura_mudou(pagamentos.consultar_assinatura(pid))
    elif tipo in ("subscription_authorized_payment", "authorized_payment"):
        cob = pagamentos.consultar_cobranca(pid)
        _assinatura_mudou(cob["assinatura"])
        # o valor da assinatura foi definido por nós na criação; se o preço mudar depois, ela continua valendo
        _confirmar(cob, conferir_valor=False)
    return "ok"


@app.get("/obrigado")
def obrigado():
    return ("<!DOCTYPE html><html lang='pt-BR'><meta charset='utf-8'><meta name='viewport' "
            "content='width=device-width, initial-scale=1'><title>Obrigado!</title>" + CABECA +
            "<body style='font-size:18px;line-height:1.5;text-align:center;padding:48px 20px'>"
            + TOPO.replace("<img ", "<img style='margin:0 auto 32px;display:block;height:40px;width:auto' ") +
            "<h1>Obrigado! 🎉</h1><p>Assim que o Mercado Pago confirmar, você recebe a mensagem no WhatsApp.</p>"
            "<p>Pode fechar esta página e voltar para a conversa.</p></body></html>")


@app.get("/simular-pagamento")
def simular_pagamento():
    if config.MODO == "real":
        abort(404)
    ref = request.args["ref"]
    _confirmar({"id": "sim-" + ref.split("|")[2], "status": "approved", "ref": ref,
                "valor": preco(ref.split("|")[1])})
    return "Pagamento simulado aprovado. Pode fechar esta página."


@app.get("/simular-assinatura")
def simular_assinatura():
    """Simula o cliente pôr o cartão: a assinatura é autorizada e a primeira cobrança aprovada."""
    if config.MODO == "real":
        abort(404)
    ref = request.args["ref"]
    nonce = ref.split("|")[2]
    _assinatura_mudou({"id": "sim-ass-" + nonce, "status": "authorized", "ref": ref})
    _confirmar({"id": "sim-cob-" + nonce, "status": "approved", "ref": ref, "valor": preco(ref.split("|")[1])})
    return "Assinatura simulada autorizada e primeira cobrança aprovada. Pode fechar esta página."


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
