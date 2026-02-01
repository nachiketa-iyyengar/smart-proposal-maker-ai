# WebSocket Real-Time Updates Feature

This document describes the WebSocket implementation for real-time proposal generation progress updates.

## Overview

When users click **"Generate Content"**, the system now provides **real-time progress updates** via WebSocket instead of requiring a manual page refresh.

## Architecture

The implementation follows the industry-standard **Redis Pub/Sub Bridge** pattern used by companies like Instagram, Dropbox, and Pinterest:

```
┌─────────────┐      POST /generate       ┌──────────────┐
│   Browser   │ ─────────────────────────▶ │   FastAPI    │
│  (Client)   │                            │   (Web API)  │
└──────┬──────┘                            └──────┬───────┘
       │                                           │
       │◀──────── task_id -------------------------┘
       │                                           │
       │ WebSocket Connect /ws/proposals/{id}      │
       │───────────────────────────────────────────▶
       │                                           │
       │◀──────── subscribe to Redis channel ------┘
       │              (WebSocket Server)           │
                        │
       ▼                ▼
┌─────────────────────────────────────────────────────────┐
│                      REDIS PUB/SUB                       │
└─────────────────────────────────────────────────────────┘
       ▲                │
       │ publish progress │
┌──────┴──────┐         │
│ Celery      │         │
│ Worker      │◀────────┘
│ (Task runs) │
└─────────────┘
```

## Components

### 1. Backend (FastAPI)

**File: `backend/app/api/websocket.py`**
- WebSocket endpoint: `/ws/proposals/{proposal_id}`
- `ConnectionManager`: Manages WebSocket connections and Redis pub/sub listeners
- Authentication via JWT token in query params
- Auto-reconnection support with exponential backoff

**File: `backend/app/tasks/proposal_tasks.py`**
- Updated `generate_proposal_sections_task` to publish progress updates via Redis
- Progress states: `starting` → `generating` → `completed`/`failed`

### 2. Frontend (Next.js)

**File: `frontend/app/hooks/useProposalWebSocket.ts`**
- Custom React hook for WebSocket connection management
- Auto-reconnection on connection failure
- TypeScript interfaces for progress messages

**File: `frontend/app/dashboard/proposals/[id]/page.tsx`**
- Real-time progress bar with animated updates
- Section-by-section progress tracking
- Connection status indicator (Live/Reconnecting)
- Auto-refresh when generation completes

## Environment Variables

### Backend
- `REDIS_URL`: Redis connection URL (already required for Celery)

### Frontend
- `NEXT_PUBLIC_WS_URL`: WebSocket URL (e.g., `ws://localhost:8001`)

## Progress Message Format

```typescript
interface GenerationProgress {
  status: 'starting' | 'generating' | 'completed' | 'failed';
  task_id: string;
  message: string;
  progress: number;  // 0.0 to 1.0
  current_section: string | null;
  sections_total: number;
  sections_completed: number;
  total_cost?: number;
  error?: string;
}
```

## User Experience

1. User clicks **"Generate Content"**
2. Button shows loading state with spinner
3. Progress panel appears with:
   - Animated progress bar
   - Current status message (e.g., "Generating Executive Summary...")
   - Section counter (e.g., "1 / 3 sections completed")
   - Live connection indicator
4. When complete:
   - Progress shows 100%
   - Generated content automatically appears
   - Page refreshes with new content

## Error Handling

- WebSocket disconnections trigger auto-reconnection (3-second delay)
- Failed generation shows error message
- Network issues are logged to console for debugging

## Deployment Notes

### Docker Compose
The `docker-compose.yml` has been updated to include:
```yaml
frontend:
  environment:
    - NEXT_PUBLIC_API_URL=http://localhost:8001
    - NEXT_PUBLIC_WS_URL=ws://localhost:8001
```

### Production Considerations

1. **WebSocket Scaling**: For multiple backend instances, use Redis Pub/Sub (already implemented)
2. **Load Balancers**: Ensure sticky sessions or use Redis Pub/Sub for cross-instance communication
3. **SSL/WSS**: In production, use `wss://` instead of `ws://`
4. **Connection Limits**: Consider rate limiting WebSocket connections per user

## Testing

To test the WebSocket functionality:

1. Start all services: `docker-compose up -d`
2. Create a proposal with an RFP and template
3. Click **"Generate Content"**
4. Observe real-time progress updates in the UI

## Troubleshooting

### WebSocket Not Connecting
- Check browser console for errors
- Verify `NEXT_PUBLIC_WS_URL` is set correctly
- Ensure backend is running and accessible

### No Progress Updates
- Check Redis is running: `docker-compose ps redis`
- Check Celery worker is running: `docker-compose ps celery-worker`
- Check backend logs: `docker-compose logs backend`

### Connection Drops Frequently
- Check network stability
- Verify JWT token is valid and not expired
- Check backend logs for WebSocket errors
