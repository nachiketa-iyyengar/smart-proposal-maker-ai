# Smart Proposal Maker - Agent Documentation

## Project Overview

**Smart Proposal Maker** is an AI-powered proposal generation platform that helps users create professional proposals from RFP (Request for Proposal) documents.

### Core Stack
- **Backend**: FastAPI (Python) + SQLAlchemy + PostgreSQL
- **Frontend**: Next.js 14 (App Router) + TypeScript + Tailwind CSS
- **AI/LLM**: Multi-provider support (Ollama, Google Gemini, OpenAI, Moonshot/Kimi, Anthropic)
- **Task Queue**: Celery + Redis
- **Storage**: MinIO (S3-compatible)
- **Vector DB**: ChromaDB


---

## Architecture Overview

### Original Design Intent
```
┌─────────────┐     ┌──────────────┐     ┌─────────────┐
│   Next.js   │────▶│   FastAPI    │────▶│  PostgreSQL │
│   Frontend  │     │   Backend    │     │   Database  │
└─────────────┘     └──────────────┘     └─────────────┘
                            │
        ┌───────────────────┼───────────────────┐
        ▼                   ▼                   ▼
   ┌─────────┐        ┌─────────┐        ┌──────────┐
   │  Redis  │        │  Celery │        │  MinIO   │
   │ (Cache) │        │ (Tasks) │        │ (Files)  │
   └─────────┘        └─────────┘        └──────────┘
```

### Key Design Principles

1. **LLM-Agnostic**: Support multiple AI providers without vendor lock-in
2. **Async-First**: All heavy operations (AI generation, file processing) use Celery
3. **Real-time Updates**: WebSocket for live progress during generation
4. **Cost Tracking**: Monitor and alert on API usage costs
5. **Template-Driven**: Dynamic proposal generation based on Word templates

---

## Current Implementation

### Backend Structure
```
backend/
├── app/
│   ├── api/              # API routes
│   │   ├── auth.py       # JWT authentication
│   │   ├── proposals.py  # Proposal CRUD + generation
│   │   ├── rfps.py       # RFP upload & analysis
│   │   ├── system.py     # Health, config, providers
│   │   └── websocket.py  # Real-time progress (WebSocket)
│   ├── core/             # Config, security
│   ├── models/           # SQLAlchemy models
│   ├── services/         # Business logic
│   │   ├── llm_service.py        # Multi-provider LLM
│   │   ├── proposal_generator.py # AI content generation
│   │   ├── storage.py            # MinIO/S3 abstraction
│   │   └── template_engine.py    # Word doc processing
│   └── tasks/            # Celery background tasks
│       ├── proposal_tasks.py     # Generation & export
│       └── document_tasks.py     # RFP processing
└── tests/                # pytest test suite
```

### Frontend Structure
```
frontend/
├── app/                          # Next.js App Router
│   ├── dashboard/
│   │   ├── proposals/
│   │   │   ├── [id]/page.tsx    # Proposal detail
│   │   │   ├── new/page.tsx     # Create proposal
│   │   │   └── page.tsx         # List proposals
│   │   ├── rfps/
│   │   └── templates/
│   ├── lib/api.ts               # API client
│   └── login/page.tsx
├── components/ui/               # shadcn/ui components
└── public/
```

---

## Design Deviations & Current State

### 1. WebSocket Implementation

**Original Design**: Full WebSocket with Redis Pub/Sub for real-time progress
- Frontend connects via WebSocket on proposal page load
- Celery publishes progress updates to Redis
- Backend forwards via WebSocket to browser

**Current State**: Hybrid approach with fallback to polling
- WebSocket endpoint exists but has reliability issues in Docker
- Frontend uses polling (2-second intervals) during generation
- Simpler and more reliable for MVP

**Why Changed**: 
- WebSocket connections were dropping in containerized environment
- Reconnection logic caused browser console spam
- Polling is simpler and sufficient for the 30-60s generation time

