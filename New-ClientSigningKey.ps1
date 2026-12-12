[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)][string]$Path,
    [Security.SecureString]$Password
)

$ErrorActionPreference = 'Stop'
$file = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($Path)
if ([IO.Path]::GetExtension($file) -ne '.pfx' -or
    $file.StartsWith($PSScriptRoot + '\', [StringComparison]::OrdinalIgnoreCase)) {
    throw 'Choose a new .pfx path outside the repository. Never publish this private key.'
}
if (!$Password) { $Password = Read-Host 'New signing key password' -AsSecureString }
if ($Password.Length -lt 12) { throw 'Use a password of at least 12 characters.' }
$rsa = [Security.Cryptography.RSACng]::new(3072)
try {
    $request = [Security.Cryptography.X509Certificates.CertificateRequest]::new(
        'CN=To Love Ru client releases', $rsa, [Security.Cryptography.HashAlgorithmName]::SHA256,
        [Security.Cryptography.RSASignaturePadding]::Pkcs1)
    $certificate = $request.CreateSelfSigned([DateTimeOffset]::UtcNow.AddMinutes(-5), [DateTimeOffset]::UtcNow.AddYears(12))
    try {
        $raw = $certificate.Export([Security.Cryptography.X509Certificates.X509ContentType]::Pfx, $Password)
        $output = [IO.File]::Open($file, [IO.FileMode]::CreateNew, [IO.FileAccess]::Write, [IO.FileShare]::None)
        try { $output.Write($raw, 0, $raw.Length) }
        finally { $output.Dispose() }
    } finally { $certificate.Dispose() }
} finally { $rsa.Dispose() }
"Created $file. Back up this key and keep its password separate."
