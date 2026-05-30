from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass
from datetime import datetime, timezone
from email.utils import format_datetime
from html import escape
from pathlib import Path
from typing import Any
from urllib.parse import urlparse
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "data"
SITE_DIR = ROOT / "docs"
CHANNELS_JSON = DATA_DIR / "channels.json"
NOJEKYLL = SITE_DIR / ".nojekyll"

SITE_URL = os.getenv("SITE_URL", "").rstrip("/")
PUBLISH_TZ = os.getenv("PUBLISH_TZ", "Europe/Prague")
REBUILD_ALL = os.getenv("REBUILD_ALL", "").strip() == "1"
MAX_FEED_ITEMS = int(os.getenv("MAX_FEED_ITEMS", "30"))


@dataclass(frozen=True)
class Channel:
    id: str
    title: str
    description: str
    language: str
    data_dir: Path
    output_dir: Path
    base_path: str
    posts_json: Path
    published_json: Path


def parse_dt(value: str) -> datetime:
    dt = datetime.fromisoformat(value)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt


def load_json(path: Path, default: Any) -> Any:
    if not path.exists():
        return default
    with path.open("r", encoding="utf-8") as file:
        return json.load(file)


def save_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as file:
        json.dump(data, file, ensure_ascii=False, indent=2)
        file.write("\n")


def write_text(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def validate_channel_id(channel_id: str) -> str:
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]*", channel_id):
        raise ValueError(
            f"Invalid channel id {channel_id!r}. Use lowercase letters, numbers and hyphens."
        )
    return channel_id


def load_channels() -> list[Channel]:
    raw_channels = load_json(CHANNELS_JSON, default=[])
    channels: list[Channel] = []

    for raw in raw_channels:
        channel_id = validate_channel_id(raw["id"])
        output_path = raw.get("output_path", channel_id).strip("/")
        data_path = raw.get("data_path", channel_id).strip("/")
        channels.append(
            Channel(
                id=channel_id,
                title=raw.get("title", channel_id),
                description=raw.get("description", ""),
                language=raw.get("language", "cs"),
                data_dir=DATA_DIR / data_path,
                output_dir=SITE_DIR / output_path,
                base_path=f"/{output_path}",
                posts_json=DATA_DIR / data_path / "posts.json",
                published_json=DATA_DIR / data_path / "published.json",
            )
        )

    if not channels:
        raise ValueError("No channels found in data/channels.json")

    return channels


def today_iso_date() -> str:
    override = os.getenv("PUBLISH_DATE", "").strip()
    if override:
        return override
    try:
        tz = ZoneInfo(PUBLISH_TZ)
    except Exception:
        tz = timezone.utc
    return datetime.now(tz).date().isoformat()


def site_path(path: str) -> str:
    normalized = "/" + path.lstrip("/")
    if not SITE_URL:
        return normalized
    parsed = urlparse(SITE_URL)
    base_path = parsed.path.rstrip("/")
    if not base_path:
        return normalized
    return f"{base_path}{normalized}"


def full_url(path: str) -> str:
    normalized = "/" + path.lstrip("/")
    if SITE_URL:
        return f"{SITE_URL}{normalized}"
    return normalized


def post_rel_path(channel: Channel, slug: str) -> str:
    return f"{channel.base_path}/posts/{slug}.html"


def post_output_path(channel: Channel, slug: str) -> Path:
    return channel.output_dir / "posts" / f"{slug}.html"


def index_rel_path(channel: Channel) -> str:
    return f"{channel.base_path}/index.html"


def feed_rel_path(channel: Channel) -> str:
    return f"{channel.base_path}/feed.xml"


def format_human_date(value: str) -> str:
    return parse_dt(value).strftime("%d.%m.%Y")


def normalize_post(channel: Channel, raw: dict[str, Any]) -> dict[str, Any]:
    slug = raw["slug"]
    published_dt = parse_dt(raw["published"])
    language = raw.get("language") or raw.get("lang") or channel.language
    return {
        "slug": slug,
        "title": raw["title"],
        "summary": raw.get("summary", ""),
        "published": raw["published"],
        "path": raw.get("path") or post_rel_path(channel, slug),
        "language": language,
        "level": raw.get("level", ""),
        "html": raw["html"],
        "published_dt": published_dt,
        "publish_date": published_dt.date().isoformat(),
    }


def normalize_posts(channel: Channel, raw_posts: list[dict[str, Any]]) -> list[dict[str, Any]]:
    posts = [normalize_post(channel, post) for post in raw_posts]
    posts.sort(key=lambda item: item["published_dt"])
    return posts


