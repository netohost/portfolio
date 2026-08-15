# Mention Checker — guia rápido (para não-devs)

Ferramenta para descobrir se a sua marca **aparece quando a IA responde
perguntas reais** de clientes, usando o Gemini com **busca na web ativada**
(*Grounding with Google Search*).

Tem dois jeitos de usar:

- **Interface web** (`app.py`) — você digita no navegador. Recomendado para você.
- **Lote / linha de comando** (`mention_checker_v2.py`) — lê um CSV e roda tudo de uma vez.

---

## 1. O erro 429 RESOURCE_EXHAUSTED — o que é e por que acontece

Você viu isto logo nas **primeiras** chamadas:

```
429 RESOURCE_EXHAUSTED
```

**Causa mais provável no seu caso:** a **busca na web (grounding) via API só
funciona com o billing (faturamento) ativado no projeto** — mesmo que o seu
uso caiba inteiramente dentro da cota gratuita.

Traduzindo: existem *duas coisas diferentes* que costumam ser confundidas:

| | Cota gratuita (grátis) | Billing ativado |
|---|---|---|
| Chamada simples ao Gemini (sem busca) | ✅ funciona sem billing | ✅ |
| **Grounding (busca na web) via API** | ❌ **retorna 429 na 1ª chamada** | ✅ funciona, e as primeiras milhares de buscas continuam **grátis** |

Ou seja: **ativar o billing não significa que você vai pagar.** Você continua
dentro da cota gratuita (família Gemini 3.x = **5.000 buscas com grounding por
mês, grátis**). O billing é apenas um "cadastro de forma de pagamento" que o
Google exige para *liberar* o recurso de busca na API. Só passa a cobrar se
você **ultrapassar** a cota gratuita.

> Por que o erro aparece "já na primeira chamada"? Porque, sem billing, a cota
> de grounding do seu projeto é literalmente **0**. Não é "acabou a cota" — é
> "nunca teve cota para esse recurso". Por isso **repetir a chamada não
> resolve**: não é um pico de tráfego, é uma trava de configuração.

Fontes que confirmam isso:

