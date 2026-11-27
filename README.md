# Z9Pay VTU Backend API

A Django REST Framework backend for wallet funding, VTU data purchases, catalog management, and transaction reconciliation.

The API uses phone-number-based JWT authentication, Paystack for wallet funding and dedicated virtual accounts, Z9Pay for data fulfillment and catalog synchronization, and Celery for background processing.

## Features

- JWT authentication with custom phone-number user accounts
- User registration and change/forgot/reset password flows
- 6-digit password reset OTPs sent by email, with one-minute resend rate limiting and ten-minute expiration
- Atomic wallet credits/debits and immutable wallet ledger entries
- Idempotent wallet and purchase transactions
- Paystack card/USSD funding initialization
- Paystack dedicated virtual account assignment and signed webhook processing
- Active network and data-plan catalog endpoints
- Z9Pay data purchases with success, failure, pending, and refund states
- Automatic refunds for confirmed failed purchases
- Celery eager mode for local development and Redis-backed workers for production
- OpenAPI 3 schema, Swagger UI, and ReDoc documentation

## Technology

| Component | Technology |
|---|---|
| Language | Python |
| Web framework | Django 6.1 |
| API framework | Django REST Framework 3.18 |
| Authentication | Django REST Framework SimpleJWT |
| API documentation | drf-spectacular |
| Database | SQLite by default; PostgreSQL via `DATABASE_URL` |
| Payments | Paystack |
| VTU provider | Z9Pay Developer API |
| Background tasks | Celery 5.6 and Redis |
| Static files | Whitenoise |

## Project Structure

```text
z9pay_vtu_backend/
├── catalog/
│   ├── models.py
│   ├── serializers.py
│   ├── views.py
│   ├── urls.py
│   ├── tasks.py
│   └── tests.py
├── config/
│   ├── settings.py
│   ├── urls.py
│   └── celery.py
├── transactions/
│   ├── models.py
│   ├── serializers.py
│   ├── views.py
│   ├── urls.py
│   ├── tasks.py
│   └── tests.py
├── users/
│   ├── models.py
│   ├── serializers.py
│   ├── views.py
│   ├── urls.py
│   └── tests.py
├── wallet/
│   ├── models.py
│   ├── serializers.py
│   ├── views.py
│   ├── urls.py
│   ├── services.py
│   ├── paystack.py
│   ├── signals.py
│   └── tests.py
├── z9pay_integration/
│   └── client.py
├── manage.py
├── build.sh
├── requirements.txt
└── .env.example
```

## Getting Started

### Prerequisites

- Python 3.12 or newer
- Redis for production/asynchronous Celery processing
- A Paystack test secret key for wallet features
- A Z9Pay API key unless Z9Pay mock mode is enabled

### Installation

```bash
git clone https://github.com/Deeja-ish/z9pay_vtu_application.git
cd z9pay_vtu_application
python -m venv venv
```

Activate the environment:

**Windows**

```powershell
.\venv\Scripts\Activate.ps1
```

**Linux/macOS**

```bash
source venv/bin/activate
```

Install dependencies:

```bash
python -m pip install -r requirements.txt
```

### Environment Variables

Create `.env` from the example file:

```bash
cp .env.example .env
```

| Variable | Required | Default | Description |
|---|---:|---|---|
| `SECRET_KEY` | Production | `unsafe_secret_key` | Django secret key |
| `DEBUG` | No | `True` | Enable Django debug mode |
| `ALLOWED_HOSTS` | No | `127.0.0.1,localhost` | Comma-separated allowed hosts |
| `RENDER_EXTERNAL_HOSTNAME` | No | - | Render hostname; automatically adds the HTTPS trusted origin |
| `DATABASE_URL` | No | SQLite | PostgreSQL or another Django-compatible database URL |
| `PAYSTACK_SECRET_KEY` | Yes | - | Paystack secret key used for API calls and webhook verification |
| `PAYSTACK_PREFERRED_BANK` | No | `test-bank` | Preferred bank used for dedicated virtual account assignment |
| `Z9PAY_BASE_URL` | No | Z9Pay developer endpoint | Z9Pay API base URL |
| `Z9PAY_API_KEY` | Yes | - | Z9Pay developer API key |
| `Z9PAY_MOCK_MODE` | No | `True` | Simulate Z9Pay success and failure responses |
| `CELERY_BROKER_URL` | No | `redis://localhost:6379/0` | Celery broker |
| `CELERY_RESULT_BACKEND` | No | `redis://localhost:6379/0` | Celery result backend |
| `CELERY_TASK_ALWAYS_EAGER` | No | `True` | Execute Celery tasks synchronously in the Django process |
| `EMAIL_BACKEND` | No | Console backend | Django email backend |
| `DEFAULT_FROM_EMAIL` | No | `noreply@z9payvtu.com` | Sender address for password reset OTP emails |

