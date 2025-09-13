import base64
import httpx
from fastapi import FastAPI, HTTPException, Depends
from pydantic import BaseModel
from typing import Optional, List, Dict, Any
import logging
from functools import lru_cache
from dotenv import load_dotenv
import os

# Load environment variables from .env file
load_dotenv()

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(
    title="Twitter User Timeline API",
    description="FastAPI server to retrieve tweets from specific Twitter users",
    version="1.0.0"
)

# Pydantic models
class TwitterConfig(BaseModel):
    consumer_key: str
    consumer_secret: str

class Tweet(BaseModel):
    id: str
    text: str
    created_at: str
    author: Optional[Dict[str, Any]] = None
    public_metrics: Optional[Dict[str, int]] = None

class UserTimelineResponse(BaseModel):
    tweets: List[Tweet]
    user_info: Optional[Dict[str, Any]] = None
    meta: Optional[Dict[str, Any]] = None

class TwitterClient:
    def __init__(self, consumer_key: str, consumer_secret: str):
        self.consumer_key = consumer_key
        self.consumer_secret = consumer_secret
        self.bearer_token: Optional[str] = None
        self.base_url = "https://api.twitter.com"
    
    def _encode_credentials(self) -> str:
        """Encode consumer key and secret for Bearer Token request"""
        # URL encode (though typically not needed for these values)
        key = self.consumer_key
        secret = self.consumer_secret
        
        # Concatenate with colon
        credentials = f"{key}:{secret}"
        
        # Base64 encode
        encoded = base64.b64encode(credentials.encode()).decode()
        return encoded
    
    async def get_bearer_token(self) -> str:
        """Obtain Bearer Token using OAuth 2.0 Client Credentials flow"""
        if self.bearer_token:
            return self.bearer_token
        
        encoded_credentials = self._encode_credentials()
        
        headers = {
            "Authorization": f"Basic {encoded_credentials}",
            "Content-Type": "application/x-www-form-urlencoded;charset=UTF-8"
        }
        
        data = "grant_type=client_credentials"
        
        async with httpx.AsyncClient() as client:
            try:
                response = await client.post(
                    f"{self.base_url}/oauth2/token",
                    headers=headers,
                    content=data
                )
                response.raise_for_status()
                
                token_data = response.json()
                if token_data.get("token_type") != "bearer":
                    raise HTTPException(status_code=400, detail="Invalid token type received")
                
                self.bearer_token = token_data["access_token"]
                logger.info("Successfully obtained Bearer Token")
                return self.bearer_token
                
            except httpx.HTTPStatusError as e:
                logger.error(f"Failed to obtain Bearer Token: {e.response.text}")
                raise HTTPException(status_code=e.response.status_code, detail="Failed to authenticate with Twitter")
    
    async def get_user_tweets(
        self, 
        username: str, 
        max_results: int = 10,
        tweet_fields: str = "id,text,created_at,public_metrics",
        user_fields: str = "id,name,username,verified"
    ) -> Dict[str, Any]:
        """Get tweets from a specific user using Twitter API v2"""
        bearer_token = await self.get_bearer_token()
        
        headers = {
            "Authorization": f"Bearer {bearer_token}",
            "User-Agent": "Twitter FastAPI Client v1.0"
        }
        
        # First, get the user ID from username
        user_response = await self._get_user_by_username(username, headers)
        if not user_response or not user_response.get("data"):
            raise HTTPException(status_code=404, detail=f"User '{username}' not found")
        
        user_id = user_response["data"]["id"]
        user_info = user_response["data"]
        
        # Now get the user's tweets
        params = {
            "max_results": min(max_results, 100),  # Twitter API limit
            "tweet.fields": tweet_fields,
            "user.fields": user_fields,
            "expansions": "author_id"
        }
        
        async with httpx.AsyncClient() as client:
            try:
                response = await client.get(
                    f"{self.base_url}/2/users/{user_id}/tweets",
                    headers=headers,
                    params=params
                )
                response.raise_for_status()
                return {
                    **response.json(),
                    "user_info": user_info
                }
                
            except httpx.HTTPStatusError as e:
                logger.error(f"Failed to get user tweets: {e.response.text}")
                if e.response.status_code == 401:
                    raise HTTPException(status_code=401, detail="Invalid or expired token")
                elif e.response.status_code == 403:
                    raise HTTPException(status_code=403, detail="Access denied - check if user exists and is public")
                elif e.response.status_code == 429:
                    raise HTTPException(status_code=429, detail="Rate limit exceeded")
                else:
                    raise HTTPException(status_code=e.response.status_code, detail="Failed to retrieve tweets")
    
    async def _get_user_by_username(self, username: str, headers: Dict[str, str]) -> Dict[str, Any]:
        """Get user information by username"""
        async with httpx.AsyncClient() as client:
            response = await client.get(
                f"{self.base_url}/2/users/by/username/{username}",
                headers=headers
            )
            response.raise_for_status()
            return response.json()

