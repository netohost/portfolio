"""
Mention Checker (Prototipo Gratuito) — versao 2
=================================================

Roda prompts contra o Gemini com BUSCA REAL NA WEB ativada (Grounding with
Google Search) e registra se a marca aparece e quais fontes foram citadas.

Este arquivo tem duas funcoes:
  1. Rodar em lote pela linha de comando, lendo `empresas_e_prompts.csv`.
  2. Servir de "motor" para a interface web (`app.py`), que importa as
     funcoes daqui.

CUSTO: Zero, dentro da cota gratuita.
- Gemini (familia 3.x): 5.000 buscas com grounding GRATIS por mes.
- Isso e mais do que suficiente para validar com 10-15 empresas x 8 prompts.
- ATENCAO: mesmo dentro da cota gratuita, o grounding (busca na web) via API
  so funciona com BILLING ATIVADO no projeto. Sem billing, a primeira chamada
  ja retorna 429 RESOURCE_EXHAUSTED. Veja o LEIA-ME.md.

COMO USAR (modo lote / linha de comando)
----------------------------------------
1. Crie uma chave de API em https://aistudio.google.com/apikey

2. Instale as dependencias:
   pip install -r requirements.txt --break-system-packages

3. Configure a chave (NUNCA coloque a chave dentro do codigo):
   export GEMINI_API_KEY="sua_chave_aqui"

4. Edite (ou deixe gerar automaticamente na 1a execucao) o arquivo
   `empresas_e_prompts.csv`.

5. Rode:
   python mention_checker_v2.py

O resultado sai em `resultados_YYYY-MM-DD.csv`.
"""

import os
import csv
import re
import time
from datetime import date
from pathlib import Path

INPUT_FILE = Path("empresas_e_prompts.csv")
OUTPUT_FILE = Path(f"resultados_{date.today().isoformat()}.csv")

# Modelo da familia 3.x (tem cota gratuita de grounding). Da para trocar por
# outro modelo pela variavel de ambiente GEMINI_MODEL, sem mexer no codigo.
MODEL = os.environ.get("GEMINI_MODEL", "gemini-3.5-flash")


class GroundingError(Exception):
    """
    Erro "traduzido" para linguagem humana, para exibir ao usuario final.

    O atributo `kind` diz qual e o tipo do problema, para a interface poder
    mostrar a orientacao certa:
      - 'no_api_key'  : a chave GEMINI_API_KEY nao foi configurada.
      - 'billing'     : cota esgotada / billing nao ativado (acao necessaria).
      - 'rate_limit'  : chamadas rapidas demais (adianta esperar e repetir).
      - 'auth'        : chave invalida ou sem permissao.
      - 'other'       : qualquer outra falha inesperada.
    """

    def __init__(self, message: str, kind: str = "other"):
        super().__init__(message)
        self.kind = kind


def ensure_input_file():
    if INPUT_FILE.exists():
        return
    with INPUT_FILE.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["empresa", "prompt", "llm"])
        writer.writerow([
            "Contabilizei",
            "melhores contabilidades online para pequenas empresas no Brasil",
            "gemini",
        ])
        writer.writerow([
            "Contabilizei",
            "alternativas a ContaAzul para pequenas empresas",
            "gemini",
        ])
    print(f"Criei um arquivo de exemplo em {INPUT_FILE}. Edite com suas empresas e prompts reais, e rode de novo.")


def brand_mentioned(text: str, brand: str, aliases=None) -> bool:
    """
    Verifica se a marca (ou qualquer um de seus apelidos/variacoes) aparece
    no texto da resposta. `aliases` e uma lista opcional de outros nomes
    (ex.: nome fantasia, produto, dominio do site).
    """
    if not text:
        return False
    hay = text.lower()
    needles = [brand.strip().lower()] if brand else []
    for a in (aliases or []):
        a = (a or "").strip().lower()
        if a:
            needles.append(a)
    return any(n in hay for n in needles if n)


def _extract_sources(response):
    """Extrai as fontes reais (grounding_metadata) que o modelo usou."""
    sources = []
    try:
        candidate = response.candidates[0]
        grounding_metadata = getattr(candidate, "grounding_metadata", None)
        if grounding_metadata and getattr(grounding_metadata, "grounding_chunks", None):
            for chunk in grounding_metadata.grounding_chunks:
                web = getattr(chunk, "web", None)
                if web and getattr(web, "uri", None):
                    domain_match = re.search(r"https?://(?:www\.)?([^/\s]+)", web.uri)
                    domain = domain_match.group(1) if domain_match else web.uri
                    title = getattr(web, "title", "") or domain
                    sources.append(f"{title} ({domain})")
    except (IndexError, AttributeError):
        pass  # sem metadata de grounding nesta resposta -- segue sem fontes
    return sources


