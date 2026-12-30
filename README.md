# NewsSwarm

**Turns today's political headlines into draft tweets for the countries your followers live in.**

NewsSwarm is a Flask web app. It estimates where a Twitter/X account's followers are, finds recent political news for those countries, ranks the headlines by urgency, and uses Llama 3.3 70B to write a draft tweet for each one. Nothing is posted unless a person clicks to post it.

> **Status:** prototype. Finding news, ranking it, drafting tweets and demo mode are built. Posting from the web page has a known bug. See [Known issues](#known-issues).

## Features

- **Follower map:** counts followers by country, using the location text on their profiles
- **Six countries:** India, UK, UAE, USA, Australia and Canada
- **News search:** looks for articles from the last 5 hours, then searches without a time limit if it finds none
- **Priority ranking:** sorts headlines into high, medium and low using keywords
- **Four writing styles:** viral, urgent, analytical and conversational
- **Live progress:** each headline and draft appears as soon as it is ready
- **Review queue:** read, copy or post each draft
- **Demo mode:** try it without Twitter keys, using sample follower data

## How it works

```mermaid
flowchart LR
    A[Follower<br/>analysis] -->|top countries| B[News<br/>search]
    B --> C[Priority<br/>ranking]
    C --> D[Tweet<br/>writing]
    D --> E[Person<br/>reviews]
    E --> F[Posting]
```

| Step | What it does | How |
|---|---|---|
| 1. Follower analysis | Reads up to 1,000 followers and matches their location to a country | Twitter API v2 and keyword matching |
| 2. News search | Finds English political articles for each country and keeps results for 10 minutes | NewsAPI |
| 3. Priority ranking | Marks a headline high (such as "election" or "crisis"), medium ("policy", "minister") or low | Keyword rules |
| 4. Tweet writing | Writes one tweet per headline in the chosen style, told to stay factual and under 220 characters | Llama 3.3 70B on Groq |
| 5. Review | Shows each draft beside its headline, source and link | Web page |
| 6. Posting | Sends approved tweets, waiting 1.5 seconds between them | Twitter API v2 |

**Where AI is used:** only step 4. The other steps are ordinary code, which makes them cheaper and easier to check. If Groq is unavailable, the app uses the headline itself as the draft.

## Tech stack

| Part | Tools |
|---|---|
| Backend | Python, Flask, Gunicorn |
| AI | Groq API, `llama-3.3-70b-versatile` |
| Data | NewsAPI, Twitter API v2 through Tweepy |
| Frontend | HTML, CSS and JavaScript in one page |
| Live updates | Server-Sent Events |
| Deployment | Railway or Render |

## Run it locally

You need Python 3, a [Groq API key](https://console.groq.com/keys) and a [NewsAPI key](https://newsapi.org).

```bash
git clone https://github.com/Jananiksha/Newswarm.git
cd Newswarm/newsswarm
python -m venv .venv
.venv\Scripts\activate          # Windows
# source .venv/bin/activate     # macOS or Linux
pip install -r requirements.txt
```

Set your keys and start the app.

**Windows PowerShell**

```powershell
$env:NEWS_API_KEY = "your NewsAPI key"
$env:GROQ_API_KEY = "your Groq key"
python app.py
```

**macOS or Linux**

```bash
export NEWS_API_KEY="your NewsAPI key"
export GROQ_API_KEY="your Groq key"
python app.py
```

Open http://localhost:5000 and choose **Use demo mode**.

## Settings

| Variable | Needed | Purpose |
|---|---|---|
| `NEWS_API_KEY` | Yes | Searching for news |
| `GROQ_API_KEY` | Yes | Writing tweets. Without it, drafts are just the headline |
| `PORT` | No | Port to run on, 5000 by default |

**Never put keys in the code or commit them.** The `.gitignore` file leaves out `.env` files.

### Twitter keys

Follower analysis and posting need four values from the Twitter developer portal: API key, API secret, access token and access token secret. You enter them on the setup screen. Posting needs write permission, and reading followers depends on your Twitter API plan.

The keys stay in the browser tab's memory and are sent to the server with each request that needs them. The app does not save or log them. Only enter them on a copy you run yourself or trust, and over HTTPS.

## Deploy

The app is in the `newsswarm` folder, so set that as the **root directory** on either service, and add `NEWS_API_KEY` and `GROQ_API_KEY` as environment variables.

- **Railway:** create a project from the GitHub repo. `railway.json` contains the start command.
- **Render:** create a web service with:
  - Build command: `pip install -r requirements.txt`
  - Start command: `gunicorn app:app --workers 2 --timeout 120 --bind 0.0.0.0:$PORT`

There is no login, so anyone with the link can use up your Groq and NewsAPI limits.

## API

| Method | Path | Purpose |
|---|---|---|
| GET | `/` | The web page |
| POST | `/api/analyse-followers` | Follower countries, or sample data if no Twitter keys are sent |
| POST | `/api/generate-tweets` | Streams headlines and drafts |
| POST | `/api/post-tweet` | Posts one tweet |
| POST | `/api/post-all` | Posts several tweets |
| GET | `/api/status` | Fixed status text, not a real health check |

Example request:

```bash
curl -N -X POST http://localhost:5000/api/generate-tweets \
  -H "Content-Type: application/json" \
  -d '{"countries": ["UK", "India"], "tone": "analytical", "max_per_country": 2}'
```

## Known issues

- **Posting from the web page fails** with "Twitter keys not configured". The page sends the keys as `ck`, `cs`, `at` and `ats`, but the server expects `consumer_key`, `consumer_secret`, `access_token` and `access_token_secret`.
- **Sample data can look real.** If none of an account's followers list a location the app recognises, it shows sample country numbers without saying so.
- **The "virality score" is not a prediction.** It comes from the priority, the style and a small random-looking amount.
- **Some news is not political.** A filter for this exists in the code but is not used yet.
- **Keyword ranking makes mistakes.** "Award winners" is marked high priority because "award" contains "war".

## Responsible use

Automated political content can mislead people, so please keep in mind:

- **A person should check every tweet.** The model only sees the headline, not the article, and it can still get facts wrong.
- **Read the source first.** Each draft links to its article.
- **"BREAKING" is chosen by a keyword,** not by an editor. Remove it when it isn't true.
- **Follow the platform's automation rules,** and be open about using AI.

## Project structure

```
Newswarm/
├── README.md
├── .gitignore
└── newsswarm/
    ├── app.py               Backend: news, ranking, writing and posting
    ├── templates/
    │   └── index.html       Web page
    ├── requirements.txt     Python packages
    ├── Procfile             Start command
    └── railway.json         Railway settings
```

## What's next

- Fix posting from the web page and add tests
- Label sample data clearly
- Match whole words when ranking headlines, and turn on the politics filter
- Give the model the article summary, and check drafts against it
- Replace the virality score with real engagement data, or remove it

## Maintainer

**Jananiksha Prabhakaran**, [github.com/Jananiksha](https://github.com/Jananiksha)
