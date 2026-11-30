#!/usr/bin/env bash
set -Eeuo pipefail
ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
OWNER="matheustxaguiar"
REPO="mininetfed-label-flipping"
cd "$ROOT"
command -v gh >/dev/null || { echo 'Instale o GitHub CLI (gh) primeiro.'; exit 1; }
LOGIN="$(gh api user --jq .login)"
[[ "${LOGIN,,}" == "$OWNER" ]] || { echo "Conta ativa: $LOGIN. Esperada: $OWNER. Interrompido sem publicar."; exit 1; }
if [[ ! -d .git ]]; then git init -b main; fi
git config user.name 'Matheus Teixeira de Aguiar'
git config user.email 'matheustxaguiar@users.noreply.github.com'
python3 scripts/verificar_publicacao.py
git add README.md LICENSE THIRD_PARTY_NOTICES.md CITATION.cff .gitignore requirements.txt requirements-analysis.txt requirements-docs.txt scripts docs implementacao artigo pdf resultados third_party
if ! git diff --cached --quiet; then
 git commit -m 'Publica estudo reprodutível de label-flipping na MininetFed 2.0'
fi
# Não reaproveitar silenciosamente um repositório remoto preexistente.
if ! git remote get-url origin >/dev/null 2>&1; then
 if gh repo view "$OWNER/$REPO" >/dev/null 2>&1; then
  echo "O repositório $OWNER/$REPO já existe. Interrompido para preservar seu conteúdo."; exit 1
 fi
 gh repo create "$OWNER/$REPO" --public --source=. --remote=origin \
  --description 'Experimentos reprodutíveis de label-flipping com dose controlada, FedAvg e mediana na MininetFed 2.0'
fi
ORIGIN="$(git remote get-url origin)"
case "$ORIGIN" in
 "https://github.com/$OWNER/$REPO.git"|"https://github.com/$OWNER/$REPO"|"git@github.com:$OWNER/$REPO.git") ;;
 *) echo "Origin inesperado: $ORIGIN. Interrompido."; exit 1 ;;
esac
gh auth setup-git
git push -u origin main
VISIBILITY="$(gh repo view "$OWNER/$REPO" --json visibility --jq .visibility)"
[[ "$VISIBILITY" == PUBLIC ]] || { echo 'Não foi possível confirmar acesso público.'; exit 1; }
REMOTE_SHA="$(gh api "repos/$OWNER/$REPO/commits/main" --jq .sha)"
[[ "$REMOTE_SHA" == "$(git rev-parse HEAD)" ]] || { echo 'HEAD remoto não corresponde ao local.'; exit 1; }
echo "PUBLICAÇÃO CONFIRMADA: https://github.com/$OWNER/$REPO"
echo "Commit: $REMOTE_SHA"
