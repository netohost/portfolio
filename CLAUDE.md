# Projeto: Portfólio do João

## O que é isto
Um portfólio front-end com três projetos independentes, todos em HTML/CSS/JavaScript
puro (sem framework, sem build, sem backend):

- `Portfolio/` — o site do portfólio (página principal, `index.html` + CSS em `css/`)
- `DevConverter/` — uma ferramenta "Dev Converter" (`index.html` + `script.js` + `css/`)
- `JavaScript/` — exercícios de aprendizado de JavaScript (`index.html` + `index.js`)

Feito por alguém em início de carreira — mantenha o código simples e bem comentado.
O conteúdo do site está em português (pt-BR); mantenha esse idioma nos textos visíveis.

## Stack
- HTML5, CSS3 e JavaScript puro (vanilla) — sem framework nem bundler
- Sem passo de build: é só abrir o `index.html` de cada pasta no navegador
- Para rodar localmente, um servidor estático simples ajuda com caminhos relativos:
  `python3 -m http.server` e acesse `http://localhost:8000`
- Sem testes automatizados por enquanto

## Convenções
- Cada projeto tem seu próprio `index.html` e sua pasta `css/`
- Os CSS seguem o padrão: `reset.css`, `header.css`, `main.css`/`styles.css`, `footer.css`, `responsive.css`
- Imagens e assets ficam dentro da pasta de cada projeto (ex.: `Portfolio/img/`)

## Regras
- NUNCA commitar segredos (chaves de API, senhas) — use variáveis de ambiente
- NUNCA commitar arquivos de dados reais (`.csv`, dumps `.json`, `.db`) — veja o `.gitignore`
- Crie uma branch e abra um Pull Request para cada mudança — não faça push direto na `master`
- Rode `git status` e confira cada arquivo staged antes de fazer commit
- Mantenha os textos do site em português (pt-BR)
