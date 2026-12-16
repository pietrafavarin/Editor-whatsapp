"""Administração pela linha de comando (controle manual de pagamentos).

  python -m whatsapp.admin clientes
  python -m whatsapp.admin ativar 5511999998888 basico anual   # recebeu Pix na mão
  python -m whatsapp.admin desativar 5511999998888
  python -m whatsapp.admin rotina                            # lembretes + limpeza + backup agora
"""
import re
import sys
import uuid
from datetime import datetime

from . import db
from .planos import CICLO_PADRAO, PLANO_PADRAO, codigo, nome, preco


def main(args):
    db.iniciar()
    if not args or args[0] == "clientes":
        print(f"{'TELEFONE':15} {'NOME':20} {'PLANO':14} {'CARTÃO':7} {'ATIVO ATÉ':12} VÍDEOS")
        for c in db.listar():
            ate = datetime.fromisoformat(c["ativo_ate"]).strftime("%d/%m/%Y") if c["ativo_ate"] else "-"
            plano = nome(codigo(c["plano"], c["ciclo"] or CICLO_PADRAO)) if c["plano"] else "teste"
            cartao = "sim" if c["assinatura_status"] == "authorized" else "-"
            print(f"{c['telefone']:15} {(c['nome'] or '')[:20]:20} {plano:14} {cartao:7} {ate:12} "
                  f"{c['videos_mes'] if c['plano'] else c['videos_gratis_usados']}")
    elif args[0] == "ativar":
        tel = re.sub(r"\D", "", args[1])
        plano = codigo(args[2] if len(args) > 2 else PLANO_PADRAO, args[3] if len(args) > 3 else CICLO_PADRAO)
        db.cliente(tel)
        db.ativar(tel, plano, f"manual-{uuid.uuid4().hex[:8]}", preco(plano))
        print("Ativado:", tel, nome(plano), "até", db.situacao(tel)["ativo_ate"][:10])
        try:
            from .bot import avisar_ativacao
            avisar_ativacao(tel, plano)
        except Exception as e:  # noqa: BLE001
            print("Aviso: não consegui mandar a mensagem de confirmação:", e)
    elif args[0] == "desativar":
        from .bot import desativar
        print("Desativado." + desativar(re.sub(r"\D", "", args[1])))
    elif args[0] == "rotina":
        from .bot import rotina_diaria
        print(rotina_diaria())
    else:
        print(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
