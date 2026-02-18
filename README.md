# RedditIntelliAssistant

> Personal Reddit intelligence tool for analyzing posts, generating reply suggestions, and tracking performance

---

## 📋 Project Overview

**Goal:** Build a personal Reddit intelligence assistant that helps you craft better replies and understand engagement patterns

**Core Features:**
- Analyze Reddit threads (tone, engagement patterns, topics)
- Generate context-aware reply **suggestions** (multiple strategies)
- Track performance metrics of your manually posted replies
- Subreddit insights (best posting times, trending topics)

**MVP Scope:**
- Reddit only (modular for future platform expansion)
- **100% Manual Posting** - User reviews, edits, and manually posts to Reddit
- Basic analytics dashboard
- Single user

**Important:** This tool provides **suggestions only**. All posting to Reddit is done manually by you. This complies with Reddit's API Terms of Service which prohibit automated posting.

---

## 🛠 Tech Stack

| Layer | Technology |
|-------|-----------|
| **Backend** | Python 3.11+, FastAPI, SQLAlchemy, PostgreSQL, PRAW |
| **Frontend** | Next.js 15+, React 18+, TailwindCSS |
| **AI** | Google Gemini 1.5 Flash (free tier) |
| **Deployment** | Docker Compose, Vercel (frontend), AWS/GCP/Hetzner (backend) |
| **Dev Tools** | Alembic, pytest, ESLint, Prettier |

---

## 🏗 Architecture Principles

1. **Suggestion-First Design** - Generate intelligent reply suggestions, never auto-post
2. **Human-in-the-Loop** - User reviews, edits, and manually posts all content
3. **Log Everything** - Track suggestions, edits, and outcomes → learn what works
4. **Reddit API Compliant** - Read-only operations + OAuth2 for user context (no automated posting)
5. **Modular** - Easy to add Twitter, LinkedIn, etc. later

---

## 🤖 AI Model Choice

**Selected: Google Gemini 1.5 Flash**

Why Gemini?
- ✅ **Completely Free** - No credit card, no expiration
- ✅ **Generous Limits** - 15 RPM, 1M tokens/min, 1500 requests/day
- ✅ **Good Quality** - Excellent for Reddit-style content
- ✅ **Fast** - Low latency responses
- ✅ **Easy Integration** - Official Python SDK

Alternatives considered:
- **Groq (Llama 3.1)** - Faster but smaller context window
- **OpenAI GPT-3.5** - $5 credit expires after 3 months
- **Gemini 1.5 Pro** - Better quality but only 2 RPM

---

## 🔐 Reddit Authentication Strategy

**Selected: OAuth2 Flow**

Why OAuth2?
- ✅ **Secure** - No password storage
- ✅ **Reddit-Recommended** - Official authentication method
- ✅ **Token-Based** - Automatic refresh, revocable access
- ✅ **PRAW Support** - Built-in OAuth helpers

### OAuth2 Flow:
1. User clicks "Connect Reddit Account"
2. Redirect to Reddit authorization page
3. User approves access (read-only scopes)
4. Reddit redirects back with authorization code
5. Exchange code for access token + refresh token
6. Store tokens in database (encrypted)
7. PRAW auto-refreshes tokens when expired

### Required Reddit App Setup:
```
App Type: Web App
Redirect URI: http://localhost:8000/auth/callback (dev)
              https://yourdomain.com/auth/callback (prod)
Permissions: read, identity, history
```

**Note:** We only request READ permissions. No write/submit permissions needed since all posting is manual.

---

## 📁 Project Structure