def _classify_client_error(err) -> "GroundingError":
    """Transforma um erro do SDK em um GroundingError com mensagem amigavel."""
    code = getattr(err, "code", None) or getattr(err, "status_code", None)
    raw = str(err).lower()

    if code == 429 or "resource_exhausted" in raw or "quota" in raw:
        # A pista de "billing nao ativado" costuma vir como limite ZERO na
        # cota, ou mensagem pedindo para ativar billing/faturamento.
        looks_like_billing = (
            "limit: 0" in raw
            or "limit_value: 0" in raw
            or "quota_limit_value\": \"0\"" in raw
            or "billing" in raw
            or "free_tier" in raw
            or "free tier" in raw
        )
        if looks_like_billing:
            return GroundingError(
                "Cota de grounding indisponivel. O mais provavel e que o BILLING "
                "(faturamento) ainda nao esteja ativado no projeto — a busca na web "
                "via API exige billing ativado, mesmo dentro da cota gratuita. "
                "Veja o passo a passo no LEIA-ME.md.",
                kind="billing",
            )
        return GroundingError(
            "Limite de taxa atingido (muitas chamadas em pouco tempo). "
            "Tentei repetir com espera, mas o limite persistiu. Espere alguns "
            "minutos e tente de novo, ou reduza a quantidade de prompts por vez. "
            "Se acontecer ja na PRIMEIRA chamada, quase sempre e billing nao ativado "
            "(veja o LEIA-ME.md).",
            kind="rate_limit",
        )

    if code in (401, 403) or "permission" in raw or "api key" in raw or "unauthorized" in raw:
        return GroundingError(
            "Chave de API invalida ou sem permissao. Confira se a GEMINI_API_KEY "
            "esta correta e ativa em https://aistudio.google.com/apikey",
            kind="auth",
        )

    return GroundingError(f"Falha ao chamar o Gemini: {err}", kind="other")


def call_gemini_grounded(prompt: str, model: str = None, max_retries: int = 4):
    """
    Chama o Gemini com a ferramenta de busca na web (grounding) ativada.
    Retorna (texto_da_resposta, lista_de_fontes_citadas).

    Em caso de 429 por limite de taxa, tenta novamente com espera crescente
    (2s, 4s, 8s, 16s). Se for problema de billing/cota-zero, nao adianta
    repetir — o erro e levantado imediatamente como GroundingError(kind=...).
    """
    from google import genai
    from google.genai import types
    from google.genai import errors

    api_key = os.environ.get("GEMINI_API_KEY")
    if not api_key:
        raise GroundingError(
            "A variavel de ambiente GEMINI_API_KEY nao esta definida. "
            'No terminal: export GEMINI_API_KEY="sua_chave_aqui"',
            kind="no_api_key",
        )

    client = genai.Client(api_key=api_key)
    google_search_tool = types.Tool(google_search=types.GoogleSearch())
    config = types.GenerateContentConfig(tools=[google_search_tool])

    attempt = 0
    while True:
        try:
            response = client.models.generate_content(
                model=model or MODEL,
                contents=prompt,
                config=config,
            )
            return (response.text or ""), _extract_sources(response)

        except errors.ClientError as e:
            friendly = _classify_client_error(e)
            # So vale a pena repetir quando e limite de taxa transitorio.
            # Cota-zero/billing nao melhora repetindo, entao aborta na hora.
            if friendly.kind == "rate_limit" and attempt < max_retries:
                wait = 2 ** (attempt + 1)  # 2, 4, 8, 16 segundos
                print(f"  Limite de taxa (429). Aguardando {wait}s e tentando de novo "
                      f"({attempt + 1}/{max_retries})...")
                time.sleep(wait)
                attempt += 1
                continue
            raise friendly

        except errors.ServerError as e:
            # Erro do lado do Google (5xx): costuma ser transitorio -> repetir.
            if attempt < max_retries:
                wait = 2 ** (attempt + 1)
                print(f"  Instabilidade no servidor do Gemini. Aguardando {wait}s "
                      f"e tentando de novo ({attempt + 1}/{max_retries})...")
                time.sleep(wait)
                attempt += 1
                continue
            raise GroundingError(
                f"O servidor do Gemini esta instavel no momento: {e}. "
                "Tente novamente em alguns minutos.",
                kind="other",
            )


