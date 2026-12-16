"""Cobrança pelo Mercado Pago.

Dois jeitos de pagar um plano:
  • cartão: assinatura que renova sozinha (API de assinaturas, "preapproval"); o cliente cancela quando quiser
  • Pix: pagamento único de 30 dias (mensal) ou 365 dias (anual), sem renovação

O número do WhatsApp vai em external_reference ("telefone|codigo|nonce"), tanto no pagamento quanto na assinatura.
Os avisos (webhooks) só dizem "algo mudou": o status real é sempre consultado no Mercado Pago.
"""
import uuid

import requests

from . import config, db
from .planos import CICLOS, EXTRAS, PLANOS, nome, preco, produto_valido, separar

MP_API = "https://api.mercadopago.com"


def _ref(telefone, cod):
    return f"{telefone}|{cod}|{uuid.uuid4().hex[:8]}"


def _ler_ref(ref):
    partes = (ref or "").split("|")
    if len(partes) < 3 or not produto_valido(partes[1]):
        return None
    return partes[0], partes[1]


def _headers(idempotente=False):
    h = {"Authorization": f"Bearer {config.MP_TOKEN}"}
    if idempotente:
        h["X-Idempotency-Key"] = uuid.uuid4().hex
    return h


def _descricao(cod):
    if cod in EXTRAS:
        return f"pacote {EXTRAS[cod]['nome']}"
    plano, ciclo = separar(cod)
    return f"plano {PLANOS[plano]['nome']} {ciclo} ({CICLOS[ciclo]['dias']} dias)"


# ---------------------------------------------------------------- pagamento único (Pix)

def link_pagamento(telefone, cod):
    """Link de pagamento único. Para planos aceita só Pix/boleto/saldo (o cartão vai pela assinatura)."""
    ref = _ref(telefone, cod)
    if config.MODO != "real":
        return f"{config.URL_PUBLICA}/simular-pagamento?ref={ref}"
    corpo = {"items": [{"title": f"{config.NOME_SERVICO} - {_descricao(cod)}",
                        "quantity": 1, "unit_price": preco(cod), "currency_id": "BRL"}],
             "external_reference": ref,
             "notification_url": f"{config.URL_PUBLICA}/webhook/mercadopago",
             "back_urls": {"success": f"{config.URL_PUBLICA}/obrigado"}}
    if cod not in EXTRAS:
        corpo["payment_methods"] = {"excluded_payment_types": [{"id": "credit_card"}, {"id": "debit_card"},
                                                               {"id": "prepaid_card"}]}
    r = requests.post(f"{MP_API}/checkout/preferences", timeout=30, headers=_headers(), json=corpo)
    r.raise_for_status()
    return r.json()["init_point"]


def consultar(pagamento_id):
    """Busca o pagamento no Mercado Pago (nunca confie só no aviso recebido)."""
    r = requests.get(f"{MP_API}/v1/payments/{pagamento_id}", timeout=30, headers=_headers())
    r.raise_for_status()
    d = r.json()
    return {"id": str(d["id"]), "status": d["status"], "ref": d.get("external_reference") or "",
            "valor": d.get("transaction_amount", 0)}


def confirmar(pag, conferir_valor=True):
    """Se aprovado, ativa o número. Devolve (telefone, codigo) quando ativou."""
    lido = _ler_ref(pag["ref"])
    if pag["status"] != "approved" or not lido:
        return None
    telefone, cod = lido
    valor = float(pag["valor"] or 0)
    if valor <= 0 or (conferir_valor and valor + 0.01 < preco(cod)):
        return None
    db.cliente(telefone)
    feito = (db.comprar_extra(telefone, cod, pag["id"], valor) if cod in EXTRAS
             else db.ativar(telefone, cod, pag["id"], valor))
    return (telefone, cod) if feito else None


# ---------------------------------------------------------------- assinatura no cartão

def criar_assinatura(telefone, cod, email):
    """Cria a assinatura e devolve o link onde o cliente põe o cartão."""
    plano, ciclo = separar(cod)
    ref = _ref(telefone, cod)
    if config.MODO != "real":
        return f"{config.URL_PUBLICA}/simular-assinatura?ref={ref}"
    r = requests.post(f"{MP_API}/preapproval", timeout=30, headers=_headers(True), json={
        "reason": f"{config.NOME_SERVICO} - plano {nome(cod)}",
        "external_reference": ref,
        "payer_email": email,
        "auto_recurring": {"frequency": CICLOS[ciclo]["meses"], "frequency_type": "months",
                           "transaction_amount": PLANOS[plano]["precos"][ciclo], "currency_id": "BRL"},
        "back_url": f"{config.URL_PUBLICA}/obrigado",
        "status": "pending",
    })
    r.raise_for_status()
    return r.json()["init_point"]


def consultar_assinatura(assinatura_id):
    r = requests.get(f"{MP_API}/preapproval/{assinatura_id}", timeout=30, headers=_headers())
    r.raise_for_status()
    d = r.json()
    return {"id": str(d["id"]), "status": d.get("status", ""), "ref": d.get("external_reference") or ""}


def cancelar_assinatura(assinatura_id):
    """Para as cobranças futuras. O que já foi pago continua valendo até o fim do período."""
    if config.MODO == "real" and assinatura_id and not assinatura_id.startswith("sim-"):
        r = requests.put(f"{MP_API}/preapproval/{assinatura_id}", timeout=30, headers=_headers(),
                         json={"status": "cancelled"})
        r.raise_for_status()


def atualizar_assinatura(ass):
    """Guarda o status da assinatura no cliente. Se ele assinou outro plano, cancela a assinatura antiga.
    Devolve (telefone, status_anterior, status_novo) ou None."""
    lido = _ler_ref(ass["ref"])
    if not lido:
        return None
    telefone = lido[0]
    cl = db.cliente(telefone)
    anterior = cl["assinatura_status"] if cl["assinatura_id"] == ass["id"] else None
    if ass["status"] == "authorized":
        if cl["assinatura_id"] and cl["assinatura_id"] != ass["id"] and cl["assinatura_status"] == "authorized":
            try:
                cancelar_assinatura(cl["assinatura_id"])  # trocou de plano: não cobrar os dois
            except Exception as e:  # noqa: BLE001
                print("Não consegui cancelar a assinatura antiga", cl["assinatura_id"], e)
        db.salvar_assinatura(telefone, ass["id"], "authorized")
    elif cl["assinatura_id"] == ass["id"]:
        db.salvar_assinatura(telefone, ass["id"], ass["status"])
    elif not cl["assinatura_id"]:
        db.salvar_assinatura(telefone, ass["id"], ass["status"])
    return telefone, anterior, ass["status"]


def consultar_cobranca(cobranca_id):
    """Cobrança recorrente de uma assinatura (authorized_payment). Devolve um pagamento no formato de consultar()."""
    r = requests.get(f"{MP_API}/authorized_payments/{cobranca_id}", timeout=30, headers=_headers())
    r.raise_for_status()
    d = r.json()
    pag = d.get("payment") or {}
    ass = consultar_assinatura(d["preapproval_id"])
    status = pag.get("status") or ""
    return {"id": str(pag.get("id") or f"ap-{d['id']}"), "status": status, "ref": ass["ref"],
            "valor": d.get("transaction_amount", 0), "assinatura": ass}
