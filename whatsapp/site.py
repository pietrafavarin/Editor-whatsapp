"""Página inicial pública (/). É o site do Pronto: explica o serviço, mostra os preços e leva para o WhatsApp.
A Meta pede um site assim para aprovar a conta do WhatsApp Business. Preços e limites vêm de planos.py."""
from urllib.parse import quote

from flask import Blueprint, render_template_string

from . import config
from .bot import DURACAO_MAX
from .marca import CABECA, TOPO
from .planos import EXTRAS, HORAS_PARA_CORRIGIR, PLANOS, TESTE_GRATIS_VIDEOS, economia_anual

site = Blueprint("site", __name__)


def _reais(v):
    txt = f"{v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return txt[:-3] if txt.endswith(",00") else txt


PAGINA = """<!DOCTYPE html>
<html lang="pt-BR"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{{ c.NOME_SERVICO }}: grave. Tá pronto.</title>
<meta name="description" content="Mande seu vídeo pelo WhatsApp e receba de volta sem pausas, sem vícios de fala, com legenda animada e nos formatos de Reels, TikTok, Shorts e YouTube.">
<meta property="og:title" content="{{ c.NOME_SERVICO }}: grave. Tá pronto.">
<meta property="og:description" content="Edição de vídeo pelo WhatsApp, em minutos.">
<meta property="og:image" content="{{ c.URL_PUBLICA }}/marca/pronto-logo.png">
{{ cabeca|safe }}
<style>
 body{font-size:17px;line-height:1.55}
 .w{max-width:1080px;margin:0 auto;padding:0 20px}
 header .w{display:flex;align-items:center;justify-content:space-between;padding-top:20px;padding-bottom:20px}
 header img{height:34px;width:auto;display:block}
 .btn{display:inline-flex;align-items:center;gap:10px;background:var(--tinta);color:var(--papel);text-decoration:none;
      font-weight:700;padding:14px 22px;border-radius:999px;font-size:17px}
 .btn:hover{background:#000;color:var(--papel)} .btn img{width:20px;height:20px;filter:invert(1)}
 .btn.am{background:var(--amarelo);color:var(--tinta)} .btn.am:hover{background:#ffc800;color:var(--tinta)}
 .btn.am img{filter:none} .btn.peq{padding:9px 16px;font-size:15px}
 .btn[aria-disabled]{opacity:.55;pointer-events:none}
 .hero{display:grid;grid-template-columns:1.15fr .85fr;gap:40px;align-items:center;padding:36px 20px 64px}
 h1{font-size:clamp(44px,7vw,84px);line-height:.98;margin:0 0 18px}
 h1 mark{background:var(--amarelo);color:var(--tinta);padding:0 .14em;border-radius:.16em}
 .sub{font-size:20px;color:var(--tinta-suave);max-width:30em;margin:0 0 28px}
 .nota{font-size:14px;color:var(--tinta-suave);margin:12px 0 0}
 .cel{justify-self:center;width:270px;aspect-ratio:9/17.5;border-radius:38px;background:var(--tinta);padding:11px;
      box-shadow:0 30px 60px -30px rgba(23,20,15,.5)}
 .tela{height:100%;border-radius:28px;position:relative;overflow:hidden;
       background:radial-gradient(120% 70% at 50% 30%,#8c7a63 0%,#4d4235 55%,#2b251d 100%)}
 .pessoa{position:absolute;left:50%;bottom:0;transform:translateX(-50%);width:62%;aspect-ratio:1/1.25;
         background:radial-gradient(circle at 50% 28%,#d9b48f 0 21%,transparent 21.5%),
                    radial-gradient(ellipse at 50% 100%,#ff4d7e 0 47%,transparent 47.5%)}
 .leg{position:absolute;left:0;right:0;bottom:17%;text-align:center;white-space:nowrap;font:800 23px/1.1 "Bricolage Grotesque",sans-serif;
      color:#fff;text-shadow:0 0 3px #17140f,0 0 3px #17140f,0 2px 0 #17140f;letter-spacing:-.01em}
 .leg span{display:inline-block;margin:0 2px;padding:1px 7px;border-radius:7px}
 .leg .on{background:var(--amarelo);color:var(--tinta);text-shadow:none;animation:pop 2.4s infinite}
 @keyframes pop{0%,100%{transform:scale(1)}8%{transform:scale(1.08)}16%{transform:scale(1)}}
 .chip{position:absolute;top:16px;left:16px;background:rgba(251,247,238,.92);color:var(--tinta);font-size:12px;
       font-weight:700;padding:5px 10px;border-radius:999px}
 section{padding:64px 0;border-top:1px solid var(--linha)}
 h2{font-size:clamp(30px,4.2vw,44px);line-height:1.05;margin:0 0 12px}
 .lead{color:var(--tinta-suave);margin:0 0 32px;max-width:36em}
 .passos{display:grid;grid-template-columns:repeat(3,1fr);gap:16px;counter-reset:p}
 .passo,.item,.plano{background:var(--papel-alto);border:1px solid var(--linha);border-radius:20px;padding:22px}
 .passo b{display:flex;align-items:center;justify-content:center;width:36px;height:36px;border-radius:999px;
          background:var(--amarelo);font:800 18px "Bricolage Grotesque",sans-serif;margin-bottom:14px}
 .passo h3,.item h3{font-size:20px;margin:0 0 6px} .passo p,.item p{margin:0;color:var(--tinta-suave)}
 .itens{display:grid;grid-template-columns:repeat(3,1fr);gap:16px}
 .item img{width:28px;height:28px;margin-bottom:12px}
 .planos{display:grid;grid-template-columns:repeat(2,1fr);gap:16px;max-width:760px}
 .plano h3{font-size:22px;margin:0 0 2px} .plano .v{color:var(--tinta-suave);margin:0 0 16px}
 .preco{font:800 44px/1 "Bricolage Grotesque",sans-serif;margin:0} .preco small{font:600 16px Figtree,sans-serif;color:var(--tinta-suave)}
 .anual{margin:8px 0 0;font-size:15px} .anual b{background:var(--amarelo-claro);padding:1px 6px;border-radius:6px}
 .plano.dest{border:2px solid var(--tinta)} .selo{display:inline-block;background:var(--rosa);color:var(--tinta);font-size:12px;
       font-weight:800;padding:3px 10px;border-radius:999px;margin-bottom:10px}
 .inclui{margin:28px 0 0;padding:0;list-style:none;display:flex;flex-wrap:wrap;gap:8px 22px;color:var(--tinta-suave);font-size:15px}
 .inclui li:before{content:"✓ ";color:var(--verde);font-weight:800}
 details{background:var(--papel-alto);border:1px solid var(--linha);border-radius:14px;padding:0 20px;margin:0 0 10px;max-width:760px}
 summary{cursor:pointer;font-weight:700;padding:16px 0;list-style-position:outside}
 details p{margin:0 0 16px;color:var(--tinta-suave)}
 .final{text-align:center;background:var(--amarelo);border:0;border-radius:28px;padding:56px 20px;margin:0 20px 48px}
 .final h2{margin-bottom:18px}
 footer{padding:0 0 40px;font-size:14px;color:var(--tinta-suave)}
 footer .w{display:flex;flex-wrap:wrap;gap:10px 24px;align-items:center;justify-content:space-between}
 footer nav{display:flex;gap:20px}
 @media (max-width:820px){.hero{grid-template-columns:1fr;padding-top:12px}.cel{width:230px} .leg{font-size:20px}
   .passos,.itens,.planos{grid-template-columns:1fr} .final{margin:0 12px 40px}}
 @media (prefers-reduced-motion:reduce){.leg .on{animation:none}}
</style></head><body>

<header><div class="w">
 {{ topo|safe }}
 <a class="btn peq" href="{{ wa }}" {% if not wa_ok %}aria-disabled="true"{% endif %}>Testar grátis</a>
</div></header>

<main>
<div class="w hero">
 <div>
  <h1>Grave.<br><mark>Tá pronto.</mark></h1>
  <p class="sub">Mande seu vídeo pelo WhatsApp. Em poucos minutos ele volta sem as pausas, sem os
     "é, tipo, né", com legenda animada e pronto para Reels, TikTok e Shorts.</p>
  <a class="btn am" href="{{ wa }}" {% if not wa_ok %}aria-disabled="true"{% endif %}>
   <img src="/marca/icones/enviar.svg" alt="">Mandar meu primeiro vídeo</a>
  <p class="nota">{{ gratis }} vídeos grátis para testar. Sem cadastro, sem app para baixar.</p>
 </div>
 <div class="cel" aria-hidden="true"><div class="tela">
  <span class="chip">Reels 9:16</span>
  <div class="pessoa"></div>
  <div class="leg"><span>GENTE</span><span class="on">OLHA</span><span>ISSO</span></div>
 </div></div>
</div>

<section id="como"><div class="w">
 <h2>Como funciona</h2>
 <p class="lead">Tudo pela conversa do WhatsApp, do jeito que você já usa.</p>
 <div class="passos">
  <div class="passo"><b>1</b><h3>Grave do seu jeito</h3><p>No celular, sem roteiro perfeito. Errou? Respira e fala de novo.</p></div>
  <div class="passo"><b>2</b><h3>Mande no WhatsApp</h3><p>Vídeo de até {{ duracao }} minutos. Se quiser, escreva junto o gancho do começo.</p></div>
  <div class="passo"><b>3</b><h3>Receba pronto</h3><p>Em poucos minutos volta editado, é só baixar e postar.</p></div>
 </div>
</div></section>

<section id="faz"><div class="w">
 <h2>O que o {{ c.NOME_SERVICO }} faz</h2>
 <p class="lead">O trabalho chato da edição, feito em minutos.</p>
 <div class="itens">
  <div class="item"><img src="/marca/icones/corte.svg" alt=""><h3>Corta as pausas</h3><p>Tira os silêncios e os vícios de fala, e dá um zoom leve para o vídeo não ficar parado.</p></div>
  <div class="item"><img src="/marca/icones/legenda.svg" alt=""><h3>Legenda animada</h3><p>Palavra por palavra, com destaque em amarelo, verde, rosa ou branco. Errou uma palavra? Você corrige pela conversa.</p></div>
  <div class="item"><img src="/marca/icones/formatos.svg" alt=""><h3>Todos os formatos</h3><p>Reels, TikTok e Shorts em 9:16. Se quiser, também feed, quadrado e YouTube.</p></div>
  <div class="item"><img src="/marca/icones/rapido.svg" alt=""><h3>Em minutos</h3><p>Sem esperar um editor. Mandou, logo chega.</p></div>
  <div class="item"><img src="/marca/icones/refazer.svg" alt=""><h3>Refaz sem custo</h3><p>Por {{ horas }} horas você corrige a legenda ou refaz com outra cor, sem gastar outro vídeo.</p></div>
  <div class="item"><img src="/marca/icones/enviar.svg" alt=""><h3>Sem app novo</h3><p>Nada para instalar nem senha para lembrar. É só o WhatsApp.</p></div>
 </div>
</div></section>

<section id="precos"><div class="w">
 <h2>Preços</h2>
 <p class="lead">Comece com {{ gratis }} vídeos grátis. Depois, escolha um plano. No cartão renova sozinho e você cancela quando quiser; no Pix você paga uma vez.</p>
 <div class="planos">
 {% for p in planos %}
  <div class="plano{% if p.dest %} dest{% endif %}">
   {% if p.dest %}<span class="selo">Para quem posta todo dia</span>{% endif %}
   <h3>{{ p.nome }}</h3><p class="v">{{ p.videos }} vídeos por mês</p>
   <p class="preco">R$ {{ p.mensal }}<small> /mês</small></p>
   <p class="anual">ou R$ {{ p.anual }} por ano: <b>2 meses grátis</b></p>
  </div>
 {% endfor %}
 </div>
 <ul class="inclui">
  <li>Sem fidelidade nem multa</li><li>Arrependeu? Devolvemos em até 7 dias</li>
  {% if extra %}<li>Acabaram os vídeos? +{{ extra.videos }} por R$ {{ extra.preco }}</li>{% endif %}
 </ul>
</div></section>

<section id="duvidas"><div class="w">
 <h2>Dúvidas</h2>
 <details><summary>Preciso baixar algum aplicativo?</summary><p>Não. Tudo acontece numa conversa do WhatsApp.</p></details>
 <details><summary>Quanto tempo demora?</summary><p>Normalmente poucos minutos. Em horários de muito movimento pode levar um pouco mais, e o robô avisa quantos vídeos estão na sua frente.</p></details>
 <details><summary>E se a legenda errar uma palavra?</summary><p>Mande, por exemplo, <em>corrigir Goku por gloss</em>. O vídeo volta corrigido, sem gastar outro vídeo do seu plano.</p></details>
 <details><summary>Meus vídeos ficam guardados?</summary><p>Não. O original é apagado assim que a edição termina e o editado fica só {{ horas }} horas, para você poder corrigir. A transcrição da fala é feita no nosso próprio servidor. Detalhes na <a href="/privacidade">política de privacidade</a>.</p></details>
 <details><summary>Como cancelo?</summary><p>Mande <em>cancelar</em> no WhatsApp. A renovação para na hora e você continua usando até o fim do período já pago.</p></details>
 <details><summary>Qual o tamanho máximo do vídeo?</summary><p>Até {{ duracao }} minutos por vídeo.</p></details>
</div></section>

<div class="final">
 <h2>Seu próximo vídeo pode estar pronto<br>antes do café esfriar.</h2>
 <a class="btn" href="{{ wa }}" {% if not wa_ok %}aria-disabled="true"{% endif %}>
  <img src="/marca/icones/enviar.svg" alt="">Testar grátis no WhatsApp</a>
</div>
</main>

<footer><div class="w">
 <span>© {{ c.NOME_SERVICO }}{% if responsavel %} · {{ responsavel }}{% endif %}{% if contato %} · <a href="mailto:{{ contato }}">{{ contato }}</a>{% endif %}</span>
 <nav><a href="/termos">Termos de Uso</a><a href="/privacidade">Privacidade</a></nav>
</div></footer>
</body></html>"""


@site.get("/")
def inicio():
    planos = [{"nome": p["nome"], "videos": p["videos_mes"], "mensal": _reais(p["precos"]["mensal"]),
               "anual": _reais(p["precos"]["anual"]), "economia": _reais(economia_anual(k)), "dest": k == "pro"}
              for k, p in PLANOS.items()]
    extra = next(iter(EXTRAS.values()), None)
    extra = extra and {"videos": extra["videos"], "preco": _reais(extra["preco"])}
    numero = config.WHATSAPP_NUMERO
    wa = f"https://wa.me/{numero}?text={quote('Oi! Quero testar o ' + config.NOME_SERVICO)}" if numero else "#"
    contato = config.EMAIL_CONTATO if "@" in config.EMAIL_CONTATO else ""
    return render_template_string(PAGINA, cabeca=CABECA, topo=TOPO, c=config, planos=planos, extra=extra, wa=wa,
                                  wa_ok=bool(numero), contato=contato,
                                  responsavel="" if config.RESPONSAVEL.startswith("[") else config.RESPONSAVEL, gratis=TESTE_GRATIS_VIDEOS,
                                  duracao=DURACAO_MAX // 60, horas=HORAS_PARA_CORRIGIR)
