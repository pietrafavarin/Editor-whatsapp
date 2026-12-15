"""Conversa do robô: entende a mensagem, confere a assinatura e edita o vídeo."""
import os
import queue
import re
import shutil
import subprocess
import threading
import traceback
import uuid
from datetime import datetime

from editor.pipeline import processar
from editor.render import info_video

from . import config, db, pagamentos
from .planos import PLANOS, PLANO_PADRAO, TESTE_GRATIS_VIDEOS
from .whatsapp_api import LIMITE_VIDEO_MB, cliente_whatsapp

DURACAO_MAX = 180  # segundos por vídeo
wa = cliente_whatsapp()
fila: "queue.Queue[dict]" = queue.Queue()


def _data(iso):
    return datetime.fromisoformat(iso).strftime("%d/%m")


def _reais(v):
    return f"R$ {v:.2f}".replace(".", ",")


def texto_ajuda(nome=None):
    oi = f"Oi{', ' + nome.split()[0] if nome else ''}! 👋"
    return (f"{oi} Eu edito seus vídeos para Reels, TikTok e Shorts.\n\n"
            "*Como usar:* me mande o vídeo gravado (até 3 minutos). Em poucos minutos eu devolvo "
            "sem as pausas, sem os \"é, tipo, né\" e com legenda animada.\n\n"
            "*Opções na legenda do vídeo:*\n"
            "• Escreva um texto e ele vira o gancho no começo do vídeo\n"
            "• #todos – recebe também os formatos feed, quadrado e YouTube\n"
            "• #semlegenda – não coloca legenda\n\n"
            "Comandos: *plano* (sua assinatura) · *assinar* (link de pagamento)")


def texto_situacao(telefone):
    s = db.situacao(telefone)
    if s["motivo"] == "ativo":
        p = PLANOS[s["plano"]]
        return (f"✅ Plano {p['nome']} ativo até {_data(s['ativo_ate'])}.\n"
                f"Restam {s['restantes']} vídeos este mês.")
    if s["motivo"] == "limite":
        return (f"Você usou os {s['limite']} vídeos do mês. Para continuar, mande *assinar pro* "
                f"e mude para o plano Pro ({PLANOS['pro']['videos_mes']} vídeos/mês).")
    if s["motivo"] == "teste":
        return f"Você tem {s['restantes']} vídeo(s) grátis para testar. É só mandar!"
    if s["motivo"] == "vencido":
        return f"Sua assinatura venceu em {_data(s['ativo_ate'])}. Mande *assinar* para renovar."
    return "Seus vídeos grátis acabaram. Mande *assinar* para continuar."


def texto_assinar(telefone, plano=PLANO_PADRAO):
    p = PLANOS[plano]
    link = pagamentos.link_pagamento(telefone, plano)
    outros = " · ".join(f"*assinar {k}*: {v['nome']} {_reais(v['preco'])} ({v['videos_mes']} vídeos)"
                        for k, v in PLANOS.items() if k != plano)
    return (f"Plano *{p['nome']}*: {_reais(p['preco'])} por 30 dias, até {p['videos_mes']} vídeos.\n"
            f"Pague por Pix ou cartão neste link:\n{link}\n\n"
            f"Assim que o pagamento cair, eu te aviso aqui. Outros planos: {outros}")


def _admin(telefone, corpo):
    partes = corpo.split()
    cmd = partes[0].lower()
    if cmd == "/ativar" and len(partes) >= 2:
        plano = partes[2] if len(partes) > 2 and partes[2] in PLANOS else PLANO_PADRAO
        num = re.sub(r"\D", "", partes[1])
        db.cliente(num)
        db.ativar(num, plano, f"manual-{uuid.uuid4().hex[:8]}", PLANOS[plano]["preco"])
        wa.texto(num, f"✅ Pagamento confirmado! Plano {PLANOS[plano]['nome']} ativo. Pode mandar seus vídeos.")
        return f"Ativado: {num} ({plano})."
    if cmd == "/desativar" and len(partes) >= 2:
        db.desativar(re.sub(r"\D", "", partes[1]))
        return "Desativado."
    if cmd == "/clientes":
        linhas = [f"{c['telefone']} {c['nome'] or ''} – {c['plano'] or 'teste'} até "
                  f"{_data(c['ativo_ate']) if c['ativo_ate'] else '-'}" for c in db.listar()[:40]]
        return "\n".join(linhas) or "Nenhum cliente ainda."
    return "Comandos: /ativar NUMERO [basico|pro] · /desativar NUMERO · /clientes"


