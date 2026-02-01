# Smart Proposal Maker

AI-powered proposal generation platform. Transform RFP documents into professional proposals using multiple LLM providers.

## Quick Start

```bash
# Clone and setup
git clone <repo>
cd smart-proposal-maker

# Configure environment
cp .env.example .env
# Edit .env and add your LLM API key (Moonshot, OpenAI, or Anthropic)

# Start services
docker-compose up -d

# Access app
open http://localhost:3000
```

## Features

- **Multi-Provider AI**: Use Moonshot (Kimi), OpenAI, or Anthropic
- **RFP Analysis**: Extract requirements from PDF/DOCX
- **Template System**: DOCX templates with dynamic content
- **Real-time Progress**: Watch generation progress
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

## Environment Variables

Required:
```bash
# At least one LLM provider
MOONSHOT_API_KEY=sk-kimi-...
# or OPENAI_API_KEY=sk-...
# or ANTHROPIC_API_KEY=sk-ant-...

JWT_SECRET=your-secret-key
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

## Documentation

- [Agent Documentation](AGENTS.md) - Technical details for developers
- `.env.example` - Configuration reference

## License

MIT
