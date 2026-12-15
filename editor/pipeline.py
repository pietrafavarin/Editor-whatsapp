"""Fluxo completo: vídeo bruto -> transcrição -> cortes -> versões por formato com legenda."""
import json
import os
import time

from . import cortes, legendas, render
from .transcribe import transcrever


def processar(entrada: str, pasta_saida: str, formatos=("reels", "feed", "quadrado", "youtube"),
              modelo="small", pausa_max=0.35, cortar_vicios=True, zoom=1.12, destaque="amarelo",
              maiusculas=True, titulo=None, legenda=True, foco_x=0.5, modo="auto", musica=None,
              progresso=lambda etapa, pct: None, manter_mestre=False):
    """manter_mestre=True guarda o corte principal e as palavras para corrigir a legenda depois."""
    os.makedirs(pasta_saida, exist_ok=True)
    t0 = time.time()
    info = render.info_video(entrada)

    progresso("Transcrevendo a fala", 5)
    palavras = transcrever(entrada, modelo=modelo) if info["audio"] else []

    progresso("Cortando silêncios e vícios", 35)
    trechos, mantidas = cortes.calcular_trechos(palavras, info["duracao"], pausa_max=pausa_max,
                                                cortar_vicios=cortar_vicios)
    ficaram = {(p.inicio, p.fim) for p in mantidas}
    removidas = [p.texto for p in palavras if (p.inicio, p.fim) not in ficaram]
    novas = cortes.remapear_palavras(mantidas, trechos)

    progresso("Montando o corte principal", 45)
    mestre = os.path.join(pasta_saida, "_mestre.mp4")
    render.render_mestre(entrada, trechos, mestre, info["w"], info["h"], zoom=zoom, tem_audio=info["audio"])
    dur_final = render.info_video(mestre)["duracao"]

    with open(os.path.join(pasta_saida, "legenda.srt"), "w", encoding="utf-8") as f:
        f.write(legendas.gerar_srt(novas))
    with open(os.path.join(pasta_saida, "transcricao.txt"), "w", encoding="utf-8") as f:
        f.write(" ".join(p.texto for p in mantidas) + "\n")

    estilo = {"formatos": list(formatos), "destaque": destaque, "maiusculas": maiusculas,
              "titulo": titulo, "legenda": legenda, "foco_x": foco_x, "modo": modo, "musica": musica}
    resultados = gerar_formatos(pasta_saida, mestre, novas, estilo, dur_final, progresso)
    if manter_mestre:
        with open(os.path.join(pasta_saida, "edicao.json"), "w", encoding="utf-8") as f:
            json.dump({"palavras": novas, "estilo": estilo, "duracao_final": dur_final}, f, ensure_ascii=False)
    else:
        os.remove(mestre)

    relatorio = {
        "duracao_original": round(info["duracao"], 2),
        "duracao_final": round(dur_final, 2),
        "tempo_cortado": round(info["duracao"] - dur_final, 2),
        "cortes": len(trechos),
        "vicios_removidos": removidas,
        "palavras": len(mantidas),
        "videos": resultados,
        "tempo_processamento": round(time.time() - t0, 1),
    }
    with open(os.path.join(pasta_saida, "relatorio.json"), "w", encoding="utf-8") as f:
        json.dump(relatorio, f, ensure_ascii=False, indent=2)
    progresso("Pronto", 100)
    return relatorio


def gerar_formatos(pasta_saida, mestre, palavras, estilo, dur_final, progresso=lambda e, p: None):
    """Reenquadra o corte principal em cada formato e queima a legenda."""
    resultados = []
    formatos = estilo["formatos"]
    for i, fmt in enumerate(formatos):
        cfg = render.FORMATOS[fmt]
        progresso(f"Gerando {cfg['nome']}", 50 + int(45 * i / len(formatos)))
        ass = os.path.join(pasta_saida, f"_{fmt}.ass")
        with open(ass, "w", encoding="utf-8") as f:
            f.write(legendas.gerar_ass(palavras, cfg["w"], cfg["h"], destaque=estilo["destaque"],
                                       maiusculas=estilo["maiusculas"], titulo=estilo["titulo"],
                                       com_legenda=estilo["legenda"]))
        saida = os.path.join(pasta_saida, f"{fmt}.mp4")
        render.render_formato(mestre, saida, cfg["w"], cfg["h"], ass_arquivo=ass, foco_x=estilo["foco_x"],
                              modo=estilo["modo"], musica=estilo.get("musica"))
        render.miniatura(saida, os.path.join(pasta_saida, f"{fmt}.jpg"), t=min(1.5, dur_final / 2))
        os.remove(ass)
        resultados.append({"formato": fmt, "nome": cfg["nome"], "arquivo": f"{fmt}.mp4",
                           "miniatura": f"{fmt}.jpg"})
    return resultados


def _trocar(texto, de, para):
    """Troca mantendo a pontuação colada ("Goku," -> "gloss,"); o texto novo fica como foi digitado."""
    import re
    m = re.match(r"^(\W*)(.*?)(\W*)$", texto)
    pre, nucleo, pos = m.groups()
    if nucleo.lower() != de.lower():
        return None
    return pre + para + pos


def corrigir_palavras(palavras, de, para):
    """Substitui uma palavra ou expressão (várias palavras) na lista [(ini, fim, texto)]."""
    alvo = de.split()
    novas, i, trocas = [], 0, 0
    while i < len(palavras):
        janela = palavras[i:i + len(alvo)]
        if len(janela) == len(alvo):
            limpos = [_trocar(w[2], a, a) for w, a in zip(janela, alvo)]
            if all(x is not None for x in limpos):
                primeira = _trocar(janela[0][2], alvo[0], para) if len(alvo) == 1 else None
                if primeira is None:
                    import re
                    pre = re.match(r"^\W*", janela[0][2]).group(0)
                    pos = re.search(r"\W*$", janela[-1][2]).group(0)
                    primeira = pre + para + pos
                novas.append((janela[0][0], janela[-1][1], primeira))
                i += len(alvo)
                trocas += 1
                continue
        novas.append(tuple(palavras[i]))
        i += 1
    return novas, trocas


def refazer_legenda(pasta, correcoes=(), estilo_novo=None, progresso=lambda e, p: None):
    """Corrige palavras e/ou muda o estilo sem transcrever nem cortar de novo."""
    with open(os.path.join(pasta, "edicao.json"), encoding="utf-8") as f:
        ed = json.load(f)
    palavras = [tuple(p) for p in ed["palavras"]]
    total = 0
    for de, para in correcoes:
        palavras, n = corrigir_palavras(palavras, de, para)
        total += n
    estilo = {**ed["estilo"], **(estilo_novo or {})}
    resultados = gerar_formatos(pasta, os.path.join(pasta, "_mestre.mp4"), palavras, estilo,
                                ed["duracao_final"], progresso)
    ed.update(palavras=palavras, estilo=estilo)
    with open(os.path.join(pasta, "edicao.json"), "w", encoding="utf-8") as f:
        json.dump(ed, f, ensure_ascii=False)
    with open(os.path.join(pasta, "legenda.srt"), "w", encoding="utf-8") as f:
        f.write(legendas.gerar_srt(palavras))
    return {"trocas": total, "videos": resultados, "duracao_final": ed["duracao_final"]}
