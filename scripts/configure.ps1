<#
.SYNOPSIS
    Puts your Docker Hub and GitHub user names into the project files.

.DESCRIPTION
    Three files contain a user name and must be set before the first build:
      k8s/deployment.yaml       the image that Kubernetes pulls from Docker Hub
      argocd/application.yaml   the GitHub repository that Argo CD watches
      Dockerfile                the image label that points back to your repository
    Run this once after unzipping, before your first commit. It is safe to run
    again if you typed a name wrong. It changes only the user name in those lines.

.EXAMPLE
    .\scripts\configure.ps1 -DockerHubUser yourname -GitHubUser yourname
#>
[CmdletBinding()]
param(
    # Docker IDs are 4 to 30 letters and digits. Docker stores them in lowercase,
    # and image names must be lowercase, so only lowercase is accepted here.
    # (-cmatch is case sensitive. ValidatePattern would accept capital letters.)
    [Parameter(Mandatory = $true)]
    [ValidateScript({
        if ($_ -cmatch '^[a-z0-9]{4,30}$') { $true }
        else { throw 'Docker Hub user names are 4 to 30 letters and digits. Docker stores them in lowercase, so type yours in lowercase.' }
    })]
    [string] $DockerHubUser,

    # GitHub names: letters, digits and single hyphens; no hyphen at the start or end.
    [Parameter(Mandatory = $true)]
    [ValidateScript({
        if ($_ -match '^[A-Za-z0-9](?:[A-Za-z0-9]|-(?=[A-Za-z0-9])){0,38}$') { $true }
        else { throw 'GitHub user names use letters, digits and single hyphens (no hyphen at the start or end), up to 39 characters.' }
    })]
    [string] $GitHubUser
)

$ErrorActionPreference = 'Stop'
$repoRoot = Split-Path -Parent $PSScriptRoot

# Each rule: the file, a pattern that captures the text before and after the
# user name, and the new user name. Single quotes keep PowerShell from reading
# the ${1} and ${2} markers as variables.
$rules = @(
    @{ File = 'k8s/deployment.yaml'
       Pattern = '(image:\s*)[^/\s]+(/gitops-dashboard:)'
       Value = $DockerHubUser },
    @{ File = 'argocd/application.yaml'
       Pattern = '(repoURL:\s*https://github\.com/)[^/\s]+(/gitops-argocd-k8s\.git)'
       Value = $GitHubUser },
    @{ File = 'Dockerfile'
       Pattern = '(https://github\.com/)[^/\s"]+(/gitops-argocd-k8s")'
       Value = $GitHubUser }
)

$utf8NoBom = New-Object System.Text.UTF8Encoding($false)

foreach ($rule in $rules) {
    $path = Join-Path $repoRoot $rule.File
    if (-not (Test-Path -LiteralPath $path)) {
        throw "Cannot find $($rule.File). Run this script from the unzipped project folder."
    }
    $text = [System.IO.File]::ReadAllText($path)
    $found = [regex]::Matches($text, $rule.Pattern).Count
    if ($found -ne 1) {
        throw "Expected exactly one place to change in $($rule.File) but found $found. Edit the file by hand."
    }
    $replacement = '${1}' + $rule.Value + '${2}'
    $newText = [regex]::Replace($text, $rule.Pattern, $replacement)
    [System.IO.File]::WriteAllText($path, $newText, $utf8NoBom)
    Write-Host ("Updated {0,-26} -> {1}" -f $rule.File, $rule.Value)
}

Write-Host ""
Write-Host "Done. Docker Hub: $DockerHubUser   GitHub: $GitHubUser"
Write-Host "Next: commit these changes before you build the image."
