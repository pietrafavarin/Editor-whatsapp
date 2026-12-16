"""Conversa do robô: entende a mensagem, confere a assinatura e edita o vídeo."""
import os
import queue
import re
import shutil
import subprocess
import threading
import traceback
import uuid
from datetime import datetime, timedelta

from editor.pipeline import processar, refazer_legenda
from editor.render import info_video

from . import config, db, pagamentos
from .planos import (CICLO_PADRAO, CICLOS, EXTRAS, HORAS_PARA_CORRIGIR, MAX_NA_FILA_POR_CLIENTE, PLANO_PADRAO,
                     PLANOS, TESTE_GRATIS_VIDEOS, codigo, economia_anual, nome, separar)
from .whatsapp_api import LIMITE_VIDEO_MB, cliente_whatsapp

DURACAO_MAX = 180  # segundos por vídeo
wa = cliente_whatsapp()
fila: "queue.Queue[int]" = queue.Queue()

CORES = {"amarelo": "amarelo", "verde": "verde", "rosa": "rosa", "branco": "branco", "branca": "branco"}
POSICOES = {"esquerda": 0.2, "centro": 0.5, "meio": 0.5, "direita": 0.8}
TODOS_FORMATOS = ["reels", "feed", "quadrado", "youtube"]


# ---------------------------------------------------------------- textos

def _data(iso):
    d = datetime.fromisoformat(iso)
    return d.strftime("%d/%m" if d.year == datetime.now().year else "%d/%m/%Y")


def _reais(v):
    return f"R$ {v:.2f}".replace(".", ",")


def texto_ajuda(nome=None):
    oi = f"Oi{', ' + nome.split()[0] if nome else ''}! 👋"
    return (f"{oi} Aqui é o *Pronto*. Eu edito seus vídeos para Reels, TikTok e Shorts.\n\n"
            "*Como usar:* me mande o vídeo gravado (até 3 minutos). Em poucos minutos eu devolvo "
            "sem as pausas, sem os \"é, tipo, né\" e com legenda animada.\n\n"
            "*Junto com o vídeo você pode escrever:*\n"
            "• um texto: vira o gancho dos primeiros segundos\n"
            "• #todos: recebe também feed, quadrado e YouTube\n"
            "• #semlegenda: sem legenda\n\n"
            "*Depois que receber:*\n"
            "• *corrigir Goku por gloss*: arruma uma palavra da legenda (grátis)\n"
            "• *refazer*: refaz o último vídeo com suas preferências novas (grátis)\n\n"
            "*Preferências:* *cor* da caixinha da legenda amarelo/verde/rosa/branco · *letras* maiúsculas/normais · "
            "*posição* esquerda/centro/direita\n\n"
            "*plano* mostra sua assinatura · *assinar* para assinar · *cancelar* cancela a renovação · "
            "*termos* e *privacidade* mostram as regras e como cuidamos dos seus dados")


def texto_situacao(telefone):
    s = db.situacao(telefone)
    if s["motivo"] == "ativo":
        p = PLANOS[s["plano"]]
        if s["renova_automatico"]:
            quando = f"Renova sozinho no cartão em {_data(s['ativo_ate'])} (mande *cancelar* para parar)."
        else:
            quando = f"Ativo até {_data(s['ativo_ate'])}, sem renovação automática."
        cota = f" Seus vídeos renovam em {_data(s['cota_renova'])}." if s.get("cota_renova") else ""
        return (f"✅ Plano {p['nome']} {s['ciclo']}. {quando}\n"
                f"Restam {s['restantes']} vídeos no seu plano.{cota}")
    if s["motivo"] == "limite":
        e = EXTRAS["extra10"]
        cota = f" Eles renovam em {_data(s['cota_renova'])}." if s.get("cota_renova") else ""
        texto = (f"Você usou os {s['limite']} vídeos do seu plano.{cota} Para continuar antes disso:\n"
                 f"• *extra*: mais {e['videos']} vídeos por {_reais(e['preco'])}")
        if s["plano"] != "pro":
            texto += f"\n• *assinar pro*: plano Pro, com {PLANOS['pro']['videos_mes']} vídeos a cada 30 dias"
        return texto
    if s["motivo"] == "teste":
        return f"Você tem {s['restantes']} vídeo(s) grátis para testar. É só mandar!"
    if s["motivo"] == "vencido":
        return f"Sua assinatura venceu em {_data(s['ativo_ate'])}. Mande *assinar* para voltar."
    return "Seus vídeos grátis acabaram. Mande *assinar* para continuar."


