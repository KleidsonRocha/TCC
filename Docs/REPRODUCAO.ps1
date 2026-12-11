param([switch]$CompararBaseline)
$ErrorActionPreference = 'Stop'
$repoRoot = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$baselineRef = '1136462c51679c4ecee3dbeecf66af983b15d7fe'

function Check-Exit {
    if ($LASTEXITCODE -ne 0) { throw "Comando falhou: $LASTEXITCODE" }
}

if ($CompararBaseline) {
    Set-Location $repoRoot
    python -X utf8 scripts/prepare_final_review.py --prepare-baseline --baseline-ref $baselineRef
    Check-Exit
    Set-Location (Join-Path $repoRoot 'docker-agent')
    docker compose run --rm --no-deps -v "${repoRoot}/.tmp/banca_baseline/docker-agent:/app" docker-agent python -m pytest -q tests/test_banca_regressions.py -k 'not family_without_reviewed_rule' --junitxml=banca_new_cases_before.xml
    if ($LASTEXITCODE -gt 1) { throw 'Falha operacional na comparacao do agente' }
    Set-Location (Join-Path $repoRoot 'docker-comm')
    docker compose run --rm --no-deps -v "${repoRoot}/.tmp/banca_baseline/docker-comm:/app" docker-comm python -m pytest -q tests/test_banca_idempotency.py --junitxml=banca_new_cases_before.xml
    if ($LASTEXITCODE -gt 1) { throw 'Falha operacional na comparacao do gateway' }
}

Set-Location (Join-Path $repoRoot 'docker-agent')
docker compose run --rm --no-deps -e ERP_SEARCH_TEST_POSTGRES=1 -v "${PWD}:/app" docker-agent python -m pytest -q --junitxml=.tmp/eval/banca_after.xml
Check-Exit
python -X utf8 -m scripts.catalog.validate_catalog_sources --output ../Docs/evidencias/catalogo.json
Check-Exit
docker compose run --rm --no-deps -v "${PWD}:/app" docker-agent python -m scripts.catalog.apply_catalog_alias_updates
Check-Exit
docker compose run --rm --no-deps -v "${PWD}:/app" docker-agent python -m scripts.eval.run_real_respond_battery --tier extended --dry-run
Check-Exit

Set-Location (Join-Path $repoRoot 'docker-comm')
docker compose run --rm --no-deps -e RUN_REDIS_INTEGRATION=1 -v "${PWD}:/app" docker-comm python -m pytest -q --junitxml=.tmp/banca_after.xml
Check-Exit

Set-Location $repoRoot
python -X utf8 evidencias/reproducao/conferir_resultados.py
Check-Exit
python -X utf8 scripts/prepare_final_review.py --baseline-ref $baselineRef
Check-Exit
git diff --check
Check-Exit
Write-Host 'Validacao concluida. Relatorios disponiveis em Docs/evidencias.'
