# AI Medical Assistant — Azure Cloud Deployment Guide

A repeatable guide for deploying the **FastAPI backend** and **Streamlit frontend** as two Azure Container Apps, using GitHub, Azure Container Registry (ACR), and Azure Cloud Shell.

> This is an educational medical-information demo, not a clinical service. This guide covers the deployment we implemented, not a production-grade health-data platform.

## 1. Prerequisites

- An Azure subscription with permission to create resources and assign the **AcrPull** role.
- A GitHub repository containing the project code.
- An OpenAI API key, stored securely outside Git.
- These project files:

| File | Purpose |
| --- | --- |
| `main.py` | FastAPI application, including `/health`, `/assess`, `/chat`, and conversation endpoints |
| `frontend.py` | Streamlit chat interface that calls the backend |
| `requirements.txt` | Python dependencies |
| `Dockerfile` | Backend container definition |
| `Dockerfile.frontend` | Frontend container definition |
| `.gitignore` | Excludes local secrets, virtual environments, and local databases |

The Dockerfiles must launch FastAPI on **port 8000** and Streamlit on **port 8501**, bound to `0.0.0.0` rather than `localhost`.

## 2. Push the project to GitHub

From the project directory in VS Code PowerShell:

```powershell
git status
git add .
git commit -m "Prepare medical assistant for Azure deployment"
git push origin main
```

If Git is not initialized yet, initialize it, add a remote, and create the initial commit first. Check `git status` and inspect staged files before committing. Never commit `.env`, API keys, tokens, or patient information.

**Repository used:** `https://github.com/omonmaxi/AI-Powered-Medical-Assistant.git` (private during deployment).

## 3. Create the Azure resource group and registry

Open **Azure Portal → Cloud Shell → Bash**, select your subscription, and run:

```bash
az account set --subscription "Azure-paid-subscription"

az group create \
  --name medical-ai-rg \
  --location eastus

az acr create \
  --resource-group medical-ai-rg \
  --name omonmaximedicalacr2026 \
  --sku Basic
```

ACR names are globally unique. Substitute another name if you are creating a separate registry. For the existing project, **reuse** the registry rather than creating another.

If needed, register the resource providers:

```bash
az provider register --namespace Microsoft.App
az provider register --namespace Microsoft.OperationalInsights
```

Wait until the required providers show `Registered` before attempting CLI-based environment creation.

## 4. Get the code into Azure Cloud Shell

```bash
git clone https://github.com/omonmaxi/AI-Powered-Medical-Assistant.git
cd AI-Powered-Medical-Assistant
ls -la
```

For an existing clone, update it instead:

```bash
cd ~/AI-Powered-Medical-Assistant
git pull origin main
git log -1 --oneline
```

Authenticate to GitHub when prompted, using a supported secure method for a private repository. Cloud Shell files may be ephemeral; the GitHub repository and Azure resources are the persistent sources of truth.

## 5. Build and store the two Docker images

Run these commands from the repository root in Cloud Shell. ACR builds the images remotely, so you do not need Docker Desktop running on your laptop.

**Backend:**

```bash
az acr build \
  --registry omonmaximedicalacr2026 \
  --image medical-assistant:v1 \
  --file Dockerfile \
  .
```

**Frontend:**

```bash
az acr build \
  --registry omonmaximedicalacr2026 \
  --image medical-streamlit:v1 \
  --file Dockerfile.frontend \
  .
```

Confirm the image tags exist:

```bash
az acr repository show-tags --name omonmaximedicalacr2026 --repository medical-assistant --output table
az acr repository show-tags --name omonmaximedicalacr2026 --repository medical-streamlit --output table
```

Use new tags (`v2`, `v3`, etc.) for subsequent releases instead of overwriting a previous release.

## 6. Create the Container Apps environment

In **Azure Portal**, search for **Container Apps** and start creating a Container App. In the Basics tab, select **Create new** next to the Container Apps environment field (or open the Container Apps Environments creation experience).

Configure:

| Setting | Value |
| --- | --- |
| Subscription | `Azure-paid-subscription` |
| Resource group | `medical-ai-rg` |
| Region | `East US` |
| Environment name | `medical-ai-env` |
| Zone redundancy | Disabled for this demo |
| Monitoring | Use the Log Analytics workspace created/selected during setup |

Complete environment creation as part of the backend app deployment. Reuse the same environment for the frontend.

## 7. Deploy the FastAPI backend Container App

In **Azure Portal → Container Apps → Create**, configure:

| Setting | Value |
| --- | --- |
| App name | `medical-ai-backend` |
| Resource group | `medical-ai-rg` |
| Environment | `medical-ai-env` |
| Image source | Azure Container Registry |
| Registry | `omonmaximedicalacr2026.azurecr.io` |
| Image | `medical-assistant` |
| Tag | `v1` (or your latest backend tag) |
| Registry authentication | Managed identity with **AcrPull** permission |
| Ingress | Enabled; accepting traffic from anywhere |
| Ingress type | HTTP |
| Target port | `8000` |

