$ErrorActionPreference = 'Stop'

$bytes = New-Object byte[] 32
$rng = [System.Security.Cryptography.RandomNumberGenerator]::Create()
try {
    $rng.GetBytes($bytes)
    $password = -join ($bytes | ForEach-Object { $_.ToString('x2') })
    $secret = @{
        apiVersion = 'v1'
        kind = 'Secret'
        metadata = @{
            name = 'timemanager-db'
            namespace = 'timemanager'
        }
        type = 'Opaque'
        stringData = @{ password = $password }
    }
    $secret | ConvertTo-Json -Depth 4 -Compress | kubectl create -f -
    if ($LASTEXITCODE -ne 0) {
        throw 'Could not create the database Secret. Existing Secrets are not replaced.'
    }
}
finally {
    $rng.Dispose()
    [Array]::Clear($bytes, 0, $bytes.Length)
    $password = $null
    $secret = $null
}