- [429 RESOURCE_EXHAUSTED em grounding após cota gratuita / billing não ativando (Fórum Google AI Developers)](https://discuss.ai.google.dev/t/429-resource-exhausted-on-gemini-3-standard-api-search-grounding-after-monthly-free-tier-exhausted-pay-as-you-go-billing-not-activating-tier-3/167290)
- [Rate limit 429 causado por Google Search grounding (Fórum Google AI Developers)](https://discuss.ai.google.dev/t/rate-limit-429-resource-exhausted-error-caused-by-google-search-grounding/173899)
- [ClientError 429 no primeiro uso do Google Search tool (googleapis/python-genai, issue #17)](https://github.com/googleapis/python-genai/issues/17)
- [Correção do "Limit 0" na cota gratuita do Gemini](https://www.technetexperts.com/gemini-api-429-limit-0-quota-fix/)
- [Preços/quotas do Gemini API (2026)](https://www.aifreeapi.com/en/posts/gemini-api-pricing-and-quotas)

**Existe uma segunda causa possível** (menos provável no seu caso): você fez
**muitas chamadas em poucos segundos** e bateu no limite por minuto (RPM). Esse
sim melhora esperando e repetindo. O código já trata os dois casos:

- Se for **limite de taxa** (transitório) → ele espera e tenta de novo
  automaticamente (2s, 4s, 8s, 16s).
- Se for **billing/cota-zero** → ele para na hora e mostra uma mensagem clara,
  porque repetir não adiantaria.

---

## 2. Passo a passo: ativar o billing na sua conta Google

Faça isto **uma vez**. Leva ~5 minutos. **Não gera cobrança** enquanto você
ficar dentro da cota gratuita.

1. Acesse o **Google AI Studio**: <https://aistudio.google.com/>
   (entre com a mesma conta Google onde você criou a API key).
2. No menu, vá em **Get API key** (ou <https://aistudio.google.com/apikey>).
3. Localize o **projeto** ligado à sua API key. Ao lado dele deve aparecer o
   plano/tier — se estiver como **"Free"**, é aí que está o problema.
4. Clique em **"Set up billing"** / **"Upgrade"** / **"Ativar faturamento"**
   (o texto varia). Isso abre o **Google Cloud Console**.
5. No Google Cloud, crie ou selecione uma **conta de faturamento (Billing
   account)** e informe um **cartão de crédito**. O Google pode fazer uma
   verificação simbólica (~R$ 1) e estornar.
6. **Vincule** essa conta de faturamento ao **projeto** que você viu no passo 3
   (Cloud Console → **Billing** → **Link a billing account** → escolha o projeto).
7. Volte ao AI Studio e confirme que o projeto agora aparece como **"Pay-as-you-go"
   / Tier 1** (não mais "Free").
8. Aguarde alguns minutos (às vezes a mudança de cota leva um tempinho para
   propagar) e rode o app de novo.

> 💡 **Como não ser cobrado sem querer:** no Google Cloud Console você pode
> criar um **Budget alert** (Billing → Budgets & alerts) para receber e-mail
> se o gasto passar de, por exemplo, R$ 5. Como a cota gratuita é de 5.000
> buscas/mês e seu teste usa ~100-150 buscas, você não deve chegar perto de
> pagar nada.

Se, mesmo após ativar o billing, o 429 continuar **na primeira chamada**, pode
ser propagação de cota (espere 10-30 min) ou a conta ainda estar como "Tier 0".
Nesse caso, veja os tópicos do fórum linkados acima.

---

## 3. 🔐 IMPORTANTE — segurança da sua chave de API

No arquivo original que você me mandou, a chave de API estava **escrita dentro
do código** (no comentário do topo):

```
export GEMINI_API_KEY=AQ.Ab8RN6...   (a chave completa estava exposta ali)
```

Isso é arriscado: qualquer pessoa que veja o arquivo (ou o repositório no
GitHub) fica com acesso à sua conta e pode gerar gastos no seu billing.

**O que fazer agora:**

1. **Revogue essa chave** em <https://aistudio.google.com/apikey> (delete a
   chave antiga) e **crie uma nova**. Considere a antiga comprometida.
2. Nunca mais coloque a chave dentro do código. Use a variável de ambiente:
   ```bash
   export GEMINI_API_KEY="sua_nova_chave"
   ```
3. Esta versão do código **já foi ajustada** para ler a chave só da variável de
   ambiente, e o `.gitignore` impede que segredos/resultados sejam commitados.

---

## 4. Como rodar

### Pré-requisitos (uma vez)

```bash
pip install -r requirements.txt --break-system-packages
export GEMINI_API_KEY="sua_nova_chave"
```

### Opção A — Interface web (recomendada)

```bash
python app.py
```

Depois abra no navegador: **http://localhost:5000**

Na tela você preenche:
- **Nome da empresa** (obrigatório)
- **Site** (opcional — melhora a detecção pelas fontes citadas)
- **Informações relevantes / apelidos** (opcional — outros nomes da empresa)
- **Prompts** (um por linha — as perguntas que um cliente faria à IA)

E vê, para cada prompt: **APARECEU / NÃO APARECEU**, as **fontes** que a IA
citou e a **resposta completa**.

> ⚠️ **Dica de método:** não coloque o nome da sua empresa dentro do prompt.
> O objetivo do teste é descobrir se a IA cita a sua marca **espontaneamente**
> ao responder uma pergunta neutra do cliente. O nome/site/apelidos servem para
> a ferramenta **detectar** a menção — não para "avisar" a IA.

### Opção B — Lote pela linha de comando

```bash
python mention_checker_v2.py
```

Na 1ª vez ele cria um `empresas_e_prompts.csv` de exemplo. Edite com suas
empresas/prompts e rode de novo. O resultado sai em `resultados_AAAA-MM-DD.csv`.