```
reddit_intelli_assistant/
│
├── backend/
│   ├── app/
│   │   ├── main.py                    # FastAPI entrypoint
│   │   ├── config.py                  # Environment config
│   │   │
│   │   ├── models/                    # SQLAlchemy + Pydantic schemas
│   │   │   ├── user.py
│   │   │   ├── reddit_account.py
│   │   │   ├── thread.py
│   │   │   ├── generation_log.py
│   │   │   └── performance_metrics.py
│   │   │
│   │   ├── routes/                    # API endpoints
│   │   │   ├── auth.py
│   │   │   ├── threads.py
│   │   │   ├── replies.py
│   │   │   ├── dashboard.py
│   │   │   └── subreddit.py
│   │   │
│   │   ├── services/                  # Business logic
│   │   │   ├── reddit_adapter.py      # PRAW wrapper
│   │   │   ├── context_engine.py      # Thread analysis
│   │   │   └── response_engine.py     # AI reply generation
│   │   │
│   │   └── db/
│   │       ├── session.py
│   │       └── base.py
│   │
│   ├── alembic/                       # Database migrations
│   ├── tests/
│   ├── requirements.txt
│   └── Dockerfile
│
├── frontend/
│   ├── app/                           # Next.js App Router
│   │   ├── layout.jsx
│   │   ├── page.jsx                   # Landing page
│   │   │
│   │   ├── dashboard/
│   │   │   └── page.jsx               # Stats overview
│   │   │
│   │   ├── thread/
│   │   │   └── [id]/
│   │   │       └── page.jsx           # Thread analysis + reply gen
│   │   │
│   │   ├── subreddit/
│   │   │   └── [name]/
│   │   │       └── page.jsx           # Subreddit insights
│   │   │
│   │   └── api/
│   │       └── proxy/
│   │           └── [...path]/
│   │               └── route.js       # Backend proxy (avoid CORS)
│   │
│   ├── components/
│   │   ├── DashboardStats.jsx
│   │   ├── ThreadView.jsx
│   │   ├── ReplyGenerator.jsx         # Client component
│   │   ├── ReplyEditor.jsx            # Edit AI suggestions
│   │   └── SubredditAnalyzer.jsx
│   │
│   ├── lib/
│   │   └── api.js                     # API client utilities
│   │
│   ├── styles/
│   │   └── globals.css
│   │
│   ├── package.json
│   └── Dockerfile
│
├── docker-compose.yml
├── .env.example
├── .env                               # Gitignored
├── .gitignore
├── alembic.ini
└── README.md
```

---

## 🗄 Database Schema

### `users`
```sql
CREATE TABLE users (
  id SERIAL PRIMARY KEY,
  username VARCHAR UNIQUE NOT NULL,
  email VARCHAR,
  created_at TIMESTAMP DEFAULT NOW()
);
```

### `reddit_accounts`
```sql
CREATE TABLE reddit_accounts (
  id SERIAL PRIMARY KEY,
  user_id INT REFERENCES users(id) ON DELETE CASCADE,
  reddit_username VARCHAR NOT NULL,
  oauth_token TEXT,
  refresh_token TEXT,
  token_expiry TIMESTAMP,
  created_at TIMESTAMP DEFAULT NOW()
);
```

### `subreddit_cache`
```sql
CREATE TABLE subreddit_cache (
  id SERIAL PRIMARY KEY,
  subreddit_name VARCHAR UNIQUE NOT NULL,
  last_fetched TIMESTAMP,
  metadata JSONB,  -- rules, subscriber count, etc.
  created_at TIMESTAMP DEFAULT NOW()
);

CREATE INDEX idx_subreddit_name ON subreddit_cache(subreddit_name);
```

### `thread_cache`
```sql
CREATE TABLE thread_cache (
  id SERIAL PRIMARY KEY,
  subreddit_id INT REFERENCES subreddit_cache(id) ON DELETE SET NULL,
  thread_id VARCHAR UNIQUE NOT NULL,  -- Reddit post ID
  title TEXT NOT NULL,
  content TEXT,
  author VARCHAR,
  score INT DEFAULT 0,
  comment_count INT DEFAULT 0,
  created_at TIMESTAMP,               -- Reddit post time
  fetched_at TIMESTAMP DEFAULT NOW(), -- When we cached it
  raw_json JSONB                      -- Full Reddit API response
);

CREATE INDEX idx_thread_id ON thread_cache(thread_id);
CREATE INDEX idx_subreddit_id ON thread_cache(subreddit_id);
CREATE INDEX idx_fetched_at ON thread_cache(fetched_at);
```

### `generation_logs`
```sql
CREATE TABLE generation_logs (
  id SERIAL PRIMARY KEY,
  user_id INT REFERENCES users(id) ON DELETE CASCADE,
  thread_id INT REFERENCES thread_cache(id) ON DELETE CASCADE,
  strategy VARCHAR NOT NULL,          -- 'informative', 'funny', 'contrarian'
  generated_text TEXT NOT NULL,
  edited_text TEXT,                   -- User's edited version
  was_used BOOLEAN DEFAULT FALSE,     -- Did user post this?
  user_rating INT CHECK (user_rating BETWEEN 1 AND 5),  -- Quality feedback
  created_at TIMESTAMP DEFAULT NOW()
);

CREATE INDEX idx_user_generation ON generation_logs(user_id, created_at);
CREATE INDEX idx_thread_generation ON generation_logs(thread_id);
CREATE INDEX idx_strategy ON generation_logs(strategy);
```

