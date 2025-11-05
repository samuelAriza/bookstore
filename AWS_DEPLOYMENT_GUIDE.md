# Guía de Despliegue de BookStore en AWS

## Objetivos 1-4: Resumen de Despliegues en AWS

### Objetivo 1: Despliegue Monolítico en 2 VMs (20%)

**Arquitectura:**
- VM 1: Aplicación Flask + Nginx (Proxy Inverso)
- VM 2: MySQL (Base de datos)
- Dominio propio con certificado SSL
- Elastic IP para acceso público

**Servicios AWS:**
- EC2: 2 instancias t3.micro
- Route 53: Dominio DNS
- ACM: Certificado SSL/TLS
- Security Groups: Control de puertos

**Pasos:**

```bash
# 1. Crear instancias EC2
aws ec2 run-instances \
  --image-id ami-0c55b159cbfafe1f0 \
  --instance-type t3.micro \
  --key-name your-key \
  --security-groups bookstore-sg \
  --count 2

# 2. Asignar Elastic IP
aws ec2 allocate-address --domain vpc

# 3. Asociar dominio en Route 53
# En AWS Console: Route 53 > Create hosted zone

# 4. Instalar certificado SSL
# En AWS Console: ACM > Request certificate

# 5. Configurar Nginx en VM 1
ssh -i your-key.pem ec2-user@vm1-public-ip
sudo yum update
sudo yum install nginx
# Configurar /etc/nginx/nginx.conf con proxy_pass hacia Flask
sudo systemctl start nginx
sudo systemctl enable nginx

# 6. Configurar Flask en VM 1
git clone <repo>
pip install -r requirements.txt
gunicorn --workers 4 --bind 0.0.0.0:5000 app:app

# 7. Configurar MySQL en VM 2
ssh -i your-key.pem ec2-user@vm2-public-ip
sudo yum install mysql-server
sudo systemctl start mysqld
mysql < scripts/init-db.sql
```

### Objetivo 2: Escalamiento Monolítico en AWS (30%)

**Arquitectura:**
- Auto Scaling Group: 2-10 VMs (app layer)
- RDS MySQL: Base de datos administrada con multi-AZ
- EFS: Sistema de archivos compartido (NFS)
- ELB/ALB: Load balancer administrado
- CloudFront: CDN (opcional)

**Servicios AWS:**
- EC2 + Auto Scaling
- RDS: MySQL Multi-AZ
- EFS: Elastic File System
- ELB/ALB: Application Load Balancer
- CloudWatch: Monitoreo

**Pasos:**

```bash
# 1. Crear RDS MySQL
aws rds create-db-instance \
  --db-instance-identifier bookstore-db \
  --db-instance-class db.t3.micro \
  --engine mysql \
  --master-username bookstore_user \
  --master-user-password bookstore_pass \
  --allocated-storage 20 \
  --backup-retention-period 7 \
  --multi-az

# Esperar endpoint de RDS...
BOOKSTORE_DB_ENDPOINT="bookstore-db.xxxxx.rds.amazonaws.com"

# 2. Inicializar BD en RDS
mysql -h $BOOKSTORE_DB_ENDPOINT -u bookstore_user -p < scripts/init-db.sql

# 3. Crear EFS
aws efs create-file-system \
  --performance-mode generalPurpose \
  --throughput-mode bursting \
  --region us-east-1

# 4. Crear Launch Template para Auto Scaling
cat > launch-template.json << 'EOF'
{
  "ImageId": "ami-0c55b159cbfafe1f0",
  "InstanceType": "t3.micro",
  "KeyName": "your-key",
  "SecurityGroupIds": ["sg-xxxxx"],
  "UserData": "base64_encoded_startup_script",
  "BlockDeviceMappings": [...],
  "TagSpecifications": [...]
}
EOF

aws ec2 create-launch-template \
  --launch-template-name bookstore-template \
  --version-description "v1" \
  --launch-template-data file://launch-template.json

# 5. Crear Auto Scaling Group
aws autoscaling create-auto-scaling-group \
  --auto-scaling-group-name bookstore-asg \
  --launch-template LaunchTemplateName=bookstore-template \
  --min-size 2 \
  --max-size 10 \
  --desired-capacity 2 \
  --availability-zones us-east-1a us-east-1b \
  --load-balancer-names bookstore-alb

# 6. Crear Application Load Balancer
aws elbv2 create-load-balancer \
  --name bookstore-alb \
  --subnets subnet-xxxxx subnet-xxxxx \
  --security-groups sg-xxxxx \
  --scheme internet-facing \
  --type application

# 7. Crear Target Group
aws elbv2 create-target-group \
  --name bookstore-tg \
  --protocol HTTP \
  --port 5000 \
  --vpc-id vpc-xxxxx

# 8. Registrar ASG con Target Group
aws autoscaling attach-load-balancer-target-groups \
  --auto-scaling-group-name bookstore-asg \
  --target-group-arns arn:aws:elasticloadbalancing:...

# 9. Configurar scaling policies
aws autoscaling put-scaling-policy \
  --auto-scaling-group-name bookstore-asg \
  --policy-name scale-up \
  --policy-type TargetTrackingScaling \
  --target-tracking-configuration file://target-tracking.json
```