# ------------------------------------------------ assinar, uma pergunta por vez: forma de pagamento -> mensal/anual
# O que falta perguntar fica em clientes.pendente: "forma:PLANO", "ciclo:PLANO:FORMA" ou "email:CODIGO".

def _plano_atual(telefone):
    cl = db.cliente(telefone)
    return cl["plano"] if cl["plano"] in PLANOS else PLANO_PADRAO


def _ler_forma(baixo):
    if re.search(r"\b(cart[aã]o|cr[eé]dito)\b", baixo):
        return "cartao"
    if re.search(r"\bpix\b", baixo):
        return "pix"
    return None


def _ler_ciclo(baixo):
    if re.search(r"\b(anual|ano|anuais)\b", baixo):
        return "anual"
    if re.search(r"\b(mensal|m[eê]s|mensais)\b", baixo):
        return "mensal"
    return None


def pergunta_forma(telefone, plano=None):
    db.marcar_pendente(telefone, f"forma:{plano or _plano_atual(telefone)}")
    return ("Como você prefere pagar?\n\n"
            "1️⃣ *Cartão*: renova sozinho e você cancela quando quiser\n"
            "2️⃣ *Pix*: pagamento único, sem renovação\n\n"
            "Responda *cartão* ou *pix*.")


def _pergunta_ciclo(telefone, plano, forma):
    db.marcar_pendente(telefone, f"ciclo:{plano}:{forma}")
    p = PLANOS[plano]
    mensal, anual = p["precos"]["mensal"], p["precos"]["anual"]
    meses = economia_anual(plano) / mensal
    brinde = f"{meses:.0f} meses grátis" if meses == int(meses) and meses >= 1 else \
        f"economia de {_reais(economia_anual(plano))}"
    return (f"Mensal ou anual?\n\n"
            f"1️⃣ *Mensal*: {_reais(mensal)} por mês\n"
            f"2️⃣ *Anual*: {_reais(anual)} por ano ({brinde})\n\n"
            f"Os dois têm até {p['videos_mes']} vídeos a cada 30 dias. Responda *mensal* ou *anual*.")


def _link_final(telefone, cod, forma):
    plano, ciclo = separar(cod)
    p = PLANOS[plano]
    preco_ = p["precos"][ciclo]
    termos = f"Ao pagar, você concorda com os termos: {config.URL_PUBLICA}/termos"
    if forma == "pix":
        db.marcar_pendente(telefone, None)
        return (f"Plano *{nome(cod)}* no Pix: {_reais(preco_)}, vale {'1 ano' if ciclo == 'anual' else '30 dias'}.\n"
                f"Pague neste link:\n{pagamentos.link_pagamento(telefone, cod)}\n\n"
                f"Assim que o pagamento cair, eu te aviso aqui.\n{termos}")
    cl = db.cliente(telefone)
    if not cl["email"]:
        db.marcar_pendente(telefone, f"email:{cod}")
        return "Qual é o seu *e-mail*? Use o mesmo da sua conta do Mercado Pago."
    try:
        link = pagamentos.criar_assinatura(telefone, cod, cl["email"])
    except Exception as e:  # noqa: BLE001
        print("Falha ao criar assinatura:", e)
        db.marcar_pendente(telefone, f"email:{cod}")
        return (f"Não consegui gerar o link com o e-mail {cl['email']}. Confira se é o mesmo da sua conta do "
                "Mercado Pago e me mande de novo, por favor.")
    db.marcar_pendente(telefone, None)
    por = "ano" if ciclo == "anual" else "mês"
    return (f"Plano *{nome(cod)}* no cartão: {_reais(preco_)} por {por}.\n"
            f"Coloque o cartão neste link:\n{link}\n\n"
            f"Renova sozinho e você cancela quando quiser, é só mandar *cancelar* aqui.\n{termos}")


def avancar_assinatura(telefone, plano=None, forma=None, ciclo=None):
    """Pergunta o que falta (forma de pagamento, depois mensal/anual) ou manda o link."""
    plano = plano or _plano_atual(telefone)
    if not forma:
        return pergunta_forma(telefone, plano)
    if not ciclo:
        return _pergunta_ciclo(telefone, plano, forma)
    return _link_final(telefone, codigo(plano, ciclo), forma)


def _oferta(telefone):
    return pergunta_forma(telefone)


