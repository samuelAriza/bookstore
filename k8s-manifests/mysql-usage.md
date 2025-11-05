Despliegue de MySQL en el clúster (uso del manifiesto `mysql-statefulset.yaml`)

Resumen rápido
--------------
Puedes usar el manifiesto `k8s-manifests/mysql-statefulset.yaml` para probar la solución completa dentro del clúster Kubernetes si no quieres usar RDS.

Pasos:

1) Crear el namespace `bookstore` (si no lo creaste aún):

   kubectl apply -f k8s-manifests/namespace-bookstore.yaml

2) Aplicar el StatefulSet de MySQL (creará Secret `mysql-secret`, Service `mysql` y el StatefulSet con PVC):

   kubectl apply -f k8s-manifests/mysql-statefulset.yaml

3) Esperar a que el Pod de MySQL esté listo:

   kubectl -n bookstore get pods -l app=mysql

4) Crear/ajustar el Secret `bookstore-secret` usado por los microservicios para apuntar al servicio `mysql`:

   kubectl create secret generic bookstore-secret \
     --from-literal=DB_HOST=mysql \
     --from-literal=DB_USER=bookstore_user \
     --from-literal=DB_PASSWORD=bookstore_pass \
     --from-literal=DB_NAME=bookstore \
     --from-literal=SECRET_KEY=replace_this_secret_key \
     -n bookstore

   (Si ya tienes `bookstore-secret.yaml`, edita DB_HOST y aplícalo.)

5) Aplicar los deployments de los microservicios:

   kubectl apply -f k8s-manifests/auth-deployment.yaml
   kubectl apply -f k8s-manifests/catalog-deployment.yaml
   kubectl apply -f k8s-manifests/purchase-deployment.yaml

6) Opcional: aplicar Ingress (requiere Ingress Controller y DNS configurado):

   kubectl apply -f k8s-manifests/bookstore-ingress-basic.yaml

Notas:
- El StatefulSet tiene un PVC template con 5Gi. Asegúrate de que tu cluster tenga una StorageClass por defecto o ajusta `storageClassName` en el manifiesto.
- El manifiesto es para pruebas/entorno de laboratorio; para producción usa RDS o un cluster de MySQL con HA.
