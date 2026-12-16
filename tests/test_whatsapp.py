import json
import os
from datetime import datetime, timedelta

import pytest

from whatsapp import bot, config, db, pagamentos
from whatsapp.planos import PLANOS, TESTE_GRATIS_VIDEOS

TEL = "5511988887777"
n = 0


def msg(tipo, **conteudo):
    global n
    n += 1
    return {"from": TEL, "id": f"wamid.T{n}", "type": tipo, tipo: conteudo}


def respostas():
    """Mensagens enviadas pelo robô até agora."""
    log = os.path.join(config.DADOS, "saida", "mensagens.jsonl")
    if not os.path.exists(log):
        return []
    return [json.loads(l) for l in open(log, encoding="utf-8")]


def ultima_texto():
    return [r for r in respostas() if r["tipo"] == "texto"][-1]["texto"]


def rodar_fila():
    while not bot.fila.empty():
        bot.executar(bot.fila.get())


def mandar_video(legenda=None, ambiente=None):
    conteudo = {"id": ambiente["video"]}
    if legenda:
        conteudo["caption"] = legenda
    bot.receber(msg("video", **conteudo), "Maria Teste")
    rodar_fila()


def test_teste_gratis_e_bloqueio(ambiente):
    for _ in range(TESTE_GRATIS_VIDEOS):
        mandar_video(ambiente=ambiente)
    assert sum(r["tipo"] == "video" for r in respostas()) == TESTE_GRATIS_VIDEOS
    mandar_video(ambiente=ambiente)
    assert sum(r["tipo"] == "video" for r in respostas()) == TESTE_GRATIS_VIDEOS  # não editou o 3º
    assert "Como você prefere pagar?" in ultima_texto()


def test_pagamento_ativa_e_conta_uso(ambiente):
    ref = f"{TEL}|basico|abc"
    assert pagamentos.confirmar({"id": "1", "status": "approved", "ref": ref, "valor": 49.0})
    assert not pagamentos.confirmar({"id": "1", "status": "approved", "ref": ref, "valor": 49.0})  # repetido
    s = db.situacao(TEL)
    assert s["motivo"] == "ativo" and s["restantes"] == PLANOS["basico"]["videos_mes"]
    mandar_video("Meu gancho #todos", ambiente)
    videos = [r for r in respostas() if r["tipo"] == "video"]
    assert len(videos) == 4
    assert db.situacao(TEL)["restantes"] == PLANOS["basico"]["videos_mes"] - 1


@pytest.mark.parametrize("pag", [
    {"id": "2", "status": "pending", "ref": f"{TEL}|basico|x", "valor": 49.0},
    {"id": "3", "status": "approved", "ref": f"{TEL}|pro|x", "valor": 1.0},
    {"id": "4", "status": "approved", "ref": "lixo", "valor": 49.0},
])
def test_pagamentos_invalidos_nao_ativam(ambiente, pag):
    assert pagamentos.confirmar(pag) is None
    assert db.situacao(TEL)["motivo"] == "teste"


def test_renovacao_soma_dias(ambiente):
    pagamentos.confirmar({"id": "a", "status": "approved", "ref": f"{TEL}|basico|1", "valor": 49})
    fim1 = datetime.fromisoformat(db.situacao(TEL)["ativo_ate"])
    pagamentos.confirmar({"id": "b", "status": "approved", "ref": f"{TEL}|basico|2", "valor": 49})
    fim2 = datetime.fromisoformat(db.situacao(TEL)["ativo_ate"])
    assert (fim2 - fim1).days == 30


def test_limite_e_pacote_extra(ambiente):
    db.cliente(TEL)
    db.ativar(TEL, "basico", "m1", 49)
    with db._con() as c:
        c.execute("UPDATE clientes SET videos_mes=? WHERE telefone=?", (PLANOS["basico"]["videos_mes"], TEL))
    mandar_video(ambiente=ambiente)
    assert "extra" in ultima_texto()
    assert pagamentos.confirmar({"id": "e1", "status": "approved", "ref": f"{TEL}|extra10|z", "valor": 29.0})
    assert db.situacao(TEL)["restantes"] == 10
    mandar_video(ambiente=ambiente)
    assert db.situacao(TEL)["restantes"] == 9


