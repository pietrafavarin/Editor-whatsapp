"""Arquivos da marca Pronto (logo, fontes e estilo) servidos em /marca, usados pelas páginas e pelo painel.
As fontes ficam no nosso servidor: nada de Google Fonts, para não passar dados de quem visita a terceiros."""
import os

from flask import Blueprint, send_from_directory

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PASTA_MARCA = os.path.join(RAIZ, "marca")
PASTA_FONTES_WEB = os.path.join(RAIZ, "fontes", "web")

marca = Blueprint("marca", __name__)

# trecho para colocar no <head> de cada página
CABECA = ('<link rel="icon" href="/marca/pronto-simbolo.svg" type="image/svg+xml">'
          '<link rel="stylesheet" href="/marca/pronto.css">')
# logo no topo da página
TOPO = '<img src="/marca/pronto-logo.svg" alt="Pronto" width="124" height="34">'


@marca.get("/marca/fontes/<path:arquivo>")
def fontes(arquivo):
    r = send_from_directory(PASTA_FONTES_WEB, arquivo, max_age=31536000)
    r.headers["Access-Control-Allow-Origin"] = "*"
    return r


@marca.get("/marca/<path:arquivo>")
def arquivos(arquivo):
    return send_from_directory(PASTA_MARCA, arquivo, max_age=86400)
