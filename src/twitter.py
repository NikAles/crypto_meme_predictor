"""
src/twitter.py — Twitter / X metrics scraper using twikit.

Supports three link types:
    - Post      (twitter.com/user/status/ID)
    - Community (twitter.com/i/communities/ID)
    - User      (twitter.com/user)
"""
import re
import asyncio
import aiohttp
from datetime import datetime, timezone


async def get_twitter_metrics(
    token_uri: str,
    token_address: str,
    twitters: list,
    twitter_index: int,
    max_tweets: int = 20,
) -> dict:
    """Fetch Twitter engagement metrics for a token's linked account/post."""

    metrics = {
        "username_or_post":           None,
        "twitter_type":               None,  # 0=community, 1=post, 2=user
        "followers":                  None,
        "following":                  None,
        "tweet_count_sample":         0,
        "account_age_days":           None,
        "last_post_mentions_token":   False,
        "token_in_profile_description": False,
        "sum_likes_last_3":           0,
        "sum_retweets_last_3":        0,
        "sum_replies_last_3":         0,
        "sum_views_last_3":           0,
        "unique_authors_mentions_token": 0,
        "post_age_minutes":           None,
        "community_members":          None,
    }

    # Fetch token metadata JSON
    data: dict = {}
    if token_uri:
        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(token_uri, timeout=5) as resp:
                    if resp.status == 200:
                        data = await resp.json()
                    else:
                        print(f"[twitter] metadata fetch error {resp.status}: {token_uri}")
        except asyncio.TimeoutError:
            print(f"[twitter] metadata timeout: {token_uri}")
        except Exception as e:
            print(f"[twitter] metadata error: {token_uri} — {e}")

    twitter_url = data.get("twitter")
    if not twitter_url:
        return metrics

    client = twitters[twitter_index % len(twitters)]

    # ── Post ──────────────────────────────────────────────────────────────────
    if "status/" in twitter_url:
        metrics["twitter_type"] = 1
        match = re.search(r"status/(\d+)", twitter_url)
        if not match:
            return metrics
        tweet_id = match.group(1)
        metrics["username_or_post"] = tweet_id
        try:
            tweet = await client.get_tweet_by_id(tweet_id)
            if tweet:
                user = tweet.user
                metrics["followers"] = int(getattr(user, "followers_count", 0) or 0)
                metrics["following"] = int(getattr(user, "following_count", 0) or 0)
                created_dt = datetime.strptime(user.created_at, "%a %b %d %H:%M:%S %z %Y")
                metrics["account_age_days"] = (datetime.now(timezone.utc) - created_dt.replace(tzinfo=timezone.utc)).days
                metrics["sum_likes_last_3"]    = int(getattr(tweet, "favorite_count", 0) or 0)
                metrics["sum_retweets_last_3"] = int(getattr(tweet, "retweet_count", 0) or 0)
                metrics["sum_replies_last_3"]  = int(getattr(tweet, "reply_count", 0) or 0)
                metrics["sum_views_last_3"]    = int(getattr(tweet, "view_count", 0) or 0)
                if getattr(tweet, "created_at", None):
                    tweet_dt = datetime.strptime(tweet.created_at, "%a %b %d %H:%M:%S %z %Y")
                    diff = datetime.now(timezone.utc) - tweet_dt.replace(tzinfo=timezone.utc)
                    metrics["post_age_minutes"] = int(diff.total_seconds() // 60)
                if token_address and token_address in (tweet.full_text or ""):
                    metrics["last_post_mentions_token"] = True
        except Exception as e:
            print(f"[twitter] post error {tweet_id}: {e}")

    # ── Community ─────────────────────────────────────────────────────────────
    elif "/i/communities/" in twitter_url:
        metrics["twitter_type"] = 0
        community_id = twitter_url.split("/")[-1].split("?")[0].strip()
        metrics["username_or_post"] = community_id
        try:
            community = await client.get_community(community_id)
            if community:
                metrics["community_members"] = int(getattr(community, "member_count", 0) or 0)
                created_ts = getattr(community, "created_at", None)
                if created_ts:
                    try:
                        if created_ts > 1e12:
                            created_ts /= 1000
                        created_dt = datetime.fromtimestamp(created_ts, tz=timezone.utc)
                        metrics["account_age_days"] = (datetime.now(timezone.utc) - created_dt).days
                    except Exception as e:
                        print(f"[twitter] community age error {community_id}: {e}")
                posts = await client.get_community_tweets(community_id, tweet_type="Latest", count=max_tweets)
                metrics["tweet_count_sample"] = len(posts)
                for t in posts:
                    try:
                        metrics["sum_likes_last_3"]    += int(getattr(t, "favorite_count", 0) or 0)
                        metrics["sum_retweets_last_3"] += int(getattr(t, "retweet_count", 0) or 0)
                        metrics["sum_replies_last_3"]  += int(getattr(t, "reply_count", 0) or 0)
                        metrics["sum_views_last_3"]    += int(getattr(t, "view_count", 0) or 0)
                    except Exception as e:
                        print(f"[twitter] community post error: {e}")
                if posts and token_address and token_address in (posts[0].full_text or ""):
                    metrics["last_post_mentions_token"] = True
                if token_address and token_address in (getattr(community, "description", "") or ""):
                    metrics["token_in_profile_description"] = True
        except Exception as e:
            print(f"[twitter] community error {community_id}: {e}")

    # ── User ──────────────────────────────────────────────────────────────────
    else:
        metrics["twitter_type"] = 2
        username = twitter_url.split("/")[-1].replace("@", "").split("?")[0].strip()
        metrics["username_or_post"] = username
        try:
            user = await client.get_user_by_screen_name(username)
            metrics["followers"] = int(getattr(user, "followers_count", 0) or 0)
            metrics["following"] = int(getattr(user, "following_count", 0) or 0)
            created_dt = datetime.strptime(user.created_at, "%a %b %d %H:%M:%S %z %Y")
            metrics["account_age_days"] = (datetime.now(timezone.utc) - created_dt.replace(tzinfo=timezone.utc)).days
            tweets = await client.get_user_tweets(user.id, tweet_type="Tweets", count=max_tweets)
            metrics["tweet_count_sample"] = len(tweets)
            for t in tweets[:3]:
                metrics["sum_likes_last_3"]    += int(getattr(t, "favorite_count", 0) or 0)
                metrics["sum_retweets_last_3"] += int(getattr(t, "retweet_count", 0) or 0)
                metrics["sum_replies_last_3"]  += int(getattr(t, "reply_count", 0) or 0)
                metrics["sum_views_last_3"]    += int(getattr(t, "view_count", 0) or 0)
            if tweets and token_address and token_address in (tweets[0].full_text or ""):
                metrics["last_post_mentions_token"] = True
            if token_address and token_address in (getattr(user, "description", "") or ""):
                metrics["token_in_profile_description"] = True
        except Exception as e:
            print(f"[twitter] user error {twitter_url}: {e}")

    return metrics