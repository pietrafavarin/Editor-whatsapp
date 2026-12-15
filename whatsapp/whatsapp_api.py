"""Envio e recebimento de mídia pela WhatsApp Cloud API (Meta).

WhatsAppFake simula tudo localmente: grava as respostas em dados_whatsapp/saida/.
"""
import json
import os
import shutil
import time

import requests

from . import config

LIMITE_VIDEO_MB = 15.5   # o WhatsApp recusa vídeos acima de 16 MB


class WhatsAppReal:
    def __init__(self):
        self.h = {"Authorization": f"Bearer {config.WA_TOKEN}"}
        self.url = f"{config.WA_API}/{config.WA_PHONE_NUMBER_ID}"

    def baixar_midia(self, media_id, destino):
        info = requests.get(f"{config.WA_API}/{media_id}", headers=self.h, timeout=30)
        info.raise_for_status()
        with requests.get(info.json()["url"], headers=self.h, stream=True, timeout=300) as r:
            r.raise_for_status()
            with open(destino, "wb") as f:
                for parte in r.iter_content(1 << 20):
                    f.write(parte)
        return destino

    def _enviar(self, payload):
        r = requests.post(f"{self.url}/messages", headers=self.h, timeout=60,
                          json={"messaging_product": "whatsapp", **payload})
        if r.status_code >= 400:
            raise RuntimeError(f"WhatsApp recusou: {r.status_code} {r.text[:500]}")
        return r.json()

    def texto(self, para, corpo):
        return self._enviar({"to": para, "type": "text", "text": {"body": corpo, "preview_url": True}})

    def video(self, para, caminho, legenda=""):
        with open(caminho, "rb") as f:
            up = requests.post(f"{self.url}/media", headers=self.h, timeout=300,
                               data={"messaging_product": "whatsapp", "type": "video/mp4"},
                               files={"file": (os.path.basename(caminho), f, "video/mp4")})
        up.raise_for_status()
        return self._enviar({"to": para, "type": "video",
                             "video": {"id": up.json()["id"], "caption": legenda}})

    def modelo(self, para, nome, parametros, idioma="pt_BR"):
        """Mensagem de modelo aprovado pela Meta (única permitida fora da janela de 24h)."""
        return self._enviar({"to": para, "type": "template",
                             "template": {"name": nome, "language": {"code": idioma},
                                          "components": _componentes(parametros)}})

    def documento(self, para, caminho, legenda=""):
        mime = "application/x-subrip" if caminho.endswith(".srt") else "text/plain"
        with open(caminho, "rb") as f:
            up = requests.post(f"{self.url}/media", headers=self.h, timeout=120,
                               data={"messaging_product": "whatsapp", "type": mime},
                               files={"file": (os.path.basename(caminho), f, mime)})
        up.raise_for_status()
        return self._enviar({"to": para, "type": "document",
                             "document": {"id": up.json()["id"], "caption": legenda,
                                          "filename": os.path.basename(caminho)}})


def _componentes(parametros):
    return [{"type": "body", "parameters": [{"type": "text", "text": str(x)} for x in parametros]}]


class WhatsAppFake:
    """Simulação: 'media_id' é o caminho de um arquivo local; respostas viram arquivos."""

    def __init__(self):
        self.saida = os.path.join(config.DADOS, "saida")
        os.makedirs(self.saida, exist_ok=True)
        self.log = os.path.join(self.saida, "mensagens.jsonl")

    def _registrar(self, para, tipo, **dados):
        with open(self.log, "a", encoding="utf-8") as f:
            f.write(json.dumps({"para": para, "tipo": tipo, "hora": time.strftime("%H:%M:%S"), **dados},
                               ensure_ascii=False) + "\n")

    def baixar_midia(self, media_id, destino):
        shutil.copy(media_id, destino)
        return destino

    def texto(self, para, corpo):
        self._registrar(para, "texto", texto=corpo)

    def video(self, para, caminho, legenda=""):
        nome = f"{para}_{int(time.time()*1000)}_{os.path.basename(caminho)}"
        shutil.copy(caminho, os.path.join(self.saida, nome))
        self._registrar(para, "video", arquivo=nome, legenda=legenda,
                        mb=round(os.path.getsize(caminho) / 1e6, 2))

    def modelo(self, para, nome, parametros, idioma="pt_BR"):
        self._registrar(para, "modelo", modelo=nome, parametros=[str(x) for x in parametros])

    def documento(self, para, caminho, legenda=""):
        nome = f"{para}_{os.path.basename(caminho)}"
        shutil.copy(caminho, os.path.join(self.saida, nome))
        self._registrar(para, "documento", arquivo=nome, legenda=legenda)


def cliente_whatsapp():
    return WhatsAppReal() if config.MODO == "real" else WhatsAppFake()