def check_company(empresa: str, prompt: str, site: str = "", info: str = ""):
    """
    Roda UM prompt e devolve um dicionario com o resultado, ja detectando a
    mencao da marca. `site` e `info` sao usados para melhorar a DETECCAO
    (nome fantasia, dominio, apelidos), nao para enviesar a pergunta.
    """
    aliases = _build_aliases(empresa, site, info)
    answer, sources = call_gemini_grounded(prompt)

    mentioned_in_text = brand_mentioned(answer, empresa, aliases)
    domain = _domain_from_site(site)
    mentioned_in_sources = bool(domain) and any(domain in s.lower() for s in sources)
    appeared = mentioned_in_text or mentioned_in_sources

    return {
        "empresa": empresa,
        "prompt": prompt,
        "apareceu": appeared,
        "no_texto": mentioned_in_text,
        "nas_fontes": mentioned_in_sources,
        "fontes": sources,
        "resposta": answer,
    }


def _domain_from_site(site: str) -> str:
    if not site:
        return ""
    m = re.search(r"(?:https?://)?(?:www\.)?([^/\s]+)", site.strip())
    return m.group(1).lower() if m else ""


def _build_aliases(empresa: str, site: str, info: str):
    """Monta a lista de apelidos para deteccao: dominio + termos do campo info."""
    aliases = []
    domain = _domain_from_site(site)
    if domain:
        aliases.append(domain)
        # tambem o nome sem o .com.br etc. (ex.: "contabilizei" de contabilizei.com.br)
        aliases.append(domain.split(".")[0])
    if info:
        # separa por virgula, ponto-e-virgula ou quebra de linha
        for part in re.split(r"[;,\n]+", info):
            part = part.strip()
            if len(part) >= 3:
                aliases.append(part)
    return aliases


def run():
    ensure_input_file()
    if not INPUT_FILE.exists():
        return

    rows = list(csv.DictReader(INPUT_FILE.open(encoding="utf-8")))
    if not rows:
        print("Arquivo de entrada vazio. Adicione linhas com empresa, prompt e llm.")
        return

    if "GEMINI_API_KEY" not in os.environ:
        print("ERRO: defina a variavel de ambiente GEMINI_API_KEY antes de rodar.")
        print('No terminal: export GEMINI_API_KEY="sua_chave_aqui"')
        return

    results = []
    for i, row in enumerate(rows, start=1):
        empresa = row["empresa"].strip()
        prompt = row["prompt"].strip()

        print(f"[{i}/{len(rows)}] Testando (Gemini + busca real): {empresa} — '{prompt[:60]}...'")
        try:
            data = check_company(empresa, prompt, site=row.get("site", ""), info=row.get("info", ""))
            answer = data["resposta"]
            sources = data["fontes"]
            appeared = "S" if data["apareceu"] else "N"
        except GroundingError as e:
            print(f"  {e}")
            answer, sources, appeared = "", [], "ERRO"
            if e.kind in ("billing", "no_api_key", "auth"):
                # Esses erros nao se resolvem sozinhos: parar aqui evita gastar
                # tempo repetindo o mesmo problema em todas as linhas.
                print("  Interrompendo: resolva a causa acima e rode de novo.")
                break

        results.append({
            "Empresa": empresa,
            "LLM testado": "Gemini (com busca real)",
            "Prompt": prompt,
            "Apareceu (S/N)": appeared,
            "Fontes citadas": "; ".join(sources) if sources else "(nenhuma fonte retornada)",
            "Concorrente citado": "",  # revisar manualmente lendo a resposta completa
            "Data do teste": date.today().isoformat(),
            "Status do outreach": "Não iniciado",
            "Resposta completa (revisar manualmente)": answer,
        })

    if not results:
        print("Nenhum resultado gerado.")
        return

    fieldnames = list(results[0].keys())
    with OUTPUT_FILE.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(results)

    print(f"\nPronto! {len(results)} testes salvos em {OUTPUT_FILE}")
    print("Copie as colunas relevantes para a aba 'Testes' da planilha de tracking.")
    print("\nLembrete de cota: familia Gemini 3.x = 5.000 buscas com grounding gratis/mes.")


if __name__ == "__main__":
    run()
