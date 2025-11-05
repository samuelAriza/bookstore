# Guía de Testing y Verificación - BookStore Microservicios

## Pruebas Locales (Docker Compose)

### 1. Verificación de Salud del Sistema

```bash
# Levantar servicios
docker-compose -f docker-compose.micro.yml up --build

# En otra terminal, verificar health checks
for service in 5001 5002 5003; do
  echo "=== Checking port $service ==="
  curl -s http://localhost:$service/health | jq
done

# Resultado esperado:
# {"status":"ok","service":"auth"}
# {"status":"ok","service":"catalog"}
# {"status":"ok","service":"purchase"}
```

### 2. Test de Flujo Completo

#### Paso 1: Registrar usuarios

```bash
# Usuario vendedor (seller)
curl -X POST http://localhost:5001/register \
  -H "Content-Type: application/json" \
  -d '{
    "username": "juan",
    "password": "password123",
    "role": "seller"
  }'
# Respuesta: {"message":"user created","user_id":1}

# Usuario comprador (buyer)
curl -X POST http://localhost:5001/register \
  -H "Content-Type: application/json" \
  -d '{
    "username": "maria",
    "password": "password456",
    "role": "buyer"
  }'
# Respuesta: {"message":"user created","user_id":2}
```

#### Paso 2: Login y obtener tokens

```bash
# Login como vendedor
JUAN_TOKEN=$(curl -s -X POST http://localhost:5001/login \
  -H "Content-Type: application/json" \
  -d '{"username":"juan","password":"password123"}' | jq -r .token)

echo "Juan Token: $JUAN_TOKEN"

# Login como comprador
MARIA_TOKEN=$(curl -s -X POST http://localhost:5001/login \
  -H "Content-Type: application/json" \
  -d '{"username":"maria","password":"password456"}' | jq -r .token)

echo "Maria Token: $MARIA_TOKEN"
```

#### Paso 3: Crear libros (como vendedor)

```bash
# Crear libro 1
curl -X POST http://localhost:5003/books \
  -H "Authorization: Bearer $JUAN_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "title": "El Quijote",
    "author": "Cervantes",
    "price": 15.50,
    "quantity": 5,
    "description": "Novela clásica de aventuras"
  }'
# Respuesta: {"id":1,"message":"book created"}

# Crear libro 2
curl -X POST http://localhost:5003/books \
  -H "Authorization: Bearer $JUAN_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "title": "Cien Años de Soledad",
    "author": "García Márquez",
    "price": 12.00,
    "quantity": 3,
    "description": "Realismo mágico latinoamericano"
  }'
# Respuesta: {"id":2,"message":"book created"}
```

#### Paso 4: Listar libros desde catálogo

```bash
# Desde Catalog Service
curl -s http://localhost:5002/books | jq

# Desde Purchase Service
curl -s http://localhost:5003/books | jq

# Con paginación
curl -s "http://localhost:5002/books?page=1&per_page=10" | jq
```

#### Paso 5: Comprar libros (como comprador)

```bash
# María compra "El Quijote"
curl -X POST http://localhost:5003/purchase \
  -H "Authorization: Bearer $MARIA_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "book_id": 1,
    "quantity": 2
  }'
# Respuesta: {"message":"purchase successful","purchase_id":1,"total_amount":31.0}

# Verificar stock actualizado
curl -s "http://localhost:5003/books?page=1&per_page=10" | jq '.books[0].quantity'
# Debe ser 3 (5 - 2 = 3)
```

#### Paso 6: Ver detalles de compra

```bash
# María ve su compra
curl -s -X GET http://localhost:5003/purchases/1 \
  -H "Authorization: Bearer $MARIA_TOKEN" | jq
```

#### Paso 7: Actualizar libro (solo vendedor)

```bash
# Juan actualiza su libro
curl -X PUT http://localhost:5003/books/1 \
  -H "Authorization: Bearer $JUAN_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "price": 18.00,
    "quantity": 10
  }'
# Respuesta: {"message":"updated"}
```

#### Paso 8: Intentar operaciones no autorizadas

```bash
# María intenta borrar el libro de Juan (debe fallar)
curl -X DELETE http://localhost:5003/books/1 \
  -H "Authorization: Bearer $MARIA_TOKEN"
# Respuesta: {"error":"unauthorized"} (status 403)

# Sin token (debe fallar)
curl -X DELETE http://localhost:5003/books/1
# Respuesta: {"error":"Authorization required"} (status 401)
```