### `performance_metrics`
```sql
CREATE TABLE performance_metrics (
  id SERIAL PRIMARY KEY,
  generation_log_id INT REFERENCES generation_logs(id) ON DELETE CASCADE,
  reddit_comment_id VARCHAR UNIQUE,   -- Actual Reddit comment ID
  upvotes INT DEFAULT 0,
  downvotes INT DEFAULT 0,
  reply_count INT DEFAULT 0,
  user_feedback TEXT,                 -- Manual notes
  updated_at TIMESTAMP DEFAULT NOW(),
  created_at TIMESTAMP DEFAULT NOW()
);

CREATE INDEX idx_generation_log ON performance_metrics(generation_log_id);
CREATE INDEX idx_reddit_comment ON performance_metrics(reddit_comment_id);
```

### `saved_threads`
```sql
CREATE TABLE saved_threads (
  id SERIAL PRIMARY KEY,
  user_id INT REFERENCES users(id) ON DELETE CASCADE,
  thread_id INT REFERENCES thread_cache(id) ON DELETE CASCADE,
  notes TEXT,
  created_at TIMESTAMP DEFAULT NOW(),
  UNIQUE(user_id, thread_id)
);

CREATE INDEX idx_user_saved ON saved_threads(user_id, created_at);
```

---

## 🔌 API Endpoints

### Authentication (OAuth2)
```
GET  /auth/reddit/login
  → Redirect to Reddit OAuth authorization
  → Scopes: read, identity, history

GET  /auth/reddit/callback
  Query: ?code={auth_code}&state={csrf_token}
  → Exchange code for tokens
  → Store access_token + refresh_token
  → Create/update reddit_accounts record
  → Redirect to dashboard

POST /auth/reddit/refresh
  → Refresh expired access token using refresh_token
  → PRAW handles this automatically

GET  /auth/me
  → Get current authenticated user info
  → Returns: { user_id, reddit_username, ... }

POST /auth/logout
  → Revoke tokens, clear session
```

### Threads
```
POST /api/threads/fetch
  Body: { url: string }
  Returns: { thread_id, title, author, score, ... }

GET  /api/threads/{id}
  Returns: Full thread with comments

GET  /api/threads/{id}/context
  Returns: { tone, engagement_pattern, topics, controversy_level }

POST /api/threads/{id}/save
  Body: { notes?: string }
  
GET  /api/threads/saved
  Returns: List of saved threads
```

### Replies (Suggestions)
```
POST /api/replies/generate
  Body: { thread_id: int, strategies: string[] }
  Returns: { replies: [{ strategy, text, confidence }] }
  Note: Generates suggestions only - user manually posts to Reddit

GET  /api/replies/history
  Query: ?thread_id={id}&limit={n}
  Returns: Past generated suggestions for thread

PATCH /api/replies/{id}
  Body: { edited_text: string, rating?: int }
  Note: Track how user edited the suggestion
  
POST /api/replies/{id}/mark-used
  Body: { reddit_comment_id: string }
  Note: User manually posts to Reddit, then links it here for tracking
```

### Dashboard
```
GET  /api/dashboard/stats
  Query: ?period=week|month|year
  Returns: { total_karma, avg_score, top_subreddits, ... }

GET  /api/dashboard/karma-history
  Query: ?period=week|month|year
  Returns: Time series data

GET  /api/dashboard/top-posts
  Query: ?limit=10
  Returns: Best performing posts

GET  /api/dashboard/strategy-performance
  Returns: Success rate by strategy
```

### Subreddit Analysis
```
GET  /api/subreddit/{name}/insights
  Query: ?period=week|month
  Returns: { top_posts, keywords, best_times, avg_engagement }

GET  /api/subreddit/{name}/top-posts
  Query: ?period=week|month&limit=20

GET  /api/subreddit/{name}/keywords
  Returns: Most common words/phrases

GET  /api/subreddit/{name}/posting-times
  Returns: Best hours/days to post
```

---

## ⚙️ Backend Services

### `reddit_adapter.py`
- PRAW wrapper for Reddit API
- OAuth token management (auto-refresh)
- Rate limit handling
- Normalize Reddit data → internal models
- Cache frequently accessed data

### `context_engine.py`
- **Tone Analysis**: Detect humor, sarcasm, hostility, formality
- **Engagement Patterns**: Comment length, upvote/comment ratio
- **Topic Extraction**: Main themes using NLP
- **Controversy Detection**: Upvote ratio, heated discussions
- **Timing Analysis**: Post age, comment velocity

### `response_engine.py`
- Call Google Gemini 1.5 Flash API to generate reply **suggestions**
- Multi-strategy generation (informative, funny, contrarian, supportive)
- Context injection (thread tone, top comments, subreddit rules)
- Response validation (length, toxicity check)
- Confidence scoring
- **Note:** Generates suggestions only - never posts to Reddit automatically

