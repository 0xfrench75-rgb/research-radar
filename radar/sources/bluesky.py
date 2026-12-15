"""Bluesky: public posts, free API, no account needed.

Many ML researchers post on Bluesky as well as X. Reading X costs money
(pay per post read), so Bluesky is the free social source.
"""

from __future__ import annotations

import urllib.parse
from datetime import datetime

from radar import links
from radar.sources.x import Lead

API = "https://public.api.bsky.app/xrpc/app.bsky.feed.getAuthorFeed"


def _post_url(uri: str, handle: str) -> str:
    # at://did/app.bsky.feed.post/<rkey> -> https://bsky.app/profile/<handle>/post/<rkey>
    rkey = uri.rsplit("/", 1)[-1]
    return f"https://bsky.app/profile/{handle}/post/{rkey}"


def fetch(client, handles: list[str], since: datetime, warnings: list | None = None) -> list[Lead]:
    leads: list[Lead] = []
    for handle in handles:
        url = f"{API}?{urllib.parse.urlencode({'actor': handle, 'limit': 50, 'filter': 'posts_no_replies'})}"
        try:
            feed = client.get_json(url).get("feed", [])
        except Exception as err:
            if warnings is not None:
                warnings.append(f"Bluesky {handle}: {err}")
            continue
        for item in feed:
            post = item.get("post", {})
            record = post.get("record", {})
            when = datetime.fromisoformat((record.get("createdAt") or post.get("indexedAt")).replace("Z", "+00:00"))
            if when < since:
                continue
            uris = [f.get("uri", "") for facet in record.get("facets", []) for f in facet.get("features", [])]
            external = ((post.get("embed") or {}).get("external") or {}).get("uri", "")
            text = " ".join([record.get("text", ""), external, *uris])
            repos, ids = links.github_repos(text), links.arxiv_ids(text)
            if repos or ids:
                author = (post.get("author") or {}).get("handle", handle)
                leads.append(Lead(text=" ".join(record.get("text", "").split())[:200], repos=repos, arxiv_ids=ids,
                                  url=_post_url(post.get("uri", ""), author), when=when, source=f"Bluesky @{author}"))
    return leads