# Global Twitter client instance
twitter_client: Optional[TwitterClient] = None

@lru_cache()
def get_twitter_config() -> TwitterConfig:
    """Get Twitter configuration from environment variables"""
    consumer_key = os.getenv("TWITTER_CONSUMER_KEY")
    consumer_secret = os.getenv("TWITTER_CONSUMER_SECRET")
    
    if not consumer_key or not consumer_secret:
        raise HTTPException(
            status_code=500, 
            detail="Twitter credentials not configured. Set TWITTER_CONSUMER_KEY and TWITTER_CONSUMER_SECRET environment variables."
        )
    
    return TwitterConfig(consumer_key=consumer_key, consumer_secret=consumer_secret)

def get_twitter_client() -> TwitterClient:
    """Dependency to get Twitter client instance"""
    global twitter_client
    if not twitter_client:
        config = get_twitter_config()
        twitter_client = TwitterClient(
            config.consumer_key,
            config.consumer_secret
        )
    return twitter_client

# API Endpoints
@app.get("/")
async def root():
    """Root endpoint with API information"""
    return {
        "message": "Twitter User Timeline API",
        "version": "1.0.0",
        "endpoints": {
            "get_user_tweets": "/tweets/{username}",
            "health": "/health"
        }
    }

@app.get("/health")
async def health_check():
    """Health check endpoint"""
    return {"status": "healthy", "service": "twitter-api"}

@app.get("/tweets/{username}", response_model=UserTimelineResponse)
async def get_user_tweets(
    username: str,
    max_results: int = 10,
    tweet_fields: str = "id,text,created_at,public_metrics",
    user_fields: str = "id,name,username,verified",
    client: TwitterClient = Depends(get_twitter_client)
):
    """
    Retrieve tweets from a specific Twitter user
    
    Args:
        username: Twitter username (without @)
        max_results: Number of tweets to retrieve (max 100)
        tweet_fields: Comma-separated list of tweet fields to include
        user_fields: Comma-separated list of user fields to include
    
    Returns:
        UserTimelineResponse containing tweets and user information
    """
    try:
        # Remove @ symbol if present
        username = username.lstrip('@')
        
        # Validate max_results
        if max_results < 1 or max_results > 100:
            raise HTTPException(status_code=400, detail="max_results must be between 1 and 100")
        
        data = await client.get_user_tweets(
            username=username,
            max_results=max_results,
            tweet_fields=tweet_fields,
            user_fields=user_fields
        )
        
        # Process the response
        tweets = []
        if data.get("data"):
            for tweet in data["data"]:
                tweets.append(Tweet(
                    id=tweet["id"],
                    text=tweet["text"],
                    created_at=tweet["created_at"],
                    public_metrics=tweet.get("public_metrics", {})
                ))
        
        return UserTimelineResponse(
            tweets=tweets,
            user_info=data.get("user_info"),
            meta=data.get("meta", {})
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Unexpected error: {str(e)}")
        raise HTTPException(status_code=500, detail="Internal server error")

@app.post("/invalidate-token")
async def invalidate_bearer_token(client: TwitterClient = Depends(get_twitter_client)):
    """
    Invalidate the current Bearer Token
    """
    if not client.bearer_token:
        raise HTTPException(status_code=400, detail="No active token to invalidate")
    
    encoded_credentials = client._encode_credentials()
    headers = {
        "Authorization": f"Basic {encoded_credentials}",
        "Content-Type": "application/x-www-form-urlencoded"
    }
    
    data = f"access_token={client.bearer_token}"
    
    async with httpx.AsyncClient() as client_http:
        try:
            response = await client_http.post(
                f"{client.base_url}/oauth2/invalidate_token",
                headers=headers,
                content=data
            )
            response.raise_for_status()
            
            # Clear the stored token
            client.bearer_token = None
            
            return {"message": "Token invalidated successfully"}
            
        except httpx.HTTPStatusError as e:
            logger.error(f"Failed to invalidate token: {e.response.text}")
            raise HTTPException(status_code=e.response.status_code, detail="Failed to invalidate token")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)