def ler_opcoes(legenda):
    legenda = legenda or ""
    tags = {t.lower() for t in re.findall(r"#(\w+)", legenda)}
    titulo = re.sub(r"#\w+", "", legenda).strip() or None
    formatos = ["reels", "feed", "quadrado", "youtube"] if "todos" in tags else ["reels"]
    for f in ("feed", "quadrado", "youtube"):
        if f in tags and f not in formatos:
            formatos.append(f)
    return {"titulo": titulo, "formatos": formatos, "legenda": "semlegenda" not in tags}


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
            wa.texto(tel, texto_situacao(tel) + "\n\n" + texto_assinar(tel) if s["motivo"] != "limite"
                     else texto_situacao(tel))
            return
        posicao = fila.qsize()
        espera = "" if posicao == 0 else f" Tem {posicao} vídeo(s) na sua frente."
        wa.texto(tel, f"🎬 Recebi! Editando agora, leva uns minutinhos.{espera}")
        fila.put({"telefone": tel, "media_id": midia["id"], "opcoes": ler_opcoes(midia.get("caption"))})
        return

    if tipo != "text":
        wa.texto(tel, "Por enquanto eu só entendo vídeos e mensagens de texto. 🙂")
        return

    corpo = msg["text"]["body"].strip()
    baixo = corpo.lower()
    if corpo.startswith("/") and tel in config.ADMINS:
        wa.texto(tel, _admin(tel, corpo))
    elif baixo.startswith("assinar"):
        plano = next((k for k in PLANOS if k in baixo), PLANO_PADRAO)
        wa.texto(tel, texto_assinar(tel, plano))
    elif baixo in ("plano", "status", "assinatura", "saldo"):
        wa.texto(tel, texto_situacao(tel))
    else:
        cl = db.cliente(tel)
        extra = ""
        if not cl["ativo_ate"] and cl["videos_gratis_usados"] == 0:
            extra = f"\n\n🎁 Seus primeiros {TESTE_GRATIS_VIDEOS} vídeos são grátis."
        wa.texto(tel, texto_ajuda(cl["nome"]) + extra)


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


def editar(tarefa):
    tel, op = tarefa["telefone"], tarefa["opcoes"]
    pasta = os.path.join(config.DADOS, "trabalhos", f"{tel}_{uuid.uuid4().hex[:8]}")
    os.makedirs(pasta, exist_ok=True)
    try:
        bruto = wa.baixar_midia(tarefa["media_id"], os.path.join(pasta, "bruto.mp4"))
        dur = info_video(bruto)["duracao"]
        if dur > DURACAO_MAX:
            wa.texto(tel, f"Esse vídeo tem {int(dur // 60)}min{int(dur % 60):02d}s. Por enquanto eu edito "
                          f"vídeos de até {DURACAO_MAX // 60} minutos. Pode cortar e mandar de novo? 🙏")
            return
        rel = processar(bruto, os.path.join(pasta, "saida"), formatos=op["formatos"],
                        titulo=op["titulo"], legenda=op["legenda"])
        db.registrar_uso(tel)
        resumo = (f"✨ Pronto! {rel['duracao_original']:.0f}s → {rel['duracao_final']:.0f}s "
                  f"({rel['tempo_cortado']:.0f}s de pausas cortadas)")
        for i, v in enumerate(rel["videos"]):
            arq = _caber_no_whatsapp(os.path.join(pasta, "saida", v["arquivo"]))
            wa.video(tel, arq, resumo if i == 0 else v["nome"])
        s = db.situacao(tel)
        rodape = (f"Restam {s['restantes']} vídeo(s) grátis." if s["motivo"] == "teste"
                  else f"Restam {s['restantes']} vídeos este mês." if s["pode"]
                  else texto_situacao(tel))
        wa.texto(tel, rodape + "\nDica: escreva um texto junto com o próximo vídeo e ele vira o gancho "
                      "dos primeiros segundos.")
    except Exception:  # noqa: BLE001
        traceback.print_exc()
        wa.texto(tel, "😕 Não consegui editar esse vídeo. Pode tentar mandar de novo? "
                      "Se continuar, grave de novo ou mande como documento.")
    finally:
        # vídeos dos clientes não ficam guardados no servidor
        shutil.rmtree(pasta, ignore_errors=True)


def _trabalhador():
    while True:
        t = fila.get()
        try:
            editar(t)
        finally:
            fila.task_done()


def iniciar_trabalhador():
    threading.Thread(target=_trabalhador, daemon=True).start()