def test_corrigir_legenda_nao_gasta_video(ambiente):
    db.cliente(TEL)
    db.ativar(TEL, "basico", "m1", 49)
    mandar_video(ambiente=ambiente)
    antes = db.situacao(TEL)["restantes"]
    bot.receber(msg("text", body="corrigir Goku por gloss"))
    rodar_fila()
    assert ambiente["refazer"][-1]["correcoes"] == [("Goku", "gloss")]
    assert respostas()[-1]["tipo"] == "video" and "Corrigido" in respostas()[-1]["legenda"]
    assert db.situacao(TEL)["restantes"] == antes
    bot.receber(msg("text", body="corrigir xyz por abc"))
    rodar_fila()
    assert "Não encontrei" in ultima_texto()
    bot.receber(msg("text", body="corrigir sem formato"))
    assert "Escreva assim" in ultima_texto()


def test_ler_correcoes():
    assert bot.ler_correcoes("corrigir Goku por gloss") == [("Goku", "gloss")]
    assert bot.ler_correcoes("trocar \"o Goku\" por \"um gloss\"; xis -> x") == [("o Goku", "um gloss"), ("xis", "x")]


def test_preferencias_e_refazer(ambiente):
    db.cliente(TEL)
    db.ativar(TEL, "basico", "m1", 49)
    mandar_video(ambiente=ambiente)
    bot.receber(msg("text", body="cor verde"))
    assert "Anotado" in ultima_texto()
    bot.receber(msg("text", body="posição direita"))
    bot.receber(msg("text", body="letras normais"))
    bot.receber(msg("text", body="refazer"))
    rodar_fila()
    assert ambiente["refazer"][-1]["estilo"] == {"destaque": "verde", "maiusculas": False, "foco_x": 0.8}
    bot.receber(msg("text", body="cor roxo"))
    assert "Cores disponíveis" in ultima_texto()


def test_refazer_sem_video_recente(ambiente):
    bot.receber(msg("text", body="refazer"))
    assert "Não achei vídeo" in ultima_texto()


def test_fila_retoma_apos_reinicio(ambiente):
    db.cliente(TEL)
    tid = db.novo_trabalho(TEL, "editar", ambiente["video"], bot.ler_opcoes(""))
    db.atualizar_trabalho(tid, status="processando")  # servidor caiu no meio
    assert tid in db.pendentes()
    rodar_fila()
    bot.executar(tid)
    assert db.trabalho(tid)["status"] == "pronto"


def test_erro_avisa_cliente_e_admin_sem_descontar(ambiente, monkeypatch):
    def quebra(*a, **k):
        raise RuntimeError("falha de teste")
    monkeypatch.setattr(bot, "processar", quebra)
    mandar_video(ambiente=ambiente)
    textos = [r for r in respostas() if r["tipo"] == "texto"]
    assert any("não foi descontado" in r["texto"] for r in textos)
    assert any(r["para"] == "5511900000001" and "Erro" in r["texto"] for r in textos)
    assert db.situacao(TEL)["restantes"] == TESTE_GRATIS_VIDEOS


def test_limite_de_fila_por_cliente(ambiente):
    for _ in range(4):
        bot.receber(msg("video", id=ambiente["video"]))
    assert "Espere eles chegarem" in ultima_texto()
    rodar_fila()


def test_lembretes_dentro_e_fora_da_janela(ambiente):
    db.cliente(TEL, "Maria")
    db.ativar(TEL, "basico", "m1", 49, dias=1)
    db.mensagem_nova("x1", TEL)  # falou agora: janela aberta -> texto com link
    assert bot.enviar_lembretes() == 1
    assert "vence" in ultima_texto() and "cartão" in ultima_texto() and "pix" in ultima_texto()
    assert bot.enviar_lembretes() == 0  # não repete
    outro = "5511977776666"
    db.cliente(outro, "João")
    db.ativar(outro, "basico", "m2", 49, dias=2)  # nunca falou: só modelo aprovado
    assert bot.enviar_lembretes() == 1
    assert respostas()[-1]["tipo"] == "modelo" and respostas()[-1]["para"] == outro


def test_limpeza_e_backup(ambiente):
    db.cliente(TEL)
    db.ativar(TEL, "basico", "m1", 49)
    mandar_video(ambiente=ambiente)
    t = db.ultimo_pronto(TEL, 24)
    assert os.path.isdir(t["pasta"])
    with db._con() as c:
        c.execute("UPDATE trabalhos SET concluido_em=?", ((datetime.now() - timedelta(hours=25)).isoformat(),))
    assert bot.limpar_antigos() == 1 and not os.path.exists(t["pasta"])
    assert os.path.getsize(bot.fazer_backup()) > 0


