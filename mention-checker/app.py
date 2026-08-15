"""
Interface web simples para o Mention Checker.
=============================================

Sobe um site local no seu navegador onde voce digita:
  - Nome da empresa
  - Site da empresa (opcional)
  - Informacoes relevantes / apelidos (opcional)
  - Os prompts (perguntas de usuario) que quer testar, um por linha

e ve, para cada prompt, se a marca apareceu na resposta do Gemini (com busca
real na web) e quais fontes foram citadas.

COMO RODAR
----------
1. pip install -r requirements.txt --break-system-packages
2. export GEMINI_API_KEY="sua_chave_aqui"
3. python app.py
4. Abra no navegador: http://localhost:5000
"""

import os
from datetime import date

from flask import Flask, render_template, request

from mention_checker_v2 import check_company, GroundingError, MODEL

app = Flask(__name__)


@app.route("/", methods=["GET", "POST"])
def index():
    context = {
        "model": MODEL,
        "has_key": bool(os.environ.get("GEMINI_API_KEY")),
        "today": date.today().isoformat(),
        # valores digitados, para nao sumirem quando a pagina recarrega
        "empresa": "",
        "site": "",
        "info": "",
        "prompts": "",
        "results": None,
        "error": None,
    }

    if request.method == "POST":
        empresa = request.form.get("empresa", "").strip()
        site = request.form.get("site", "").strip()
        info = request.form.get("info", "").strip()
        prompts_raw = request.form.get("prompts", "").strip()

        context.update(empresa=empresa, site=site, info=info, prompts=prompts_raw)

        prompts = [p.strip() for p in prompts_raw.splitlines() if p.strip()]

        if not empresa:
            context["error"] = "Preencha o nome da empresa."
        elif not prompts:
            context["error"] = "Escreva pelo menos um prompt (uma pergunta por linha)."
        else:
            results = []
            for prompt in prompts:
                try:
                    data = check_company(empresa, prompt, site=site, info=info)
                    results.append({"ok": True, **data})
                except GroundingError as e:
                    results.append({
                        "ok": False,
                        "prompt": prompt,
                        "error": str(e),
                        "kind": e.kind,
                    })
                    # Erros de causa fixa (billing/chave) se repetiriam em todos
                    # os prompts: paramos e mostramos a orientacao uma vez so.
                    if e.kind in ("billing", "no_api_key", "auth"):
                        break
            context["results"] = results

    return render_template("index.html", **context)


if __name__ == "__main__":
    # debug=True recarrega sozinho quando voce edita o codigo.
    app.run(host="127.0.0.1", port=5000, debug=True)
