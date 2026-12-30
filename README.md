# Automated CI/CD Release & Cloud Monitor

A release task tracker and container/cost health monitor built with **Python (FastAPI)**, **HTML/CSS/JS**, **pytest**, **Docker**, **Trivy**, **GitHub Actions**, **Terraform**, and **AWS (ECR, ECS, IAM, CloudWatch)**.

## Features
- Track deployment releases across `dev`, `staging`, and `prod` environments.
- Record CPU, memory, and daily cloud spend with automatic `ok` / `warning` / `critical` threshold classification.
- Clean zero-build web dashboard served directly from FastAPI.
- GitHub Actions CI/CD pipeline: `pytest` → Docker build → **Trivy** vulnerability scan → conditional **AWS ECR** push via OIDC (no static AWS keys needed).
- Starter Terraform configuration (`infra/main.tf`) for ECR, ECS cluster, and CloudWatch log group.

## Quick Start
```bash
pip install -r requirements.txt
uvicorn app.main:app --reload
# Open http://localhost:8000
```

## Run Tests
```bash
pytest -v
```