Example local `.env`:

```ini
SECRET_KEY=replace-with-a-long-random-secret
DEBUG=True
ALLOWED_HOSTS=127.0.0.1,localhost

PAYSTACK_SECRET_KEY=sk_test_your_key
PAYSTACK_PREFERRED_BANK=test-bank

Z9PAY_BASE_URL=https://backend.z9pay.com.ng/api/v1/developer
Z9PAY_API_KEY=your_z9pay_api_key
Z9PAY_MOCK_MODE=True

CELERY_BROKER_URL=redis://localhost:6379/0
CELERY_RESULT_BACKEND=redis://localhost:6379/0
CELERY_TASK_ALWAYS_EAGER=True

EMAIL_BACKEND=django.core.mail.backends.console.EmailBackend
DEFAULT_FROM_EMAIL=noreply@z9payvtu.com
```

### Database and Superuser

```bash
python manage.py migrate
python manage.py createsuperuser
```

The custom user model requires `phone_number`, `email`, `first_name`, `last_name`, and `password`.

### Run Locally

With eager Celery mode enabled:

```bash
python manage.py runserver
```

Application URLs:

- API: `http://127.0.0.1:8000/`
- Django admin: `http://127.0.0.1:8000/admin/`
- Swagger UI: `http://127.0.0.1:8000/api/docs/`
- ReDoc: `http://127.0.0.1:8000/api/redoc/`
- OpenAPI schema: `http://127.0.0.1:8000/api/schema/`

For a full asynchronous stack:

```bash
redis-server
python manage.py runserver
celery -A config worker --loglevel=info
```

Set `CELERY_TASK_ALWAYS_EAGER=False` before starting the worker.

## API Reference

All application endpoints are under `/api/v1/`. JWT bearer authentication is required unless an endpoint explicitly permits anonymous access.

### Authentication

| Method | Endpoint | Authentication | Description |
|---|---|---|---|
| `POST` | `/api/v1/auth/register/` | Public | Register a user |
| `POST` | `/api/v1/auth/login/` | Public | Obtain access and refresh JWT tokens |
| `POST` | `/api/v1/auth/token/refresh/` | Public | Refresh an access token |
| `POST` | `/api/v1/auth/password/change/` | JWT | Change the current user's password |
| `POST` | `/api/v1/auth/password/forgot/` | Public | Send a password reset OTP |
| `POST` | `/api/v1/auth/password/reset/` | Public | Reset a password using an OTP |

Registration example:

```json
{
  "phone_number": "08012345678",
  "email": "user@example.com",
  "first_name": "Amina",
  "last_name": "Bello",
  "password": "SecurePassword123"
}
```

Login example:

```json
{
  "phone_number": "08012345678",
  "password": "SecurePassword123"
}
```

Change-password example:

```json
{
  "old_password": "SecurePassword123",
  "new_password": "NewSecurePassword456"
}
```

Forgot-password and reset examples:

```json
{"email": "user@example.com"}
```

```json
{
  "email": "user@example.com",
  "code": "123456",
  "new_password": "NewSecurePassword456"
}
```

OTP codes expire after 10 minutes. Duplicate forgot-password requests for the same user are rate-limited for one minute.

### Wallet

| Method | Endpoint | Authentication | Description |
|---|---|---|---|
| `GET` | `/api/v1/wallet/` | JWT | Get balance and assigned virtual account details |
| `GET` | `/api/v1/wallet/ledger/` | JWT | List the user's wallet ledger |
| `POST` | `/api/v1/wallet/fund/initiate/` | JWT | Initialize Paystack card/USSD funding |
| `POST` | `/api/v1/wallet/webhook/` | Paystack signature | Process Paystack wallet events |

