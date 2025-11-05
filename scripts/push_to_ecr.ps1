param(
  [string]$AwsAccountId,
  [string]$Region = 'us-east-1',
  [string]$RepoPrefix = 'bookstore',
  [string]$Tag = 'latest'
)

if (-not $AwsAccountId) { Write-Error "Provide AWS Account ID as -AwsAccountId"; exit 1 }

# Ensure AWS CLI is configured (aws configure)
$services = @(
  @{ name = 'auth'; path = 'services/auth_service'; repo = "$RepoPrefix-auth" },
  @{ name = 'catalog'; path = 'services/catalog_service'; repo = "$RepoPrefix-catalog" },
  @{ name = 'purchase'; path = 'services/purchase_service'; repo = "$RepoPrefix-purchase" }
)

$registry = "$AwsAccountId.dkr.ecr.$Region.amazonaws.com"
Write-Host "Logging into ECR $registry"
aws ecr get-login-password --region $Region | docker login --username AWS --password-stdin $registry
if ($LASTEXITCODE -ne 0) { Write-Error "ECR login failed"; exit 1 }

foreach ($s in $services) {
  $repoName = $s.repo
  # create repo if not exists (no error if exists)
  aws ecr describe-repositories --repository-names $repoName --region $Region 2>$null
  if ($LASTEXITCODE -ne 0) {
    Write-Host "Creating ECR repo $repoName"
    aws ecr create-repository --repository-name $repoName --region $Region | Out-Null
  }

  $imageLocal = "$($s.name):$Tag"
  $imageEcr = "$registry/$repoName:$Tag"

  Write-Host "Building $($s.name) -> $imageEcr"
  docker build -t $imageEcr -f (Join-Path $PSScriptRoot "..\$($s.path)\Dockerfile") (Join-Path $PSScriptRoot "..\$($s.path)")
  if ($LASTEXITCODE -ne 0) { Write-Error "Build failed for $($s.name)"; exit 1 }
  Write-Host "Pushing $imageEcr"
  docker push $imageEcr
  if ($LASTEXITCODE -ne 0) { Write-Error "Push failed for $($s.name)"; exit 1 }
}

Write-Host "All images built and pushed to ECR: $registry"