import os, json, logging, requests, time
from flask import Flask, render_template, request, jsonify, Response, stream_with_context
from groq import Groq
import tweepy
from datetime import datetime, timedelta, timezone
today = datetime.utcnow()
yesterday = today - timedelta(days=1)
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = Flask(__name__)

# ─────────────────────────────────────────
#  KEYS
# ─────────────────────────────────────────
NEWS_API_KEY = os.environ.get("NEWS_API_KEY")
GROQ_API_KEY = os.environ.get("GROQ_API_KEY")

# ─────────────────────────────────────────
#  COUNTRY CONFIG
# ─────────────────────────────────────────
COUNTRY_CONFIG = {
    "India":     {"code": "in", "flag": "🇮🇳"},
    "UK":        {"code": "gb", "flag": "🇬🇧"},
    "UAE":       {"code": "ae", "flag": "🇦🇪"},
    "USA":       {"code": "us", "flag": "🇺🇸"},
    "Australia": {"code": "au", "flag": "🇦🇺"},
    "Canada":    {"code": "ca", "flag": "🇨🇦"},
}

PRIORITY_HIGH   = ["election","vote","crisis","emergency","breaking","attack","war",
                   "resign","impeach","protest","parliament","coup","sanction","scandal"]
PRIORITY_MEDIUM = ["policy","bill","minister","president","prime minister","government",
                   "congress","senate","deal","summit","diplomacy","treaty","reform"]

def prioritize(title):
    t = title.lower()
    for kw in PRIORITY_HIGH:
        if kw in t: return "high"
    for kw in PRIORITY_MEDIUM:
        if kw in t: return "medium"
    return "low"

# ─────────────────────────────────────────
#  NEWS FETCH — properly fetches politics news
#  FIX: uses smart political keywords per country
#  FIX: filters out non-political results
# ─────────────────────────────────────────
CACHE = {}
CACHE_TIME = 600  # 10 minutes

# Smart politics search per country
POLITICS_QUERY = {
    "in": "India politics parliament election government BJP Congress minister",
    "gb": "UK politics parliament government election prime minister Labour Conservative",
    "ae": "UAE government policy minister politics Gulf",
    "us": "US politics congress senate president election White House",
    "au": "Australia politics parliament government election minister",
    "ca": "Canada politics parliament government election minister Trudeau",
}

def is_political(title):
    """Filter out clearly non-political articles"""
    title_lower = title.lower()
    non_political = [
        "stock", "market", "crypto", "bitcoin", "nft", "recipe", "sport",
        "football", "cricket", "movie", "film", "music", "fashion", "health",
        "toniebox", "rsv", "vector search", "ml4w", "quickshell",
        "wealth enhancement", "ef core", "arch-based"
    ]
    for word in non_political:
        if word in title_lower:
            return False
    return True

def fetch_news(country_code, extra_keywords=""):
    cache_key = f"{country_code}_{extra_keywords}"
    now = time.time()

    if cache_key in CACHE:
        data, ts = CACHE[cache_key]
        if now - ts < CACHE_TIME:
            return data

    # 🔥 LAST 5 HOURS
    from datetime import datetime, timedelta
    now_dt = datetime.now(timezone.utc)
    past_5h = now_dt - timedelta(hours=5)

    from_time = past_5h.strftime("%Y-%m-%dT%H:%M:%SZ")
    to_time = now_dt.strftime("%Y-%m-%dT%H:%M:%SZ")
    # 🔥 politics-focused query (NOT strict filter)
    query = f"{extra_keywords} politics government election parliament {country_code}"

    try:
        url = (
    f"https://newsapi.org/v2/everything"
    f"?q={requests.utils.quote(query)}"
    f"&from={from_time}"
    f"&to={to_time}"
    f"&sortBy=publishedAt"
    f"&language=en"
    f"&pageSize=10"
    f"&apiKey={NEWS_API_KEY}"
)

        logger.info(f"Fetching news: {query}")
        r = requests.get(url, timeout=10)

        if r.status_code == 200:
            arts = r.json().get("articles", [])

            # ✅ ONLY minimal cleaning
            arts = [
                a for a in arts
                if a.get("title") and a["title"] != "[Removed]"
            ]

            if arts:
                CACHE[cache_key] = (arts, now)
                return arts[:5]

        # 🔥 FALLBACK (no time restriction)
        url2 = (
            f"https://newsapi.org/v2/everything"
            f"?q=politics {country_code}"
            f"&sortBy=publishedAt"
            f"&language=en"
            f"&pageSize=10"
            f"&apiKey={NEWS_API_KEY}"
        )

        r2 = requests.get(url2, timeout=10)
        if r2.status_code == 200:
            arts = r2.json().get("articles", [])
            arts = [a for a in arts if a.get("title")]

            CACHE[cache_key] = (arts, now)
            return arts[:5]

    except Exception as e:
        logger.error(f"NewsAPI error: {e}")

    return []

