Manifests para desplegar los microservicios de Bookstore en Kubernetes (namespace `bookstore`).

Pasos rápidos:

1) Construir las imágenes y subirlas a un registry (ECR / DockerHub):
   - auth -> YOUR_REGISTRY/bookstore-auth:latest
   - catalog -> YOUR_REGISTRY/bookstore-catalog:latest
   - purchase -> YOUR_REGISTRY/bookstore-purchase:latest

2) Ajustar `k8s-manifests/bookstore-secret.yaml` con tu endpoint DB (RDS) y SECRET_KEY, o crea el secret con kubectl:

   kubectl create secret generic bookstore-secret \
     --from-literal=DB_HOST=<rds-endpoint> \
     --from-literal=DB_USER=bookstore_user \
     --from-literal=DB_PASSWORD=bookstore_pass \
     --from-literal=DB_NAME=bookstore \
     --from-literal=SECRET_KEY=<secret_key> \
     -n bookstore

3) Aplicar manifests:
   kubectl apply -f k8s-manifests/namespace-bookstore.yaml
   kubectl apply -f k8s-manifests/bookstore-secret.yaml
   kubectl apply -f k8s-manifests/auth-deployment.yaml
   kubectl apply -f k8s-manifests/catalog-deployment.yaml
   kubectl apply -f k8s-manifests/purchase-deployment.yaml
   kubectl apply -f k8s-manifests/bookstore-ingress-basic.yaml

Notas y recomendaciones:
- Para la base de datos en producción usa RDS (MySQL) y pon su endpoint en DB_HOST. Para pruebas rápidas, puedes desplegar un StatefulSet MySQL, pero RDS es recomendado por el curso.
- Para almacenamiento de ficheros, usa EFS y monta mediante PersistentVolumes si los servicios lo requieren.
- Configura un Ingress Controller (NGINX) y cert-manager para TLS automático con Let's Encrypt.
