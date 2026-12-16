"""Planos à venda. Ajuste preço e limite aqui.

Cada plano tem um preço mensal e um anual. O código de um produto é "plano-ciclo", por exemplo "pro-anual".
No cartão a assinatura renova sozinha (o cliente cancela quando quiser); no Pix é um pagamento único.
"""
PLANOS = {
    "basico": {"nome": "Básico", "videos_mes": 20, "precos": {"mensal": 49.00, "anual": 490.00}},
    "pro":    {"nome": "Pro",    "videos_mes": 60, "precos": {"mensal": 99.00, "anual": 990.00}},
}
CICLOS = {
    "mensal": {"nome": "mensal", "dias": 30, "meses": 1},
    "anual":  {"nome": "anual", "dias": 365, "meses": 12},
}
PLANO_PADRAO = "basico"
CICLO_PADRAO = "mensal"
DIAS_COTA = 30            # a cota de vídeos (videos_mes) vale por 30 dias, também no plano anual
DIAS_TOLERANCIA = 5       # assinatura no cartão: dias de acesso extra enquanto o Mercado Pago tenta cobrar
TESTE_GRATIS_VIDEOS = 2   # vídeos grátis para quem nunca assinou

# Pacotes avulsos para quem passou do limite do mês (não vencem enquanto a assinatura estiver ativa)
EXTRAS = {
    "extra10": {"nome": "+10 vídeos", "preco": 29.00, "videos": 10},
}

HORAS_PARA_CORRIGIR = 24   # por quanto tempo o cliente pode corrigir a legenda do último vídeo
MAX_NA_FILA_POR_CLIENTE = 3


def codigo(plano=PLANO_PADRAO, ciclo=CICLO_PADRAO):
    return f"{plano}-{ciclo}"


def separar(cod):
    """'pro-anual' -> ('pro', 'anual'). Aceita o formato antigo 'pro' (= mensal). None se não existir."""
    plano, _, ciclo = (cod or "").partition("-")
    ciclo = ciclo or CICLO_PADRAO
    if plano in PLANOS and ciclo in CICLOS:
        return plano, ciclo
    return None


def preco(cod):
    if cod in EXTRAS:
        return EXTRAS[cod]["preco"]
    plano, ciclo = separar(cod)
    return PLANOS[plano]["precos"][ciclo]


def nome(cod):
    """'pro-anual' -> 'Pro anual'; 'extra10' -> '+10 vídeos'."""
    if cod in EXTRAS:
        return EXTRAS[cod]["nome"]
    par = separar(cod)
    if not par:
        return cod or "-"
    return f"{PLANOS[par[0]]['nome']} {par[1]}"


def produto_valido(cod):
    return cod in EXTRAS or separar(cod) is not None


def economia_anual(plano):
    p = PLANOS[plano]["precos"]
    return round(p["mensal"] * 12 - p["anual"], 2)


def todos_os_codigos():
    return [codigo(p, c) for p in PLANOS for c in CICLOS]
