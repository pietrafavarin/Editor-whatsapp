"""Planos à venda. Ajuste preço e limite aqui."""
PLANOS = {
    "basico": {"nome": "Básico", "preco": 49.00, "videos_mes": 20, "dias": 30},
    "pro":    {"nome": "Pro",    "preco": 99.00, "videos_mes": 60, "dias": 30},
}
PLANO_PADRAO = "basico"
TESTE_GRATIS_VIDEOS = 2   # vídeos grátis para quem nunca assinou

# Pacotes avulsos para quem passou do limite do mês (não vencem enquanto a assinatura estiver ativa)
EXTRAS = {
    "extra10": {"nome": "+10 vídeos", "preco": 29.00, "videos": 10},
}

HORAS_PARA_CORRIGIR = 24   # por quanto tempo o cliente pode corrigir a legenda do último vídeo
MAX_NA_FILA_POR_CLIENTE = 3
