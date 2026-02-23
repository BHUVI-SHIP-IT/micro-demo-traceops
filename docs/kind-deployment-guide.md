# Quick Deployment to Kind Cluster

This guide provides step-by-step instructions to deploy Online Boutique to a kind (Kubernetes in Docker) cluster using pre-built images.

## Prerequisites

- [Docker](https://www.docker.com/products/docker-desktop) installed and running
- [kubectl](https://kubernetes.io/docs/tasks/tools/) installed
- [kind](https://kind.sigs.k8s.io/docs/user/quick-start/) installed
- At least 4 CPUs, 4GB RAM, and 30GB disk space available
- Git (to clone the repository)

## Step 1: Clone the Repository

```bash
git clone https://github.com/GoogleCloudPlatform/microservices-demo.git
cd microservices-demo/
```

## Step 2: Create a Kind Cluster

```bash
kind create cluster --name boutique
```

Verify the cluster is ready:

```bash
kubectl get nodes
```

You should see output similar to:

```
NAME                    STATUS   ROLES           AGE   VERSION
boutique-control-plane  Ready    control-plane   5s    v1.31.0
```

## Step 3: Deploy Online Boutique

Deploy using the pre-built public images from Google Cloud:

```bash
kubectl apply -f ./release/kubernetes-manifests.yaml
```

This command deploys all 12 microservices with pre-built Docker images. No local building required!

## Step 4: Wait for Pods to Start

Monitor the pod startup:

```bash
kubectl get pods -w
```

Wait until all pods show `Running` status. This typically takes 2-3 minutes. Example output:

```
NAME                                     READY   STATUS    RESTARTS   AGE
adservice-76bdd69666-ckc5j               1/1     Running   0          2m
cartservice-66d497c6b7-dp5jr             1/1     Running   0          2m
checkoutservice-666c784bd6-4jd22         1/1     Running   0          2m
currencyservice-5d5d496984-4jmd7         1/1     Running   0          2m
emailservice-667457d9d6-75jcq            1/1     Running   0          2m
frontend-6b8d69b9fb-wjqdg                1/1     Running   0          2m
loadgenerator-6b8d69b9fb-wjqdg           1/1     Running   0          2m
paymentservice-5d5d496984-4jmd7          1/1     Running   0          2m
productcatalogservice-76bdd69666-ckc5j   1/1     Running   0          2m
recommendationservice-66d497c6b7-dp5jr   1/1     Running   0          2m
shippingservice-666c784bd6-4jd22         1/1     Running   0          2m
```

Press `Ctrl+C` to stop watching when all are `Running`.

## Step 5: Access the Frontend

Port-forward the frontend service to your local machine:

```bash
kubectl port-forward deployment/frontend 8080:8080
```

You should see:

```
Forwarding from 127.0.0.1:8080 -> 8080
Forwarding from [::1]:8080 -> 8080
Handling connection for 8080
```

## Step 6: Open the Web Application

Open your web browser and navigate to:

```
http://localhost:8080
```

You should see the Online Boutique homepage with products to browse, add to cart, and checkout!

## Verify the Deployment

In a new terminal window, verify all services are running:

```bash
# Check all pods
kubectl get pods

# List all services
kubectl get svc

# Check deployments
kubectl get deployments
```

## Test the Application Flow

1. **Browse Products**: Click on items on the homepage
2. **Add to Cart**: Select a product and add it to your shopping cart
3. **View Cart**: Navigate to the cart to see your items
4. **Checkout**: Complete the checkout process
5. **Confirmation**: You'll receive an order confirmation

The LoadGenerator service automatically sends realistic traffic patterns in the background.

## Verify Service Communication

Test that services can communicate with each other:

```bash
# Get into a pod
kubectl exec -it deployment/frontend -- bash

# Test productcatalogservice
curl -v http://productcatalogservice:3550/

# Exit the pod
exit
```

## View Logs

Monitor logs from specific services:

```bash
# Frontend logs
kubectl logs -f deployment/frontend

# CartService logs
kubectl logs -f deployment/cartservice

# View all service logs (in separate terminals)
kubectl logs -f deployment/<SERVICE_NAME>
```

## Cleanup

When you're done testing, delete the kind cluster to free up resources:

```bash
kind delete cluster --name boutique
```

This removes all deployed services and the cluster itself.

## Restart the Application

If you need to restart without recreating the cluster:

```bash
# Delete deployed resources
kubectl delete -f ./release/kubernetes-manifests.yaml

# Redeploy
kubectl apply -f ./release/kubernetes-manifests.yaml
```

## Troubleshooting

### Pods stuck in Pending state
**Cause**: Not enough Docker memory  
**Solution**: Increase Docker memory allocation to at least 4GB, then recreate the cluster

### "No space left on device" error
**Cause**: Insufficient disk space  
**Solution**: Ensure you have at least 30GB free disk space

### Can't access localhost:8080
**Cause**: Port forwarding not working  
**Solution**: Check that the frontend pod is running and port-forward is active:
```bash
kubectl get pods -l app=frontend
kubectl port-forward deployment/frontend 8080:8080
```

### Images stuck in ImagePullBackOff
**Cause**: Pre-built images not available  
**Solution**: Ensure you're using the images from `./release/kubernetes-manifests.yaml`, which use public Google images

## Advanced: View Metrics and Health

Check service health status:

```bash
# Check all endpoints
kubectl get endpoints

# Describe a deployment for details
kubectl describe deployment frontend

# Check resource usage
kubectl top nodes
kubectl top pods
```

## Next Steps

- **Explore Kustomize**: Try optional components from `kustomize/components/`
- **Development**: Switch to `skaffold dev` for local code changes
- **Production-like**: Remove LoadGenerator with `kustomize/components/without-loadgenerator`

## Why This Method Works Best for Kind

- **No Registry**: Pre-built images are fetched from Google Cloud public repos
- **Fast**: Deployment takes 2-3 minutes without build time
- **Simple**: Single kubectl apply command
- **Cloud-Agnostic**: Works on any Kubernetes cluster, demonstrates the project's portability
- **Testing**: Perfect for demos, testing, and learning Kubernetes

---

For more information, see the [main README](../README.md) and [development guide](./development-guide.md).
