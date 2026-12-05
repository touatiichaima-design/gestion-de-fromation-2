#!/usr/bin/env bash
# Deploiement continu (GitOps) : installe Argo CD dans le cluster et declare l'application.
set -euo pipefail
cd "$(dirname "$0")/.."
VERSION=v3.6.4

kubectl create namespace argocd --dry-run=client -o yaml | kubectl apply -f -
kubectl apply -n argocd --server-side --force-conflicts \
  -f "https://raw.githubusercontent.com/argoproj/argo-cd/${VERSION}/manifests/install.yaml"

# Environnement local aux ressources limitees : on garde uniquement les composants utiles
# (pas de SSO Dex, pas de notifications, pas d'ApplicationSet)
kubectl -n argocd scale deploy argocd-dex-server argocd-notifications-controller \
  argocd-applicationset-controller --replicas=0
# Laisse le temps au premier clonage du depot sur une machine chargee (90 s par defaut)
kubectl -n argocd set env deploy/argocd-repo-server ARGOCD_EXEC_TIMEOUT=10m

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
