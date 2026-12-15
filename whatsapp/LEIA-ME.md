# Robô de WhatsApp do editor

O cliente manda um vídeo no WhatsApp e recebe de volta o vídeo editado: sem pausas, sem vícios
de linguagem, com legenda animada e, se pedir, em todos os formatos.

## Como funciona para o cliente

| O cliente manda | O robô responde |
|---|---|
| Qualquer texto ("oi") | Explica como usar e oferece 2 vídeos grátis |
| Um vídeo | "Recebi!", e minutos depois o vídeo editado |
| Vídeo com texto junto | O texto vira o gancho dos 3 primeiros segundos |
| Vídeo com `#todos` | Também manda feed (4:5), quadrado (1:1) e YouTube (16:9) |
| Vídeo com `#semlegenda` | Edita sem colocar legenda |
| `plano` | Até quando a assinatura vale e quantos vídeos restam |
| `assinar` / `assinar pro` | Link de pagamento do Mercado Pago (Pix ou cartão) |

## Controle de pagamento

- Cada cliente é identificado pelo número de WhatsApp.
- O link de pagamento leva o número junto. Quando o Mercado Pago confirma, o robô ativa
  30 dias e avisa o cliente. Renovando antes de vencer, os dias se somam.
- Sem assinatura ativa, ou depois do limite do mês, o robô não edita e manda o link.
- Os planos (preço e limite de vídeos) ficam em `whatsapp/planos.py`.

### Controle manual (para começar sem Mercado Pago)

```bash
python -m whatsapp.admin clientes                      # lista quem está ativo
python -m whatsapp.admin ativar 5511999998888 basico   # recebeu um Pix direto
python -m whatsapp.admin desativar 5511999998888
```

Se o seu número estiver em `ADMINS`, você também pode mandar pelo próprio WhatsApp:
`/ativar 5511999998888 pro`, `/desativar 5511999998888`, `/clientes`.

## Testar sem WhatsApp real

```bash
python -m whatsapp.simular caminho/video1.mp4 caminho/video2.mp4
```

Ele simula a conversa inteira (teste grátis, bloqueio, pagamento, vídeo com `#todos`). As respostas
ficam em `dados_whatsapp/saida/`.

## Colocar no ar

1. **Servidor:** uma máquina Linux com ffmpeg e Python, com endereço https público
   (por exemplo Railway, Render, Fly.io ou uma VPS). Custo estimado: R$ 100 a 300 por mês no começo.
   Rodar: `python -m whatsapp.servidor`.
2. **WhatsApp (Meta):**
   1. Crie uma conta no Meta Business e um app em developers.facebook.com com o produto WhatsApp.
   2. Cadastre e verifique um número exclusivo para o robô. Ele não pode estar em uso no WhatsApp comum.
   3. Em WhatsApp > Configuração > Webhook, coloque `https://SEU-ENDERECO/webhook/whatsapp`, use o
      mesmo texto de `WA_VERIFY_TOKEN` e assine o campo `messages`.
   4. Gere um token de acesso permanente (usuário do sistema no Business Manager).
3. **Mercado Pago:** crie as credenciais de produção em mercadopago.com.br/developers. O endereço
   de aviso é enviado automaticamente em cada link.
4. **Variáveis de ambiente no servidor:**

| Variável | O que é |
|---|---|
| `MODO` | `real` |
| `WA_TOKEN` | Token permanente da Meta |
| `WA_PHONE_NUMBER_ID` | ID do número (aparece no painel da Meta) |
| `WA_VERIFY_TOKEN` | Um texto qualquer, igual ao cadastrado no webhook |
| `WA_APP_SECRET` | Chave secreta do app da Meta (valida que a mensagem veio mesmo da Meta) |
| `MP_ACCESS_TOKEN` | Access token de produção do Mercado Pago |
| `URL_PUBLICA` | Endereço do servidor, ex.: `https://editor.seudominio.com.br` |
| `ADMINS` | Seu número, ex.: `5511999998888` |

## Limites e custos a conhecer

- **Janela de 24 horas:** o WhatsApp só permite mensagem livre até 24h depois da última mensagem do
  cliente. Isso cobre as respostas normais. Lembretes de vencimento (`python -m whatsapp.admin lembretes`)
  fora dessa janela precisam de um modelo de mensagem aprovado pela Meta. Isso ainda não foi feito.
- **Custos da Meta:** a Meta cobra por algumas conversas, conforme a tabela dela para o Brasil.
  Confira os valores atuais no site da Meta.
- **Tamanho:** o WhatsApp aceita vídeos de até 16 MB. O robô recomprime automaticamente quando passa.
- **Duração:** vídeos de até 3 minutos (ajustável em `bot.py`).
- **Velocidade:** um vídeo por vez. Num servidor simples, cerca de 1 minuto por vídeo de 30 segundos.
- **Privacidade:** os vídeos dos clientes são apagados do servidor logo depois do envio.
