# Kubernetes Manifests for Golden FastAPI Template
#
# This directory contains Kubernetes manifests for deploying the application.
# Manifests are organized as follows:
#
# - namespace.yaml    - Namespace definition
# - configmap.yaml    - Non-sensitive configuration
# - secret.yaml       - Sensitive configuration (template only)
# - deployment.yaml   - Application deployment
# - service.yaml      - Service definition
# - ingress.yaml      - Ingress configuration
# - hpa.yaml          - Horizontal Pod Autoscaler
# - pdb.yaml          - Pod Disruption Budget
# - networkpolicy.yaml - Network policies
# - servicemonitor.yaml - Prometheus ServiceMonitor
#
# ## Quick Start
#
# Apply all manifests:
# ```bash
# kubectl apply -k k8s/
# ```
#
# Or apply individually:
# ```bash
# kubectl apply -f k8s/namespace.yaml
# kubectl apply -f k8s/configmap.yaml
# kubectl apply -f k8s/deployment.yaml
# kubectl apply -f k8s/service.yaml
# ```
#
# ## Customization
#
# For environment-specific customization, use Kustomize overlays
# or Helm charts in production.
