#!/usr/bin/env python3
"""Uso: python editar.py video_bruto.mp4 [--saida pasta] [--formatos reels,youtube] [--titulo "Gancho"]"""
import argparse
import json

from editor.pipeline import processar
from editor.render import FORMATOS

ap = argparse.ArgumentParser(description="Transforma um vídeo bruto em vídeos prontos para as redes.")
ap.add_argument("video")
ap.add_argument("--saida", default="saida")
ap.add_argument("--formatos", default=",".join(FORMATOS), help="reels,feed,quadrado,youtube")
ap.add_argument("--titulo", help="texto de gancho nos 3 primeiros segundos")
ap.add_argument("--modelo", default="small", help="modelo Whisper: tiny, base, small, medium")
ap.add_argument("--pausa-max", type=float, default=0.35, help="pausas maiores que isso (s) são cortadas")
ap.add_argument("--manter-vicios", action="store_true", help="não cortar 'é,', 'tipo,', 'hã'...")
ap.add_argument("--zoom", type=float, default=1.12, help="zoom alternado nos cortes (1 = desliga)")
ap.add_argument("--cor", default="amarelo", choices=["amarelo", "verde", "rosa", "branco"])
ap.add_argument("--minusculas", action="store_true")
ap.add_argument("--sem-legenda", action="store_true", help="não queimar legenda (vídeo que já tem)")
ap.add_argument("--foco-x", type=float, default=0.5, help="0 = esquerda, 0.5 = centro, 1 = direita")
ap.add_argument("--modo", default="auto", choices=["auto", "cortar", "desfoque"])
ap.add_argument("--musica", help="arquivo de música de fundo (abaixa sozinha durante a fala)")
a = ap.parse_args()

rel = processar(a.video, a.saida, formatos=a.formatos.split(","), modelo=a.modelo,
                pausa_max=a.pausa_max, cortar_vicios=not a.manter_vicios, zoom=a.zoom,
                destaque=a.cor, maiusculas=not a.minusculas, titulo=a.titulo, legenda=not a.sem_legenda, foco_x=a.foco_x,
                modo=a.modo, musica=a.musica,
                progresso=lambda e, p: print(f"[{p:3d}%] {e}", flush=True))
print(json.dumps(rel, ensure_ascii=False, indent=2))
