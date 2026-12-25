# Run from the repository root with PowerShell 7.
$ErrorActionPreference = 'Stop'
$env:QA_PASSWORD = [Convert]::ToHexString([Security.Cryptography.RandomNumberGenerator]::GetBytes(24))
$env:QA_AUTH_KEY = [Convert]::ToHexString([Security.Cryptography.RandomNumberGenerator]::GetBytes(32))
function Invoke-QaCompose {
    docker compose -p gost-qa --env-file .env -f qa/compose.yaml @args
    if ($LASTEXITCODE) { throw "Compose failed: $args" }
}
if (Invoke-QaCompose ps -aq) { throw 'QA containers already exist. Stop the previous QA run first.' }
Invoke-QaCompose build
Invoke-QaCompose up -d --wait db
Invoke-QaCompose run --rm --no-deps backend alembic upgrade head
Invoke-QaCompose exec -T db psql -v ON_ERROR_STOP=1 -U qa -d qa -c "INSERT INTO users (id,email,password_hash,role,created_at) VALUES ('migration','migration@example.com','unused','student',now())"
Invoke-QaCompose run --rm --no-deps backend alembic downgrade 20261215_0008
Invoke-QaCompose run --rm --no-deps backend alembic upgrade head
$value = Invoke-QaCompose exec -T db psql -At -U qa -d qa -c "SELECT email FROM users WHERE id='migration'"
if ($value -ne 'migration@example.com') { throw 'Migration data loss' }
Write-Output 'PASS DB-01'
Invoke-QaCompose up --no-build -d
foreach ($i in 1..60) {
    try {
        $health = Invoke-RestMethod http://127.0.0.1:13030/health -TimeoutSec 5
        if ($health.integrations_ok) { Write-Output 'PASS SYS-01'; return }
    } catch { }
    Start-Sleep 2
}
throw 'QA stack did not become ready'