def serialize_published(published: list[dict[str, Any]]) -> list[dict[str, Any]]:
    keys = ["slug", "title", "summary", "published", "path", "language", "level", "html"]
    return [{key: post.get(key, "") for key in keys} for post in published]


def html_document(
    *,
    title: str,
    description: str,
    body: str,
    canonical_path: str,
    feed_path_for_head: str | None = None,
) -> str:
    canonical_url = full_url(canonical_path)
    feed_link = ""
    if feed_path_for_head:
        feed_url = full_url(feed_path_for_head)
        feed_link = f'<link rel="alternate" type="application/rss+xml" title="{escape(title)}" href="{escape(feed_url)}">'

    return f"""<!doctype html>
<html lang="cs">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{escape(title)}</title>
  <meta name="description" content="{escape(description)}">
  <link rel="canonical" href="{escape(canonical_url)}">
  {feed_link}
  <style>
    :root {{ color-scheme: light dark; }}
    body {{
      max-width: 760px;
      margin: 0 auto;
      padding: 2rem 1rem 4rem;
      font: 18px/1.65 system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
    }}
    header, main, footer {{ margin-bottom: 2rem; }}
    h1 {{ line-height: 1.2; }}
    a {{ text-decoration-thickness: 0.08em; text-underline-offset: 0.18em; }}
    .meta {{ opacity: 0.72; font-size: 0.95rem; }}
    .summary {{ font-weight: 500; }}
    .post-list {{ padding-left: 1.2rem; }}
    .post-nav {{ display: flex; justify-content: space-between; gap: 1rem; margin-top: 2rem; }}
    .rss {{ display: inline-block; margin: 0.5rem 0 1.5rem; }}
    code {{ font-size: 0.95em; }}
  </style>
</head>
<body>
{body}
</body>
</html>
"""


def render_post_html(
    channel: Channel,
    post: dict[str, Any],
    prev_post: dict[str, Any] | None,
    next_post: dict[str, Any] | None,
) -> str:
    meta_parts = [format_human_date(post["published"])]
    if post.get("language"):
        meta_parts.append(post["language"])
    if post.get("level"):
        meta_parts.append(post["level"])

    summary_html = ""
    if post.get("summary"):
        summary_html = f'<p class="summary">{escape(post["summary"])}</p>'

    nav_html = ""
    if prev_post or next_post:
        left = (
            f'<a href="{escape(site_path(prev_post["path"]))}">← {escape(prev_post["title"])}</a>'
            if prev_post
            else "<span></span>"
        )
        right = (
            f'<a href="{escape(site_path(next_post["path"]))}">{escape(next_post["title"])} →</a>'
            if next_post
            else "<span></span>"
        )
        nav_html = f'<nav class="post-nav">{left}{right}</nav>'

    body = f"""<main>
  <article>
    <h1>{escape(post["title"])}</h1>
    <p class="meta">{escape(" · ".join(meta_parts))}</p>
    {summary_html}
    <section>
      {post["html"]}
    </section>
    {nav_html}
    <p><a href="{escape(site_path(index_rel_path(channel)))}">← Zpět na archiv</a></p>
  </article>
</main>
"""
    return html_document(
        title=post["title"],
        description=post.get("summary") or channel.description,
        body=body,
        canonical_path=post["path"],
        feed_path_for_head=feed_rel_path(channel),
    )


def render_channel_index_html(channel: Channel, published: list[dict[str, Any]]) -> str:
    items: list[str] = []
    for post in reversed(published):
        summary = f" — {escape(post['summary'])}" if post.get("summary") else ""
        items.append(
            f'<li><a href="{escape(site_path(post["path"]))}">{escape(post["title"])}</a> '
            f'<span class="meta">({escape(format_human_date(post["published"]))})</span>{summary}</li>'
        )

    archive_html = "\n".join(items) if items else "<li>Zatím tu není žádný publikovaný článek.</li>"
    body = f"""<header>
  <h1>{escape(channel.title)}</h1>
  <p>{escape(channel.description)}</p>
  <p><a class="rss" href="{escape(site_path(feed_rel_path(channel)))}">RSS feed</a></p>
</header>
<main>
  <h2>Archiv</h2>
  <ol class="post-list">
    {archive_html}
  </ol>
  <p><a href="{escape(site_path('/index.html'))}">← Všechny feedy</a></p>
</main>
"""
    return html_document(
        title=channel.title,
        description=channel.description,
        body=body,
        canonical_path=index_rel_path(channel),
        feed_path_for_head=feed_rel_path(channel),
    )


def cdata(text: str) -> str:
    return text.replace("]]>", "]]]]><![CDATA[>")


