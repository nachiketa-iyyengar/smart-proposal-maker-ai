# Smart Proposal Maker

AI-powered proposal generation platform. Transform RFP documents into professional proposals using multiple LLM providers.

## Quick Start

```bash
# Clone and setup
git clone <repo>
cd smart-proposal-maker

# Configure environment
cp .env.example .env
# Edit .env and configure at least one LLM provider (see below)

# Start services
docker-compose up -d

# Seed database (required for first-time setup)
docker compose exec backend python seed.py

# Access app
open http://localhost:3000
```

## Features

- **Multi-Provider AI**: Use Ollama (local), Google Gemini, OpenAI, Moonshot, or Anthropic
- **RFP Analysis**: Extract requirements from PDF/DOCX
- **Template System**: DOCX templates with dynamic content
- **Real-time Progress**: Watch generation progress
- **Supervisor Workflow**: Mandatory review/approval process
- **Commenting**: Section-level comments and threaded replies
- **Inline Editing**: Edit generated content directly in the browser
- **Dashboard**: Role-based views for authors and supervisors
- **Cost Tracking**: Monitor API usage costs
- **Export**: Generate final DOCX/PDF proposals

## Architecture

```
┌─────────────┐     ┌──────────────┐     ┌─────────────┐
│   Next.js   │────▶│   FastAPI    │────▶│  PostgreSQL │
│  (Port 3000)│     │  (Port 8001) │     │  (Port 5432)│
└─────────────┘     └──────────────┘     └─────────────┘
                            │
        ┌───────────────────┼───────────────────┐
        ▼                   ▼                   ▼
   ┌─────────┐        ┌─────────┐        ┌──────────┐
   │  Redis  │        │  Celery │        │  MinIO   │
   │ (Cache) │        │ (Tasks) │        │ (Files)  │
   └─────────┘        └─────────┘        └──────────┘
```

## LLM Provider Setup

At least one LLM provider is required. Priority: Ollama > Google > Moonshot > OpenAI > Anthropic

### Option 1: Ollama (Local, Free - Recommended for Development)
```bash
# Install Ollama: https://ollama.ai/download
ollama pull llama3:70b   # Best for proposals
ollama pull qwen3-vl     # Vision/OCR for scanned RFPs

# In .env:
OLLAMA_BASE_URL=http://host.docker.internal:11434
OLLAMA_MODEL=llama3:70b
```

### Option 2: Google Gemini
```bash
# Get API key: https://aistudio.google.com/app/apikey
GOOGLE_API_KEY=your-key
```

### Option 3: Cloud Providers
```bash
OPENAI_API_KEY=sk-...
ANTHROPIC_API_KEY=sk-ant-...
MOONSHOT_API_KEY=sk-kimi-...
```

See `.env.example` for full configuration.


## Development

```bash
# View logs
docker-compose logs -f backend
docker-compose logs -f celery-worker

# Run tests
docker-compose exec backend python -m pytest tests/ -v

# Restart services
docker-compose restart backend frontend
```

## Key Design Decisions

1. **LLM-Agnostic**: Auto-detects available API keys, uses first valid provider
2. **Async Tasks**: All AI generation runs in Celery workers
3. **Polling > WebSocket**: Frontend polls for updates (more reliable than WebSocket in Docker)
4. **Fresh Event Loops**: Each Celery task creates new asyncio loop (avoids retry conflicts)

## Troubleshooting

| Issue | Solution |
|-------|----------|
| "No LLM providers" | Check API key format in .env, no quotes |
| "401 Unauthorized" | API key may be invalid or expired |
| Database errors | Ensure session.close() in finally blocks |
| Frontend not updating | Hard refresh (Ctrl+Shift+R) |
| "422 Unprocessable Entity" | Check browser console for validation details |
| React Error #31 | Error object not stringified - check error handling |

## Documentation

- [Agent Documentation](AGENTS.md) - Technical details for developers
- `.env.example` - Configuration reference

## License

MIT