**Configuración de EC2 Instance (user-data):**

```bash
#!/bin/bash
set -e

# Actualizar sistema
sudo yum update -y
sudo yum install -y python3 python3-pip git

# Clonar repositorio
cd /home/ec2-user
git clone https://github.com/tu-repo/bookstore.git
cd bookstore

# Instalar dependencias
pip3 install -r requirements.txt

# Configurar variables de entorno
export DB_HOST="bookstore-db.xxxxx.rds.amazonaws.com"
export DB_USER="bookstore_user"
export DB_PASSWORD="bookstore_pass"
export DB_NAME="bookstore"
export FLASK_ENV="production"

# Montar EFS para archivos compartidos
sudo mkdir -p /mnt/efs
sudo mount -t efs -o tls fs-xxxxx:/ /mnt/efs

# Iniciar aplicación con gunicorn
gunicorn --workers 4 --bind 0.0.0.0:5000 app:app &

# Habilitar servicio (systemd)
sudo systemctl start bookstore
sudo systemctl enable bookstore
```

### Objetivo 3: Despliegue en Kubernetes (EKS) (20%)

**Arquitectura:**
- EKS Cluster: 3 nodos (multi-AZ)
- RDS MySQL o StatefulSet MySQL con replicación
- EFS: PersistentVolumes
- Ingress Controller (NGINX)
- cert-manager: TLS automático

**Servicios AWS:**
- EKS: Elastic Kubernetes Service
- EC2: Worker nodes
- RDS: Base de datos
- EFS: Almacenamiento
- VPC/Subnets: Networking

**Pasos:**

```bash
# 1. Crear cluster EKS
aws eks create-cluster \
  --name bookstore-cluster \
  --version 1.28 \
  --role-arn arn:aws:iam::YOUR_ACCOUNT_ID:role/eks-service-role \
  --resources-vpc-config subnetIds=subnet-xxxxx,subnet-xxxxx,subnet-xxxxx

# 2. Crear IAM role para worker nodes
aws iam create-role \
  --role-name eks-worker-role \
  --assume-role-policy-document file://trust-policy.json

# 3. Crear Node Group
aws eks create-nodegroup \
  --cluster-name bookstore-cluster \
  --nodegroup-name bookstore-nodes \
  --subnets subnet-xxxxx subnet-xxxxx \
  --node-role arn:aws:iam::YOUR_ACCOUNT_ID:role/eks-worker-role \
  --scaling-config minSize=3,maxSize=10,desiredSize=3 \
  --instance-types t3.medium

# 4. Configurar kubectl
aws eks update-kubeconfig \
  --region us-east-1 \
  --name bookstore-cluster

# 5. Instalar NGINX Ingress Controller
helm repo add ingress-nginx https://kubernetes.github.io/ingress-nginx
helm install nginx-ingress ingress-nginx/ingress-nginx \
  --namespace ingress-nginx --create-namespace

# 6. Instalar cert-manager
kubectl apply -f https://github.com/cert-manager/cert-manager/releases/download/v1.13.0/cert-manager.yaml

# 7. Configurar RDS (o MySQL en Kubernetes)
# Ver Objetivo 2 para RDS, o desplegar StatefulSet

# 8. Configurar EFS
aws efs create-file-system --region us-east-1
# Configurar mount targets en subnets de EKS

# 9. Instalar EFS CSI Driver
helm repo add aws-efs-csi-driver https://kubernetes-sigs.github.io/aws-efs-csi-driver/
helm install aws-efs-csi-driver aws-efs-csi-driver/aws-efs-csi-driver \
  --namespace kube-system

# 10. Crear StorageClass para EFS
kubectl apply -f - << 'EOF'
apiVersion: storage.k8s.io/v1
kind: StorageClass
metadata:
  name: efs-sc
provisioner: efs.csi.aws.com
EOF

# 11. Desplegar microservicios
kubectl apply -f k8s-manifests/

# 12. Verificar despliegue
kubectl get pods -n bookstore
kubectl get svc -n bookstore
kubectl get ingress -n bookstore
```

### Objetivo 4: Microservicios + Kubernetes (30%)

**Arquitectura:**
- EKS Cluster con 3 microservicios
- Auth Service, Catalog Service, Purchase Service
- RDS MySQL (BD compartida)
- EFS para almacenamiento compartido
- Ingress con TLS
- Patrón CQRS preparado (Catalog con replicación)

**Implementación:**

Ver `MICROSERVICES_README.md` para detalles completos.

```bash
# Resumen de despliegue
kubectl apply -f k8s-manifests/namespace-bookstore.yaml
kubectl apply -f k8s-manifests/bookstore-configmap.yaml
kubectl apply -f k8s-manifests/bookstore-secret.yaml
kubectl apply -f k8s-manifests/auth-deployment.yaml
kubectl apply -f k8s-manifests/catalog-deployment.yaml
kubectl apply -f k8s-manifests/purchase-deployment.yaml
kubectl apply -f k8s-manifests/bookstore-ingress-nginx.yaml
```