def test_admin_pelo_whatsapp(ambiente):
    bot.receber({"from": "5511900000001", "id": "adm1", "type": "text", "text": {"body": "/ativar 11 98888-7777 pro"}})
    assert db.situacao("5511988887777")["plano"] == "pro"
    bot.receber({"from": "5511900000001", "id": "adm2", "type": "text", "text": {"body": "/ativar 123"}})
    assert "Número inválido" in ultima_texto()
    bot.receber({"from": TEL, "id": "naoadm", "type": "text", "text": {"body": "/ativar 5511 pro"}})
    assert "Eu edito seus vídeos" in ultima_texto()  # quem não é admin não ativa nada


def test_servidor_webhooks_e_painel(ambiente, monkeypatch):
    from whatsapp.servidor import app, criar_app
    criar_app(agendar=False)
    cli = app.test_client()
    assert cli.get(f"/webhook/whatsapp?hub.mode=subscribe&hub.verify_token={config.WA_VERIFY_TOKEN}"
                   "&hub.challenge=9").data == b"9"
    corpo = {"entry": [{"changes": [{"value": {"contacts": [{"wa_id": TEL, "profile": {"name": "Ana"}}],
                                                "messages": [{"from": TEL, "id": "w1", "type": "text",
                                                              "text": {"body": "oi"}}]}}]}]}
    cli.post("/webhook/whatsapp", json=corpo)
    cli.post("/webhook/whatsapp", json=corpo)  # reenvio da Meta
    assert sum("Eu edito seus vídeos" in r.get("texto", "") for r in respostas()) == 1
    monkeypatch.setattr(pagamentos, "consultar",
                        lambda pid: {"id": pid, "status": "approved", "ref": f"{TEL}|pro|q", "valor": 99.0})
    cli.post("/webhook/mercadopago", json={"type": "payment", "data": {"id": "77"}})
    assert db.situacao(TEL)["plano"] == "pro"
    # painel
    assert cli.get("/painel").status_code == 401
    auth = {"Authorization": "Basic " + __import__("base64").b64encode(b"admin:senha-teste").decode()}
    pag = cli.get("/painel", headers=auth)
    assert pag.status_code == 200 and "Ana" in pag.data.decode()
    assert cli.post("/painel/ativar", headers=auth, data={"telefone": "21977776666", "plano": "basico"}).status_code == 403
    from whatsapp.painel import _token
    r = cli.post("/painel/ativar", headers=auth, data={"telefone": "21977776666", "plano": "basico", "t": _token()})
    assert r.status_code == 302 and db.situacao("5521977776666")["motivo"] == "ativo"
    assert cli.get("/painel/backup", headers=auth).status_code == 200


def test_nome_com_html_nao_quebra_painel(ambiente):
    from whatsapp.servidor import app
    db.cliente("5511911112222", "<script>alert(1)</script>")
    auth = {"Authorization": "Basic " + __import__("base64").b64encode(b"admin:senha-teste").decode()}
    html = app.test_client().get("/painel", headers=auth).data.decode()
    assert "<script>alert(1)</script>" not in html and "&lt;script&gt;" in html


def test_exclusao_de_dados_lgpd(ambiente):
    db.cliente(TEL, "Maria")
    pagamentos.confirmar({"id": "p1", "status": "approved", "ref": f"{TEL}|basico|1", "valor": 49})
    mandar_video(ambiente=ambiente)
    pasta = db.ultimo_pronto(TEL, 24)["pasta"]
    bot.receber(msg("text", body="quero apagar meus dados"))
    assert any(r["para"] == TEL and "Recebi seu pedido" in r.get("texto", "") for r in respostas())
    assert any(r["para"] == "5511900000001" and "/apagar" in r.get("texto", "") for r in respostas())
    bot.receber({"from": "5511900000001", "id": "adm9", "type": "text", "text": {"body": f"/apagar {TEL}"}})
    assert "apagados" in ultima_texto()
    assert not os.path.exists(pasta)
    assert all(c["telefone"] != TEL for c in db.listar())
    assert any(p["id"] == "p1" for p in db.ultimos_pagamentos())  # pagamento fica pelo prazo legal


def test_apaga_inativos_ha_6_meses(ambiente):
    velho, recente, pagante = "5511911110000", "5511922220000", "5511933330000"
    for t in (velho, recente, pagante):
        db.cliente(t)
    antigo = (datetime.now() - timedelta(days=200)).isoformat()
    with db._con() as c:
        c.execute("UPDATE clientes SET criado_em=? WHERE telefone IN (?,?)", (antigo, velho, pagante))
    db.ativar(pagante, "basico", "x", 49)
    assert bot.apagar_inativos() == 1
    restantes = {c["telefone"] for c in db.listar()}
    assert velho not in restantes and {recente, pagante} <= restantes


