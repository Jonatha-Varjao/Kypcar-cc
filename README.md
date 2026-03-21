# Kypcar-cc

Kypcar Code Challenge — Jonatha Varjão

## Descrição

Integração com a API Kypcar para receber eventos de veículos via webhook, consultar disponibilidade e criar reservas automaticamente.

## Arquitetura
![System Design](system_desing.png)


### Componentes

| Componente | Tecnologia | Função |
|---|---|---|
| API | FastAPI + Uvicorn | Recebe webhooks, expõe endpoints |
| Worker | TaskIQ + RabbitMQ | Processa eventos em background |
| Broker | RabbitMQ | Fila de mensagens com dead-letter queue |
| Banco | PostgreSQL (asyncpg) | Persistência de eventos (idempotência) |
| Proxy | webhook.site + whcli | URL pública estável + proxy bidirecional |
| Retry | Tenacity | Backoff exponencial em chamadas HTTP |

## Estrutura do Projeto

```
app/
├── core/           # config, logging, exceptions
├── db/             # engine, session, migrations
├── models/         # ORM (SQLAlchemy) + schemas (Pydantic)
├── clients/        # KypcarClient (HTTP com retry via tenacity)
├── services/       # Lógica de negócio (auth, webhook, event)
├── broker/         # TaskIQ config + tasks
└── web/            # FastAPI app + routes
    ├── routes/
    │   ├── health.py       # GET /health
    │   ├── webhook.py      # POST /webhook
    │   └── events.py       # CRUD /webhook-events
    └── app.py              # lifespan (init DB, auth, register webhook)
```

## Requisitos

### Funcionais

- **RF01/RF02:** Autenticar na API Kypcar, gerenciar tokens (access + refresh)
- **RF03/RF04:** Registrar webhook (limpa antigos antes de criar novo)
- **RF05/RF06:** Receber eventos via POST /webhook (prazo de 60s)
- **RF07:** Consultar veículo via GET /vehicles/:vehicle_id
- **RF08/RF09:** Criar reserva via POST /reservations/
- **RF10:** Idempotência — mesmo event_id não é processado duas vezes
- **RF11:** Todas as configs via variáveis de ambiente

### Não Funcionais

- **RNF01:** Logs estruturados (structlog + JSON em produção)
- **RNF02:** Dias da reserva parametrizável via `RESERVATION_DAYS`
- **RNF03:** Resiliência — TaskIQ retry + tenacity backoff exponencial

## Como Rodar

### Pré-requisitos

- Python 3.14 + [uv](https://docs.astral.sh/uv/)
- PostgreSQL 16+
- RabbitMQ 3+
- [whcli](https://github.com/nicholasgasior/whcli) (proxy webhook.site)

### Passo 1: Configurar ambiente

```bash
# Copiar e editar .env
cp .env.example .env
```

```env
APP_ENV=development
WEBHOOK_SITE_TOKEN=<token_do_webhook_site>

KYPCAR_API_URL=https://dev.api.kypcar.com/v1/exam
KYPCAR_EMAIL=seu_email@teste.com
KYPCAR_PASSWORD=sua_senha

DATABASE_URL=postgresql+asyncpg://user:password@localhost:5432/kypcar
RABBITMQ_URL=amqp://guest:guest@localhost:5672/

RESERVATION_DAYS=1
```

### Passo 2: Gerar migration (uma vez)

```bash
uv sync
uv run alembic revision --autogenerate -m "create_webhook_events_table"
```

### Passo 3: Configurar webhook.site

1. Abrir https://webhook.site/
2. Copiar o token da URL (`https://webhook.site/TOKEN`)
3. Colocar no `.env` como `WEBHOOK_SITE_TOKEN=TOKEN`

### Passo 4: Rodar a aplicação

#### On-premise

```bash
# Terminal 1 — API
uv run uvicorn app.web.app:app --host 0.0.0.0 --port 8000
# O app cria o banco, aplica migrations, conecta broker, registra webhook

# Terminal 2 — Worker
uv run taskiq worker app.broker.broker:broker

# Terminal 3 — Proxy webhook.site → API local
whcli forward --token=<WEBHOOK_SITE_TOKEN> --target=http://localhost:8000/webhook
```

#### Docker Compose

```bash
# Gerar migration (precisa de PostgreSQL)
docker compose up -d postgres
uv run alembic revision --autogenerate -m "create_webhook_events_table"
docker compose down

# Subir tudo
docker compose up --build

# Proxy
whcli forward --token=<WEBHOOK_SITE_TOKEN> --target=http://localhost:8000/webhook
```

### Passo 5: Verificar

```bash
# Health check
curl http://localhost:8000/health

# Swagger UI
open http://localhost:8000/docs

# RabbitMQ UI
open http://localhost:15672  # guest/guest

# Listar eventos
curl http://localhost:8000/webhook-events/
```

## Endpoints

| Método | Path | Descrição |
|---|---|---|
| `GET` | `/health` | Health check |
| `POST` | `/webhook` | Receber eventos da API Kypcar |
| `GET` | `/webhook-events/` | Listar eventos (filtro: `?status=pending\|processing\|completed\|failed`) |
| `GET` | `/webhook-events/{id}` | Buscar evento por ID |
| `DELETE` | `/webhook-events/{id}` | Deletar evento |
| `GET` | `/docs` | Swagger UI |

## Testes

Cobertura acima de 83%.

```bash
uv run pytest tests/ -v                                   # verbose
uv run pytest tests/ --cov=app --cov-report=term-missing  # com coverage
uv run pytest tests/unit/ -v                              # só unitários
uv run pytest tests/integration/ -v                       # só integração
```

## Comandos Úteis

```bash
# Gerar nova migration após mudar modelos
uv run alembic revision --autogenerate -m "descricao_da_mudanca"

# Ver logs do Docker
docker compose logs -f app
docker compose logs -f worker

# Lint
uv run ruff check app/ --fix
```

## Core Libs

| Lib | Função |
|---|---|
| FastAPI | Framework HTTP |
| SQLAlchemy 2.x | ORM async |
| asyncpg / psycopg | Drivers PostgreSQL |
| Alembic | Migrations |
| TaskIQ | Background tasks |
| aio-pika | Driver RabbitMQ |
| httpx | Cliente HTTP async |
| tenacity | Retry com backoff |
| structlog | Logs estruturados |
| Pydantic | Validação de schemas |
| pytest | Testes |