**Gemini Integration:**
```python
import google.generativeai as genai

genai.configure(api_key=os.getenv('GEMINI_API_KEY'))
model = genai.GenerativeModel('gemini-1.5-flash')

response = model.generate_content(prompt)
suggestion = response.text
```

---

## 🤖 AI Prompt Templates

### Context Analysis Prompt
```
Analyze this Reddit thread and provide:

Thread: "{title}"
Top Comments: {comments}

Output JSON:
{
  "dominant_tone": "funny|serious|sarcastic|hostile|supportive",
  "engagement_pattern": "short_quick|long_detailed|debate|circlejerk",
  "main_topics": ["topic1", "topic2", "topic3"],
  "controversy_level": "low|medium|high",
  "emotional_intensity": 1-10
}
```

### Reply Generation Prompt
```
Generate a Reddit comment SUGGESTION for this thread using the "{strategy}" strategy.

Thread: "{title}"
Context: {context_summary}
Dominant Tone: {tone}
Top Comments: {top_comments}

Strategy Guidelines:
- informative: Provide value, cite sources, be helpful
- funny: Witty, Reddit-style humor, no cringe
- contrarian: Respectful disagreement, new perspective
- supportive: Empathetic, encouraging, positive

Requirements:
- 50-200 words
- Natural, human-like
- Match thread tone
- No toxicity
- This is a SUGGESTION - the user will review and manually post

Generate 3 variations.
```

---

## 🎨 Frontend Architecture

### Server Components (Default)
- Fetch data directly from backend
- SEO-friendly, fast initial load
- Pages: `/dashboard`, `/thread/[id]`, `/subreddit/[name]`

### Client Components (`'use client'`)
- Interactive UI: reply generator, editors, charts
- Real-time updates, form handling

### Example: Thread Page (Server Component)
```jsx
// app/thread/[id]/page.jsx
import ThreadView from '@/components/ThreadView';
import ReplyGenerator from '@/components/ReplyGenerator';

export default async function ThreadPage({ params }) {
  const { id } = await params; // Next.js 15+ async params
  
  const res = await fetch(`${process.env.BACKEND_URL}/api/threads/${id}`, {
    cache: 'no-store'
  });
  
  if (!res.ok) throw new Error('Failed to fetch thread');
  const thread = await res.json();

  return (
    <main className="container mx-auto p-6">
      <ThreadView thread={thread} />
      <ReplyGenerator threadId={thread.id} />
    </main>
  );
}
```

### Example: Reply Generator (Client Component)
```jsx
// components/ReplyGenerator.jsx
'use client';
import { useState } from 'react';

export default function ReplyGenerator({ threadId }) {
  const [replies, setReplies] = useState([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const [selectedStrategy, setSelectedStrategy] = useState('informative');

  const generateReplies = async () => {
    setLoading(true);
    setError(null);
    
    try {
      const res = await fetch('/api/proxy/replies/generate', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ 
          thread_id: threadId, 
          strategies: [selectedStrategy] 
        })
      });
      
      if (!res.ok) throw new Error('Failed to generate replies');
      const data = await res.json();
      setReplies(data.replies);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="mt-8 p-6 bg-white rounded-lg shadow">
      <h2 className="text-2xl font-bold mb-4">Generate Reply</h2>
      
      <select 
        value={selectedStrategy} 
        onChange={(e) => setSelectedStrategy(e.target.value)}
        className="mb-4 p-2 border rounded"
      >
        <option value="informative">Informative</option>
        <option value="funny">Funny</option>
        <option value="contrarian">Contrarian</option>
        <option value="supportive">Supportive</option>
      </select>
      
      <button 
        onClick={generateReplies} 
        disabled={loading}
        className="px-4 py-2 bg-blue-500 text-white rounded disabled:opacity-50"
      >
        {loading ? 'Generating...' : 'Generate Replies'}
      </button>
      
      {error && <p className="text-red-500 mt-2">{error}</p>}
      
      <div className="mt-4 space-y-4">
        {replies.map((reply, i) => (
          <div key={i} className="p-4 border rounded">
            <div className="text-xs text-gray-500 mb-2">Suggestion {i + 1}</div>
            <p>{reply.text}</p>
            <div className="mt-2 flex gap-2">
              <button className="text-sm text-blue-500">
                Copy to Clipboard
              </button>
              <button className="text-sm text-gray-500">
                Edit Suggestion
              </button>
            </div>
            <div className="text-xs text-gray-400 mt-2">
              💡 Review and manually post to Reddit
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
```