def test_pagina_de_privacidade(ambiente):
    from whatsapp.servidor import app
    r = app.test_client().get("/privacidade")
    html = r.data.decode()
    assert r.status_code == 200 and "Política de Privacidade" in html and "LGPD" in html
    assert "24 horas" in html
    bot.receber(msg("text", body="privacidade"))
    assert "/privacidade" in ultima_texto()


def test_cada_pagamento_libera_os_videos_de_novo(ambiente):
    db.cliente(TEL)
    db.ativar(TEL, "basico", "a1", 49)
    for _ in range(3):
        db.registrar_uso(TEL)
    assert db.situacao(TEL)["restantes"] == PLANOS["basico"]["videos_mes"] - 3
    db.ativar(TEL, "basico", "a2", 49)  # renovação
    assert db.situacao(TEL)["restantes"] == PLANOS["basico"]["videos_mes"]


def test_termos_e_reembolso(ambiente):
    from whatsapp.servidor import app
    html = app.test_client().get("/termos").data.decode()
    assert "Termos de Uso" in html and "R$ 49,00" in html and "7 dias" in html and "renovação automática" in html
    for passo in ("assinar", "pix", "mensal"):
        bot.receber(msg("text", body=passo))
    assert "/termos" in ultima_texto()
    bot.receber(msg("text", body="termos"))
    assert "reembolso integral" in ultima_texto()
    bot.receber(msg("text", body="quero reembolso"))
    assert any(r["para"] == TEL and "pedido de reembolso" in r.get("texto", "") for r in respostas())
    assert any(r["para"] == "5511900000001" and "reembolso" in r.get("texto", "") for r in respostas())


# ---------------------------------------------------------------- planos mensal/anual e assinatura no cartão

def _admin_msg(texto):
    global n
    n += 1
    bot.receber({"from": "5511900000001", "id": f"adm{n}", "type": "text", "text": {"body": texto}})


def test_assinar_uma_pergunta_por_vez_pix_anual(ambiente):
    bot.receber(msg("text", body="assinar"))
    t = ultima_texto()
    assert "Como você prefere pagar?" in t and "R$" not in t and "Pro" not in t  # sem excesso de opção
    bot.receber(msg("text", body="2"))  # Pix
    t = ultima_texto()
    assert "Mensal ou anual?" in t and "R$ 49,00 por mês" in t and "R$ 490,00 por ano (2 meses grátis)" in t
    bot.receber(msg("text", body="anual"))
    t = ultima_texto()
    assert "Básico anual" in t and "R$ 490,00" in t and "simular-pagamento" in t and "/termos" in t
    assert db.cliente(TEL)["pendente"] is None
    ref = t.split("simular-pagamento?ref=")[1].split()[0]
    assert ref.split("|")[1] == "basico-anual"
    from whatsapp.servidor import app
    assert app.test_client().get(f"/simular-pagamento?ref={ref}").status_code == 200
    s = db.situacao(TEL)
    assert s["plano"] == "basico" and s["ciclo"] == "anual" and not s["renova_automatico"]
    dias = (datetime.fromisoformat(s["ativo_ate"]) - datetime.now()).days
    assert 364 <= dias <= 365
    assert "Básico anual" in ultima_texto()


def test_atalhos_e_respostas_fora_de_hora(ambiente):
    bot.receber(msg("text", body="2"))  # sem pergunta pendente: não é resposta
    assert "Eu edito seus vídeos" in ultima_texto()
    bot.receber(msg("text", body="assinar pro pix anual"))  # tudo de uma vez: link direto
    assert "Pro anual" in ultima_texto() and "simular-pagamento" in ultima_texto()
    bot.receber(msg("text", body="quero pagar no pix"))
    assert "Mensal ou anual?" in ultima_texto()


def test_extra_so_aparece_quando_acaba(ambiente):
    db.cliente(TEL)
    db.ativar(TEL, "pro-mensal", "p1", 99)
    bot.receber(msg("text", body="extra"))
    assert "ainda tem 60 vídeos" in ultima_texto() and "simular" not in ultima_texto()
    with db._con() as c:
        c.execute("UPDATE clientes SET videos_mes=60 WHERE telefone=?", (TEL,))
    bot.receber(msg("text", body="plano"))
    t = ultima_texto()
    assert "*extra*" in t and "assinar pro" not in t  # já é Pro
    bot.receber(msg("text", body="extra"))
    assert "simular-pagamento" in ultima_texto()


