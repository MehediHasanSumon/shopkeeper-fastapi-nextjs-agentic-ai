# Shopkeeper — Store Analytics & AI Dashboard

Production full-stack store management and AI analytics platform built with **Next.js (App Router)**, **FastAPI**, **LangChain**, **Google Gemini**, and **PostgreSQL**.

## Features

- **Shopkeeper AI Assistant (Floating Chatbar)**:
  - Bottom-right collapsible floating chatbar with Markdown rendering and conversation history.
  - Autonomous LangChain tool-calling across 30+ grounded PostgreSQL analytics, inventory, customer, order, and dashboard layout tools.
  - Decides automatically whether to answer in text or render interactive dashboard widgets (`stat-grid`, `chart`, `donut`, `table`, `progress-list`, `insight`) built deterministically from verified database results.
- **Persistent Dashboard Canvas (`/`)**:
  - Widgets persist in `backend/component.json` across browser refreshes.
  - Right-click context menu on any widget to **Move (Drag & Drop)**, **Pin / Unpin**, or **Delete**.
  - AI can also list, move, rename, delete, or clear dashboard widgets on request.
- **Full CRUD Management Pages**:
  - **Products (`/products`)** — search, category filter, pagination, create/edit/delete, and bulk delete.
  - **Customers (`/customers`)** — search, segment filter, pagination, create/edit/delete, and bulk delete.
  - **Orders (`/orders`)** — search, status filter, pagination, multi-item order creation/editing with live Taka (`৳`) totals, delete, and bulk delete.
- **Production UX**:
  - Dedicated Next.js App Router pages with route-level loading skeletons and 404 handling.
  - Light & Dark mode support, Bangladeshi Taka (`৳`) currency formatting throughout.

## Tech Stack

- **Frontend (`frontend/`)**: Next.js 16, React 19, TypeScript, Tailwind CSS v4, Lucide Icons, `react-markdown` + `remark-gfm`
- **Backend (`backend/`)**: Python 3.12+, `uv`, FastAPI, SQLAlchemy 2, `psycopg` (PostgreSQL), Pydantic v2, LangChain, `langchain-google-genai`

## Project Structure

```text
python-nextjs-ai/
├── backend/
│   ├── src/
│   │   ├── main.py             # FastAPI app, chat & widget persistence routes
│   │   ├── crud_routes.py      # Products, Customers, Orders CRUD & bulk-delete API
│   │   ├── agent.py            # Grounded LangChain + Gemini decision agent
│   │   ├── model.py            # Gemini chat model factory
│   │   ├── database.py         # SQLAlchemy engine & session setup
│   │   ├── db_models.py        # PostgreSQL ORM models
│   │   ├── component_store.py  # Atomic component.json widget store
│   │   ├── widget_builder.py   # Deterministic tool-output-to-widget builder
│   │   ├── widget_schemas.py   # Strict Pydantic widget validation
│   │   └── tools/              # Analytics, Order, Product, Customer, SQL & Dashboard tools
│   ├── component.json          # Persisted dashboard widgets
│   ├── seed_db.py              # PostgreSQL seeder (100 customers, 500 products, 200 orders)
│   └── pyproject.toml
├── frontend/
│   ├── app/
│   │   ├── page.tsx            # Dashboard route (/)
│   │   ├── products/page.tsx   # Products CRUD (/products)
│   │   ├── customers/page.tsx  # Customers CRUD (/customers)
│   │   ├── orders/page.tsx     # Orders CRUD (/orders)
│   │   └── layout.tsx          # Persistent AppShell & WorkspaceProvider
│   ├── components/
│   │   ├── dashboard/          # AppShell, Sidebar, DashboardCanvas, ChatbotPanel, MarkdownViewer
│   │   ├── crud/               # ProductsPage, CustomersPage, OrdersPage
│   │   ├── widgets/            # StatCard, Chart, Donut, DataTable, ProgressList, Insight
│   │   └── ui/                 # Skeleton loaders
│   └── lib/api.ts              # Typed backend API client
├── .gitignore
└── README.md
```

## Getting Started

### Prerequisites

- **Node.js** 20+
- **Python** 3.12+ & **[uv](https://docs.astral.sh/uv/)**
- **PostgreSQL** 15+
- **Google AI Studio API Key**

### 1. Backend Setup

```bash
cd backend
uv sync
```

Create `backend/.env` (see `backend/.env.example`):

```env
HOST=0.0.0.0
PORT=8000
CORS_ORIGINS=http://localhost:3000,http://127.0.0.1:3000

GEMINI_API_KEY=your_google_ai_studio_key
GEMINI_MODEL=gemini-3.5-flash-lite

DATABASE_URL=postgresql://postgres:your_password@127.0.0.1:5432/pulseai_db
```

*(Optional)* Seed sample store data into PostgreSQL:

```bash
uv run python seed_db.py
```

Run the FastAPI server (`http://localhost:8000`):

```bash
uv run fastapi dev src/main.py --port 8000
```

### 2. Frontend Setup

```bash
cd frontend
npm install
npm run dev
```

Open **http://localhost:3000** in your browser.

*(Optional)* If your backend runs on a different host/port, set `NEXT_PUBLIC_API_URL` in `frontend/.env.local`.

## API Overview

| Method | Endpoint | Description |
| --- | --- | --- |
| `GET` | `/health` | Health check |
| `POST` | `/api/chat` | Shopkeeper AI chat & tool-driven dashboard updates |
| `GET` / `DELETE` | `/api/widgets` | Load or clear saved dashboard widgets |
| `PATCH` | `/api/widgets/{id}/pin` | Pin or unpin a dashboard widget |
| `PUT` | `/api/widgets/order` | Save drag-and-drop widget order |
| `GET` / `POST` / `PUT` / `DELETE` | `/api/products` | Products CRUD + `/api/products/bulk-delete` |
| `GET` / `POST` / `PUT` / `DELETE` | `/api/customers` | Customers CRUD + `/api/customers/bulk-delete` |
| `GET` / `POST` / `PUT` / `DELETE` | `/api/orders` | Orders CRUD + `/api/orders/bulk-delete` |