def responder_etapa(tel, baixo):
    """Resposta a uma pergunta da assinatura. Devolve o texto, ou None se a mensagem não for resposta."""
    pend = db.cliente(tel)["pendente"] or ""
    if pend.startswith("forma:"):
        forma = _ler_forma(baixo) or {"1": "cartao", "2": "pix"}.get(baixo)
        if forma:
            return avancar_assinatura(tel, pend.split(":")[1], forma, _ler_ciclo(baixo))
    elif pend.startswith("ciclo:"):
        ciclo = _ler_ciclo(baixo) or {"1": "mensal", "2": "anual"}.get(baixo)
        if ciclo:
            _, plano, forma = pend.split(":")
            return avancar_assinatura(tel, plano, _ler_forma(baixo) or forma, ciclo)
    return None


def pedido_assinatura(tel, baixo):
    """'assinar', 'assinar pro', 'quero pix anual', 'cartão'... Devolve o texto, ou None se não for pedido."""
    if not (re.match(r"^(assinar|assinatura|planos|pre[cç]os?|renovar|quero assinar)\b", baixo)
            or _ler_forma(baixo) or re.fullmatch(r"(plano )?(mensal|anual)", baixo)):
        return None
    if baixo in ("assinatura",):
        return None
    plano = next((k for k in PLANOS if re.search(rf"\b{k}\b", baixo.replace("á", "a"))), None)
    return avancar_assinatura(tel, plano, _ler_forma(baixo), _ler_ciclo(baixo))


EMAIL = re.compile(r"^[\w.+-]+@[\w-]+(\.[\w-]+)+$")


def _receber_email(tel, email):
    db.salvar_email(tel, email)
    pend = db.cliente(tel)["pendente"] or ""
    if not pend.startswith("email:"):
        return f"Anotei seu e-mail: {email}. Mande *assinar* quando quiser assinar."
    return _link_final(tel, pend.split(":", 1)[1], "cartao")


def cancelar_renovacao(tel):
    cl = db.cliente(tel)
    if not (cl["assinatura_id"] and cl["assinatura_status"] == "authorized"):
        s = db.situacao(tel)
        fim = f" Seu acesso vale até {_data(s['ativo_ate'])}." if s.get("ativo_ate") and s["motivo"] in (
            "ativo", "limite") else ""
        return (f"Você não tem renovação automática ativa, então não haverá nenhuma cobrança nova.{fim}\n"
                f"Para pedir reembolso (até 7 dias da compra), escreva *quero reembolso*. "
                f"Termos: {config.URL_PUBLICA}/termos")
    try:
        pagamentos.cancelar_assinatura(cl["assinatura_id"])
    except Exception as e:  # noqa: BLE001
        avisar_admins(f"Falha ao cancelar a assinatura de {tel} no Mercado Pago ({cl['assinatura_id']}): {e}"[:300])
        return ("Recebi seu pedido de cancelamento, mas o Mercado Pago não respondeu agora. Vou cancelar manualmente "
                "e te confirmo por aqui em até 1 dia útil. Nenhuma cobrança nova será feita.")
    db.salvar_assinatura(tel, cl["assinatura_id"], "cancelled")
    return (f"Assinatura cancelada. ✅ Não haverá novas cobranças e você continua usando até "
            f"{_data(cl['ativo_ate'])}.\n"
            "Se foi há menos de 7 dias do pagamento e quiser o dinheiro de volta, escreva *quero reembolso*.\n"
            "Mudou de ideia? É só mandar *assinar*.")


def texto_extra(telefone):
    s = db.situacao(telefone)
    if s["motivo"] == "ativo":
        return (f"Você ainda tem {s['restantes']} vídeos no seu plano. 🙂 O pacote extra fica disponível quando "
                "eles acabarem.")
    if s["motivo"] != "limite":
        return "O pacote extra é para quem já tem assinatura ativa. Mande *assinar* para começar."
    e = EXTRAS["extra10"]
    return (f"Pacote *{e['nome']}* por {_reais(e['preco'])}. Os vídeos extras valem enquanto sua "
            f"assinatura estiver ativa.\nPague por Pix ou cartão:\n"
            f"{pagamentos.link_pagamento(telefone, 'extra10')}")


# ---------------------------------------------------------------- comandos

def numero(txt):
    """Só dígitos; acrescenta 55 quando vem só DDD + número."""
    n = re.sub(r"\D", "", txt or "")
    if len(n) in (10, 11):
        n = "55" + n
    return n


