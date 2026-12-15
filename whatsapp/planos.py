"""Planos à venda. Ajuste preço e limite aqui."""
PLANOS = {
    "basico": {"nome": "Básico", "preco": 49.00, "videos_mes": 20, "dias": 30},
    "pro":    {"nome": "Pro",    "preco": 99.00, "videos_mes": 60, "dias": 30},
}
PLANO_PADRAO = "basico"
TESTE_GRATIS_VIDEOS = 2   # vídeos grátis para quem nunca assinou
