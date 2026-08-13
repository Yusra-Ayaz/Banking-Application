# Northstar Wallet

Northstar Wallet is a FastAPI and PostgreSQL digital-wallet application with a Vite frontend. It supports authenticated account access, transfers, transaction history, profile updates, and in-app notifications.

## Setup

1. Create and activate a virtual environment, then install backend dependencies:

   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   pip install -r requirements.txt
   ```

2. Install frontend dependencies:

   ```bash
   cd frontend
   npm install
   cd ..
   ```

3. Copy the environment template. Keep `.env` private; it is gitignored.

   ```bash
   cp .env.example .env
   ```

   Configure these values in `.env`:

   - `DATABASE_URL`: PostgreSQL SQLAlchemy URL.
   - `JWT_SECRET`: a unique, high-entropy secret. It is mandatory when `APP_ENV=production`.
   - `APP_ENV`: `development` locally or `production` for production.
   - `DEBUG`: keep `false` in production.
   - `JWT_EXPIRE_MINUTES`: bearer-token lifetime in minutes.

4. Start PostgreSQL, then run the backend from the repository root:

   ```bash
   .venv/bin/uvicorn src.app.main:app --host 127.0.0.1 --port 8000
   ```

5. In another terminal, run the frontend:

   ```bash
   cd frontend
   npm run dev -- --host 127.0.0.1
   ```

The frontend is available at `http://127.0.0.1:5173`, the API at `http://127.0.0.1:8000`, and Swagger at `http://127.0.0.1:8000/docs`.

## Testing and checks

Run the backend suite against a configured PostgreSQL database:

```bash
pytest -q
python -m compileall -q src tests
```

Build the frontend production bundle:

```bash
cd frontend
npm run build
```

## Production notes

- Use a managed PostgreSQL instance and a unique `JWT_SECRET` supplied only through the deployment environment.
- Set `APP_ENV=production` and `DEBUG=false`; startup rejects production configuration without a JWT secret or with debug enabled.
- The API does not enable cross-origin access by default. Serve the built frontend from the same trusted origin or configure an explicit allowlist at the deployment edge.
- The development demo wallet is never seeded in production.
- Build the deployable frontend with `npm run build`; the output is `frontend/dist`.

### Railway and Vercel

Railway uses `railway.toml` to start the API. Add a Railway PostgreSQL service and set the API service's `DATABASE_URL` to its `DATABASE_URL` reference. Set `APP_ENV=production`, `DEBUG=false`, a unique `JWT_SECRET`, `JWT_EXPIRE_MINUTES=60`, and `CORS_ORIGINS=https://banking-application-psi.vercel.app`. The API creates its required tables safely at startup and preserves existing rows.

In Vercel, set `VITE_API_BASE_URL` to the public Railway API URL (without a trailing `/api`) and deploy with `frontend` as the project root.