def test_valor_menor_que_o_anual_nao_ativa(ambiente):
    assert pagamentos.confirmar({"id": "z", "status": "approved", "ref": f"{TEL}|pro-anual|x", "valor": 99.0}) is None


def test_cota_do_anual_renova_a_cada_30_dias(ambiente):
    db.cliente(TEL)
    db.ativar(TEL, "basico-anual", "an1", 490)
    limite = PLANOS["basico"]["videos_mes"]
    with db._con() as c:
        c.execute("UPDATE clientes SET videos_mes=? WHERE telefone=?", (limite, TEL))
    assert db.situacao(TEL)["motivo"] == "limite"
    with db._con() as c:  # passaram 31 dias
        c.execute("UPDATE clientes SET cota_inicio=? WHERE telefone=?",
                  ((datetime.now() - timedelta(days=31)).isoformat(), TEL))
    s = db.situacao(TEL)
    assert s["motivo"] == "ativo" and s["restantes"] == limite
    inicio = datetime.fromisoformat(db.cliente(TEL)["cota_inicio"])
    assert 0 <= (datetime.now() - inicio).days <= 1


def test_cota_do_mensal_nao_rola_sozinha(ambiente):
    db.cliente(TEL)
    db.ativar(TEL, "basico-mensal", "m1", 49)
    with db._con() as c:
        c.execute("UPDATE clientes SET videos_mes=?, cota_inicio=? WHERE telefone=?",
                  (PLANOS["basico"]["videos_mes"], (datetime.now() - timedelta(days=31)).isoformat(), TEL))
    assert db.situacao(TEL)["motivo"] == "limite"


def test_assinatura_no_cartao_pede_email_e_cancela(ambiente):
    from whatsapp.servidor import app
    bot.receber(msg("text", body="assinar"))
    bot.receber(msg("text", body="cartão"))
    bot.receber(msg("text", body="1"))  # mensal
    assert "e-mail" in ultima_texto() and db.cliente(TEL)["pendente"] == "email:basico-mensal"
    bot.receber(msg("text", body="Maria@Exemplo.com"))
    t = ultima_texto()
    assert "simular-assinatura" in t and db.cliente(TEL)["email"] == "maria@exemplo.com"
    assert db.cliente(TEL)["pendente"] is None
    ref = t.split("simular-assinatura?ref=")[1].split()[0]
    app.test_client().get(f"/simular-assinatura?ref={ref}")
    s = db.situacao(TEL)
    assert s["motivo"] == "ativo" and s["renova_automatico"] and s["ciclo"] == "mensal"
    assert "cancelar" in ultima_texto()
    # sem lembrete de vencimento: o cartão renova sozinho
    with db._con() as c:
        c.execute("UPDATE clientes SET ativo_ate=? WHERE telefone=?", ((datetime.now() + timedelta(days=1)).isoformat(), TEL))
    db.mensagem_nova("j1", TEL)
    assert bot.enviar_lembretes() == 0
    # vencido há 2 dias, mas o cartão ainda está sendo cobrado: continua usando
    with db._con() as c:
        c.execute("UPDATE clientes SET ativo_ate=? WHERE telefone=?", ((datetime.now() - timedelta(days=2)).isoformat(), TEL))
    assert db.situacao(TEL)["pode"]
    # próximo email já fica guardado: novo "assinar" gera link direto
    bot.receber(msg("text", body="assinar pro"))
    bot.receber(msg("text", body="cartão"))
    bot.receber(msg("text", body="anual"))
    assert "simular-assinatura" in ultima_texto() and "Pro anual" in ultima_texto()
    # cancela
    bot.receber(msg("text", body="cancelar"))
    assert "Assinatura cancelada" in ultima_texto() and db.cliente(TEL)["assinatura_status"] == "cancelled"
    assert db.situacao(TEL)["motivo"] == "vencido"  # sem cartão não há tolerância
    bot.receber(msg("text", body="cancelar"))
    assert "não tem renovação automática" in ultima_texto()


