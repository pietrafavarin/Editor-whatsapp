"""Fluxo completo: vídeo bruto -> transcrição -> cortes -> versões por formato com legenda."""
import json
import os
import time

from . import cortes, legendas, render
from .transcribe import transcrever


def processar(entrada: str, pasta_saida: str, formatos=("reels", "feed", "quadrado", "youtube"),
              modelo="small", pausa_max=0.35, cortar_vicios=True, zoom=1.12, destaque="amarelo",
              maiusculas=True, titulo=None, legenda=True, foco_x=0.5, modo="auto", musica=None,
              progresso=lambda etapa, pct: None):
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

    resultados = []
    for i, fmt in enumerate(formatos):
        cfg = render.FORMATOS[fmt]
        progresso(f"Gerando {cfg['nome']}", 50 + int(45 * i / len(formatos)))
        ass = os.path.join(pasta_saida, f"_{fmt}.ass")
        with open(ass, "w", encoding="utf-8") as f:
            f.write(legendas.gerar_ass(novas, cfg["w"], cfg["h"], destaque=destaque,
                                       maiusculas=maiusculas, titulo=titulo,
                                       com_legenda=legenda))
        saida = os.path.join(pasta_saida, f"{fmt}.mp4")
        render.render_formato(mestre, saida, cfg["w"], cfg["h"], ass_arquivo=ass, foco_x=foco_x,
                              modo=modo, musica=musica)
        render.miniatura(saida, os.path.join(pasta_saida, f"{fmt}.jpg"), t=min(1.5, dur_final / 2))
        os.remove(ass)
        resultados.append({"formato": fmt, "nome": cfg["nome"], "arquivo": f"{fmt}.mp4",
                           "miniatura": f"{fmt}.jpg"})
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
