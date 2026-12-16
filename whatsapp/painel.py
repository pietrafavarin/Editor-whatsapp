"""Painel de administração: /painel  (usuário 'admin', senha em PAINEL_SENHA)."""
import hashlib
import hmac
import os
import uuid
from datetime import datetime, timedelta

from flask import Blueprint, Response, abort, redirect, render_template_string, request, send_file

from .marca import CABECA, TOPO
from . import config, db
from .planos import CICLO_PADRAO, DIAS_TOLERANCIA, PLANOS, codigo, nome, preco, separar, todos_os_codigos

painel = Blueprint("painel", __name__)


def _token():
    return hmac.new(config.PAINEL_SENHA.encode(), b"painel-csrf", hashlib.sha256).hexdigest()[:32]


@painel.before_request
def _proteger():
    if not config.PAINEL_SENHA:
        abort(404)  # painel desligado sem senha configurada
    auth = request.authorization
    if not auth or auth.username != "admin" or not hmac.compare_digest(auth.password or "", config.PAINEL_SENHA):
        return Response("Senha necessária", 401, {"WWW-Authenticate": 'Basic realm="Painel"'})
    if request.method == "POST" and not hmac.compare_digest(request.form.get("t", ""), _token()):
        abort(403)


def _reais(v):
    return f"R$ {v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


@painel.app_template_filter("reais")
def _filtro_reais(v):
    return _reais(v)


RENOVACAO = {"authorized": "Cartão (automática)", "cancelled": "Cartão cancelado", "paused": "Cartão pausado",
             "pending": "Pix (sem renovação)"}


def _fmt_data(iso, com_hora=False):
    if not iso:
        return "-"
    d = datetime.fromisoformat(iso)
    return d.strftime("%d/%m/%Y %H:%M" if com_hora else "%d/%m/%Y")