def render_feed_xml(channel: Channel, published: list[dict[str, Any]]) -> str:
    items: list[str] = []
    for post in reversed(published[-MAX_FEED_ITEMS:]):
        url = full_url(post["path"])
        pub_dt = parse_dt(post["published"]).astimezone(timezone.utc)
        summary = post.get("summary", "")
        html_content = post.get("html", "")
        items.append(
            f"""  <item>
    <title>{escape(post["title"])}</title>
    <link>{escape(url)}</link>
    <guid isPermaLink="true">{escape(url)}</guid>
    <pubDate>{format_datetime(pub_dt)}</pubDate>
    <description><![CDATA[{cdata(summary or html_content)}]]></description>
    <content:encoded><![CDATA[{cdata(html_content)}]]></content:encoded>
  </item>"""
        )

    home = full_url(index_rel_path(channel))
    self_feed = full_url(feed_rel_path(channel))
    xml_items = "\n".join(items)
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0"
  xmlns:atom="http://www.w3.org/2005/Atom"
  xmlns:content="http://purl.org/rss/1.0/modules/content/">
<channel>
  <title>{escape(channel.title)}</title>
  <link>{escape(home)}</link>
  <description>{escape(channel.description)}</description>
  <language>{escape(channel.language)}</language>
  <atom:link href="{escape(self_feed)}" rel="self" type="application/rss+xml" />
{xml_items}
</channel>
</rss>
"""


def render_post_neighbors(channel: Channel, published: list[dict[str, Any]], index: int) -> None:
    post = published[index]
    prev_post = published[index - 1] if index > 0 else None
    next_post = published[index + 1] if index + 1 < len(published) else None
    html = render_post_html(channel, post, prev_post, next_post)
    write_text(post_output_path(channel, post["slug"]), html)


def publish_channel(channel: Channel, publish_date: str) -> tuple[int, int]:
    channel.output_dir.mkdir(parents=True, exist_ok=True)
    (channel.output_dir / "posts").mkdir(parents=True, exist_ok=True)

    raw_posts = load_json(channel.posts_json, default=[])
    raw_published = load_json(channel.published_json, default=[])
    posts = normalize_posts(channel, raw_posts)
    published = normalize_posts(channel, raw_published)

    published_slugs = {item["slug"] for item in published}
    todays_posts = [post for post in posts if post["publish_date"] == publish_date]
    added_slugs: set[str] = set()

    for post in todays_posts:
        if post["slug"] not in published_slugs:
            published.append(post)
            published_slugs.add(post["slug"])
            added_slugs.add(post["slug"])

    published.sort(key=lambda item: item["published_dt"])

    if REBUILD_ALL:
        indices_to_render = set(range(len(published)))
    else:
        indices_to_render: set[int] = set()
        for index, post in enumerate(published):
            if post["slug"] in added_slugs:
                indices_to_render.update({index - 1, index, index + 1})
            if not post_output_path(channel, post["slug"]).exists():
                indices_to_render.add(index)
        indices_to_render = {idx for idx in indices_to_render if 0 <= idx < len(published)}

    for idx in sorted(indices_to_render):
        render_post_neighbors(channel, published, idx)

    save_json(channel.published_json, serialize_published(published))
    write_text(channel.output_dir / "index.html", render_channel_index_html(channel, published))
    write_text(channel.output_dir / "feed.xml", render_feed_xml(channel, published))

    return len(added_slugs), len(published)


def render_home_index(channels: list[Channel]) -> str:
    items = []
    for channel in channels:
        items.append(
            f'<li><a href="{escape(site_path(index_rel_path(channel)))}">{escape(channel.title)}</a> '
            f'<span class="meta">— {escape(channel.description)}</span> '
            f'<a href="{escape(site_path(feed_rel_path(channel)))}">RSS</a></li>'
        )
    body = f"""<header>
  <h1>RSS feedy</h1>
  <p>Rozcestník všech kanálů v tomto repozitáři.</p>
</header>
<main>
  <ul>
    {'\n    '.join(items)}
  </ul>
</main>
"""
    return html_document(
        title="RSS feedy",
        description="Rozcestník všech RSS kanálů.",
        body=body,
        canonical_path="/index.html",
    )


def main() -> None:
    SITE_DIR.mkdir(parents=True, exist_ok=True)
    NOJEKYLL.write_text("", encoding="utf-8")

    publish_date = today_iso_date()
    channels = load_channels()

    total_added = 0
    for channel in channels:
        added, total = publish_channel(channel, publish_date)
        total_added += added
        print(f"{channel.id}: added {added}, total published {total}")

    write_text(SITE_DIR / "index.html", render_home_index(channels))

    if total_added:
        print(f"Published {total_added} post(s) for {publish_date}")
    else:
        print(f"No new posts published for {publish_date}")


if __name__ == "__main__":
    main()
