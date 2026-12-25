# The password is required only for Compose interpolation during teardown.
$env:QA_PASSWORD = 'unused-for-teardown'
$env:QA_AUTH_KEY = 'unused-for-teardown'
docker compose -p gost-qa --env-file .env -f qa/compose.yaml down
if ($LASTEXITCODE) { throw 'QA teardown failed' }
