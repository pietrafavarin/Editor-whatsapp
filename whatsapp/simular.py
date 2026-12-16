"""Simula uma conversa completa sem WhatsApp real:  python -m whatsapp.simular VIDEO [VIDEO2]"""
import json
import os
import sys
import time

from . import bot, config
from .servidor import criar_app

TEL = "5511988887777"
n = 0


def mensagem(tipo, **conteudo):
    global n
    n += 1
    msg = {"from": TEL, "id": f"wamid.SIM{n}", "timestamp": str(int(time.time())), "type": tipo, tipo: conteudo}
    return {"object": "whatsapp_business_account", "entry": [{"changes": [{"field": "messages", "value": {
        "messaging_product": "whatsapp", "contacts": [{"wa_id": TEL, "profile": {"name": "Maria Teste"}}],
        "messages": [msg]}}]}]}


def main(videos):
    app = criar_app(agendar=False).test_client()
    log = os.path.join(config.DADOS, "saida", "mensagens.jsonl")
    lidas = 0

    def enviar(payload, rotulo):
        nonlocal lidas
        print(f"\n>>> CLIENTE: {rotulo}")
        assert app.post("/webhook/whatsapp", json=payload).status_code == 200
        bot.fila.join()
        with open(log, encoding="utf-8") as f:
            linhas = f.readlines()[lidas:]
        lidas += len(linhas)
        for l in linhas:
            d = json.loads(l)
            corpo = d.get("texto") or f"[{d['tipo']}: {d['arquivo']} {d.get('mb', '')}MB] {d.get('legenda', '')}"
            print("<<< ROBÔ:", corpo.replace("\n", "\n           "))

    assert app.get(f"/webhook/whatsapp?hub.mode=subscribe&hub.verify_token={config.WA_VERIFY_TOKEN}"
                   "&hub.challenge=123").data == b"123"
    print("Verificação do webhook: ok")
    enviar(mensagem("text", body="Oi"), "Oi")
    enviar(mensagem("video", id=videos[0], caption="Testei na franja"), "(vídeo 1, grátis)")
    p = mensagem("video", id=videos[0], caption="")
    enviar(p, "(vídeo 2, grátis)")
    enviar(p, "(mesma mensagem reenviada pela Meta: deve ser ignorada)")
    enviar(mensagem("video", id=videos[0]), "(vídeo 3: grátis acabou)")
    enviar(mensagem("text", body="assinar"), "assinar")
    enviar(mensagem("text", body="cartão"), "cartão")
    enviar(mensagem("text", body="anual"), "anual")
    enviar(mensagem("text", body="maria@exemplo.com"), "maria@exemplo.com")
    # cliente põe o cartão: o link simulado faz o papel do Mercado Pago
    with open(log, encoding="utf-8") as f:
        link = [json.loads(l)["texto"] for l in f if "simular-assinatura" in l][-1]
    url = next(x for x in link.split() if "simular-assinatura" in x).replace(config.URL_PUBLICA, "")
    print("\n>>> CLIENTE: (assina pelo link, com cartão)")
    print("    página:", app.get(url).data.decode())
    with open(log, encoding="utf-8") as f:
        linhas = f.readlines()[lidas:]
    lidas += len(linhas)
    for l in linhas:
        print("<<< ROBÔ:", json.loads(l).get("texto", "").replace("\n", "\n           "))
    enviar(mensagem("text", body="plano"), "plano")
    enviar(mensagem("video", id=videos[-1], caption="Meu primeiro microfone #todos"),
           "(vídeo do microfone com '#todos' e texto de gancho)")
    enviar(mensagem("video", id=videos[0], caption="Testei na franja"), "(vídeo da franja de novo)")
    enviar(mensagem("text", body="corrigir Goku por gloss"), "corrigir Goku por gloss")
    enviar(mensagem("text", body="cor verde"), "cor verde")
    enviar(mensagem("text", body="refazer"), "refazer")
    enviar(mensagem("text", body="cancelar"), "cancelar")
    enviar(mensagem("text", body="plano"), "plano")


if __name__ == "__main__":
    main(sys.argv[1:])
