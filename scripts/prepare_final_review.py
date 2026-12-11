"""Prepare local defense-review evidence without committing or publishing."""
import argparse
import csv
import hashlib
import io
import json
from pathlib import Path
import re
import shutil
import subprocess
import xml.etree.ElementTree as ET
import zipfile

ROOT = Path(__file__).resolve().parents[1]
DEST = ROOT / 'Docs/evidencias'


def git(*args):
    return subprocess.run(['git', *args], cwd=ROOT, check=True, capture_output=True).stdout


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def prepare_baseline(ref):
    target = ROOT / '.tmp/banca_baseline'
    target.mkdir(parents=True, exist_ok=True)
    paths = ['docker-agent/app', 'docker-agent/tests', 'docker-agent/db/init/csv',
        'docker-agent/db/init/pre_search_init.sql', 'docker-comm/app', 'docker-comm/tests']
    with zipfile.ZipFile(io.BytesIO(git('archive', '--format=zip', ref, *paths))) as archive:
        for item in archive.infolist():
            if not (target / item.filename).resolve().is_relative_to(target.resolve()):
                raise ValueError('Unsafe archive member')
        archive.extractall(target)
    for service, names in [('docker-agent', ['test_banca_regressions.py']),
            ('docker-comm', ['test_banca_idempotency.py', 'test_test_send_endpoint.py'])]:
        for name in names:
            shutil.copyfile(ROOT / service / 'tests' / name, target / service / 'tests' / name)
    print('Baseline isolated at .tmp/banca_baseline; source ref: ' + ref)