def _admin(corpo):
    partes = corpo.split()
    cmd = partes[0].lower()
    resto = partes[1:]
    plano, ciclo = PLANO_PADRAO, CICLO_PADRAO
    while resto and resto[-1].lower() in (*PLANOS, *CICLOS):
        tok = resto.pop().lower()
        if tok in PLANOS:
            plano = tok
        else:
            ciclo = tok
    cod = codigo(plano, ciclo)
    num = numero(" ".join(resto))
    if cmd in ("/ativar", "/desativar", "/apagar") and len(num) < 12:
        return "Número inválido. Ex.: /ativar 11 99999-8888 pro anual"
    if cmd == "/ativar":
        db.cliente(num)
        db.ativar(num, cod, f"manual-{uuid.uuid4().hex[:8]}", PLANOS[plano]["precos"][ciclo])
        avisar_ativacao(num, cod)
        return f"Ativado: {num} ({nome(cod)})."
    if cmd == "/desativar":
        return f"Desativado: {num}." + desativar(num)
    if cmd == "/apagar":
        if len(num) < 12:
            return "Número inválido. Ex.: /apagar 11 99999-8888"
        return (f"Dados de {num} apagados (os registros de pagamento ficam pelo prazo legal)."
                if apagar_cliente(num) else f"Não achei o número {num}.")
    if cmd == "/clientes":
        linhas = [f"{c['telefone']} {c['nome'] or ''} – "
                  f"{nome(codigo(c['plano'], c['ciclo'] or CICLO_PADRAO)) if c['plano'] else 'teste'}"
                  f"{' (cartão)' if c['assinatura_status'] == 'authorized' else ''} até "
                  f"{_data(c['ativo_ate']) if c['ativo_ate'] else '-'}" for c in db.listar()[:40]]
        return "\n".join(linhas) or "Nenhum cliente ainda."
    if cmd == "/resumo":
        e = db.estatisticas()
        return (f"Clientes: {e['clientes']} ({e['ativos']} ativos, {e['renovam']} renovam no cartão)\nReceita no mês: {_reais(e['receita_mes'])}\n"
                f"Vídeos editados no mês: {e['videos_mes']}\nNa fila agora: {e['na_fila']}\nErros em 7 dias: {e['erros_7d']}")
    return ("Comandos: /ativar NUMERO [basico|pro] [mensal|anual] · /desativar NUMERO · /apagar NUMERO (exclusão LGPD) · "
            "/clientes · /resumo")


def avisar_ativacao(telefone, cod):
    if cod in EXTRAS:
        s = db.situacao(telefone)
        wa.texto(telefone, f"✅ Pagamento confirmado! {EXTRAS[cod]['nome']} liberados. "
                           f"Agora você tem {s['restantes']} vídeos para usar.")
        return
    s = db.situacao(telefone)
    if s.get("renova_automatico"):
        prox = f"A próxima cobrança no cartão é perto de {_data(s['ativo_ate'])}. Para cancelar, mande *cancelar*."
    else:
        prox = f"Vale até {_data(s['ativo_ate'])}."
    wa.texto(telefone, f"✅ Pagamento confirmado! Plano {nome(cod)} ativo. {prox}\n"
                       f"Pode mandar seus vídeos. 🎬")


def avisar_assinatura(telefone, anterior, novo):
    """A assinatura no cartão mudou de status no Mercado Pago (por exemplo, cancelada pelo próprio app dele)."""
    if anterior == "authorized" and novo in ("cancelled", "paused"):
        s = db.situacao(telefone)
        ate = f" Você continua usando até {_data(s['ativo_ate'])}." if s.get("ativo_ate") and s["pode"] else ""
        try:
            wa.texto(telefone, f"Sua assinatura no cartão foi {'pausada' if novo == 'paused' else 'cancelada'} "
                               f"e não haverá novas cobranças.{ate} Para voltar, mande *assinar*.")
        except Exception:  # noqa: BLE001  (fora da janela de 24h a Meta recusa)
            pass


def desativar(telefone):
    """Corta o acesso agora (reembolso, abuso) e para a renovação no cartão. Devolve um aviso para o admin."""
    cl = db.cliente(telefone)
    aviso = ""
    if cl["assinatura_id"] and cl["assinatura_status"] == "authorized":
        try:
            pagamentos.cancelar_assinatura(cl["assinatura_id"])
            aviso = " Renovação no cartão cancelada."
        except Exception as e:  # noqa: BLE001
            aviso = f" ATENÇÃO: não consegui cancelar a assinatura no Mercado Pago ({e}). Cancele por lá."
    db.desativar(telefone)
    return aviso


def avisar_admins(texto):
    for adm in config.ADMINS:
        try:
            wa.texto(adm, "⚠️ " + texto)
        except Exception:  # noqa: BLE001  (fora da janela de 24h a Meta recusa; o erro fica no painel)
            pass