Card/USSD funding example:

```json
{
  "amount": "1000.00",
  "callback_url": "https://example.com/payment/callback"
}
```

The amount must be at least `100.00`. A successful initialization returns Paystack fields such as `authorization_url`, `access_code`, and `reference`.

The webhook requires a valid `x-paystack-signature` header. Supported events include:

- `dedicatedaccount.assign.success`: saves the customer's assigned bank and account details
- `charge.success`: credits the wallet and creates an idempotent Paystack ledger entry
- Other events: acknowledged and ignored

### Catalog

| Method | Endpoint | Authentication | Description |
|---|---|---|---|
| `GET` | `/api/v1/catalog/networks/` | Public | List active networks |
| `GET` | `/api/v1/catalog/plans/` | Public | List active data plans |

Example plan filters:

```text
GET /api/v1/catalog/plans/?network=MTN
GET /api/v1/catalog/plans/?network=AIRTEL&category=SME
```

Catalog views only expose networks and plans with `is_active=True`.

### Purchases and Transactions

| Method | Endpoint | Authentication | Description |
|---|---|---|---|
| `POST` | `/api/v1/purchase/data/` | JWT | Purchase a data plan |
| `GET` | `/api/v1/transactions/` | JWT | List the authenticated user's purchases |
| `GET` | `/api/v1/transactions/<reference>/` | JWT | Retrieve a purchase by client reference |

Purchase example:

```json
{
  "plan_id": "c8b417e2-4148-43bb-a536-1e6b539cf243",
  "phone_number": "08012345678",
  "reference": "REQ-TXN-1731600001"
}
```

The request atomically checks for sufficient balance, debits the selling price, and creates a `PENDING` data transaction. Celery then submits the purchase to Z9Pay.

Transaction states include:

- `PENDING`: awaiting or retrying fulfillment
- `SUCCESS`: Z9Pay confirmed delivery
- `FAILED`: Z9Pay reported permanent failure
- `REFUNDED`: the wallet was credited after a failed purchase

The purchase endpoint is idempotent by client reference for each user. Retrying the same reference returns the existing transaction instead of debiting the wallet again.

## Z9Pay Mock Mode

Set `Z9PAY_MOCK_MODE=True` to test purchases without spending Z9Pay developer funds.

| Phone number pattern | Mock result |
|---|---|
| A normal valid phone number | `SUCCESS` |
| Any number ending in `0000` | `FAILED`, followed by wallet refund |

Z9Pay integration is implemented in `z9pay_integration/client.py`. Celery tasks are responsible for purchase submission, pending-transaction verification, and catalog synchronization.

## Catalog Synchronization

Run the catalog sync task in eager mode:

```bash
python manage.py shell
```

```python
from catalog.tasks import sync_catalog_from_z9pay
sync_catalog_from_z9pay()
```

The task fetches Z9Pay networks and plans, creates or updates local catalog records, and recalculates selling prices as cost price plus markup.

## Financial Safety

- Wallet mutations run inside database transactions with row-level locking.
- Ledger entries have unique references and immutable balance snapshots.
- Duplicate purchase references and wallet ledger references are rejected.
- Wallet debits require a non-negative resulting balance.
- Purchases cannot use inactive networks or inactive plans.
- Pending Z9Pay transactions can be reconciled through verification tasks.
- Confirmed failed purchases credit the wallet with a `PURCHASE_REFUND` ledger entry.
- Paystack webhook credits and DVA assignments are processed from signed HTTP requests.

## Testing

Run the Django test suite:

```bash
python manage.py test
```

## Production Deployment

`build.sh` installs dependencies, collects static files, and applies migrations:

```bash
./build.sh
```

Production deployments should:

- Set `DEBUG=False`
- Set a strong, private `SECRET_KEY`
- Configure `ALLOWED_HOSTS`
- Provide `DATABASE_URL` for PostgreSQL
- Use a private Redis broker and result backend
- Set `CELERY_TASK_ALWAYS_EAGER=False`
- Configure the Paystack webhook URL as `/api/v1/wallet/webhook/`
- Use a real SMTP email backend
- Set `Z9PAY_MOCK_MODE=False`