### 3. Tests de Errores y Edge Cases

```bash
# Registrar usuario con credentials débiles
curl -X POST http://localhost:5001/register \
  -H "Content-Type: application/json" \
  -d '{"username":"ab","password":"pass"}'
# Esperado: error con requerimientos mínimos

# Registrar usuario duplicado
curl -X POST http://localhost:5001/register \
  -H "Content-Type: application/json" \
  -d '{"username":"juan","password":"pass123"}'
# Esperado: {"error":"user already exists"}

# Login con credenciales incorrectas
curl -X POST http://localhost:5001/login \
  -H "Content-Type: application/json" \
  -d '{"username":"juan","password":"wrongpass"}'
# Esperado: {"error":"invalid credentials"} (status 401)

# Comprar más cantidad que disponible
curl -X POST http://localhost:5003/purchase \
  -H "Authorization: Bearer $MARIA_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"book_id":1,"quantity":100}'
# Esperado: {"error":"insufficient stock, available: X"}

# Crear libro sin título
curl -X POST http://localhost:5003/books \
  -H "Authorization: Bearer $JUAN_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"author":"Test"}'
# Esperado: {"error":"title required"}
```

### 4. Tests de Performance (Load Testing)

```bash
# Instalar apache2-utils si no lo tienes
sudo apt-get install apache2-utils

# Test de lista de libros (100 requests, 10 concurrentes)
ab -n 100 -c 10 http://localhost:5002/books

# Test de login (simulación de múltiples usuarios)
ab -n 50 -c 5 -p login-data.json -T application/json http://localhost:5001/login
```

### 5. Tests con Docker Compose

```bash
# Ver logs en tiempo real
docker-compose -f docker-compose.micro.yml logs -f

# Logs de servicio específico
docker-compose -f docker-compose.micro.yml logs -f auth

# Ejecutar comando en contenedor
docker-compose -f docker-compose.micro.yml exec auth bash

# Verificar estado
docker-compose -f docker-compose.micro.yml ps
```

## Pruebas en Kubernetes

### 1. Verificación de Despliegue

```bash
# Verificar namespace
kubectl get namespaces | grep bookstore

# Verificar pods
kubectl get pods -n bookstore
# Esperado: todos los pods en Running

# Verificar servicios
kubectl get svc -n bookstore

# Verificar ingress
kubectl get ingress -n bookstore

# Verificar secrets
kubectl get secrets -n bookstore
```

### 2. Tests de Connectividad

```bash
# Port-forward para acceso local
kubectl port-forward -n bookstore svc/auth-service 5001:80 &
kubectl port-forward -n bookstore svc/catalog-service 5002:80 &
kubectl port-forward -n bookstore svc/purchase-service 5003:80 &

# Ahora puedes usar los mismos tests que en Docker Compose
curl http://localhost:5001/health
curl http://localhost:5002/books
curl http://localhost:5003/health
```

### 3. Tests de Logs

```bash
# Ver logs de deployment
kubectl logs -f deployment/auth-deployment -n bookstore

# Ver logs de pod específico
kubectl logs <pod-name> -n bookstore

# Ver logs con timestamps
kubectl logs <pod-name> -n bookstore --timestamps=true

# Ver últimas 100 líneas
kubectl logs <pod-name> -n bookstore --tail=100
```

### 4. Tests de Health Checks

```bash
# Ejecutar health check dentro del pod
kubectl exec -it <pod-name> -n bookstore -- \
  wget -O - http://localhost:5001/health

# Verif icar readiness
kubectl describe pod <pod-name> -n bookstore | grep Readiness

# Verificar liveness
kubectl describe pod <pod-name> -n bookstore | grep Liveness
```

### 5. Tests de Escalado

```bash
# Escalar deployment
kubectl scale deployment/purchase-deployment \
  --replicas=5 -n bookstore

# Verificar scaling
kubectl get pods -n bookstore | grep purchase

# Monitorear evento de scaling
kubectl get events -n bookstore --sort-by='.lastTimestamp'
```

### 6. Tests de Actualización (Rolling Update)

