param(
  [string]$DockerUser,
  [string]$Tag = "latest"
)

if (-not $DockerUser) {
  Write-Error "Provide DockerHub username as -DockerUser <user>"
  exit 1
}

# Build and push images for the three services
$services = @(
  @{ name = 'auth'; path = 'services/auth_service'; image = "$DockerUser/bookstore-auth:$Tag" },
  @{ name = 'catalog'; path = 'services/catalog_service'; image = "$DockerUser/bookstore-catalog:$Tag" },
  @{ name = 'purchase'; path = 'services/purchase_service'; image = "$DockerUser/bookstore-purchase:$Tag" }
)

foreach ($s in $services) {
  Write-Host "Building $($s.name) -> $($s.image)"
  docker build -t $($s.image) -f (Join-Path $PSScriptRoot "..\$($s.path)\Dockerfile") (Join-Path $PSScriptRoot "..\$($s.path)")
  if ($LASTEXITCODE -ne 0) { Write-Error "Build failed for $($s.name)"; exit 1 }
  Write-Host "Pushing $($s.image)"
  docker push $($s.image)
  if ($LASTEXITCODE -ne 0) { Write-Error "Push failed for $($s.name)"; exit 1 }
}

Write-Host "All images built and pushed to DockerHub under user $DockerUser"