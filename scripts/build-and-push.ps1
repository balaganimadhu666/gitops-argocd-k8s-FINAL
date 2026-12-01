<#
.SYNOPSIS
    Builds the gitops-dashboard image and, with -Push, uploads it to Docker Hub.

.DESCRIPTION
    Works from any folder; it always builds from the repository root.
    The image is tagged  <DockerHubUser>/gitops-dashboard:<Version>.
    The Git commit and today's date are stored in the image, so the dashboard shows them.
    Commit your changes first, so the commit hash matches the code in the image.

.EXAMPLE
    .\scripts\build-and-push.ps1 -DockerHubUser yourname -Version 1.0.0
    .\scripts\build-and-push.ps1 -DockerHubUser yourname -Version 1.0.0 -Push
#>
[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)]
    [string] $DockerHubUser,

    [Parameter(Mandatory = $true)]
    [ValidatePattern('^\d+\.\d+\.\d+$')]
    [string] $Version,

    [switch] $Push
)

$repoRoot = Split-Path -Parent $PSScriptRoot
Set-Location $repoRoot

$image = "$DockerHubUser/gitops-dashboard"
$tag = "${image}:${Version}"

# Short commit hash of HEAD. Falls back to "unknown" outside a Git repository.
$commit = git rev-parse --short HEAD 2>$null
if ($LASTEXITCODE -ne 0 -or [string]::IsNullOrWhiteSpace($commit)) {
    $commit = 'unknown'
}
$buildDate = (Get-Date).ToUniversalTime().ToString('yyyy-MM-dd')

Write-Host "Building $tag (commit $commit, built $buildDate)"
docker build `
    --build-arg "APP_VERSION=$Version" `
    --build-arg "BUILD_COMMIT=$commit" `
    --build-arg "BUILD_DATE=$buildDate" `
    --tag $tag `
    .
if ($LASTEXITCODE -ne 0) {
    Write-Error "docker build failed. Check that Docker Desktop is running."
    exit 1
}

Write-Host ""
docker image ls $image

if ($Push) {
    Write-Host ""
    Write-Host "Pushing $tag to Docker Hub"
    docker push $tag
    if ($LASTEXITCODE -ne 0) {
        Write-Error "docker push failed. Run 'docker login' first, then try again."
        exit 1
    }
    Write-Host "Pushed. Tags are listed at https://hub.docker.com/r/$DockerHubUser/gitops-dashboard/tags"
}
else {
    Write-Host ""
    Write-Host "Built locally only. Add -Push to upload it to Docker Hub."
}