**Code Location**:
- WebSocket: `backend/app/api/websocket.py`
- Polling: `frontend/app/dashboard/proposals/[id]/page.tsx` (useEffect with setInterval)

### 2. LLM Provider Configuration

**Original Design**: Hardcoded default to OpenAI
```python
default_llm_provider: str = "openai"
```

**Current State**: Auto-detection based on available API keys
```python
@property
def resolved_default_provider(self) -> str:
    if self.moonshot_api_key:
        return "moonshot"
    if self.openai_api_key:
        return "openai"
    if self.anthropic_api_key:
        return "anthropic"
    return "openai"  # fallback
```

**Why Changed**: Users wanted to use Moonshot/Kimi without setting fake OpenAI keys

**Code Location**: `backend/app/core/config.py`

### 3. Celery Task Async Handling

**Original Design**: 
```python
@celery_app.task
def task():
    async def _run():
        async with AsyncSessionLocal() as session:
            # ... work ...
    return asyncio.run(_run())
```

**Current State**:
```python
@celery_app.task
def task():
    async def _run():
        session = AsyncSessionLocal()
        try:
            # ... work ...
        finally:
            await session.close()
    
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    try:
        return loop.run_until_complete(_run())
    finally:
        loop.close()
```

**Why Changed**: Event loop conflicts when retrying tasks. Each Celery retry needs a fresh loop.

**Code Location**: `backend/app/tasks/proposal_tasks.py`

### 4. API Key Handling

**Original Design**: Direct use from environment variables
```python
openai_api_key: Optional[str] = None
```

**Current State**: Validation and cleaning
```python
def _is_valid_api_key(self, key: Optional[str]) -> bool:
    if not key:
        return False
    key = key.strip().strip('"').strip("'")
    if key in ("...", "sk-...", "your-api-key"):
        return False
    if len(key) < 10:
        return False
    return True
```

**Why Changed**: .env files often have placeholder values that caused auth failures

**Code Location**: `backend/app/services/llm_service.py`

### 5. Frontend Progress Tracking

**Original Design**: WebSocket hook with callbacks
```typescript
const { isConnected, lastProgress } = useProposalWebSocket(
  proposalId,
  {
    onProgress: (p) => setProgress(p),
    onComplete: (p) => handleComplete(p),
  }
);
```

**Current State**: Simple polling
```typescript
useEffect(() => {
  if (!isGenerating) return;
  const interval = setInterval(async () => {
    await refetch(); // Re-fetch proposal data
    // Check if content was generated
  }, 2000);
  return () => clearInterval(interval);
}, [isGenerating]);
```

**Why Changed**: Eliminated complex WebSocket state management issues

**Code Location**: `frontend/app/dashboard/proposals/[id]/page.tsx`

---

## Key Technical Decisions

### 1. Database: Async SQLAlchemy
- **Decision**: Use `asyncpg` with SQLAlchemy async session
- **Rationale**: Better performance for I/O-bound operations (AI API calls)
- **Gotcha**: Must explicitly close sessions; `async with` doesn't work well in Celery

### 2. LLM Service: Provider Pattern
- **Decision**: Abstract base class with provider implementations
- **Rationale**: Easy to add new providers without changing business logic
- **Pattern**: `BaseLLMProvider` → `OpenAIProvider`, `MoonshotProvider`, `AnthropicProvider`

### 3. File Storage: MinIO
- **Decision**: S3-compatible object storage instead of filesystem
- **Rationale**: Better for containerized deployment; can swap to AWS S3 later
- **Structure**: Separate buckets per content type (templates, rfps, exports)

### 4. Document Processing: python-docx
- **Decision**: Use python-docx for Word document manipulation
- **Rationale**: Native Python library; no LibreOffice dependency
- **Limitation**: Complex formatting may not be preserved perfectly

