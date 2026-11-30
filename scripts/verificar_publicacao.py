"""Verificação do pacote público sem imprimir conteúdo potencialmente sensível."""
from pathlib import Path
import re
import json
import hashlib

ROOT=Path(__file__).resolve().parents[1]
required=['README.md','LICENSE','THIRD_PARTY_NOTICES.md','requirements.txt','requirements-analysis.txt',
 'implementacao/EXECUTAR_ATAQUES.sh','scripts/instalar.sh','scripts/reproduzir_resultados.py',
 'implementacao/MNIST/experiment.py','implementacao/MNIST/prepare_data.py',
 'resultados/matriz-v1/batch.json','third_party/PROVENANCE.json','docs/REPRODUCAO.md']
for item in required:
    if not (ROOT/item).is_file():raise SystemExit(f'Arquivo obrigatório ausente: {item}')
patterns=[re.compile(r'gh[pousr]_[A-Za-z0-9]{30,}'),re.compile(r'github_pat_[A-Za-z0-9_]{40,}'),
          re.compile(r'AKIA[A-Z0-9]{16}'),re.compile(r'-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----')]
for file in ROOT.rglob('*'):
    if not file.is_file() or set(file.relative_to(ROOT).parts)&{'.git','.venv','.pytest_cache','__pycache__'}:continue
    rel=file.relative_to(ROOT)
    if file.stat().st_size>40*1024*1024:raise SystemExit(f'Arquivo grande inesperado: {rel}')
    if file.name.startswith('.env') or file.suffix in {'.key','.pem','.p12'}:
        raise SystemExit(f'Arquivo de credencial inesperado: {rel}')
    if file.suffix.lower() in {'.pdf','.png','.jpg','.jpeg','.gif','.ico','.woff','.ttf','.gz','.zip'}:continue
    text=file.read_text(errors='replace')
    if any(p.search(text) for p in patterns):raise SystemExit(f'Possível segredo em {rel}; revisar antes de publicar.')
    if file.suffix in {'.py','.sh'} and ('/home/'+'matheus/') in text:
        raise SystemExit(f'Caminho pessoal executável em {rel}')
provenance=json.loads((ROOT/'third_party/PROVENANCE.json').read_text())
for name,package in provenance.items():
    for rel,digest in package['snapshot_files_sha256'].items():
        file=ROOT/'third_party'/name/rel
        if hashlib.sha256(file.read_bytes()).hexdigest()!=digest:
            raise SystemExit(f'Snapshot de dependência alterado: {name}/{rel}')
print('OK: arquivos obrigatórios, snapshots, tamanho e verificação básica de credenciais/caminhos.')