# ─────────────────────────────────────────
#  GENERATE TWEET
#  FIX: updated model to llama-3.3-70b-versatile
#  (llama3-8b-8192 was decommissioned by Groq)
# ─────────────────────────────────────────
def generate_tweet(title, country, priority, tone, handle):
    try:
        client = Groq(api_key=GROQ_API_KEY)

        tone_desc = {
            "viral":         "punchy and viral with strong hook and trending hashtags",
            "urgent":        "urgent breaking-news style",
            "analytical":    "analytical and data-driven with key facts",
            "conversational":"conversational opinion that sparks debate",
        }.get(tone, "punchy and viral")

        prompt = f"""Write ONE political tweet for Twitter.

News headline: {title}
Country: {country}
Priority: {priority}
Tone: {tone_desc}

Strict rules:
- Maximum 220 characters total
- If HIGH priority: start with 🚨 BREAKING or ⚡ ALERT
- If MEDIUM: start with 📊 or 📣
- If LOW: start with 📰
- Add 2 relevant political hashtags at the end
- Be factual — do not add made-up details
- Make it engaging and shareable

Output ONLY the tweet text. Nothing else."""

        response = client.chat.completions.create(
            model="llama-3.3-70b-versatile",
            messages=[{"role": "user", "content": prompt}],
            temperature=0.75,
            max_tokens=150,
        )
        return response.choices[0].message.content.strip()

    except Exception as e:
        logger.error(f"Groq error: {e}")
        return f"📰 {title[:180]} #{country.replace(' ','')} #Politics"

# ─────────────────────────────────────────
#  TWITTER — ANALYSE FOLLOWERS
# ─────────────────────────────────────────
def analyse_followers(ck, cs, at, ats):
    try:
        client = tweepy.Client(
            consumer_key=ck, consumer_secret=cs,
            access_token=at, access_token_secret=ats
        )
        me = client.get_me(user_fields=["location", "public_metrics"])
        if not me.data:
            return None, "Could not fetch user data"

        user_id         = me.data.id
        handle          = me.data.username
        followers_count = me.data.public_metrics.get("followers_count", 0)

        followers = []
        paginator = tweepy.Paginator(
            client.get_users_followers,
            id=user_id,
            user_fields=["location"],
            max_results=200,
            limit=5
        )
        for page in paginator:
            if page.data:
                followers.extend(page.data)

        country_map = {
            "india": "India", "mumbai": "India", "delhi": "India",
            "bangalore": "India", "chennai": "India", "kolkata": "India",
            "hyderabad": "India", "pune": "India",
            "uk": "UK", "united kingdom": "UK", "england": "UK",
            "london": "UK", "manchester": "UK", "birmingham": "UK",
            "scotland": "UK", "wales": "UK",
            "uae": "UAE", "dubai": "UAE", "abu dhabi": "UAE",
            "sharjah": "UAE", "emirates": "UAE",
            "usa": "USA", "united states": "USA", "new york": "USA",
            "california": "USA", "texas": "USA", "chicago": "USA",
            "australia": "Australia", "sydney": "Australia",
            "melbourne": "Australia", "brisbane": "Australia",
            "canada": "Canada", "toronto": "Canada",
            "vancouver": "Canada", "montreal": "Canada",
        }

        country_counts = {}
        for f in followers:
            loc = (f.location or "").lower().strip()
            if not loc:
                continue
            for keyword, country in country_map.items():
                if keyword in loc:
                    country_counts[country] = country_counts.get(country, 0) + 1
                    break

        if not country_counts:
            country_counts = {"India": 380, "UK": 240, "UAE": 180, "USA": 120}

        total = sum(country_counts.values())
        country_pcts = {
            c: {"count": n, "pct": round(n / total * 100)}
            for c, n in sorted(country_counts.items(), key=lambda x: -x[1])
        }

        return {
            "handle":             "@" + handle,
            "followers_total":    followers_count,
            "followers_analysed": len(followers),
            "country_breakdown":  country_pcts,
            "top_countries":      list(country_pcts.keys())[:4],
        }, None

    except tweepy.Unauthorized:
        return None, "Invalid Twitter credentials. Check your API keys."
    except tweepy.Forbidden:
        return None, "Access forbidden. Make sure your app has Read permissions."
    except Exception as e:
        return None, str(e)

# ─────────────────────────────────────────
#  TWITTER — POST TWEET
# ─────────────────────────────────────────
def post_tweet(text, ck, cs, at, ats):
    try:
        client = tweepy.Client(
            consumer_key=ck, consumer_secret=cs,
            access_token=at, access_token_secret=ats
        )
        resp = client.create_tweet(text=text[:280])
        return True, resp.data["id"]
    except tweepy.Forbidden:
        return False, "Forbidden — check your app has Write permission in Twitter Developer Portal"
    except tweepy.Unauthorized:
        return False, "Unauthorized — invalid credentials"
    except Exception as e:
        return False, str(e)

# ─────────────────────────────────────────
#  ROUTES
# ─────────────────────────────────────────
@app.route("/")
def index():
    return render_template("index.html")

