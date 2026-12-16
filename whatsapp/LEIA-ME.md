# Robô de WhatsApp do editor

O cliente manda um vídeo no WhatsApp e recebe de volta o vídeo editado: sem pausas, sem vícios
de linguagem, com legenda animada e, se pedir, em todos os formatos.

## O que o cliente pode fazer

| O cliente manda | O robô faz |
|---|---|
| Qualquer texto ("oi") | Explica como usar e oferece 2 vídeos grátis |
| Um vídeo (até 3 min) | "Recebi!", e minutos depois o vídeo editado |
| Vídeo com texto junto | O texto vira o gancho dos 3 primeiros segundos |
| Vídeo com `#todos` | Também manda feed (4:5), quadrado (1:1) e YouTube (16:9) |
| Vídeo com `#semlegenda` | Edita sem legenda |
| `corrigir Goku por gloss` | Corrige a palavra na legenda do último vídeo e reenvia. Não gasta vídeo. Várias correções: separe com `;` |
| `cor verde` (amarelo, verde, rosa, branco) | Muda a cor do destaque da legenda nos próximos vídeos |
| `letras normais` / `letras maiúsculas` | Muda o estilo da legenda |
| `posição direita` (esquerda, centro, direita) | Ajusta o corte vertical para quem não grava centralizado |
| `refazer` | Refaz o último vídeo com as preferências novas. Não gasta vídeo |
| `plano` | Até quando a assinatura vale e quantos vídeos restam |
| `assinar` | Pergunta uma coisa por vez: **cartão ou Pix?**, depois **mensal ou anual?**, e manda o link. No cartão, pede o e-mail na primeira vez. Dá para responder com a palavra ou com 1 e 2 |
| `assinar pro pix anual` | Atalho: tudo de uma vez, vai direto para o link |
| `cancelar` | Cancela a renovação no cartão. O cliente continua usando até o fim do período pago |
| `extra` | Link do pacote de +10 vídeos. Só é oferecido quando os vídeos do plano acabam |

Correções e "refazer" funcionam por 24 horas depois da entrega. Depois disso, o vídeo é apagado do servidor.

## Planos e preços

Em `whatsapp/planos.py`. Mude os valores ali quando quiser; os termos e as mensagens mudam junto.

| Plano | Mensal | Anual | Vídeos |
|---|---|---|---|
| Básico | R$ 49 | R$ 490 (2 meses grátis) | 20 a cada 30 dias |
| Pro | R$ 99 | R$ 990 (2 meses grátis) | 60 a cada 30 dias |

Também há o pacote extra de +10 vídeos por R$ 29 e 2 vídeos grátis de teste. No plano anual, a cota de vídeos
recomeça a cada 30 dias.

## Controle de pagamento

- Cada cliente é identificado pelo número de WhatsApp.
- Duas formas de pagar o plano:
  - **Cartão (assinatura):** renova sozinho todo mês ou todo ano. O Mercado Pago exige o e-mail da conta do
    cliente, então o robô pede o e-mail uma vez e guarda. O cliente cancela mandando `cancelar` (ou pelo app do
    Mercado Pago) e continua usando até o fim do que já pagou. Se a cobrança falhar, o acesso continua por mais
    5 dias enquanto o Mercado Pago tenta de novo.
  - **Pix (pagamento único):** libera 30 ou 365 dias, sem renovação. O robô lembra perto do vencimento.
- Os links levam o número junto. Quando o Mercado Pago confirma, o robô ativa o plano e avisa o cliente.
  Pagando antes de vencer, os dias se somam.
- O plano Pro não aparece na hora de assinar, para não confundir. Ele é oferecido, junto com o pacote extra, quando
  a pessoa usa todos os vídeos do Básico.
- Quem assina outro plano no cartão tem a assinatura antiga cancelada automaticamente, para não pagar duas.
- Quem tem renovação no cartão não recebe lembrete de vencimento.
- Sem assinatura ativa ou depois do limite, o robô não edita e manda o link.
- Se a edição falhar, o vídeo não é descontado. O cliente recebe um aviso, e você também.

## Painel de administração