PAGINA = """<!DOCTYPE html>
<html lang="pt-BR"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Painel · {{ nome }}</title>
{{ cabeca|safe }}
<style>
 body{font-size:15px;line-height:1.45}
 main{max-width:1100px;margin:0 auto;padding:20px 14px 60px}
 h1{font-size:22px;margin:0 0 14px} h2{font-size:17px;margin:28px 0 10px}
 .cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:10px}
 .card{background:var(--papel-alto);border:1px solid var(--linha);border-radius:12px;padding:12px 14px}
 .card b{display:block;font-size:26px} .card span{color:var(--tinta-suave);font-size:13px}
 .tabela{overflow-x:auto;background:var(--papel-alto);border:1px solid var(--linha);border-radius:12px}
 table{border-collapse:collapse;width:100%;font-size:14px}
 th,td{padding:8px 10px;border-bottom:1px solid var(--linha);text-align:left;white-space:nowrap}
 th{color:var(--tinta-suave);font-weight:600;font-size:12px;text-transform:uppercase}
 .ok{color:var(--verde);font-weight:600}.venc{color:var(--alerta);font-weight:600}.teste{color:var(--tinta-suave)}
 form.inline{display:inline} button,select,input{font:inherit;padding:6px 9px;border-radius:8px;border:1px solid var(--linha);background:var(--papel-alto);color:var(--tinta)}
 button.p{background:var(--amarelo);color:var(--tinta);border:0;font-weight:700} button{cursor:pointer}
 .linha{display:flex;gap:8px;flex-wrap:wrap;align-items:center}
 .msg{background:var(--amarelo-claro);border:1px solid var(--linha);padding:10px 12px;border-radius:10px;margin-bottom:14px}
 small{color:var(--tinta-suave)}
</style></head><body><main>
<div class="topo">{{ topo|safe }}<small>Painel</small></div>
{% if msg %}<div class="msg">{{ msg }}</div>{% endif %}
<div class="cards">
 <div class="card"><b>{{ e.ativos }}</b><span>assinantes ativos</span></div>
 <div class="card"><b>{{ e.renovam }}</b><span>renovam sozinhos no cartão</span></div>
 <div class="card"><b>{{ e.clientes }}</b><span>contatos no total</span></div>
 <div class="card"><b>{{ receita }}</b><span>recebido este mês</span></div>
 <div class="card"><b>{{ e.videos_mes }}</b><span>vídeos editados no mês</span></div>
 <div class="card"><b>{{ e.na_fila }}</b><span>na fila agora</span></div>
 <div class="card"><b>{{ e.erros_7d }}</b><span>erros em 7 dias</span></div>
</div>

<h2>Ativar manualmente (Pix recebido direto, sem renovação)</h2>
<form method="post" action="painel/ativar" class="linha">
 <input type="hidden" name="t" value="{{ t }}">
 <input name="telefone" placeholder="Número com DDD, ex. 11999998888" required>
 <select name="plano">{% for p in produtos %}<option value="{{ p.codigo }}">{{ p.nome }} ({{ p.preco|reais }})</option>{% endfor %}</select>
 <button class="p">Ativar</button>
</form>
<small>Mensal = 30 dias, anual = 365 dias. Números sem o 55 recebem o código do Brasil automaticamente.</small>

<h2>Clientes</h2>
<div class="tabela"><table>
<tr><th>Nome</th><th>WhatsApp</th><th>Situação</th><th>Plano</th><th>Renovação</th><th>Ativo até</th><th>Vídeos usados</th><th>Total</th><th></th></tr>
{% for c in clientes %}<tr>
 <td>{{ c.nome or '-' }}</td><td>{{ c.telefone }}</td>
 <td class="{{ c.classe }}">{{ c.situacao }}</td><td>{{ c.plano_nome }}</td><td>{{ c.renovacao }}</td><td>{{ c.ate }}</td>
 <td>{{ c.uso }}</td><td>{{ c.total_videos }}</td>
 <td>{% if c.classe == 'ok' %}<form class="inline" method="post" action="painel/desativar" onsubmit="return confirm('Desativar {{ c.telefone }} agora? A renovação no cartão também é cancelada.')">
   <input type="hidden" name="t" value="{{ t }}"><input type="hidden" name="telefone" value="{{ c.telefone }}"><button>Desativar</button></form>{% endif %}
   <form class="inline" method="post" action="painel/apagar" onsubmit="return confirm('Apagar TODOS os dados de {{ c.telefone }}? Não dá para desfazer.')">
   <input type="hidden" name="t" value="{{ t }}"><input type="hidden" name="telefone" value="{{ c.telefone }}"><button>Apagar dados</button></form></td>
</tr>{% else %}<tr><td colspan="9">Nenhum cliente ainda.</td></tr>{% endfor %}
</table></div>

<h2>Últimos vídeos</h2>
<div class="tabela"><table>
<tr><th>#</th><th>Cliente</th><th>Tipo</th><th>Situação</th><th>Recebido</th><th>Concluído</th><th>Erro</th></tr>
{% for w in trabalhos %}<tr><td>{{ w.id }}</td><td>{{ w.nome or w.telefone }}</td><td>{{ w.tipo }}</td>
 <td class="{{ 'venc' if w.status == 'erro' else 'ok' if w.status == 'pronto' else '' }}">{{ w.status }}</td>
 <td>{{ w.criado }}</td><td>{{ w.concluido }}</td><td><small>{{ w.erro or '' }}</small></td></tr>
{% else %}<tr><td colspan="7">Nenhum vídeo ainda.</td></tr>{% endfor %}
</table></div>

<h2>Últimos pagamentos</h2>
<div class="tabela"><table>
<tr><th>Data</th><th>Cliente</th><th>Produto</th><th>Valor</th><th>Origem</th></tr>
{% for p in pagamentos %}<tr><td>{{ p.data }}</td><td>{{ p.nome or p.telefone }}</td><td>{{ p.produto }}</td>
 <td>{{ p.valor|reais }}</td><td>{{ 'manual' if p.id.startswith('manual') else 'Mercado Pago' }}</td></tr>
{% else %}<tr><td colspan="5">Nenhum pagamento ainda.</td></tr>{% endfor %}
</table></div>

<h2>Manutenção</h2>
<div class="linha">
 <form method="post" action="painel/rotina" class="inline"><input type="hidden" name="t" value="{{ t }}">
  <button>Rodar agora: lembretes, limpeza e backup</button></form>
 <a href="painel/backup"><button type="button">Baixar cópia do banco de dados</button></a>
</div>
<p><small>A rotina também roda sozinha todos os dias às {{ hora }}h.</small></p>
</main></body></html>"""