```bash
# Actualizar imagen de un deployment
kubectl set image deployment/auth-deployment \
  auth=YOUR_REGISTRY/bookstore-auth:v2 -n bookstore

# Monitorear rollout
kubectl rollout status deployment/auth-deployment -n bookstore

# Ver historial de rollout
kubectl rollout history deployment/auth-deployment -n bookstore

# Revertir a versión anterior
kubectl rollout undo deployment/auth-deployment -n bookstore
```

### 7. Tests de Recursos

```bash
# Ver uso de recursos de pods
kubectl top pods -n bookstore

# Ver uso de recursos de nodos
kubectl top nodes

# Describir pod para ver requests/limits
kubectl describe pod <pod-name> -n bookstore

# Monitorear recursos en tiempo real
watch 'kubectl top pods -n bookstore'
```

## Checklist de Testing

- [ ] Health checks responden correctamente
- [ ] Registro de usuarios funciona (buyer y seller)
- [ ] Login genera tokens válidos
- [ ] Creación de libros solo para sellers
- [ ] Listado de libros desde ambos servicios
- [ ] Compra reduce stock correctamente
- [ ] Autorización y validación de permisos
- [ ] Manejo de errores de entrada
- [ ] Performance aceptable (< 500ms respuesta)
- [ ] Pods en Kubernetes están en Running
- [ ] Health probes funcionan
- [ ] Logs se generan correctamente
- [ ] Escalado automático funciona
- [ ] Ingress resuelve dominio correctamente
- [ ] TLS funciona (en Kubernetes)

## Resultados Esperados

| Test | Esperado | Actual | Estado |
|------|----------|--------|--------|
| Auth Health | 200 OK | | ✓ |
| Catalog Health | 200 OK | | ✓ |
| Purchase Health | 200 OK | | ✓ |
| Register User | 201 Created | | ✓ |
| Login | 200 + Token | | ✓ |
| Create Book | 201 Created | | ✓ |
| List Books | 200 + Array | | ✓ |
| Purchase | 201 + Order ID | | ✓ |
| Unauthorized | 403 Forbidden | | ✓ |
| Invalid Input | 400 Bad Request | | ✓ |
| Kubernetes Deploy | All Running | | ✓ |

## Scripts de Testing Automático

```bash
#!/bin/bash
# test-bookstore.sh - Script de prueba automatizado

set -e

# Variables
BASE_URL="http://localhost"
AUTH_PORT="5001"
CATALOG_PORT="5002"
PURCHASE_PORT="5003"

echo "========== Testing BookStore Microservices =========="

# 1. Health checks
echo "1. Testing health checks..."
curl -s http://$BASE_URL:$AUTH_PORT/health | jq .
curl -s http://$BASE_URL:$CATALOG_PORT/health | jq .
curl -s http://$BASE_URL:$PURCHASE_PORT/health | jq .

# 2. Register users
echo "2. Registering users..."
curl -s -X POST http://$BASE_URL:$AUTH_PORT/register \
  -H "Content-Type: application/json" \
  -d '{"username":"testuser","password":"test123","role":"seller"}' | jq .

# 3. Login
echo "3. Testing login..."
TOKEN=$(curl -s -X POST http://$BASE_URL:$AUTH_PORT/login \
  -H "Content-Type: application/json" \
  -d '{"username":"testuser","password":"test123"}' | jq -r .token)
echo "Token: $TOKEN"

# 4. Create book
echo "4. Creating book..."
curl -s -X POST http://$BASE_URL:$PURCHASE_PORT/books \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"title":"Test Book","author":"Test Author","price":10.00,"quantity":5}' | jq .

# 5. List books
echo "5. Listing books..."
curl -s http://$BASE_URL:$CATALOG_PORT/books | jq .

echo "========== Testing Complete =========="
```

Guarda como `test-bookstore.sh` y ejecuta:

```bash
chmod +x test-bookstore.sh
./test-bookstore.sh
```

## Monitoreo Continuo

```bash
# Terminal 1: Ver logs
docker-compose -f docker-compose.micro.yml logs -f

# Terminal 2: Ejecutar tests
watch -n 5 'curl -s http://localhost:5001/health; curl -s http://localhost:5002/health'

# Terminal 3: Estadísticas
watch -n 2 'docker stats'
```
