"""Shared rendering helpers for short-form cards and pages."""

import html as html_lib
import re
from datetime import datetime, timezone
from urllib.parse import urlparse


TWITTER_ICON_SVG = '''<svg class="twitter-icon" viewBox="0 0 24 24" width="16" height="16">
    <path fill="#1da1f2" d="M23.953 4.57a10 10 0 01-2.825.775 4.958 4.958 0 002.163-2.723c-.951.555-2.005.959-3.127 1.184a4.92 4.92 0 00-8.384 4.482C7.69 8.095 4.067 6.13 1.64 3.162a4.822 4.822 0 00-.666 2.475c0 1.71.87 3.213 2.188 4.096a4.904 4.904 0 01-2.228-.616v.06a4.923 4.923 0 003.946 4.827 4.996 4.996 0 01-2.212.085 4.936 4.936 0 004.604 3.417 9.867 9.867 0 01-6.102 2.105c-.39 0-.779-.023-1.17-.067a13.995 13.995 0 007.557 2.209c9.053 0 13.998-7.496 13.998-13.985 0-.21 0-.42-.015-.63A9.935 9.935 0 0024 4.59z"/>
</svg>'''


def post_service(url):
    """Identify the service for a public post URL."""
    hostname = urlparse(url).hostname or ""
    hostname = hostname.lower().removeprefix("www.")
    if hostname in {"twitter.com", "x.com"}:
        return "twitter"
    if hostname == "bsky.app":
        return "bluesky"
    return "other"


def source_links_html(post_data):
    """Render one source link per service from the first logical post."""
    posts = post_data.get("posts") or []
    urls = posts[0] if posts and isinstance(posts[0], list) else []
    links = []
    rendered_services = set()
    for url in urls:
        service = post_service(url)
        if service in rendered_services:
            continue
        rendered_services.add(service)
        escaped_url = html_lib.escape(url, quote=True)
        if service == "bluesky":
            links.append(
                '<a href="%s" target="_blank" class="tweet-bluesky-link" '
                'title="View original post on Bluesky">'
                '<img class="bluesky-icon" src="/asset/icon/bluesky.svg" '
                'alt="Bluesky"></a>' % escaped_url
            )
        elif service == "twitter":
            links.append(
                '<a href="%s" target="_blank" class="tweet-twitter-link" '
                'title="View original post on X">%s</a>'
                % (escaped_url, TWITTER_ICON_SVG)
            )
        else:
            links.append(
                '<a href="%s" target="_blank" class="tweet-source-link" '
                'title="View original post">Source</a>' % escaped_url
            )
    return "".join(links)


def shortform_sort_key(post_data):
    """Sort by the precise source timestamp, then by the source's sortable ID."""
    value = post_data.get("original_date")
    parsed = None

    if isinstance(value, str):
        try:
            parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError:
            try:
                parsed = datetime.strptime(value, "%a %b %d %H:%M:%S %z %Y")
            except ValueError:
                pass

    if parsed is None:
        value = post_data.get("Date", "")
        for date_format in ("%Y-%m-%d", "%m/%d/%Y"):
            try:
                parsed = datetime.strptime(value, date_format).replace(
                    tzinfo=timezone.utc,
                )
                break
            except ValueError:
                pass

    timestamp = parsed.timestamp() if parsed is not None else float("-inf")
    return timestamp, str(post_data.get("tweet_id", ""))


# The X archive importer appends these records to the plain text of each post.
ARCHIVE_IMAGE = re.compile(r"!\[Tweet image\]\((/asset/[^()\s]+)\)")
ARCHIVE_VIDEO = re.compile(r"\[Video: (/asset/[^()\s]+)\]\(\1\)")
ARCHIVE_QUOTE = re.compile(
    r"(?:> <strong>@(\w+):</strong> (.*?)\n)?"
    r"> \[(Quote tweet of @\w+|View original tweet|View original post on X)\]"
    r"\((https://(?:twitter|x)\.com/\w+/status/\d+[^()\s]*)\)"
)


def render_archive_post(text):
    blocks = []
    for block in re.split(r"\n{2,}", text.strip()):
        image = ARCHIVE_IMAGE.fullmatch(block)
        video = ARCHIVE_VIDEO.fullmatch(block)
        quote = ARCHIVE_QUOTE.fullmatch(block)
        if image:
            source = html_lib.escape(image[1])
            blocks.append(f'<img class="tweet-image" src="{source}" alt="Tweet image">')
        elif video:
            source = html_lib.escape(video[1])
            blocks.append(f'<video controls preload="metadata" src="{source}"></video>')
        elif quote:
            user, body, label, url = quote.groups()
            link = f'<a href="{html_lib.escape(url)}" target="_blank">{label}</a>'
            attribution = ""
            if user:
                attribution = f"<p><strong>@{user}:</strong> {html_lib.escape(body)}</p>"
            blocks.append(f'<blockquote>{attribution}<p>{link}</p></blockquote>')
        elif block:
            # Some archived tweets already contain encoded entities such as &gt;.
            escaped = html_lib.escape(html_lib.unescape(block), quote=False)
            blocks.append("<p>" + escaped.replace("\n", "<br>") + "</p>")
    return "\n".join(blocks)


def parse_thread_parts(thread_content):
    if not thread_content.startswith("# Thread"):
        return []

    sections = re.split(r"^## Tweet \d+$", thread_content, flags=re.MULTILINE)[1:]
    parts = []
    for section in sections:
        part = section.rstrip().removesuffix("\n---").strip()
        if part:
            parts.append(part)
    return parts


def render_short_content(content, data):
    # sync_bluesky already escapes text and renders link facets and embeds.
    def render_post(part):
        if data.get("bluesky_uri"):
            return part.strip().replace("<img ", '<img class="tweet-image" ')
        return render_archive_post(part)

    if not data.get("is_thread"):
        return render_post(content)

    parts = parse_thread_parts(content)
    if not parts:
        return render_archive_post(data.get("Summary", ""))

    rendered_parts = []
    for part in parts:
        rendered = render_post(part)
        rendered_parts.append(
            """
            <div class="thread-tweet">
                <div class="thread-tweet-number"></div>
                <div class="thread-tweet-content">
                    %s
                </div>
            </div>
            """ % rendered
        )

    return '<div class="thread-content">\n%s\n</div>' % "".join(rendered_parts)


def thread_indicator_text(thread_data):
    count = thread_data.get("thread_length", 1)
    noun = "post"
    if count != 1:
        noun += "s"
    return f"🧵 Thread ({count} {noun})"
