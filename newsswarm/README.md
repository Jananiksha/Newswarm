# NewsSwarm — Political Twitter Agent

AI-powered political news swarm that:
1. Reads your Twitter follower geography
2. Fetches real political news per country via NewsAPI
3. Writes geo-targeted tweets via Groq AI (Llama 3)
4. Posts directly to your Twitter account


## Run locally

```bash
pip install -r requirements.txt
python app.py
# open http://localhost:5000
```

---

## Deploy to Railway (recommended — free)

1. Go to https://railway.app
2. Click "New Project" → "Deploy from GitHub repo"
3. Push this folder to a GitHub repo first:
   ```bash
   git init
   git add .
   git commit -m "NewsSwarm deploy"
   gh repo create newsswarm --public --push
   ```
4. Connect Railway to that repo
5. Railway auto-detects Python and deploys
6. You get a live URL like: https://newsswarm.up.railway.app

---

## Deploy to Render (also free)

1. Go to https://render.com
2. New → Web Service → connect GitHub repo
3. Build command: `pip install -r requirements.txt`
4. Start command: `gunicorn app:app --workers 2 --timeout 120`
5. Deploy — get live URL in 2 minutes

---

## Twitter API keys (when mentor gives them)

Enter them in the setup screen when you open the app:
- API Key (Consumer Key)
- API Secret (Consumer Secret)  
- Access Token
- Access Token Secret

The app will:
1. Authenticate with Twitter
2. Fetch your follower list
3. Map followers by country
4. Pre-select top countries for news
5. Generate and post tweets

---

## How the follower analysis works

Twitter API endpoint: GET /2/users/:id/followers
- Returns list of followers with their profile data
- Each profile has a "location" field (text, e.g. "Mumbai, India")
- We scan for country keywords (india, uk, dubai, etc.)
- Count by country → rank descending
- Top 3 countries become active news feeds

No AI needed for this step. It's just counting.
AI (Groq Llama 3) is only used to write the tweets.

---

## File structure

```
newsswarm/
├── app.py              — Flask backend (all API logic)
├── requirements.txt    — Python dependencies  
├── Procfile            — For Railway/Heroku
├── railway.json        — Railway config
├── README.md           — This file
└── templates/
    └── index.html      — Full website frontend
```