### 5. Frontend: React Query
- **Decision**: Use TanStack Query for server state management
- **Rationale**: Automatic caching, background updates, optimistic updates
- **Pattern**: `useQuery` for reads, `useMutation` for writes

---

## Environment Variables

### Required
```bash
# Database
DATABASE_URL=postgresql+asyncpg://user:pass@localhost/db

# Redis (for Celery + caching)
REDIS_URL=redis://localhost:6379/0
CELERY_BROKER_URL=redis://localhost:6379/1
CELERY_RESULT_BACKEND=redis://localhost:6379/2

# At least ONE LLM provider
MOONSHOT_API_KEY=sk-kimi-...  # or
OPENAI_API_KEY=sk-...         # or
ANTHROPIC_API_KEY=sk-ant-...

# JWT
JWT_SECRET=your-secret-key
```

### Optional
```bash
# MinIO (defaults to local)
MINIO_ENDPOINT=localhost:9000
MINIO_ACCESS_KEY=minioadmin
MINIO_SECRET_KEY=minioadmin

# Cost alerting
COST_ALERT_THRESHOLD=10.0
COST_DAILY_BUDGET=50.0
```

---

## Common Issues & Solutions

### 1. "Another operation is in progress" (Database)
**Cause**: Async SQLAlchemy session conflict in Celery
**Solution**: Use fresh event loop per task, explicit session close

### 2. WebSocket Connection Failed
**Cause**: Docker networking or stale Next.js cache
**Solution**: Frontend now uses polling as primary method

### 3. 401 Unauthorized (LLM API)
**Cause**: API key has quotes or is placeholder
**Solution**: Key validation strips quotes and checks for placeholders

### 4. "No LLM providers available"
**Cause**: All API keys invalid or missing
**Solution**: Check logs for which keys were rejected and why

---

## Testing

### Run Tests
```bash
docker-compose exec backend python -m pytest tests/ -v
```

### Current Test Coverage
- ✅ Health endpoint
- ✅ Root endpoint
- ✅ Celery tasks import
- ✅ LLM service initialization
- ✅ Database connection

### Manual Testing Checklist
1. Login works
2. Create proposal (select RFP + template)
3. Generate content → Progress bar shows
4. Content appears after generation
5. Export to DOCX works

---

## Future Improvements

### 1. WebSocket Reliability
- Investigate Socket.IO for better reconnection handling
- Or stick with polling for simplicity

### 2. Rate Limiting
- Add per-user rate limits for generation
- Implement cost budget enforcement

### 3. Document Templates
- Support more complex conditional logic
- Add template versioning

### 4. Collaboration
- Real-time editing with Operational Transform
- Comment threading

### 5. Vector Search
- Use ChromaDB for RFP similarity search
- Suggest templates based on RFP content

---

## Key Files for Agents

### Backend
| File | Purpose |
|------|---------|
| `app/core/config.py` | Settings, auto-detect LLM provider |
| `app/services/llm_service.py` | Multi-provider LLM abstraction |
| `app/tasks/proposal_tasks.py` | Celery tasks with fresh event loop |
| `app/api/proposals.py` | Main proposal API endpoints |

### Frontend
| File | Purpose |
|------|---------|
| `app/lib/api.ts` | API client methods |
| `app/dashboard/proposals/[id]/page.tsx` | Main proposal UI with polling |
| `app/hooks/` | Custom React hooks (currently empty) |

---

## Docker Compose Services

```yaml
services:
  postgres:    # Database
  redis:       # Cache + Celery broker
  minio:       # Object storage
  chroma:      # Vector database
  backend:     # FastAPI app
  celery-worker:  # Background task processor
  frontend:    # Next.js app
```

All services restart automatically unless manually stopped.

---

## Documentation History

- **v1.0** (Original): WebSocket-first, OpenAI default, simple Celery
- **v2.0** (Current): Polling fallback, auto-detect LLM, robust Celery handling

Last Updated: 2026-02-01
