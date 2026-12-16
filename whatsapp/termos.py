"""Termos de uso públicos em /termos. Os números vêm de planos.py, para o texto nunca ficar diferente do sistema."""
from flask import Blueprint, render_template_string

from . import config
from .marca import CABECA, TOPO
from .bot import DURACAO_MAX
from .planos import DIAS_COTA, EXTRAS, HORAS_PARA_CORRIGIR, PLANOS, TESTE_GRATIS_VIDEOS, economia_anual

termos = Blueprint("termos", __name__)


def _reais(v):
    return f"R$ {v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


PAGINA = """<!DOCTYPE html>
<html lang="pt-BR"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Termos de Uso · {{ c.NOME_SERVICO }}</title>
{{ cabeca|safe }}
<style>
 body{font-size:16px;line-height:1.6}
 main{max-width:760px;margin:0 auto;padding:32px 20px 64px}
 h1{font-size:34px;line-height:1.15;margin:0 0 6px} h2{font-size:19px;margin:32px 0 8px}
 .data{color:var(--tinta-suave);margin:0 0 24px}
 .resumo{background:var(--amarelo-claro);border:1px solid var(--linha);border-radius:12px;padding:16px 18px}
 .resumo ul{margin:6px 0 0;padding-left:20px}
 table{border-collapse:collapse;width:100%;font-size:15px;margin:8px 0}
 th,td{border:1px solid var(--linha);padding:8px 10px;text-align:left;vertical-align:top}
 th{background:var(--papel)} td{background:var(--papel-alto)} .tabela{overflow-x:auto}
</style></head><body><main>
<div class="topo">{{ topo|safe }}</div>
<h1>Termos de Uso</h1>
<p class="data">{{ c.NOME_SERVICO }} · Última atualização: {{ c.POLITICA_ATUALIZADA_EM }}</p>

<div class="resumo"><strong>Resumo</strong>
<ul>
 <li>Você manda um vídeo pelo WhatsApp e recebe de volta a versão editada automaticamente.</li>
 <li>Os {{ gratis }} primeiros vídeos são grátis. Depois, você escolhe um plano mensal ou anual.</li>
 <li><strong>No cartão, a assinatura tem renovação automática</strong> no fim de cada mês ou ano. Você cancela quando quiser,
     mandando <em>cancelar</em> no WhatsApp, e continua usando até o fim do período já pago. Não há multa nem fidelidade.</li>
 <li>No Pix, o pagamento é único e não renova.</li>
 <li>Arrependeu-se? Em até 7 dias da compra ou da renovação, devolvemos o valor integral.</li>
 <li>Os vídeos continuam sendo seus. Você é responsável pelo que manda.</li>
</ul></div>

<h2>1. Quem oferece o serviço</h2>
<p>O {{ c.NOME_SERVICO }} é oferecido por {{ c.RESPONSAVEL }}, inscrito(a) sob o nº {{ c.DOCUMENTO }}.
Contato: <strong>{{ c.EMAIL_CONTATO }}</strong> ou pelo próprio WhatsApp do serviço. Ao mandar um vídeo ou assinar um plano,
você concorda com estes termos e com a <a href="privacidade">Política de Privacidade</a>.</p>

<h2>2. O que o serviço faz</h2>
<p>Edição automática de vídeos enviados pelo WhatsApp: corte de pausas e de vícios de linguagem, legenda gerada a partir da
fala, texto de gancho e versões em formatos para redes sociais (9:16, 4:5, 1:1 e 16:9). Por {{ horas }} horas depois da
entrega, você pode pedir correções de palavras na legenda e refazer o vídeo com outras preferências, sem custo.</p>
<p>Cada vídeo pode ter até {{ duracao }} minutos. A edição é feita por computador, sem revisão humana, e normalmente leva
alguns minutos. Esse prazo pode aumentar quando há muitos pedidos.</p>

<h2>3. Planos e preços</h2>
<div class="tabela"><table>
<tr><th>Produto</th><th>Preço</th><th>O que inclui</th></tr>
<tr><td>Teste grátis</td><td>R$ 0</td><td>{{ gratis }} vídeos, uma vez por número de WhatsApp</td></tr>
{% for p in planos %}<tr><td>Plano {{ p.nome }} mensal</td><td>{{ p.mensal }} por mês</td><td>Até {{ p.videos }} vídeos a cada {{ cota }} dias</td></tr>
<tr><td>Plano {{ p.nome }} anual</td><td>{{ p.anual }} por ano</td><td>Até {{ p.videos }} vídeos a cada {{ cota }} dias, durante 12 meses (economia de {{ p.economia }} em relação ao mensal)</td></tr>{% endfor %}
{% for e in extras %}<tr><td>Pacote {{ e.nome }}</td><td>{{ e.preco }}</td><td>{{ e.videos }} vídeos a mais, para quem já tem plano ativo</td></tr>{% endfor %}
</table></div>
<ul>
 <li>O plano começa quando o pagamento é confirmado. O mensal vale por 30 dias e o anual por 365 dias. Se você pagar
     antes de vencer, o período novo é somado ao fim do período atual.</li>
 <li>A cota de vídeos vale por {{ cota }} dias e recomeça a cada pagamento. No plano anual ela recomeça a cada {{ cota }} dias.
     Vídeos não usados dentro desse prazo não passam para o próximo.</li>
 <li>Os vídeos do pacote extra só podem ser usados enquanto houver um plano ativo e continuam valendo nas renovações seguintes.</li>
 <li>Correções de legenda e "refazer" não descontam vídeos. Vídeos que falharem na edição também não são descontados.</li>
 <li>Os pagamentos são processados pelo Mercado Pago. Há duas formas:
   <ul>
    <li><strong>Assinatura no cartão de crédito:</strong> ao assinar, você autoriza a cobrança automática do mesmo valor no
        mesmo cartão a cada mês (plano mensal) ou a cada ano (plano anual), até cancelar. Para isso pedimos o e-mail da sua
        conta do Mercado Pago. Se uma cobrança não passar, o Mercado Pago tenta de novo por alguns dias; nesse tempo seu
        acesso continua. Se não der certo, a assinatura é encerrada e avisamos pelo WhatsApp.</li>
    <li><strong>Pix (pagamento único):</strong> libera 30 dias (mensal) ou 365 dias (anual) e não renova. Avisamos pelo
        WhatsApp quando estiver perto de vencer.</li>
   </ul></li>
 <li>Podemos mudar os preços. Para quem já assina, avisamos pelo WhatsApp com pelo menos 30 dias de antecedência, e o
     preço novo só vale a partir da renovação seguinte ao aviso. Se não concordar, basta cancelar antes dela.</li>
</ul>

<h2>4. Cancelamento e reembolso</h2>
<ul>
 <li><strong>Direito de arrependimento:</strong> em até 7 dias da confirmação do pagamento (o primeiro ou uma renovação), você pode desistir e receber o valor
     integral de volta, mesmo que já tenha usado o serviço (art. 49 do Código de Defesa do Consumidor). Basta pedir pelo
     WhatsApp do serviço ou por e-mail. O reembolso é feito pelo mesmo meio de pagamento, pelo Mercado Pago.</li>
 <li><strong>Cancelar a assinatura:</strong> mande <em>cancelar</em> no WhatsApp do serviço, a qualquer momento. As
     cobranças futuras param na hora e você continua usando até o fim do período já pago. Também é possível cancelar
     pela sua conta do Mercado Pago. Não há multa nem fidelidade.</li>
 <li>Fora do prazo de 7 dias, não devolvemos valores proporcionais do período em curso (por exemplo, os meses restantes do
     plano anual), salvo falha do serviço ou quando a lei exigir.</li>
 <li>Nos pagamentos por Pix não há renovação: para não continuar, basta não pagar de novo.</li>
</ul>

<h2>5. Seus vídeos e seus direitos</h2>
<ul>
 <li>Os vídeos que você manda e os vídeos editados continuam sendo seus. Você pode usá-los como quiser, inclusive
     comercialmente.</li>
 <li>Você nos autoriza a processar os vídeos apenas para prestar o serviço, pelos prazos da Política de Privacidade.
     Não publicamos seus vídeos nem os usamos em propaganda sem a sua autorização por escrito.</li>
</ul>

<h2>6. O que não é permitido</h2>
<p>Você não pode mandar vídeos que:</p>
<ul>
 <li>tenham conteúdo ilegal, de nudez ou sexual envolvendo menores, ou de violência real contra pessoas ou animais;</li>
 <li>mostrem ou exponham outras pessoas sem a autorização delas;</li>
 <li>tenham discurso de ódio, discriminação, ameaça ou assédio;</li>
 <li>violem direitos autorais ou de imagem de terceiros, por exemplo músicas, filmes ou marcas que você não tem direito de usar;</li>
 <li>sejam usados para enganar pessoas, se passar por outra pessoa ou aplicar golpes.</li>
</ul>
<p>Também não é permitido tentar sobrecarregar ou burlar o sistema, nem revender ou compartilhar o plano com outras
pessoas. Se houver violação, podemos recusar o vídeo e suspender o acesso. Em casos graves, o acesso pode ser encerrado sem
reembolso do período restante e, quando a lei exigir, comunicado às autoridades.</p>

<h2>7. Limitações do serviço</h2>
<ul>
 <li>A transcrição e os cortes são automáticos e podem ter erros, por exemplo palavras trocadas na legenda ou cortes no lugar
     errado. Confira o vídeo antes de publicar. Para erros de legenda, use a correção gratuita.</li>
 <li>O serviço depende do WhatsApp (Meta), do Mercado Pago e da hospedagem. Instabilidades desses serviços podem atrasar ou
     impedir a entrega, e não temos controle sobre elas.</li>
 <li>Não garantimos resultado de alcance, curtidas ou vendas com os vídeos editados.</li>
 <li>Respondemos pelos danos causados por falha do serviço nos termos do Código de Defesa do Consumidor.</li>
</ul>

<h2>8. Mudanças nestes termos</h2>
<p>Podemos atualizar estes termos. A data da última atualização fica no topo da página. Mudanças relevantes são avisadas
pelo WhatsApp e valem para pagamentos feitos depois do aviso.</p>

<h2>9. Lei e foro</h2>
<p>Estes termos seguem as leis brasileiras, inclusive o Código de Defesa do Consumidor. Eventuais disputas podem ser levadas
ao foro do seu domicílio.</p>
</main></body></html>"""


@termos.get("/termos")
def pagina():
    planos = [{"nome": p["nome"], "mensal": _reais(p["precos"]["mensal"]), "anual": _reais(p["precos"]["anual"]),
               "economia": _reais(economia_anual(k)), "videos": p["videos_mes"]} for k, p in PLANOS.items()]
    extras = [{"nome": e["nome"], "preco": _reais(e["preco"]), "videos": e["videos"]} for e in EXTRAS.values()]
    return render_template_string(PAGINA, cabeca=CABECA, topo=TOPO, c=config, planos=planos, extras=extras, gratis=TESTE_GRATIS_VIDEOS,
                                  horas=HORAS_PARA_CORRIGIR, duracao=DURACAO_MAX // 60, cota=DIAS_COTA)
