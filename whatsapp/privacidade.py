"""Política de privacidade pública em /privacidade (link exigido pela Meta e pela LGPD)."""
from flask import Blueprint, render_template_string

from . import config
from .marca import CABECA, TOPO
from .planos import HORAS_PARA_CORRIGIR

privacidade = Blueprint("privacidade", __name__)

DIAS_BACKUP = 14

PAGINA = """<!DOCTYPE html>
<html lang="pt-BR"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Política de Privacidade · {{ c.NOME_SERVICO }}</title>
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
 th{background:var(--papel)} td{background:var(--papel-alto)}
 .tabela{overflow-x:auto}
</style></head><body><main>
<div class="topo">{{ topo|safe }}</div>
<h1>Política de Privacidade</h1>
<p class="data">{{ c.NOME_SERVICO }} · Última atualização: {{ c.POLITICA_ATUALIZADA_EM }} ·
<a href="termos">Termos de Uso</a></p>

<div class="resumo"><strong>Resumo</strong>
<ul>
 <li>Usamos seus dados só para editar os vídeos que você manda e para cuidar da sua assinatura.</li>
 <li>O vídeo original é apagado assim que a edição termina. O vídeo editado fica guardado por
     {{ horas }} horas, para você poder corrigir a legenda, e depois é apagado.</li>
 <li>A transcrição da fala é feita no nosso próprio servidor. Seus vídeos não são enviados para
     serviços de inteligência artificial de terceiros nem usados para treinar modelos.</li>
 <li>Não vendemos seus dados e não publicamos seus vídeos.</li>
 <li>Você pode pedir a qualquer momento uma cópia ou a exclusão dos seus dados.</li>
</ul></div>

<h2>1. Quem somos</h2>
<p>O {{ c.NOME_SERVICO }} é um serviço de edição automática de vídeos pelo WhatsApp, oferecido por
{{ c.RESPONSAVEL }}, inscrito(a) sob o nº {{ c.DOCUMENTO }} ("nós"). Somos o controlador dos seus dados
pessoais, nos termos da Lei Geral de Proteção de Dados (Lei nº 13.709/2018, "LGPD").</p>
<p>Contato para qualquer assunto de privacidade, inclusive com o encarregado pelo tratamento de dados:
<strong>{{ c.EMAIL_CONTATO }}</strong>.</p>

<h2>2. Quais dados coletamos</h2>
<div class="tabela"><table>
<tr><th>Dado</th><th>De onde vem</th></tr>
<tr><td>Número de telefone e nome do seu perfil no WhatsApp</td><td>Enviados pelo WhatsApp quando você fala com o serviço</td></tr>
<tr><td>Mensagens de texto que você manda (comandos, correções, preferências)</td><td>Você</td></tr>
<tr><td>Vídeos que você manda, incluindo sua imagem e sua voz e a de outras pessoas que apareçam neles</td><td>Você</td></tr>
<tr><td>Transcrição da fala dos vídeos e vídeos editados</td><td>Gerados pelo serviço a partir dos seus vídeos</td></tr>
<tr><td>Preferências de edição (cor e formato da legenda, enquadramento)</td><td>Você</td></tr>
<tr><td>E-mail (só se você assinar no cartão, porque o Mercado Pago exige o e-mail da sua conta)</td><td>Você</td></tr>
<tr><td>Plano contratado (mensal ou anual), datas de validade, quantidade de vídeos usados, identificador e situação da assinatura no cartão</td><td>Gerados pelo serviço e pelo Mercado Pago</td></tr>
<tr><td>Identificador, valor, data e situação dos pagamentos</td><td>Mercado Pago. Não recebemos nem guardamos dados do seu cartão</td></tr>
<tr><td>Registros técnicos (data e hora das mensagens, erros)</td><td>Gerados pelo serviço</td></tr>
</table></div>
<p>Não usamos sua imagem ou sua voz para identificar você (reconhecimento facial ou de voz). Elas são
processadas apenas para editar o vídeo.</p>

<h2>3. Para que usamos os dados e com qual base legal</h2>
<div class="tabela"><table>
<tr><th>Finalidade</th><th>Base legal (LGPD, art. 7º)</th></tr>
<tr><td>Receber, transcrever, editar e devolver seus vídeos; aplicar correções e preferências</td><td>Execução de contrato (inciso V)</td></tr>
<tr><td>Controlar o teste grátis, a assinatura, os limites do plano e os pagamentos</td><td>Execução de contrato (inciso V)</td></tr>
<tr><td>Avisar sobre pagamento confirmado e vencimento da assinatura</td><td>Execução de contrato (inciso V)</td></tr>
<tr><td>Guardar registros de pagamento exigidos por lei, inclusive fiscais</td><td>Cumprimento de obrigação legal (inciso II)</td></tr>
<tr><td>Prevenir fraudes e abusos, manter a segurança e corrigir falhas do serviço</td><td>Legítimo interesse (inciso IX)</td></tr>
</table></div>
<p>Não usamos seus dados para publicidade de terceiros nem enviamos mensagens de propaganda sem o seu pedido.</p>

<h2>4. Por quanto tempo guardamos</h2>
<div class="tabela"><table>
<tr><th>Dado</th><th>Prazo</th></tr>
<tr><td>Vídeo original que você mandou</td><td>Apagado assim que a edição termina</td></tr>
<tr><td>Vídeo editado, transcrição e legenda</td><td>{{ horas }} horas após a entrega (para permitir correções), depois apagados</td></tr>
<tr><td>Cadastro (número, nome, plano, preferências, uso)</td><td>Enquanto você usar o serviço e até 6 meses depois da última interação, ou até você pedir a exclusão</td></tr>
<tr><td>Registros de pagamento</td><td>Pelo prazo exigido pela legislação fiscal (em geral, 5 anos)</td></tr>
<tr><td>Cópias de segurança (backup) do cadastro</td><td>Até {{ backup }} dias</td></tr>
</table></div>
<p>As mensagens e vídeos também ficam no seu WhatsApp e no servidor do WhatsApp conforme as regras da Meta,
que não controlamos.</p>

<h2>5. Com quem compartilhamos</h2>
<p>Compartilhamos dados apenas com os fornecedores necessários para o serviço funcionar, que os tratam em nosso nome ou
segundo as próprias políticas:</p>
<ul>
 <li><strong>Meta (WhatsApp Business Platform)</strong>: transporte das mensagens e dos vídeos entre você e o serviço.</li>
 <li><strong>Mercado Pago</strong>: processamento dos pagamentos. Os dados que você informa no pagamento são tratados por ele.</li>
 <li><strong>{{ c.HOSPEDAGEM }}</strong>: servidor onde o serviço roda e os dados ficam armazenados.</li>
 <li><strong>Autoridades</strong>: quando houver obrigação legal ou ordem judicial.</li>
</ul>
<p>Alguns desses fornecedores podem armazenar ou processar dados fora do Brasil. Nesses casos, a transferência
segue o art. 33 da LGPD e as garantias contratuais oferecidas por eles.</p>

<h2>6. Pessoas que aparecem nos seus vídeos</h2>
<p>Se outras pessoas aparecerem ou falarem nos vídeos que você manda, você é responsável por ter a autorização delas.
Tratamos esses dados da mesma forma e pelos mesmos prazos descritos acima.</p>

<h2>7. Seus direitos</h2>
<p>Pela LGPD (art. 18), você pode, a qualquer momento e sem custo:</p>
<ul>
 <li>confirmar se tratamos seus dados e pedir acesso a eles;</li>
 <li>corrigir dados incompletos ou errados;</li>
 <li>pedir a exclusão, o bloqueio ou a anonimização de dados desnecessários ou tratados em desacordo com a lei;</li>
 <li>pedir a portabilidade dos seus dados;</li>
 <li>saber com quem compartilhamos seus dados;</li>
 <li>revogar o consentimento, quando ele for a base do tratamento;</li>
 <li>reclamar à Autoridade Nacional de Proteção de Dados (ANPD).</li>
</ul>
<p>Para exercer esses direitos, escreva para <strong>{{ c.EMAIL_CONTATO }}</strong> ou mande uma mensagem no próprio
WhatsApp do serviço. Respondemos em até 15 dias. A exclusão do cadastro encerra o acesso ao serviço. Os registros de
pagamento exigidos por lei são mantidos pelo prazo legal.</p>

<h2>8. Segurança</h2>
<p>Usamos conexão criptografada (HTTPS), conferimos a assinatura digital das mensagens recebidas do WhatsApp, restringimos
o acesso aos dados à administração do serviço, com senha, e apagamos os vídeos nos prazos acima. Nenhum sistema é
totalmente imune a falhas. Se houver um incidente de segurança que possa causar risco ou dano relevante, avisaremos você
e a ANPD, conforme a lei.</p>

<h2>9. Idade mínima</h2>
<p>O serviço é destinado a maiores de 18 anos. Menores de 18 anos só podem usar com autorização e acompanhamento dos pais
ou responsáveis.</p>

<h2>10. Mudanças nesta política</h2>
<p>Podemos atualizar esta política. A data da última atualização fica no topo da página. Se a mudança for relevante,
avisaremos pelo WhatsApp antes de ela valer.</p>
</main></body></html>"""


@privacidade.get("/privacidade")
def politica():
    return render_template_string(PAGINA, cabeca=CABECA, topo=TOPO, c=config, horas=HORAS_PARA_CORRIGIR, backup=DIAS_BACKUP)