Choose a supported CPU/memory combination for the Consumption workload profile, then **Review + create → Create**.

Once deployed, open the app's **Overview** page to find its Application URL. For this project:

`https://medical-ai-backend.bluepebble-82a10588.eastus.azurecontainerapps.io`

Verify:

- `/health` returns `{"status":"ok"}`.
- `/docs` loads FastAPI Swagger UI.

## 8. Add the OpenAI API key to the backend

In **medical-ai-backend → Security → Secrets**:

1. Add a Container Apps secret named `openai-api-key` containing your OpenAI API key.
2. Open **Containers → Environment variables**.
3. Add `OPENAI_API_KEY`, select **Reference a secret**, and choose `openai-api-key`.
4. Save the container configuration as a new revision when prompted.

Do not put the key in GitHub, `frontend.py`, or a plaintext environment variable value displayed in screenshots.

## 9. Deploy the Streamlit frontend Container App

Create a **second Container App** in the **same environment**:

| Setting | Value |
| --- | --- |
| App name | `medical-ai-frontend` |
| Environment | `medical-ai-env` |
| Registry | `omonmaximedicalacr2026.azurecr.io` |
| Image | `medical-streamlit` |
| Tag | `v1` (or latest frontend tag) |
| Registry authentication | Managed identity with **AcrPull** permission |
| Ingress | Enabled; accepting traffic from anywhere |
| Ingress type | HTTP |
| Target port | `8501` |
| CPU / memory | `0.5` vCPU / `1.0 GiB` |

Under **Containers → Environment variables**, add:

| Name | Source | Value |
| --- | --- | --- |
| `API_URL` | Manual entry | `https://medical-ai-backend.bluepebble-82a10588.eastus.azurecontainerapps.io` |

Use the **backend base URL**, without `/docs` or `/chat` appended. The frontend should read this environment variable in Python:

```python
import os
API_URL = os.getenv("API_URL", "http://localhost:8000").rstrip("/")
```

Save the revision. For this project, the frontend URL is:

`https://medical-ai-frontend.bluepebble-82a10588.eastus.azurecontainerapps.io`

## 10. Verify the application end to end

1. Visit the backend `/docs` page. Confirm these routes appear: `GET /health`, `POST /assess`, `POST /chat`, `GET /conversations`, `GET /conversations/{conversation_id}/messages`, and `DELETE /conversations/{conversation_id}`.
2. Open the Streamlit frontend URL.
3. Click **New chat**, submit a sample symptom description, and confirm the assistant responds.
4. Send a follow-up in the **same chat** and confirm the response reflects earlier context.
5. Confirm that the chat appears in the sidebar and can be reopened or deleted.

For this deployment, the working versions demonstrated were **backend `medical-assistant:v2`** and **frontend `medical-streamlit:v3`**.

## 11. Deploy code updates later

Whenever you change the application:

**On your laptop:**

```powershell
git add .
git commit -m "Describe the update"
git push origin main
```

**In Azure Cloud Shell:**

```bash
cd ~/AI-Powered-Medical-Assistant
git pull origin main
```

Build **only the image(s) whose code or dependencies changed**, with a new tag:

```bash
# Backend, if changed
az acr build --registry omonmaximedicalacr2026 --image medical-assistant:v2 --file Dockerfile .

# Frontend, if changed
az acr build --registry omonmaximedicalacr2026 --image medical-streamlit:v3 --file Dockerfile.frontend .
```

In **Azure Portal → Container Apps → [app] → Containers → Properties**, select the new image tag and **Save as a new revision**. Verify the new revision is healthy and test the relevant URL. A successful ACR build alone does **not** update the running app.

## 12. Important next steps before real-world use

- **Durable conversation storage:** SQLite stored on a container's local filesystem can be lost on restart, rescheduling, scaling, or redeployment. Persistence across restarts has **not yet been verified**. Use a managed database or suitable persistent storage before relying on chat history.
- **Privacy and access control:** The demonstrated app is a prototype. Add authentication, authorization, data-retention rules, and appropriate safeguards before storing real health information.
- **Safety:** Add explicit emergency-symptom handling and evaluate medical responses systematically. Do not rely solely on a language model for urgent triage.
- **Operations:** Configure monitoring, cost alerts, and a CI/CD workflow if you want future deployments automated.

---

### Architecture at a glance

```text
User's browser
      |
      v
Streamlit UI — Azure Container App (port 8501)
      |  API_URL = backend HTTPS URL
      v
FastAPI API — Azure Container App (port 8000)
      |                  |
      v                  v
OpenAI API       SQLite conversation storage
                 (not yet durable across restarts)

GitHub -> Azure Cloud Shell -> ACR remote image builds
                                  |
                                  v
                         Container Apps revisions
```
