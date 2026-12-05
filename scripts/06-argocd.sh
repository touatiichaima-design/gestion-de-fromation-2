#!/usr/bin/env bash
# Deploiement continu (GitOps) : installe Argo CD dans le cluster et declare l'application.
set -euo pipefail
cd "$(dirname "$0")/.."
VERSION=v3.6.4

kubectl create namespace argocd --dry-run=client -o yaml | kubectl apply -f -
kubectl apply -n argocd --server-side --force-conflicts \
  -f "https://raw.githubusercontent.com/argoproj/argo-cd/${VERSION}/manifests/install.yaml"

# Argo CD verifie le depot toutes les 60 s (180 s par defaut)
kubectl -n argocd patch configmap argocd-cm --type merge -p '{"data":{"timeout.reconciliation":"60s"}}'
kubectl -n argocd rollout restart statefulset/argocd-application-controller
kubectl -n argocd rollout status deploy/argocd-server --timeout=600s
kubectl -n argocd rollout status statefulset/argocd-application-controller --timeout=300s

# Interface web d'Argo CD sur le NodePort 30443
kubectl -n argocd patch svc argocd-server -p \
  '{"spec":{"type":"NodePort","ports":[{"name":"https","port":443,"targetPort":8080,"nodePort":30443}]}}'

kubectl apply -f argocd/application.yaml

echo "Interface Argo CD : https://$(minikube ip):30443  (utilisateur admin)"
echo -n "Mot de passe initial : "
kubectl -n argocd get secret argocd-initial-admin-secret -o jsonpath='{.data.password}' | base64 -d; echo