Abra `https://SEU-ENDERECO/painel` (usuário `admin`, senha em `PAINEL_SENHA`). Funciona no celular. Mostra:
- assinantes ativos, receita do mês, vídeos editados, fila e erros;
- todos os clientes, com situação, plano (mensal ou anual), forma de renovação, uso e botão para desativar;
- um formulário para **ativar manualmente** quem pagou por Pix direto para você;
- os últimos vídeos e pagamentos;
- botões para rodar a rotina diária e baixar uma cópia do banco de dados.

Também dá para administrar pelo WhatsApp, se o seu número estiver em `ADMINS`:
`/ativar 11 99999-8888 pro anual`, `/desativar 11 99999-8888`, `/clientes`, `/resumo`.
`/desativar` corta o acesso na hora e também cancela a renovação no cartão.

## Termos de uso, política de privacidade e LGPD

- Os termos ficam em `https://SEU-ENDERECO/termos`, e a política em `https://SEU-ENDERECO/privacidade`. Use
  esses links no cadastro do app na Meta. Preços e limites nos termos vêm de `planos.py`, então mudam junto.
- O link dos termos vai junto em toda mensagem de pagamento.
- **Reembolso (até 7 dias da compra ou da renovação, valor integral):** quando o cliente pede, o robô te avisa.
  Faça o estorno no painel do Mercado Pago e mande `/desativar NUMERO` (isso também cancela a renovação no cartão).
- Preencha `RESPONSAVEL`, `DOCUMENTO`, `EMAIL_CONTATO` e `HOSPEDAGEM`. Sem isso, a página mostra campos entre colchetes.
- Se o cliente mandar "apagar meus dados", o robô confirma o pedido e te avisa. Para apagar: `/apagar NUMERO`
  no WhatsApp ou o botão "Apagar dados" no painel. Os registros de pagamento ficam pelo prazo legal.
- Cadastros sem assinatura e sem mensagens há 6 meses são apagados automaticamente na rotina diária.
- O texto foi escrito para refletir o que o sistema faz, mas não substitui a revisão de um advogado.

## Rotina diária automática (todo dia às `HORA_ROTINA`, padrão 10h)

1. **Lembretes:** avisa quem vence em até 3 dias e quem venceu nos últimos 2 dias, uma vez para cada situação.
2. **Limpeza:** apaga os vídeos com mais de 24 horas e os cadastros inativos há 6 meses.
3. **Backup:** salva uma cópia do banco em `/dados/backups` e mantém as últimas 14.

### Modelo de mensagem para a Meta aprovar (obrigatório para os lembretes)

O WhatsApp só deixa mandar mensagem livre até 24h depois da última mensagem do cliente. Fora disso,
só com um modelo aprovado. No WhatsApp Manager, crie:

- **Nome:** `lembrete_vencimento`
- **Categoria:** Utilidade
- **Idioma:** Português (BR)
- **Texto:**
  `Oi, {{1}}! Sua assinatura do {{2}} {{3}} em {{4}}. Para renovar, responda *assinar* aqui nesta conversa.`
- **Exemplo das variáveis:** `Maria`, `Pronto`, `vence`, `20/01`

Quando o cliente responde "assinar", a janela de 24h abre e o robô manda o link.

## Testar sem WhatsApp real

```bash
python -m pytest tests -q                       # 21 testes automáticos (5 segundos)
python -m whatsapp.simular video1.mp4 video2.mp4  # conversa completa com edição de verdade
```

## Colocar no ar

### 1. Contas a criar

1. **Meta:** conta no Meta Business e um app em developers.facebook.com com o produto WhatsApp.
   Use um número exclusivo para o robô (não pode estar em uso no WhatsApp comum). Gere um token
   permanente (usuário do sistema no Business Manager) e anote o ID do número e a chave secreta do app.
2. **Mercado Pago:** credenciais de produção em mercadopago.com.br/developers (Access Token). Em
   "Webhooks", cadastre `https://SEU-ENDERECO/webhook/mercadopago` e marque os eventos **Pagamentos**,
   **Planos e assinaturas** (assinaturas e pagamentos recorrentes). Antes de abrir para clientes, teste com as
   credenciais e os usuários de teste do Mercado Pago: na assinatura, o e-mail precisa ser o da conta de teste
   que vai pagar.
