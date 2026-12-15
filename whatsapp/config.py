"""Configuração por variáveis de ambiente (nunca coloque chaves no código)."""
import os

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DADOS = os.environ.get("DADOS_DIR", os.path.join(BASE, "dados_whatsapp"))

# "fake" = simulação local (sem Meta nem Mercado Pago); "real" = produção
MODO = os.environ.get("MODO", "fake")

# WhatsApp Cloud API (Meta)
WA_TOKEN = os.environ.get("WA_TOKEN", "")                  # token de acesso permanente
WA_PHONE_NUMBER_ID = os.environ.get("WA_PHONE_NUMBER_ID", "")
WA_VERIFY_TOKEN = os.environ.get("WA_VERIFY_TOKEN", "troque-este-texto")
WA_APP_SECRET = os.environ.get("WA_APP_SECRET", "")        # valida a assinatura das mensagens
WA_API = os.environ.get("WA_API", "https://graph.facebook.com/v21.0")

# Mercado Pago
MP_TOKEN = os.environ.get("MP_ACCESS_TOKEN", "")
URL_PUBLICA = os.environ.get("URL_PUBLICA", "http://localhost:8000")  # endereço do servidor no ar

# Administração: números que podem usar comandos de admin pelo WhatsApp
ADMINS = {n.strip() for n in os.environ.get("ADMINS", "").split(",") if n.strip()}

NOME_SERVICO = os.environ.get("NOME_SERVICO", "Editor")

# Painel web (/painel): usuário "admin" e esta senha. Sem senha, o painel fica desligado.
PAINEL_SENHA = os.environ.get("PAINEL_SENHA", "")

# Hora (0-23) em que rodam lembretes, limpeza e backup
HORA_ROTINA = int(os.environ.get("HORA_ROTINA", "10"))
