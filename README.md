# Smart Proposal Maker

An AI-powered proposal generation platform that transforms RFP documents into customer-ready, compliant, and professionally formatted proposals.

## Features

- **RFP Intelligence**: OCR, parse, and intelligently shred RFP documents to extract requirements, constraints, and evaluation criteria
- **Dynamic Templates**: Jinja2-powered template engine with conditional logic for domain-specific content
- **AI-Powered Generation**: Generate executive summaries, solution overviews, technical approaches, and compliance matrices
- **Human-in-the-Loop**: Single-editor workflow with comments, review, and approval gates
- **Cost Tracking**: Monitor AI usage costs with configurable alerts
- **SharePoint Integration**: Export proposals directly to SharePoint document libraries
- **RBAC**: Role-based access control (Author, Collaborator, Supervisor)

## Architecture

```
┌─────────────┐      ┌─────────────┐      ┌─────────────┐
│   Next.js   │──────│   FastAPI   │──────│  PostgreSQL │
│  Frontend   │      │   Backend   │      │  (Primary)  │
└─────────────┘      └─────────────┘      └─────────────┘
                            │
       ┌────────────────────┼────────────────────┐
       ▼                    ▼                    ▼
  ┌─────────┐         ┌─────────┐         ┌──────────┐
  │  Redis  │         │  MinIO  │         │ ChromaDB │
  │ (Queue) │         │  (S3)   │         │ (Vector) │
  └─────────┘         └─────────┘         └──────────┘
       │
       ▼
  ┌─────────┐
  │  Celery │
  │ Workers │
  └─────────┘
```

## Quick Start

### Prerequisites

- Docker & Docker Compose
- Node.js 18+ (for local frontend development)
- Python 3.12+ (for local backend development)
- At least one LLM API key (OpenAI, Moonshot/Kimi, or Anthropic)

### Setup

1. **Clone and configure:**
```bash
git clone <repository>
cd smart-proposal-maker
cp .env.example .env
# Edit .env with your API keys
```

### LLM Provider Configuration

The system supports multiple LLM providers and can switch between them:

| Provider | Models | Best For |
|----------|--------|----------|
| **OpenAI** | GPT-4o, GPT-4o-mini | General purpose, excellent quality |
| **Moonshot/Kimi** | moonshot-v1-8k/32k/128k | Chinese content, competitive pricing |
| **Anthropic** | Claude 3.5 Sonnet | Long context, careful reasoning |

**Configuration:**
```bash
# .env file - configure at least one
OPENAI_API_KEY=sk-...
MOONSHOT_API_KEY=sk-...  # Get from https://platform.moonshot.cn
ANTHROPIC_API_KEY=sk-...

# Set default provider
DEFAULT_LLM_PROVIDER=openai  # or: moonshot | anthropic
```

**Switching Providers:**
Simply change `DEFAULT_LLM_PROVIDER` and restart. Cost tracking will show you exactly how much each provider costs for comparison.

2. **Start services:**
```bash
docker-compose up -d
```

3. **Initialize database:**
```bash
docker-compose exec backend python -c "from app.models.database import init_db; import asyncio; asyncio.run(init_db())"
```

4. **Access the application:**
- Frontend: http://localhost:3000
- Backend API: http://localhost:8001
- MinIO Console: http://localhost:9001 (minioadmin/minioadmin)

### Default Login

- Email: `admin@example.com`
- Password: `password123`

*Note: Create a proper admin user after first login.*

## Evaluating LLM Providers

To compare providers (OpenAI vs Moonshot/Kimi vs Anthropic):

1. **Configure all providers** in your `.env` file
2. **Process RFPs** with each provider by changing `DEFAULT_LLM_PROVIDER`
3. **Check cost tracking** in the dashboard or API:
   ```bash
   curl http://localhost:8001/api/v1/system/providers
   ```

4. **Compare metrics:**
   - Quality of requirements extraction
   - Cost per RFP (shown in dashboard)
   - Response time
   - Token efficiency

**API Endpoint for Provider Info:**
```bash
GET /api/v1/system/providers
```

Returns available providers, models, and current pricing.

## Development

### Backend Development

```bash
cd backend
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```

### Frontend Development

```bash
cd frontend
npm install
npm run dev
```

### Running Tests

```bash
# Backend
cd backend
pytest

# Frontend
cd frontend
npm test
```

## API Documentation

Once the backend is running, access the interactive API docs at:
- Swagger UI: http://localhost:8001/docs
- ReDoc: http://localhost:8001/redoc

## Key Components

### Template Engine

Templates support Jinja2-style conditional logic:

```jinja2
{% if rfp.domain == 'smart_city' %}
## Smart City Capabilities
Our IoT platform integrates with urban infrastructure...
{% endif %}
```

### RFP Processing Pipeline

1. **Upload**: Document stored in MinIO
2. **OCR**: Text extraction (PyPDF / OCRmyPDF for scanned docs)
3. **Shredding**: LLM extracts structured requirements
4. **Compliance Matrix**: Auto-maps requirements to proposal sections

### Cost Tracking

All AI operations are tracked per entity:
- RFP processing costs
- Proposal generation costs
- Embedding costs

Alerts trigger when costs exceed configured thresholds.

## Deployment

### Production Checklist

- [ ] Change JWT_SECRET to a secure random value
- [ ] Configure production PostgreSQL
- [ ] Set up SSL certificates
- [ ] Configure production SharePoint credentials
- [ ] Set appropriate cost alert thresholds
- [ ] Enable audit logging
- [ ] Configure backup strategy for MinIO/PostgreSQL

### Docker Production

```bash
docker-compose -f docker-compose.yml -f docker-compose.prod.yml up -d
```

## Security Considerations

1. **AI Data Privacy**: 
   - RFP content (public documents) → Can use OpenAI/Anthropic
   - Generated proposals (private) → Kept local, not sent to third parties

2. **Document Storage**: 
   - MinIO provides S3-compatible object storage
   - Presigned URLs for temporary access

3. **Authentication**: 
   - JWT tokens with configurable expiration
   - Role-based access control
   - Audit trail for all actions

## License

MIT License - See LICENSE file for details

## Contributing

1. Fork the repository
2. Create a feature branch
3. Commit your changes
4. Push to the branch
5. Create a Pull Request

## Support

For issues and feature requests, please use GitHub Issues.