3. **Hospedagem** com Docker e disco permanente. Opções: Railway, Render, Fly.io ou uma VPS.
   Custo estimado: R$ 100 a 300 por mês no começo. Recomendado: 2 vCPUs e 4 GB de memória.

### 2. Subir o robô

- **Railway, Render ou Fly.io:** conecte o repositório do GitHub. Eles usam o `Dockerfile` automaticamente.
  Crie um disco permanente montado em `/dados` e preencha as variáveis abaixo.
- **VPS:** copie `.env.exemplo` para `.env`, preencha e rode `docker compose up -d --build`.

| Variável | O que é |
|---|---|
| `MODO` | `real` |
| `NOME_SERVICO` | Nome que aparece nas mensagens e no pagamento |
| `URL_PUBLICA` | Endereço https do servidor |
| `WA_TOKEN` | Token permanente da Meta |
| `WA_PHONE_NUMBER_ID` | ID do número (painel da Meta) |
| `WA_VERIFY_TOKEN` | Um texto qualquer, igual ao cadastrado no webhook |
| `WA_APP_SECRET` | Chave secreta do app da Meta (garante que a mensagem veio mesmo da Meta) |
| `MP_ACCESS_TOKEN` | Access token de produção do Mercado Pago |
| `ADMINS` | Seu número com 55 e DDD |
| `PAINEL_SENHA` | Senha do painel |
| `HORA_ROTINA` | Hora da rotina diária (padrão 10) |
| `TZ` | `America/Sao_Paulo` |
| `RESPONSAVEL` | Seu nome completo ou razão social (aparece na política de privacidade) |
| `DOCUMENTO` | CPF ou CNPJ |
| `EMAIL_CONTATO` | E-mail para assuntos de privacidade |
| `HOSPEDAGEM` | Nome da hospedagem usada, ex.: Railway |

### 3. Ligar o webhook na Meta

Em WhatsApp > Configuração > Webhook: URL `https://SEU-ENDERECO/webhook/whatsapp`, o mesmo texto de
`WA_VERIFY_TOKEN`, e assine o campo `messages`. Depois, mande "oi" para o número do robô.

## Limites a conhecer

- **Velocidade:** um vídeo por vez, cerca de 1 minuto por vídeo de 30 segundos num servidor simples. Com muitos
  clientes ao mesmo tempo, aumente a máquina.
- **Tamanho:** o WhatsApp aceita vídeos de até 16 MB. O robô recomprime automaticamente quando passa.
- **Custos da Meta:** a Meta cobra por algumas conversas, conforme a tabela dela para o Brasil.
- **Privacidade:** o vídeo original do cliente é apagado assim que a edição termina; o editado, em 24 horas.
- **Não testado aqui:** a conexão com a Meta e o Mercado Pago de verdade (incluindo as assinaturas no cartão), e a
  montagem da imagem Docker.
  Esta sessão não tem acesso a esses serviços. Todo o resto foi testado com simulação e com vídeos reais.

## Site (página inicial)

- O robô também é o site: o endereço principal (`/`) mostra a página do Pronto, com como funciona, preços e o botão para o WhatsApp.
- Preencha `WHATSAPP_NUMERO` no `.env` (só números, com 55 e DDD). Sem ele o botão fica apagado.
- Aponte seu domínio (por exemplo pronto.video) para o servidor. Use esse endereço como site na conta da Meta e no Mercado Pago.
- Preços e limites vêm de `planos.py`: mudou lá, muda no site, nos termos e no robô.

## Marca (Pronto)

- **Logo, símbolo e foto de perfil do WhatsApp:** pasta `marca/`. Use `marca/pronto-foto-perfil.png` como foto do número no WhatsApp Business.
- **Fontes:** pasta `fontes/` (Bricolage Grotesque e Figtree, licença OFL, uso comercial liberado). A legenda dos vídeos usa a Bricolage; as páginas usam as duas, servidas pelo próprio robô (sem Google Fonts).
- **Legenda:** a palavra falada aparece dentro de uma caixinha amarela (ou verde, rosa ou branca, se o cliente mandar *cor verde* etc.).
