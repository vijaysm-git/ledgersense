[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)]
    [ValidateNotNullOrEmpty()]
    [string]$RequestPath,
    [Parameter(Mandatory = $false)]
    [AllowNull()]
    [string]$CompanyName
)

$ErrorActionPreference = 'Stop'
$expectedRequestHash = 'c79ed8960376501257bdd1acc415cab90ab090dbe1b8a7c8028481d3838ec822'
$hasCompanyName = $PSBoundParameters.ContainsKey('CompanyName')
if ($hasCompanyName -and [string]::IsNullOrWhiteSpace($CompanyName)) {
    throw 'CompanyName must be the exact non-empty Tally company name from onboarding.'
}
$resolvedRequestPath = (Resolve-Path -LiteralPath $RequestPath -ErrorAction Stop).Path
if ((Get-Item -LiteralPath $resolvedRequestPath).PSIsContainer) {
    throw 'RequestPath must refer to the verified debtor-ledger XML file.'
}

$requestHash = (Get-FileHash -LiteralPath $resolvedRequestPath -Algorithm SHA256).Hash.ToLowerInvariant()
if ($requestHash -ne $expectedRequestHash) {
    throw 'Request file does not match the verified debtor-ledger Export request. Nothing was sent.'
}

$requestDocument = New-Object System.Xml.XmlDocument
$requestDocument.XmlResolver = $null
$requestDocument.Load($resolvedRequestPath)
$requestType = $requestDocument.SelectSingleNode('/ENVELOPE/HEADER/TALLYREQUEST')
if ($null -eq $requestType -or $requestType.InnerText -ne 'Export') {
    throw 'Only the verified read-only Export request is allowed. Nothing was sent.'
}

if ([string]::IsNullOrWhiteSpace($env:LOCALAPPDATA)) {
    throw 'LOCALAPPDATA is unavailable; cannot choose a private per-user capture folder.'
}

$outputDirectory = Join-Path $env:LOCALAPPDATA 'LedgerSense\private-captures'
New-Item -ItemType Directory -Force -Path $outputDirectory | Out-Null
$requestBodyPath = $resolvedRequestPath
if ($hasCompanyName) {
    $staticVariables = $requestDocument.SelectSingleNode('/ENVELOPE/BODY/DESC/STATICVARIABLES')
    if ($null -eq $staticVariables) {
        throw 'Verified request has no STATICVARIABLES node; no request was sent.'
    }

    $companyVariable = $staticVariables.SelectSingleNode('./SVCURRENTCOMPANY')
    if ($null -eq $companyVariable) {
        $companyVariable = $requestDocument.CreateElement('SVCURRENTCOMPANY')
        [void]$staticVariables.AppendChild($companyVariable)
    }
    $companyVariable.InnerText = $CompanyName.Trim()
    $requestBodyPath = [IO.Path]::GetTempFileName()
    [IO.File]::WriteAllText(
        $requestBodyPath,
        $requestDocument.OuterXml,
        (New-Object -TypeName System.Text.UTF8Encoding -ArgumentList $false)
    )
    $requestHash = (Get-FileHash -LiteralPath $requestBodyPath -Algorithm SHA256).Hash.ToLowerInvariant()
}

$stamp = [DateTime]::UtcNow.ToString('yyyyMMddTHHmmssfffZ')
$responseFileName = "debtor_ledgers_$stamp.xml"
$responsePath = Join-Path $outputDirectory $responseFileName
$partialResponsePath = "$responsePath.partial"
$manifestPath = Join-Path $outputDirectory "manifest_$stamp.json"
$timer = [Diagnostics.Stopwatch]::StartNew()

try {
    Invoke-WebRequest `
        -Uri 'http://127.0.0.1:9000' `
        -Method Post `
        -ContentType 'text/xml' `
        -InFile $requestBodyPath `
        -OutFile $partialResponsePath `
        -TimeoutSec 90 `
        -UseBasicParsing | Out-Null
}
catch {
    if (Test-Path -LiteralPath $partialResponsePath) {
        Remove-Item -LiteralPath $partialResponsePath -Force
    }
    throw "Could not capture from Tally on localhost:9000. No response was saved. $($_.Exception.Message)"
}
finally {
    if ($requestBodyPath -ne $resolvedRequestPath -and (Test-Path -LiteralPath $requestBodyPath)) {
        Remove-Item -LiteralPath $requestBodyPath -Force
    }
}

$responseDocument = New-Object System.Xml.XmlDocument
$responseDocument.XmlResolver = $null
try {
    $responseDocument.Load($partialResponsePath)
}
catch {
    Remove-Item -LiteralPath $partialResponsePath -Force
    throw 'Tally response was not valid XML. No response was saved.'
}

$statusNode = $responseDocument.SelectSingleNode('/ENVELOPE/HEADER/STATUS')
$lineErrors = $responseDocument.SelectNodes('//LINEERROR')
if (
    $null -eq $statusNode -or
    $statusNode.InnerText -ne '1' -or
    $lineErrors.Count -gt 0
) {
    Remove-Item -LiteralPath $partialResponsePath -Force
    throw 'Tally did not confirm a successful Export. No response was saved.'
}

$timer.Stop()
Move-Item -LiteralPath $partialResponsePath -Destination $responsePath
$manifest = [ordered]@{
    captured_at_utc = [DateTime]::UtcNow.ToString('o')
    endpoint = 'http://127.0.0.1:9000'
    request_file = [IO.Path]::GetFileName($resolvedRequestPath)
    request_sha256 = $requestHash
    target_company = if ($hasCompanyName) { $CompanyName.Trim() } else { $null }
    response_file = $responseFileName
    response_sha256 = (Get-FileHash -LiteralPath $responsePath -Algorithm SHA256).Hash.ToLowerInvariant()
    response_size_bytes = (Get-Item -LiteralPath $responsePath).Length
    duration_seconds = [Math]::Round($timer.Elapsed.TotalSeconds, 3)
    tally_status = $statusNode.InnerText
}
$manifestJson = $manifest | ConvertTo-Json
[IO.File]::WriteAllText(
    $manifestPath,
    $manifestJson + [Environment]::NewLine,
    (New-Object -TypeName System.Text.UTF8Encoding -ArgumentList $false)
)

Write-Host "Validated response saved privately: $responsePath"
Write-Host "Metadata manifest saved privately: $manifestPath"
Write-Host "Response size: $($manifest.response_size_bytes) bytes; duration: $($manifest.duration_seconds)s"