@painel.get("/painel")
def inicio():
    agora = datetime.now()
    clientes = []
    for c in db.listar():
        cartao = c["assinatura_id"] and c["assinatura_status"] == "authorized"
        fim = datetime.fromisoformat(c["ativo_ate"]) if c["ativo_ate"] else None
        if fim and fim + timedelta(days=DIAS_TOLERANCIA if cartao else 0) >= agora:
            situacao, classe = "Ativo", "ok"
        elif c["ativo_ate"]:
            situacao, classe = "Vencido", "venc"
        else:
            situacao, classe = "Teste grátis", "teste"
        uso = (c["videos_mes"] or 0) if c["plano"] else c["videos_gratis_usados"]
        if c["plano"]:
            uso = f"{uso} de {PLANOS[c['plano']]['videos_mes']}" + (f" (+{c['extras']} extras)" if c["extras"] else "")
        clientes.append({**c, "situacao": situacao, "classe": classe, "uso": uso, "ate": _fmt_data(c["ativo_ate"]),
                         "plano_nome": nome(codigo(c["plano"], c["ciclo"] or CICLO_PADRAO)) if c["plano"] else "-",
                         "renovacao": RENOVACAO.get(c["assinatura_status"] or "", "Pix (sem renovação)")
                         if c["plano"] else "-"})
    trabalhos = [{**w, "criado": _fmt_data(w["criado_em"], True), "concluido": _fmt_data(w["concluido_em"], True)}
                 for w in db.ultimos_trabalhos(40)]
    pagamentos = [{**p, "data": _fmt_data(p["criado_em"], True), "produto": nome(p["plano"])}
                  for p in db.ultimos_pagamentos(40)]
    e = db.estatisticas()
    return render_template_string(PAGINA, cabeca=CABECA, topo=TOPO, nome=config.NOME_SERVICO, e=e, clientes=clientes, trabalhos=trabalhos,
                                  pagamentos=pagamentos, t=_token(),
                                  produtos=[{"codigo": k, "nome": nome(k), "preco": preco(k)} for k in todos_os_codigos()], hora=config.HORA_ROTINA,
                                  receita=_reais(e["receita_mes"]),
                                  msg=request.args.get("msg"))


def _numero(txt):
    from .bot import numero
    return numero(txt)


@painel.post("/painel/ativar")
def ativar():
    from .bot import avisar_ativacao
    tel, plano = _numero(request.form.get("telefone")), request.form.get("plano")
    if len(tel) < 12 or not separar(plano):
        return redirect("../painel?msg=Número ou plano inválido.")
    db.cliente(tel)
    db.ativar(tel, plano, f"manual-{uuid.uuid4().hex[:8]}", preco(plano))
    try:
        avisar_ativacao(tel, plano)
        aviso = "O cliente foi avisado pelo WhatsApp."
    except Exception:  # noqa: BLE001
        aviso = "Não consegui avisar pelo WhatsApp (o cliente precisa ter falado com o robô nas últimas 24h)."
    return redirect(f"../painel?msg=Ativado: {tel}. {aviso}")


@painel.post("/painel/desativar")
def desativar():
    from .bot import desativar as desativar_cliente
    aviso = desativar_cliente(_numero(request.form.get("telefone")))
    return redirect("../painel?msg=Desativado." + aviso)


@painel.post("/painel/apagar")
def apagar():
    from .bot import apagar_cliente
    tel = _numero(request.form.get("telefone"))
    feito = apagar_cliente(tel)
    return redirect("../painel?msg=" + (f"Dados de {tel} apagados. Os registros de pagamento ficam pelo prazo legal."
                                        if feito else "Número não encontrado."))


@painel.post("/painel/rotina")
def rotina():
    from .bot import rotina_diaria
    r = rotina_diaria()
    return redirect(f"../painel?msg=Feito: {r['lembretes']} lembrete(s), {r['limpos']} vídeo(s) antigos apagados, "
                    f"{r['inativos_apagados']} cadastro(s) inativo(s) apagado(s), backup salvo.")


@painel.get("/painel/backup")
def backup():
    destino = os.path.join(config.DADOS, "backups", f"download_{uuid.uuid4().hex[:6]}.db")
    os.makedirs(os.path.dirname(destino), exist_ok=True)
    db.backup(destino)
    resp = send_file(destino, as_attachment=True, download_name=f"clientes_{datetime.now():%Y-%m-%d}.db")
    resp.call_on_close(lambda: os.remove(destino))
    return resp