def ler_opcoes(legenda):
    legenda = legenda or ""
    tags = {t.lower() for t in re.findall(r"#(\w+)", legenda)}
    titulo = re.sub(r"#\w+", "", legenda).strip() or None
    formatos = list(TODOS_FORMATOS) if "todos" in tags else ["reels"]
    for f in ("feed", "quadrado", "youtube"):
        if f in tags and f not in formatos:
            formatos.append(f)
    return {"titulo": titulo, "formatos": formatos, "legenda": "semlegenda" not in tags}


def ler_correcoes(corpo):
    """'corrigir Goku por gloss; trocar xis por x' -> [('Goku','gloss'), ('xis','x')]"""
    corpo = re.sub(r"^\s*(corrigir|corrige|trocar|troca)\s*:?\s*", "", corpo, flags=re.I)
    pares = []
    for parte in re.split(r"[;\n]+", corpo):
        m = re.match(r"\s*[\"“']?(.+?)[\"”']?\s+(?:por|->|=>|→)\s+[\"“']?(.+?)[\"”']?\s*$", parte, flags=re.I)
        if m:
            pares.append((m.group(1).strip(), m.group(2).strip()))
    return pares


def _preferencia(tel, baixo):
    """Trata 'cor verde', 'letras normais', 'posição direita'. Devolve a resposta ou None."""
    m = re.match(r"^(cor|letra|letras|posi[cç][aã]o)\s+(\w+)", baixo)
    if not m:
        return None
    campo, valor = m.groups()
    if campo == "cor":
        if valor not in CORES:
            return "Cores disponíveis: amarelo, verde, rosa ou branco. Ex.: *cor verde*"
        db.salvar_preferencia(tel, cor=CORES[valor])
        feito = f"cor {CORES[valor]}"
    elif campo.startswith("letra"):
        if valor.startswith("mai"):
            db.salvar_preferencia(tel, maiusculas=1)
            feito = "letras maiúsculas"
        elif valor.startswith(("norm", "min")):
            db.salvar_preferencia(tel, maiusculas=0)
            feito = "letras normais"
        else:
            return "Use *letras maiúsculas* ou *letras normais*."
    else:
        if valor not in POSICOES:
            return "Use *posição esquerda*, *posição centro* ou *posição direita*."
        db.salvar_preferencia(tel, foco_x=POSICOES[valor])
        feito = f"posição {valor} (para o corte vertical)"
    return f"Anotado: {feito}. Vale para os próximos vídeos. Para aplicar no último, mande *refazer*."


def _estilo_cliente(tel):
    cl = db.cliente(tel)
    return {"destaque": cl["cor"] or "amarelo", "maiusculas": bool(cl["maiusculas"]),
            "foco_x": cl["foco_x"] if cl["foco_x"] is not None else 0.5}


# ---------------------------------------------------------------- mensagens recebidas

