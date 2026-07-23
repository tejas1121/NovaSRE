## NovaSRE — Kubernetes Manifests

### Structure
- base/: Contains Kubernetes manifests for each microservice (Deployment, Service, ConfigMap). Each service folder is ready to be applied via GitOps (ArgoCD).
- monitoring/: Helm values for Prometheus, Grafana, and Loki to deploy monitoring stack configured for the NovaSRE services.
- argocd/: ArgoCD Application manifests (one per service) plus an App-of-Apps to deploy the three services automatically.

### Deploy Step by Step
Step 1 — Install ArgoCD:
  kubectl create namespace argocd
  kubectl apply -n argocd -f https://raw.githubusercontent.com/argoproj/argo-cd/stable/manifests/install.yaml
  kubectl wait --for=condition=available --timeout=300s deployment/argocd-server -n argocd

Step 2 — Get ArgoCD admin password:
  kubectl -n argocd get secret argocd-initial-admin-secret -o jsonpath="{.data.password}" | base64 -d

Step 3 — Apply App-of-Apps (this deploys all 3 services automatically):
  kubectl apply -f k8s/argocd/app-of-apps.yaml

Step 4 — Verify all pods running:
  kubectl get pods -n default

Step 5 — Install Prometheus + Grafana:
  helm repo add prometheus-community https://prometheus-community.github.io/helm-charts
  helm repo update
  helm install kube-prometheus-stack prometheus-community/kube-prometheus-stack \
    --namespace monitoring \
    --create-namespace \
    --values k8s/monitoring/prometheus-values.yaml

Step 6 — Install Loki:
  helm repo add grafana https://grafana.github.io/helm-charts
  helm install loki-stack grafana/loki-stack \
    --namespace monitoring \
    --values k8s/monitoring/loki-values.yaml

Step 7 — Get Grafana URL:
  kubectl get svc -n monitoring kube-prometheus-stack-grafana
  (open the EXTERNAL-IP in browser, login: admin / novasre2026)

### Verify Everything Works
  kubectl get pods -n default          # 3 services running
  kubectl get pods -n argocd           # ArgoCD running
  kubectl get pods -n monitoring       # Prometheus + Grafana + Loki running
  kubectl get svc -n monitoring        # Get Grafana external IP

### Replace AWS Account ID
Before applying: replace <AWS_ACCOUNT_ID> in all deployment.yaml files:
  sed -i 's/<AWS_ACCOUNT_ID>/YOUR_ACTUAL_ACCOUNT_ID/g' k8s/base/*/deployment.yaml