### API Proxy Route
```js
// app/api/proxy/[...path]/route.js
export async function GET(request, { params }) {
  const path = params.path.join('/');
  const url = new URL(request.url);
  
  const res = await fetch(
    `${process.env.BACKEND_URL}/api/${path}${url.search}`,
    { headers: { 'Authorization': request.headers.get('Authorization') } }
  );
  
  return res;
}

export async function POST(request, { params }) {
  const path = params.path.join('/');
  const body = await request.json();
  
  const res = await fetch(`${process.env.BACKEND_URL}/api/${path}`, {
    method: 'POST',
    headers: { 
      'Content-Type': 'application/json',
      'Authorization': request.headers.get('Authorization')
    },
    body: JSON.stringify(body)
  });
  
  return res;
}
```

---

## 🚀 MVP Feature Roadmap

### Phase 1: Core Infrastructure
- [x] Project setup (backend + frontend)
- [ ] Database schema + migrations
- [ ] Reddit OAuth flow
- [ ] Basic API endpoints

### Phase 2: Thread Analysis
- [ ] Fetch & cache Reddit threads
- [ ] Context engine (tone, topics, engagement)
- [ ] Thread view UI

### Phase 3: Reply Suggestion Generation
- [ ] OpenAI integration
- [ ] Multi-strategy suggestion prompts
- [ ] Reply suggestion generator UI
- [ ] Copy to clipboard + edit functionality
- [ ] Clear "manual posting" UX messaging

### Phase 4: Performance Tracking
- [ ] Manual "I posted this" linking flow
- [ ] Track which suggestions were used
- [ ] Performance metrics for manually posted replies
- [ ] Dashboard stats

### Phase 5: Subreddit Insights
- [ ] Subreddit analyzer
- [ ] Best posting times
- [ ] Keyword extraction

### Phase 6: Polish
- [ ] Reply editing
- [ ] User feedback (ratings)
- [ ] Saved threads
- [ ] Strategy performance analytics

---

## 🔮 Future Enhancements

- **Multi-Account Support** - Manage multiple Reddit accounts
- **Virality Scoring** - Predict suggestion success probability
- **A/B Testing** - Compare different suggestion strategies
- **Browser Extension** - Generate suggestions directly on Reddit
- **Platform Expansion** - Twitter, LinkedIn, HackerNews (all manual posting)
- **ML Training** - Learn from your successful manually-posted replies
- **Team Features** - Collaborate on reply suggestions (SaaS pivot)
- **Suggestion History** - Search and reuse past successful suggestions

---

## 🐳 Deployment

### Local Development
```bash
# Clone repo
git clone <repo-url>
cd reddit_intelli_assistant

# Setup environment
cp .env.example .env
# Edit .env with your API keys

# Start services
docker-compose up -d

# Run migrations
docker-compose exec backend alembic upgrade head

# Access
# Frontend: http://localhost:3000
# Backend: http://localhost:8000
# API Docs: http://localhost:8000/docs
```

### Production
- **Backend**: Deploy to AWS ECS, GCP Cloud Run, or Hetzner VPS
- **Frontend**: Deploy to Vercel (automatic Next.js optimization)
- **Database**: Managed PostgreSQL (AWS RDS, Supabase, Neon)
- **Secrets**: AWS Secrets Manager or environment variables
- **Caching**: Redis for session management and API response caching

---

## 📝 Environment Variables

```bash
# .env.example

# Database
DATABASE_URL=postgresql://user:pass@localhost:5432/reddit_intelli

# Reddit API
REDDIT_CLIENT_ID=your_client_id
REDDIT_CLIENT_SECRET=your_client_secret
REDDIT_REDIRECT_URI=http://localhost:8000/auth/callback
REDDIT_USER_AGENT=RedditIntelliAssistant/1.0

# Google Gemini AI
GEMINI_API_KEY=your_gemini_api_key_here
# Get free API key: https://aistudio.google.com/app/apikey

# Backend
BACKEND_URL=http://localhost:8000
SECRET_KEY=your-secret-key-here

# Frontend (Next.js)
NEXT_PUBLIC_APP_URL=http://localhost:3000
```

---

## 🧪 Testing

```bash
# Backend tests
cd backend
pytest tests/ -v

# Frontend tests
cd frontend
npm test

# E2E tests
npm run test:e2e
```

---

## 📄 License

MIT

---

## 🤝 Contributing

This is a personal project, but feel free to fork and adapt for your own use!

---

**Ready to build?** Start with Phase 1 and work through the roadmap systematically.
