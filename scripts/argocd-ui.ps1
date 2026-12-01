<#
.SYNOPSIS
    Opens a local tunnel to the Argo CD web interface and prints the admin login.

.DESCRIPTION
    Leave this window open while you use the interface. Press Ctrl+C to stop it.
    The interface is then at https://localhost:8443. Your browser warns about the
    certificate because Argo CD creates its own; that is expected on a local setup.

.EXAMPLE
    .\scripts\argocd-ui.ps1
#>
[CmdletBinding()]
param(
    [int] $LocalPort = 8443
)

# Argo CD stores the first admin password in a Kubernetes Secret, base64 encoded.
# You delete that Secret after you change the password (see docs/06-argocd.md),
# so it may be missing. The tunnel below still works without it.
$encoded = kubectl -n argocd get secret argocd-initial-admin-secret -o "jsonpath={.data.password}" 2>$null
if ($LASTEXITCODE -eq 0 -and -not [string]::IsNullOrWhiteSpace($encoded)) {
    $password = [System.Text.Encoding]::UTF8.GetString([System.Convert]::FromBase64String($encoded))
}
else {
    $password = "(not shown: the first-login Secret is gone. Use the password you chose.)"
}

Write-Host ""
Write-Host "Argo CD is at   https://localhost:$LocalPort"
Write-Host "User name       admin"
Write-Host "Password        $password"
Write-Host ""
Write-Host "Keep this window open. Press Ctrl+C to stop the tunnel."
Write-Host ""

kubectl port-forward svc/argocd-server -n argocd "${LocalPort}:443"
