# Twitter Server API

A FastAPI-based Python server that retrieves tweets from specific Twitter users using the Twitter API v2.

## Features

- Fetch tweets from any public Twitter user
- OAuth 2.0 authentication with Twitter API
- Rate limiting and error handling
- FastAPI with automatic API documentation
- Health check endpoints

## ⚠️ Rate Limits

**Important:** This server uses Twitter API v2 with a rate limit of **100 tweets per month** for basic access. Please be mindful of your usage to avoid exceeding limits.

## Setup

### 1. Install Dependencies

```bash
pip install fastapi uvicorn httpx python-dotenv pydantic
```

### 2. Environment Variables

Create a `.env` file in the project root with your Twitter API credentials:

```env
TWITTER_CONSUMER_KEY=your_consumer_key_here
TWITTER_CONSUMER_SECRET=your_consumer_secret_here
```

**Note:** The `TWITTER_CONSUMER_KEY` and `TWITTER_CONSUMER_SECRET` work as Consumer Key and Consumer Secret respectively from your Twitter Developer Account.

### 3. Getting Twitter API Credentials

1. Go to the [Twitter Developer Portal](https://developer.twitter.com/en/portal/dashboard)
2. Create a new app or use an existing one
3. Navigate to your app's "Keys and Tokens" section
4. Copy the **API Key** (use as `TWITTER_CONSUMER_KEY`)
5. Copy the **API Key Secret** (use as `TWITTER_CONSUMER_SECRET`)

## Running the Application

### Development Mode

```bash
python main.py
```

### Production Mode

```bash
uvicorn main:app --host 0.0.0.0 --port 8000
```

The server will start on `http://localhost:8000`

## API Endpoints

### Get User Tweets
```
GET /tweets/{username}
```

Parameters:
- `username`: Twitter username (without @)
- `max_results`: Number of tweets to retrieve (1-100, default: 10)
- `tweet_fields`: Tweet fields to include (default: "id,text,created_at,public_metrics")
- `user_fields`: User fields to include (default: "id,name,username,verified")

Example:
```bash
curl http://localhost:8000/tweets/elonmusk?max_results=5
```

### Health Check
```
GET /health
```

### API Documentation
```
GET /docs
```
Interactive API documentation (Swagger UI)

### Root
```
GET /
```
Basic API information

## Response Format

```json
{
  "tweets": [
    {
      "id": "1234567890",
      "text": "Tweet content here",
      "created_at": "2024-01-01T12:00:00.000Z",
      "public_metrics": {
        "retweet_count": 10,
        "like_count": 50,
        "reply_count": 5,
        "quote_count": 2
      }
    }
  ],
  "user_info": {
    "id": "123456",
    "name": "User Name",
    "username": "username",
    "verified": false
  },
  "meta": {
    "result_count": 5
  }
}
```

## Error Handling

The API handles common errors:
- 401: Invalid or expired token
- 403: Access denied (private account or user doesn't exist)
- 404: User not found
- 429: Rate limit exceeded
- 500: Server error

## Additional Notes

- The server automatically obtains and manages OAuth 2.0 Bearer tokens
- Bearer tokens are cached to minimize API calls
- All endpoints include proper logging and error handling
- The server supports CORS for web applications