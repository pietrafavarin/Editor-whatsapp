from whatsapp import config
from whatsapp.servidor import app


def test_pagina_inicial_mostra_precos_e_botao(monkeypatch):
    monkeypatch.setattr(config, "WHATSAPP_NUMERO", "5511999998888")
    html = app.test_client().get("/").data.decode()
    assert "Tá pronto." in html and "R$ 49" in html and "R$ 990" in html
    assert "https://wa.me/5511999998888" in html


def test_pagina_inicial_sem_numero_nao_quebra(monkeypatch):
    monkeypatch.setattr(config, "WHATSAPP_NUMERO", "")
    r = app.test_client().get("/")
    assert r.status_code == 200 and 'aria-disabled="true"' in r.data.decode()