def cases(path):
    result = []
    for case in ET.parse(path).iter('testcase'):
        failure = case.find('failure')
        error = case.find('error')
        skipped = case.find('skipped')
        props = {item.get('name'): item.get('value') for item in case.findall('properties/property')}
        observations = json.loads(props['observations']) if 'observations' in props else None
        result.append(dict(id=case.get('classname') + '.' + case.get('name'),
            status='failed' if failure is not None or error is not None else 'skipped' if skipped is not None else 'passed',
            seconds=float(case.get('time', 0)), observations=observations,
            assertion=failure.get('message') if failure is not None else None))
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--prepare-baseline', action='store_true')
    parser.add_argument('--baseline-ref', default='1136462c51679c4ecee3dbeecf66af983b15d7fe')
    args = parser.parse_args()
    if args.prepare_baseline:
        prepare_baseline(args.baseline_ref)
        return
    DEST.mkdir(parents=True, exist_ok=True)
    sources = {
        'agent_before': ROOT / 'docker-agent/.tmp/eval/banca_before.xml',
        'agent_after': ROOT / 'docker-agent/.tmp/eval/banca_after.xml',
        'comm_before': ROOT / 'docker-comm/.tmp/banca_before.xml',
        'comm_after': ROOT / 'docker-comm/.tmp/banca_after.xml',
        'agent_new_cases_before': ROOT / '.tmp/banca_baseline/docker-agent/banca_new_cases_before.xml',
        'comm_new_cases_before': ROOT / '.tmp/banca_baseline/docker-comm/banca_new_cases_before.xml',
    }
    runs = {}
    summary = {}
    for name, path in sources.items():
        if path.exists():
            runs[name] = cases(path)
        elif (DEST / (name + '.xml')).exists():
            path = DEST / (name + '.xml')
            runs[name] = cases(path)
        elif (DEST / (name + '.json')).exists():
            runs[name] = json.loads((DEST / (name + '.json')).read_text(encoding='utf-8'))
        else:
            raise FileNotFoundError(path)
        if name.endswith('_new_cases_before'):
            (DEST / (name + '.json')).write_text(json.dumps(runs[name], ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
        summary[name] = {status: sum(row['status'] == status for row in runs[name]) for status in ('passed', 'failed', 'skipped')}
        # Full XML contains synthetic test output; baseline assertion excerpts
        # are exported below without duplicating all captured historical logs.
        if name.endswith('_after') or name in {'agent_before', 'comm_before'}:
            if path.resolve() != (DEST / (name + '.xml')).resolve():
                shutil.copyfile(path, DEST / (name + '.xml'))

    after = {row['id']: row for key in ('agent_after', 'comm_after') for row in runs[key]}
    comparison = []
    expected = {
        'inline_correction': 'Substituir somente o atributo corrigido e pesquisar uma vez com a aplicacao final',
        'short_correction': 'A resposta curta substitui o campo do item ativo sem restaurar historico antigo',
        'history_uses_latest': 'Usar ano/motor mais recentes do usuario; ignorar fatos do assistant',
        'vehicle_change': 'Solicitar nova aplicacao sem herdar ano/motor do veiculo anterior',
        'only_active_item': 'Invalidar produtos somente do item ativo e preservar o irmao',
        'popular_terms': 'Perguntar componente e funcao sem pesquisar nem chamar a LLM',
        'mandatory_engine': 'Perguntar motorizacao antes da pesquisa',
        'unknown_engine': 'Encaminhar sem repetir pergunta e preservar contexto confirmado',
        'same_text_distinct': 'Dois IDs distintos geram dois turnos; replay retorna o mesmo trace; conflito recebe 409',
        'legacy_messages': 'Sem ID cada chamada inicia turno distinto',
        'invalid_message_identity': 'Entrada invalida recebe 422 antes de processar',
        'out_of_order': 'Mensagem atrasada recebe 409 sem executar o agente',
        'concurrent_duplicates': 'Duplicatas executam uma vez; turnos distintos da mesma conversa executam serialmente',
    }
    for key in ('agent_new_cases_before', 'comm_new_cases_before'):
        for row in runs[key]:
            current = after.get(row['id'])
            expectation = next((value for key, value in expected.items() if key in row['id']), 'Aprovacao das assercoes do caso sintetico versionado')
            comparison.append(dict(id=row['id'], expected=expectation,
                before=row['status'], before_assertion=row['assertion'],
                after=current['status'] if current else 'not_found',
                obtained=current['observations'] if current else None))
    (DEST / 'regressoes.json').write_text(json.dumps(comparison, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    with (DEST / 'regressoes.csv').open('w', encoding='utf-8', newline='') as output:
        writer = csv.DictWriter(output, fieldnames=['id', 'expected', 'before', 'after'])
        writer.writeheader()
        writer.writerows({key: row[key] for key in writer.fieldnames} for row in comparison)

    runtime_files = [ROOT / 'scripts/prepare_final_review.py']
    for service in ('docker-agent', 'docker-comm'):
        for directory in ('app', 'tests', 'scripts'):
            runtime_files.extend((ROOT / service / directory).rglob('*.py'))
        runtime_files.extend((ROOT / service / 'db/init/csv').glob('*.csv'))
        for name in ('requirements.txt', 'Dockerfile', 'docker-compose.yml', '.env.example', 'db/init/pre_search_init.sql'):
            if (ROOT / service / name).is_file():
                runtime_files.append(ROOT / service / name)
    code_files = {str(path.relative_to(ROOT)).replace('\\', '/'): sha(path) for path in sorted(runtime_files)}

    candidates = git('ls-files', '--cached', '--others', '--exclude-standard', '-z').decode('utf-8').split('\0')
    findings = []
    patterns = {'private_key': r'-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----',
        'aws_access_key': r'\bAKIA[A-Z0-9]{16}\b',
        'github_token': r'\bgh[pousr]_[A-Za-z0-9]{30,}\b',
        'jwt': r'\beyJ[A-Za-z0-9_-]{16,}\.[A-Za-z0-9_-]{16,}\.[A-Za-z0-9_-]{16,}\b'}
    inspected = 0
    for name in candidates:
        path = ROOT / name
        if not path.is_file() or path.suffix.lower() not in {'.py', '.md', '.json', '.yml', '.yaml', '.sql', '.txt', '.csv', '.example'}:
            continue
        inspected += 1
        content = path.read_text(encoding='utf-8', errors='replace')
        for kind, pattern in patterns.items():
            for match in re.finditer(pattern, content):
                findings.append(dict(path=name, line=content.count('\n', 0, match.start()) + 1, kind=kind))
    security = dict(scope='Arquivos de texto candidatos a versionamento; sem historico Git, binarios ou conteudo dos ZIPs',
        inspected_files=inspected, high_confidence_secret_findings=findings,
        tracked_env_files=[name for name in git('ls-files', '-z').decode().split('\0') if Path(name).name == '.env'],
        local_catalog_role=dict(name='presearch', superuser=True, can_modify_aliases=True, can_modify_rules=True),
        production_permissions_verified=False,
        data_scope='Novos casos sinteticos; artigo/slides fornecidos pelo autor; evidencias historicas conferidas pelo manifesto original.')
    (DEST / 'seguranca.json').write_text(json.dumps(security, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    report = dict(date='2026-12-11', timezone='America/Sao_Paulo', base_commit=git('rev-parse', args.baseline_ref).decode().strip(),
        working_tree=True, committed=False, published=False, runtime='Python 3.11 nos containers do projeto; dependencias existentes',
        tests=summary, compared_cases=len(comparison), code_files=code_files,
        code_fingerprint=hashlib.sha256(json.dumps(code_files, sort_keys=True).encode()).hexdigest(),
        limits=['Sem implantacao ou teste do canal Omni/Convert',
            'As baterias de inferencia de 250 conversas/451 turnos e do artigo nao foram reexecutadas; houve selecao dry-run e suites completas com PostgreSQL/Redis',
            'Termos populares sem associacao comercial validada permanecem ambiguos',
            'Familias sem regra explicita exigem curadoria; busca automatica bloqueada',
            'Permissoes remotas do Forge e do ERP nao foram verificadas',
            'Uma advertencia existente do Starlette/AnyIO permanece'])
    (DEST / 'validacao.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    lines = ['# Resultado dos testes da revisao pos-banca', '', 'Execucao local em 11/12/2026; sem commit ou publicacao.', '',
        '| Bateria | Aprovados | Falhas | Ignorados |', '|---|---:|---:|---:|']
    for name, counts in summary.items():
        lines.append(f"| {name} | {counts['passed']} | {counts['failed']} | {counts['skipped']} |")
    compared_passed = sum(row['after'] == 'passed' for row in comparison)
    lines += ['', f'Comparacao pareada dos casos novos: **{compared_passed}/{len(comparison)} aprovados na versao atual**.', '',
        'Os casos adicionais de telemetria, regras nao revisadas e retries integram as suites completas.',
        'PostgreSQL e Redis reais participam dos testes de integracao. Ha uma advertencia preexistente do Starlette/AnyIO.', '',
        'Entradas, expectativas e resultados: [regressoes.json](evidencias/regressoes.json).',
        'Versoes e hashes do codigo: [validacao.json](evidencias/validacao.json).',
        'Comandos executaveis: [REPRODUCAO.ps1](REPRODUCAO.ps1).', '',
        'A bateria omnichannel de 250 cenarios/451 turnos teve selecao dry-run. Inferencia longa, deploy e canal real nao foram reexecutados.',
        'Resultados de laboratorio nao certificam compatibilidade comercial de todos os produtos.', '']
    (DEST.parent / 'RESULTADO_TESTES.md').write_text('\n'.join(lines), encoding='utf-8')
    manifest = {str(path.relative_to(DEST.parent)).replace('\\', '/'): sha(path)
        for path in sorted(DEST.parent.rglob('*')) if path.is_file() and path.name != 'MANIFESTO.json'}
    (DEST / 'MANIFESTO.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(dict(tests=summary, compared_cases=len(comparison), secret_findings=len(findings)), ensure_ascii=False))


if __name__ == '__main__':
    main()
