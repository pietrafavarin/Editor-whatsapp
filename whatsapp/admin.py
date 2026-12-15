"""Administração pela linha de comando (controle manual de pagamentos).

  python -m whatsapp.admin clientes
  python -m whatsapp.admin ativar 5511999998888 basico      # recebeu Pix na mão
  python -m whatsapp.admin desativar 5511999998888
  python -m whatsapp.admin lembretes                         # avisa quem vence em até 3 dias
"""
import re
import sys
import uuid
from datetime import datetime

from . import db
from .planos import PLANOS, PLANO_PADRAO


def main(args):
    db.iniciar()
    if not args or args[0] == "clientes":
        print(f"{'TELEFONE':15} {'NOME':20} {'PLANO':8} {'ATIVO ATÉ':12} VÍDEOS NO MÊS")
        for c in db.listar():
            ate = datetime.fromisoformat(c["ativo_ate"]).strftime("%d/%m/%Y") if c["ativo_ate"] else "-"
            print(f"{c['telefone']:15} {(c['nome'] or '')[:20]:20} {c['plano'] or 'teste':8} {ate:12} "
                  f"{c['videos_mes'] if c['plano'] else c['videos_gratis_usados']}")
    elif args[0] == "ativar":
        tel = re.sub(r"\D", "", args[1])
        plano = args[2] if len(args) > 2 else PLANO_PADRAO
        db.cliente(tel)
        db.ativar(tel, plano, f"manual-{uuid.uuid4().hex[:8]}", PLANOS[plano]["preco"])
        print("Ativado:", tel, plano, "até", db.situacao(tel)["ativo_ate"][:10])
        try:
            from .bot import wa
            wa.texto(tel, f"✅ Pagamento confirmado! Plano {PLANOS[plano]['nome']} ativo. Pode mandar seus vídeos.")
        except Exception as e:  # noqa: BLE001
            print("Aviso: não consegui mandar a mensagem de confirmação:", e)
    elif args[0] == "desativar":
        db.desativar(re.sub(r"\D", "", args[1]))
        print("Desativado.")
    elif args[0] == "lembretes":
        from .bot import texto_assinar, wa
        for c in db.vencendo(3):
            data = datetime.fromisoformat(c["ativo_ate"]).strftime("%d/%m")
            wa.texto(c["telefone"], f"Oi! Sua assinatura vence em {data}. Para não ficar sem edição:\n\n"
                     + texto_assinar(c["telefone"], c["plano"]))
            print("Lembrete enviado para", c["telefone"])
    else:
        print(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