def receber(msg, nome=None):
    """Chamado para cada mensagem recebida (já sem duplicatas)."""
    tel = msg["from"]
    db.cliente(tel, nome)
    tipo = msg.get("type")

    midia = None
    if tipo == "video":
        midia = msg["video"]
    elif tipo == "document" and msg["document"].get("mime_type", "").startswith("video/"):
        midia = msg["document"]

    if midia:
        s = db.situacao(tel)
        if not s["pode"]:
            if s["motivo"] == "limite":
                texto = texto_situacao(tel)
            elif s["motivo"] == "vencido":
                texto = f"Sua assinatura venceu em {_data(s['ativo_ate'])}. Para voltar:\n\n" + _oferta(tel)
            else:
                texto = "Seus vídeos grátis acabaram. Para continuar, é só assinar. 🙂\n\n" + _oferta(tel)
            wa.texto(tel, texto)
            return
        if db.na_fila(tel) >= MAX_NA_FILA_POR_CLIENTE:
            wa.texto(tel, "Você já tem vídeos sendo editados. Espere eles chegarem e mande o próximo. 🙏")
            return
        posicao = fila.qsize()
        espera = "" if posicao == 0 else f" Tem {posicao} vídeo(s) na sua frente."
        wa.texto(tel, f"🎬 Recebi! Editando agora, leva uns minutinhos.{espera}")
        fila.put(db.novo_trabalho(tel, "editar", midia["id"], ler_opcoes(midia.get("caption"))))
        return

    if tipo != "text":
        wa.texto(tel, "Por enquanto eu só entendo vídeos e mensagens de texto. 🙂")
        return

    corpo = msg["text"]["body"].strip()
    baixo = corpo.lower()
    if corpo.startswith("/") and tel in config.ADMINS:
        wa.texto(tel, _admin(corpo))
    elif re.search(r"\b(apagar|excluir|deletar|remover)\b.*\b(meus dados|meu cadastro|minha conta)\b", baixo):
        wa.texto(tel, "Recebi seu pedido para apagar seus dados. Vamos fazer a exclusão em até 15 dias e te "
                      "confirmar por aqui. Os registros de pagamento ficam guardados só pelo prazo que a lei exige.")
        avisar_admins(f"Pedido de exclusão de dados (LGPD) de {tel}. Para apagar: /apagar {tel}")
    elif re.match(r"^(cancelar|cancela|cancelamento)\b", baixo) and "reembolso" not in baixo:
        wa.texto(tel, cancelar_renovacao(tel))
    elif baixo in ("termos", "termos de uso", "regras", "reembolso"):
        wa.texto(tel, f"Nossos termos de uso: {config.URL_PUBLICA}/termos\n"
                      "Resumo: no cartão a assinatura renova sozinha e você cancela quando quiser mandando *cancelar* "
                      "(continua usando até o fim do período pago). No Pix não há renovação. Você tem reembolso integral em até "
                      "7 dias da compra: escreva aqui *quero reembolso*.")
    elif "reembolso" in baixo or "estorno" in baixo or "dinheiro de volta" in baixo:
        wa.texto(tel, "Recebi seu pedido de reembolso. Vamos analisar e responder por aqui em até 2 dias úteis.")
        avisar_admins(f"Pedido de reembolso de {tel}. Se for em até 7 dias da compra, estorne no Mercado Pago e "
                      f"mande /desativar {tel} (isso também cancela a renovação no cartão)")
    elif "privacidade" in baixo or baixo in ("meus dados", "dados"):
        wa.texto(tel, f"Nossa política de privacidade: {config.URL_PUBLICA}/privacidade\n"
                      "Para pedir uma cópia ou a exclusão dos seus dados, mande *apagar meus dados* ou escreva para "
                      f"{config.EMAIL_CONTATO}.")
    elif EMAIL.match(corpo):
        wa.texto(tel, _receber_email(tel, corpo.lower()))
    elif (resp := responder_etapa(tel, baixo) or pedido_assinatura(tel, baixo)) is not None:
        wa.texto(tel, resp)
    elif baixo in ("extra", "extras", "pacote", "comprar"):
        wa.texto(tel, texto_extra(tel))
    elif baixo in ("plano", "status", "assinatura", "saldo"):
        wa.texto(tel, texto_situacao(tel))
    elif re.match(r"^(corrigir|corrige|trocar|troca)\b", baixo):
        pares = ler_correcoes(corpo)
        if not pares:
            wa.texto(tel, "Escreva assim: *corrigir PALAVRA ERRADA por PALAVRA CERTA*\n"
                          "Ex.: *corrigir Goku por gloss*. Para várias, separe com ponto e vírgula.")
        else:
            _pedir_refazer(tel, correcoes=pares)
    elif baixo in ("refazer", "refaz", "de novo"):
        _pedir_refazer(tel, correcoes=[])
    elif (resp := _preferencia(tel, baixo)) is not None:
        wa.texto(tel, resp)
    else:
        cl = db.cliente(tel)
        extra = ""
        if not cl["ativo_ate"] and cl["videos_gratis_usados"] == 0:
            extra = f"\n\n🎁 Seus primeiros {TESTE_GRATIS_VIDEOS} vídeos são grátis."
        wa.texto(tel, texto_ajuda(cl["nome"]) + extra)


def _pedir_refazer(tel, correcoes):
    ultimo = db.ultimo_pronto(tel, HORAS_PARA_CORRIGIR)
    if not ultimo:
        wa.texto(tel, f"Não achei vídeo seu das últimas {HORAS_PARA_CORRIGIR} horas para refazer. "
                      "Mande o vídeo de novo, por favor.")
        return
    fila.put(db.novo_trabalho(tel, "refazer", opcoes={"origem": ultimo["id"], "correcoes": correcoes}))
    wa.texto(tel, "🔁 Certo! Refazendo seu último vídeo, já te mando.")


# ---------------------------------------------------------------- processamento