## Configuración de Dominio y SSL en AWS

### Route 53 (DNS)

```bash
# 1. Crear hosted zone
aws route53 create-hosted-zone \
  --name bookstore.example.com \
  --caller-reference $(date +%s)

# 2. Obtener nameservers
aws route53 get-hosted-zone --id Z1234567890ABC

# 3. Actualizar DNS registrar con nameservers de Route 53

# 4. Crear A record que apunte a ALB/Ingress
aws route53 change-resource-record-sets \
  --hosted-zone-id Z1234567890ABC \
  --change-batch '{
    "Changes": [{
      "Action": "CREATE",
      "ResourceRecordSet": {
        "Name": "bookstore.example.com",
        "Type": "A",
        "AliasTarget": {
          "HostedZoneId": "Z35SXDOTRQ7X7K",
          "DNSName": "bookstore-alb-1234567.us-east-1.elb.amazonaws.com",
          "EvaluateTargetHealth": true
        }
      }
    }]
  }'
```

### ACM (Certificado SSL)

```bash
# 1. Solicitar certificado
aws acm request-certificate \
  --domain-name bookstore.example.com \
  --subject-alternative-names www.bookstore.example.com \
  --validation-method DNS \
  --region us-east-1

# 2. Validar dominio (agregar DNS records en Route 53)

# 3. En Kubernetes con cert-manager (automático)
kubectl apply -f k8s-manifests/letsencrypt-issuer.yaml
# El certificado se crea automáticamente con Let's Encrypt
```

## Monitoreo y Logs en AWS

### CloudWatch

```bash
# Crear log group
aws logs create-log-group --log-group-name /aws/bookstore/app

# Ver logs en tiempo real
aws logs tail /aws/bookstore/app --follow

# Crear alarma de CPU
aws cloudwatch put-metric-alarm \
  --alarm-name bookstore-high-cpu \
  --alarm-description "Alert when CPU exceeds 80%" \
  --metric-name CPUUtilization \
  --namespace AWS/EC2 \
  --statistic Average \
  --period 300 \
  --threshold 80 \
  --comparison-operator GreaterThanThreshold \
  --dimensions Name=AutoScalingGroupName,Value=bookstore-asg
```

### X-Ray (Tracing distribuido)

```bash
# En requirements.txt agregar: aws-xray-sdk

# En app.py
from aws_xray_sdk.core import xray_recorder
xray_recorder.configure(service='BookStore')
app = xray_recorder.configure(app)
```

## Escalamiento Automático

### Auto Scaling Group (EC2)

```bash
# Política de escalado por CPU
aws autoscaling put-scaling-policy \
  --auto-scaling-group-name bookstore-asg \
  --policy-name scale-up-policy \
  --scaling-adjustment 2 \
  --adjustment-type ChangeInCapacity

aws cloudwatch put-metric-alarm \
  --alarm-name scale-up-alarm \
  --alarm-actions arn:aws:autoscaling:us-east-1:ACCOUNT:asg-action:asg-name/bookstore-asg:policyname/scale-up-policy \
  --metric-name CPUUtilization \
  --namespace AWS/EC2 \
  --statistic Average \
  --period 300 \
  --threshold 70 \
  --comparison-operator GreaterThanThreshold
```

### Kubernetes HPA

```bash
kubectl apply -f - << 'EOF'
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: bookstore-hpa
  namespace: bookstore
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: purchase-deployment
  minReplicas: 2
  maxReplicas: 10
  metrics:
  - type: Resource
    resource:
      name: cpu
      target:
        type: Utilization
        averageUtilization: 70
  - type: Resource
    resource:
      name: memory
      target:
        type: Utilization
        averageUtilization: 80
EOF
```

## Costos Estimados (Mensual)

| Servicio | Estimado |
|----------|----------|
| EC2 (t3.micro, 2 inst) | $20 |
| RDS MySQL (t3.micro) | $35 |
| ELB | $22 |
| EFS (5GB) | $2 |
| Data Transfer | $10 |
| **Total** | **~$89/mes** |

**Nota:** Los precios varían según región y uso actual.

## Checklist de Despliegue

- [ ] AWS Account con permisos suficientes
- [ ] VPC y Subnets configuradas
- [ ] Security Groups y Network ACLs
- [ ] IAM Roles para EC2 y EKS
- [ ] RDS MySQL creado e inicializado
- [ ] EFS creado (para Kubernetes)
- [ ] Dominio registrado en Route 53
- [ ] Certificado SSL en ACM
- [ ] Imágenes Docker subidas a ECR
- [ ] Manifests Kubernetes actualizados
- [ ] Load Balancer configurado
- [ ] CloudWatch alerts configuradas
- [ ] Backup strategy definida
- [ ] Plan de disaster recovery

## Referencias

- [AWS EKS Best Practices](https://aws.github.io/aws-eks-best-practices/)
- [AWS RDS Best Practices](https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/CHAP_BestPractices.html)
- [AWS ECS vs EKS](https://aws.amazon.com/blogs/containers/)
- [Kubernetes on AWS](https://aws.amazon.com/kubernetes/)
