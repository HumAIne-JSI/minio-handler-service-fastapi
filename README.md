# minio-handler-service-fastapi

> Part of the **HumAIne Secure Data Collection and Management Framework** (exploitable result ER25, WP4 Task 4.1), developed by **UBITECH** in the [HumAIne](https://humaine-horizon.eu) project, funded by the European Union (Horizon Europe). This is the version delivered by UBITECH; GFT later adapted the deployment on the HumAIne Kubernetes cluster, so the running configuration may differ. Credentials are configured through environment variables; none are included.

## Overview

This repository implements the **MinIO Operations API**, a FastAPI back-end service that acts as an intermediary between the HumAIne platform and MinIO object storage. It is part of the HumAIne authentication and data-access stack.

Within HumAIne, MinIO is used as the main object storage solution for pilot data (e.g. JSON, CSV, YAML, PDF). Access is governed by an **Attribute-Based Access Control (ABAC)** architecture: eIDAS and Keycloak handle authentication and user/attribute management, and MinIO enforces bucket-level access via policies derived from Keycloak groups. MinIO does **not** support using Keycloak credentials directly for automated processes or scripts. This service bridges that gap: it accepts Keycloak credentials (username/password), obtains a Keycloak JWT for the dedicated MinIO client, uses that JWT to obtain short-lived **STS (Security Token Service)** credentials from MinIO, and exposes a REST API so that scripts and applications can perform MinIO operations in a policy-compliant way.

The API supports standard object operations (upload, download, list buckets/objects, delete) as well as metadata retrieval and update, metadata-based search/filtering, and presigned URL generation. The service is containerized with Docker and can be run standalone or as part of a broader deployment.

## Key Design Principles

- **Keycloak as identity provider**  
  All authentication is done via Keycloak. The service does not store user credentials; it forwards them to Keycloak and uses the returned JWT to obtain MinIO STS credentials.

- **Policy-compliant MinIO access**  
  STS credentials are scoped by the Keycloak JWT (and thus by the user’s groups/attributes). MinIO applies the same pilot-specific policies as for console access, so API usage respects ABAC.

- **Single entry point for programmatic access**  
  Scripts, workflows, and other back-end components use this API instead of talking to MinIO directly, ensuring consistent authentication and auditability.

- **Extended capabilities**  
  The API adds operations that the MinIO SDK does not expose directly (e.g. searching objects by metadata with different filter types: exact, contains, regex, range).

## Role in the HumAIne Authentication Backend

This service sits **downstream** of:

- **eIDAS** – Sovereign identity; users authenticate with eIDAS during registration.
- **Keycloak** – User base and group membership (one group per pilot); group attributes (e.g. `policy`) drive MinIO policies.
- **Authentication back-end** – Handles registration (eIDAS → Keycloak) and login (Keycloak JWT for the HumAIne front-end).

Users who already have a Keycloak account (created via the HumAIne registration flow) can use the **same** username and password with this MinIO Operations API. They call `POST /auth/auth` to get a JWT for the MinIO client; that token is then used as a Bearer token for all other endpoints. The service exchanges the JWT for MinIO STS credentials so that each request is authorized according to the user’s pilot membership and MinIO policies.

## Local Development

### Development environment

1. Create a virtual environment:
   ```bash
   python -m venv venv
   ```
2. Activate the virtual environment:
   - Windows: `venv\Scripts\activate`
   - Linux/macOS: `source venv/bin/activate`
3. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
4. Copy the example environment file and configure it in the **project root** (same folder as `docker-compose.yml`):
   ```bash
   cp .env.example .env
   ```
   Edit `.env` with your Keycloak and MinIO settings (realm URL, client id/secret, MinIO URL, STS URL). Do not commit `.env`; it is listed in `.gitignore`.

### Running the service

**Option A – Docker (recommended)**

```bash
docker-compose up --build
```

This starts the FastAPI app. API base: `http://localhost:8000`. Interactive docs: `http://localhost:8000/docs`.

**Option B – Local uvicorn**

From the project root, with `app` as the working directory for the app:

```bash
cd app
uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

Or from the project root with module path:

```bash
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

Ensure `.env` is in the project root so `config.py` can load it.

## Project Structure

```
minio-handler-service-fastapi/
├── app/
│   ├── main.py              # FastAPI app, CORS, route registration
│   ├── config.py            # Configuration from environment (.env at project root)
│   ├── routes/
│   │   ├── auth.py          # POST /auth/auth – Keycloak login, returns JWT
│   │   └── main_ops.py      # MinIO operations (upload, buckets, objects, metadata, download, delete, search, presigned)
│   └── services/
│       ├── keycloak.py      # Keycloak token endpoint client (JWT for MinIO client)
│       └── minio_client.py  # STS credential exchange and MinIO client creation
├── .env.example             # Template for KEYCLOAK_*, MINIO_*, STS_* variables
├── docker-compose.yml
├── Dockerfile
├── requirements.txt
└── README.md
```

## API Endpoints

All endpoints except `/auth/auth` require a valid JWT in the `Authorization` header as `Bearer <token>`. The token is obtained from `POST /auth/auth` using Keycloak username and password; it is then used to generate MinIO STS credentials for each request.

### Authentication

| Method | Path        | Description |
|--------|-------------|-------------|
| `POST` | `/auth/auth` | Authenticates with Keycloak (form: `username`, `password`). Returns a JWT for the MinIO client to use with all other endpoints. |

### MinIO Operations (prefix `/main_ops`)

| Method   | Path | Description |
|----------|------|-------------|
| `POST`   | `/main_ops/upload` | Upload a file. Form: `bucket_name`, `object_name`, `file`. |
| `GET`    | `/main_ops/buckets` | List all buckets accessible to the authenticated user. |
| `GET`    | `/main_ops/objects/{bucket_name}` | List objects in a bucket (name and size). |
| `GET`    | `/main_ops/metadata/{bucket_name}/{object_name}` | Get full metadata (system + custom) for an object. |
| `PATCH`  | `/main_ops/update_metadata/{bucket_name}/{object_name}` | Update custom metadata for an object. Body: JSON key-value pairs. |
| `GET`    | `/main_ops/download/{bucket_name}/{object_name}` | Download an object (streaming). |
| `DELETE` | `/main_ops/delete/{bucket_name}/{object_name}` | Delete an object. |
| `GET`    | `/main_ops/search/objects` | Search objects by prefix, name (`q`), and/or metadata. Query params: `bucket_name`, optional `prefix`, `q`, `metadata_key`, `metadata_value`, `filter_type` (exact, contains, regex, range), `limit`. |
| `GET`    | `/main_ops/presigned/{bucket_name}/{object_name}` | Generate a presigned URL. Optional query: `expires` (seconds, default 3600). |

Detailed request/response and error behaviour are available in the interactive docs at `/docs` and in the deliverable documentation (MinIO Operations API section).


## Contact

tgeorgoulakis@ubitech.eu