def _caber_no_whatsapp(caminho):
    """Recomprime se passar do limite de tamanho do WhatsApp."""
    mb = os.path.getsize(caminho) / 1e6
    if mb <= LIMITE_VIDEO_MB:
        return caminho
    dur = info_video(caminho)["duracao"]
    kbps = int((LIMITE_VIDEO_MB * 0.92 * 8000) / dur) - 128
    menor = caminho.replace(".mp4", "_wa.mp4")
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", caminho, "-c:v", "libx264", "-preset", "veryfast",
                    "-b:v", f"{kbps}k", "-maxrate", f"{kbps}k", "-bufsize", f"{2*kbps}k",
                    "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", menor], check=True)
    return menor


def _enviar_videos(tel, pasta_saida, videos, primeira_legenda):
    for i, v in enumerate(videos):
        arq = _caber_no_whatsapp(os.path.join(pasta_saida, v["arquivo"]))
        wa.video(tel, arq, primeira_legenda if i == 0 else v["nome"])
        if arq.endswith("_wa.mp4"):
            os.remove(arq)


def _rodape(tel):
    s = db.situacao(tel)
    if s["motivo"] == "teste":
        saldo = f"Restam {s['restantes']} vídeo(s) grátis."
    elif s["pode"]:
        saldo = f"Restam {s['restantes']} vídeos no seu plano."
    else:
        saldo = texto_situacao(tel)
    return (saldo + "\nAlguma palavra errada na legenda? Mande, por exemplo, *corrigir Goku por gloss* "
            "(não gasta vídeo).")


def _editar(t):
    tel, op = t["telefone"], t["opcoes"]
    pasta = os.path.join(config.DADOS, "trabalhos", f"{t['id']}_{tel}")
    os.makedirs(pasta, exist_ok=True)
    bruto = os.path.join(pasta, "bruto.mp4")
    try:
        wa.baixar_midia(t["media_id"], bruto)
        dur = info_video(bruto)["duracao"]
        if dur > DURACAO_MAX:
            wa.texto(tel, f"Esse vídeo tem {int(dur // 60)}min{int(dur % 60):02d}s. Por enquanto eu edito "
                          f"vídeos de até {DURACAO_MAX // 60} minutos. Pode cortar e mandar de novo? 🙏")
            db.atualizar_trabalho(t["id"], status="erro", erro="vídeo longo demais")
            shutil.rmtree(pasta, ignore_errors=True)
            return
        saida = os.path.join(pasta, "saida")
        rel = processar(bruto, saida, formatos=op["formatos"], titulo=op["titulo"], legenda=op["legenda"],
                        manter_mestre=True, **_estilo_cliente(tel))
        os.remove(bruto)  # o vídeo original do cliente não fica guardado
        db.registrar_uso(tel)
        db.atualizar_trabalho(t["id"], status="pronto", pasta=pasta,
                              relatorio={k: rel[k] for k in ("duracao_original", "duracao_final",
                                                             "tempo_cortado", "cortes")})
        resumo = (f"✨ Pronto! {rel['duracao_original']:.0f}s → {rel['duracao_final']:.0f}s "
                  f"({rel['tempo_cortado']:.0f}s de pausas cortadas)")
        _enviar_videos(tel, saida, rel["videos"], resumo)
        wa.texto(tel, _rodape(tel))
    except Exception as e:  # noqa: BLE001
        traceback.print_exc()
        shutil.rmtree(pasta, ignore_errors=True)
        db.atualizar_trabalho(t["id"], status="erro", erro=f"{type(e).__name__}: {e}"[:500])
        wa.texto(tel, "😕 Não consegui editar esse vídeo e ele não foi descontado do seu plano. "
                      "Pode tentar mandar de novo? Se continuar, mande como documento.")
        avisar_admins(f"Erro ao editar vídeo de {tel} (trabalho {t['id']}): {e}"[:300])


def _refazer(t):
    tel, op = t["telefone"], t["opcoes"]
    origem = db.trabalho(op["origem"])
    try:
        if not origem or not origem["pasta"] or not os.path.exists(os.path.join(origem["pasta"], "saida")):
            wa.texto(tel, "Esse vídeo já não está mais guardado. Mande o vídeo de novo, por favor.")
            db.atualizar_trabalho(t["id"], status="erro", erro="origem expirada")
            return
        saida = os.path.join(origem["pasta"], "saida")
        correcoes = [tuple(par) for par in op["correcoes"]]
        res = refazer_legenda(saida, correcoes=correcoes, estilo_novo=_estilo_cliente(tel))
        if op["correcoes"] and res["trocas"] == 0:
            nao = ", ".join(f"\"{de}\"" for de, _ in op["correcoes"])
            wa.texto(tel, f"Não encontrei {nao} na legenda. Confira se escreveu igual aparece no vídeo. "
                          "Ex.: *corrigir Goku por gloss*")
            db.atualizar_trabalho(t["id"], status="erro", erro="palavra não encontrada")
            return
        db.atualizar_trabalho(t["id"], status="pronto")
        msg = f"✅ Corrigido ({res['trocas']} troca(s))." if op["correcoes"] else "✅ Refeito com suas preferências."
        _enviar_videos(tel, saida, res["videos"], msg)
    except Exception as e:  # noqa: BLE001
        traceback.print_exc()
        db.atualizar_trabalho(t["id"], status="erro", erro=f"{type(e).__name__}: {e}"[:500])
        wa.texto(tel, "😕 Não consegui refazer. Tente de novo em instantes.")
        avisar_admins(f"Erro ao refazer vídeo de {tel} (trabalho {t['id']}): {e}"[:300])


