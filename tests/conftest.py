import os
import shutil
import tempfile

import pytest

DADOS = tempfile.mkdtemp(prefix="wa_testes_")
os.environ["DADOS_DIR"] = DADOS
os.environ["MODO"] = "fake"
os.environ["ADMINS"] = "5511900000001"
os.environ["PAINEL_SENHA"] = "senha-teste"


def _video_teste(caminho, segundos=4):
    import subprocess
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", f"testsrc=s=320x568:d={segundos}:r=15",
                    "-f", "lavfi", "-i", f"sine=f=300:d={segundos}", "-c:v", "libx264", "-preset", "ultrafast",
                    "-c:a", "aac", "-shortest", caminho], check=True)
    return caminho


@pytest.fixture
def ambiente(monkeypatch):
    """Banco limpo + edição de vídeo simulada (rápida)."""
    for nome in os.listdir(DADOS):
        caminho = os.path.join(DADOS, nome)
        shutil.rmtree(caminho) if os.path.isdir(caminho) else os.remove(caminho)
    from whatsapp import bot, db
    from whatsapp import whatsapp_api
    bot.wa = whatsapp_api.WhatsAppFake()
    db.iniciar()
    video = _video_teste(os.path.join(DADOS, "entrada.mp4"))

    def processar_falso(entrada, saida, formatos=("reels",), manter_mestre=False, **kw):
        import json
        os.makedirs(saida, exist_ok=True)
        for f in formatos:
            shutil.copy(entrada, os.path.join(saida, f"{f}.mp4"))
        if manter_mestre:
            shutil.copy(entrada, os.path.join(saida, "_mestre.mp4"))
            json.dump({"palavras": [[0, 1, "Gente,"], [1, 2, "fiz"], [2, 3, "Goku"]],
                       "estilo": {"formatos": list(formatos), **kw}, "duracao_final": 3.0},
                      open(os.path.join(saida, "edicao.json"), "w"))
        return {"duracao_original": 4.0, "duracao_final": 3.0, "tempo_cortado": 1.0, "cortes": 2,
                "videos": [{"formato": f, "nome": f, "arquivo": f"{f}.mp4"} for f in formatos]}

    chamadas = []

    def refazer_falso(saida, correcoes=(), estilo_novo=None):
        chamadas.append({"correcoes": list(correcoes), "estilo": estilo_novo})
        trocas = sum(1 for de, _ in correcoes if de.lower() == "goku")
        return {"trocas": trocas, "videos": [{"formato": "reels", "nome": "reels", "arquivo": "reels.mp4"}],
                "duracao_final": 3.0}

    monkeypatch.setattr(bot, "processar", processar_falso)
    monkeypatch.setattr(bot, "refazer_legenda", refazer_falso)
    return {"video": video, "refazer": chamadas}
