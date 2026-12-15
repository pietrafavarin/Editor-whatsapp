"""Cobrança pelo Mercado Pago (Pix e cartão). O número do WhatsApp vai em external_reference."""
import uuid

import requests

from . import config, db
from .planos import PLANOS

MP_API = "https://api.mercadopago.com"


def _ref(telefone, plano):
    return f"{telefone}|{plano}|{uuid.uuid4().hex[:8]}"


def link_pagamento(telefone, plano):
    p = PLANOS[plano]
    ref = _ref(telefone, plano)
    if config.MODO != "real":
        return f"{config.URL_PUBLICA}/simular-pagamento?ref={ref}"
    r = requests.post(f"{MP_API}/checkout/preferences", timeout=30,
                      headers={"Authorization": f"Bearer {config.MP_TOKEN}"},
                      json={"items": [{"title": f"{config.NOME_SERVICO} - plano {p['nome']} (30 dias)",
                                       "quantity": 1, "unit_price": p["preco"], "currency_id": "BRL"}],
                            "external_reference": ref,
                            "notification_url": f"{config.URL_PUBLICA}/webhook/mercadopago"})
    r.raise_for_status()
    return r.json()["init_point"]


def consultar(pagamento_id):
    """Busca o pagamento no Mercado Pago (nunca confie só no aviso recebido)."""
    r = requests.get(f"{MP_API}/v1/payments/{pagamento_id}", timeout=30,
                     headers={"Authorization": f"Bearer {config.MP_TOKEN}"})
    r.raise_for_status()
    d = r.json()
    return {"id": str(d["id"]), "status": d["status"], "ref": d.get("external_reference") or "",
            "valor": d.get("transaction_amount", 0)}


def confirmar(pag):
    """Se aprovado, ativa o número. Devolve (telefone, plano) quando ativou."""
    if pag["status"] != "approved" or pag["ref"].count("|") < 2:
        return None
    telefone, plano, _ = pag["ref"].split("|", 2)
    if plano not in PLANOS or float(pag["valor"]) + 0.01 < PLANOS[plano]["preco"]:
        return None
    if db.ativar(telefone, plano, pag["id"], pag["valor"]):
        return telefone, plano
    return None