def executar(tid):
    t = db.trabalho(tid)
    if not t or t["status"] != "fila":
        return
    db.atualizar_trabalho(tid, status="processando")
    (_editar if t["tipo"] == "editar" else _refazer)(t)


def _trabalhador():
    while True:
        tid = fila.get()
        try:
            executar(tid)
        except Exception:  # noqa: BLE001
            traceback.print_exc()
        finally:
            fila.task_done()


def iniciar_trabalhador():
    for tid in db.pendentes():  # retoma o que ficou parado se o servidor reiniciou
        fila.put(tid)
    threading.Thread(target=_trabalhador, daemon=True).start()


# ---------------------------------------------------------------- rotinas diárias

MODELO_LEMBRETE = "lembrete_vencimento"   # nome do modelo a cadastrar na Meta (ver LEIA-ME)


def _janela_aberta(tel):
    ultima = db.ultima_mensagem(tel)
    return bool(ultima) and datetime.now() - ultima < timedelta(hours=23)


def enviar_lembretes():
    """Avisa quem vence em até 3 dias e quem venceu há pouco. Um aviso por situação.
    Quem tem renovação automática no cartão não recebe (o Mercado Pago cobra sozinho)."""
    enviados = 0
    for c in db.vencendo(3) + db.vencidos_recentes(7):
        venc = datetime.fromisoformat(c["ativo_ate"])
        vencido = venc < datetime.now()
        chave = f"{'vencido' if vencido else 'vence'}-{venc.date().isoformat()}"
        if c["ultimo_lembrete"] == chave:
            continue
        primeiro = (c["nome"] or "").split()[0] if c["nome"] else "tudo bem"
        quando = "venceu" if vencido else "vence"
        try:
            if _janela_aberta(c["telefone"]):
                wa.texto(c["telefone"], f"Oi, {primeiro}! Sua assinatura {quando} em {venc.strftime('%d/%m')}.\n\n"
                         + _oferta(c["telefone"]))
            else:
                # fora da janela de 24h só é permitido modelo aprovado; o cliente responde "assinar"
                wa.modelo(c["telefone"], MODELO_LEMBRETE,
                          [primeiro, config.NOME_SERVICO, quando, venc.strftime("%d/%m")])
            db.marcar_lembrete(c["telefone"], chave)
            enviados += 1
        except Exception as e:  # noqa: BLE001
            print("Lembrete falhou para", c["telefone"], e)
    return enviados


def limpar_antigos():
    """Apaga os vídeos guardados para correção depois do prazo."""
    n = 0
    for t in db.pastas_antigas(HORAS_PARA_CORRIGIR):
        shutil.rmtree(t["pasta"], ignore_errors=True)
        db.atualizar_trabalho(t["id"], pasta=None)
        n += 1
    return n


def fazer_backup(manter=14):
    pasta = os.path.join(config.DADOS, "backups")
    os.makedirs(pasta, exist_ok=True)
    destino = os.path.join(pasta, f"clientes_{datetime.now():%Y-%m-%d}.db")
    db.backup(destino)
    for antigo in sorted(os.listdir(pasta))[:-manter]:
        os.remove(os.path.join(pasta, antigo))
    return destino


DIAS_INATIVIDADE = 180  # prazo da política de privacidade


def apagar_cliente(telefone):
    existia, pastas = db.apagar_cliente(telefone)
    for p in pastas:
        shutil.rmtree(p, ignore_errors=True)
    return existia


def apagar_inativos():
    return sum(apagar_cliente(t) for t in db.inativos(DIAS_INATIVIDADE))


def rotina_diaria():
    return {"lembretes": enviar_lembretes(), "limpos": limpar_antigos(), "inativos_apagados": apagar_inativos(),
            "backup": fazer_backup()}