def test_renovacao_no_cartao_pelo_webhook(ambiente, monkeypatch):
    from whatsapp.servidor import app
    db.cliente(TEL, "Ana")
    ref = f"{TEL}|basico-mensal|n1"
    ass = {"id": "PRE1", "status": "authorized", "ref": ref}
    monkeypatch.setattr(pagamentos, "consultar_assinatura", lambda i: dict(ass))
    cobrancas = {"C1": "P1", "C2": "P2"}
    monkeypatch.setattr(pagamentos, "consultar_cobranca", lambda i: {
        "id": cobrancas[i], "status": "approved", "ref": ref, "valor": 39.0, "assinatura": dict(ass)})
    cli = app.test_client()
    cli.post("/webhook/mercadopago", json={"type": "subscription_preapproval", "data": {"id": "PRE1"}})
    assert db.cliente(TEL)["assinatura_id"] == "PRE1"
    # valor antigo (preço mudou depois): a assinatura continua valendo
    cli.post("/webhook/mercadopago", json={"type": "subscription_authorized_payment", "data": {"id": "C1"}})
    fim1 = datetime.fromisoformat(db.situacao(TEL)["ativo_ate"])
    cli.post("/webhook/mercadopago", json={"type": "subscription_authorized_payment", "data": {"id": "C1"}})  # repetido
    assert datetime.fromisoformat(db.situacao(TEL)["ativo_ate"]) == fim1
    cli.post("/webhook/mercadopago", json={"type": "subscription_authorized_payment", "data": {"id": "C2"}})
    assert (datetime.fromisoformat(db.situacao(TEL)["ativo_ate"]) - fim1).days == 30
    # cancelada pelo app do Mercado Pago: cliente é avisado e mantém o acesso pago
    ass["status"] = "cancelled"
    cli.post("/webhook/mercadopago", json={"type": "subscription_preapproval", "data": {"id": "PRE1"}})
    assert "foi cancelada" in ultima_texto() and db.situacao(TEL)["pode"]


def test_trocar_de_plano_cancela_assinatura_antiga(ambiente, monkeypatch):
    canceladas = []
    monkeypatch.setattr(pagamentos, "cancelar_assinatura", canceladas.append)
    db.cliente(TEL)
    pagamentos.atualizar_assinatura({"id": "A1", "status": "authorized", "ref": f"{TEL}|basico-mensal|1"})
    pagamentos.atualizar_assinatura({"id": "A2", "status": "authorized", "ref": f"{TEL}|pro-anual|2"})
    assert canceladas == ["A1"] and db.cliente(TEL)["assinatura_id"] == "A2"
    # uma assinatura antiga que só agora mudou de status não sobrescreve a atual
    pagamentos.atualizar_assinatura({"id": "A1", "status": "cancelled", "ref": f"{TEL}|basico-mensal|1"})
    assert db.cliente(TEL)["assinatura_id"] == "A2" and db.cliente(TEL)["assinatura_status"] == "authorized"


def test_admin_ativa_anual_e_desativar_cancela_cartao(ambiente, monkeypatch):
    canceladas = []
    monkeypatch.setattr(pagamentos, "cancelar_assinatura", canceladas.append)
    _admin_msg("/ativar 11 98888-7777 pro anual")
    s = db.situacao(TEL)
    assert s["plano"] == "pro" and s["ciclo"] == "anual"
    db.salvar_assinatura(TEL, "A9", "authorized")
    _admin_msg(f"/desativar {TEL}")
    assert canceladas == ["A9"] and "cancelada" in ultima_texto()
    assert not db.situacao(TEL)["pode"]


def test_painel_mostra_ciclo_e_renovacao(ambiente):
    from whatsapp.servidor import app
    from whatsapp.painel import _token
    db.cliente(TEL, "Ana")
    db.ativar(TEL, "pro-anual", "p1", 990)
    db.salvar_assinatura(TEL, "A1", "authorized")
    auth = {"Authorization": "Basic " + __import__("base64").b64encode(b"admin:senha-teste").decode()}
    cli = app.test_client()
    html = cli.get("/painel", headers=auth).data.decode()
    assert "Pro anual" in html and "Cartão (automática)" in html and "Básico anual" in html
    cli.post("/painel/ativar", headers=auth, data={"telefone": "21977776666", "plano": "basico-anual", "t": _token()})
    assert db.situacao("5521977776666")["ciclo"] == "anual"


def test_termos_falam_de_assinatura(ambiente):
    from whatsapp.servidor import app
    html = app.test_client().get("/termos").data.decode()
    assert "R$ 490,00 por ano" in html and "cancelar" in html and "até o fim do período" in html
    priv = app.test_client().get("/privacidade").data.decode()
    assert "E-mail" in priv