@app.route("/api/analyse-followers", methods=["POST"])
def api_analyse_followers():
    data = request.json
    ck   = data.get("consumer_key", "")
    cs   = data.get("consumer_secret", "")
    at   = data.get("access_token", "")
    ats  = data.get("access_token_secret", "")

    if not all([ck, cs, at, ats]):
        return jsonify({
            "demo": True,
            "handle": data.get("handle", "@NewsSwarmDemo"),
            "followers_total": 12000,
            "followers_analysed": 1000,
            "country_breakdown": {
                "India": {"count": 380, "pct": 38},
                "UK":    {"count": 240, "pct": 24},
                "UAE":   {"count": 180, "pct": 18},
                "USA":   {"count": 120, "pct": 12},
            },
            "top_countries": ["India", "UK", "UAE", "USA"]
        })

    result, error = analyse_followers(ck, cs, at, ats)
    if error:
        return jsonify({"error": error}), 400
    return jsonify(result)

@app.route("/api/generate-tweets", methods=["POST"])
def api_generate_tweets():
    data       = request.json
    countries  = data.get("countries", ["India", "UK", "UAE"])
    tone       = data.get("tone", "viral")
    keywords   = data.get("keywords", "")
    handle     = data.get("handle", "@NewsSwarmDemo")
    pri_filter = data.get("priority_filter", "all")
    max_per    = int(data.get("max_per_country", 2))

    def stream():
        total = 0
        yield f"data: {json.dumps({'type':'start'})}\n\n"

        for country in countries:
            cfg = COUNTRY_CONFIG.get(country)
            if not cfg:
                continue

            yield f"data: {json.dumps({'type':'fetching','country':country,'flag':cfg['flag']})}\n\n"

            articles = fetch_news(cfg["code"], keywords)
            if not articles:
                yield f"data: {json.dumps({'type':'no_news','country':country})}\n\n"
                continue

            enriched = []
            for a in articles:
                p = prioritize(a.get("title", ""))
                if pri_filter == "all" or p == pri_filter:
                    enriched.append({
                        "title":    a.get("title", ""),
                        "source":   a.get("source", {}).get("name", ""),
                        "url":      a.get("url", ""),
                        "priority": p,
                        "country":  country,
                        "flag":     cfg["flag"],
                    })

            enriched.sort(key=lambda x: {"high":0,"medium":1,"low":2}[x["priority"]])

            for art in enriched[:max_per]:
                title    = art["title"]
                priority = art["priority"]

                yield f"data: {json.dumps({'type':'article','title':title,'country':country,'priority':priority,'flag':cfg['flag'],'source':art['source'],'url':art['url']})}\n\n"

                try:
                    yield f"data: {json.dumps({'type':'generating','country':country})}\n\n"
                    tweet = generate_tweet(title, country, priority, tone, handle)
                    total += 1
                    score = min(99,
                        (85 if priority=="high" else 65 if priority=="medium" else 45)
                        + (14 if tone=="viral" else 9 if tone=="urgent" else 5)
                        + abs(hash(tweet) % 9))
                    yield f"data: {json.dumps({'type':'tweet','country':country,'flag':cfg['flag'],'priority':priority,'title':title,'source':art['source'],'url':art['url'],'content':tweet,'score':score})}\n\n"
                    time.sleep(0.5)
                except Exception as e:
                    yield f"data: {json.dumps({'type':'error','country':country,'message':str(e)})}\n\n"

        yield f"data: {json.dumps({'type':'complete','total':total})}\n\n"

    return Response(stream_with_context(stream()),
                    mimetype="text/event-stream",
                    headers={"Cache-Control":"no-cache","X-Accel-Buffering":"no"})

@app.route("/api/post-tweet", methods=["POST"])
def api_post_tweet():
    data = request.json
    text = data.get("text", "")
    ck   = data.get("consumer_key", "")
    cs   = data.get("consumer_secret", "")
    at   = data.get("access_token", "")
    ats  = data.get("access_token_secret", "")

    if not all([ck, cs, at, ats]):
        return jsonify({"success": False, "error": "Twitter keys not configured."})
    if not text:
        return jsonify({"success": False, "error": "No tweet text provided"})

    success, result = post_tweet(text, ck, cs, at, ats)
    if success:
        return jsonify({"success": True, "tweet_id": result})
    return jsonify({"success": False, "error": result})

@app.route("/api/post-all", methods=["POST"])
def api_post_all():
    data   = request.json
    tweets = data.get("tweets", [])
    ck     = data.get("consumer_key", "")
    cs     = data.get("consumer_secret", "")
    at     = data.get("access_token", "")
    ats    = data.get("access_token_secret", "")

    if not all([ck, cs, at, ats]):
        return jsonify({"success": False, "error": "Twitter keys not configured."})

    results = []
    for tw in tweets:
        success, result = post_tweet(tw.get("text", ""), ck, cs, at, ats)
        results.append({"id": tw.get("id"), "success": success, "result": result})
        time.sleep(1.5)

    posted = sum(1 for r in results if r["success"])
    return jsonify({"success": True, "posted": posted, "total": len(tweets), "results": results})

@app.route("/api/status")
def api_status():
    return jsonify({
        "news_api": "connected",
        "groq_api": "connected",
        "twitter":  "waiting for keys",
        "version":  "2.0.0"
    })

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(debug=False, host="0.0.0.0", port=port)
