"""Read the public snapshot requested by Gemini's share page."""

import json
import re
import urllib.request
from urllib.parse import urlencode, urlsplit

HOSTS = {"gemini.google.com", "share.gemini.google", "g.co"}
RPC = "ujx1Bf"


def share_id(source: str, timeout: int) -> str:
    url = urlsplit(source)
    host = url.netloc.lower()
    if host in {"share.gemini.google", "g.co"}:
        prefix = "/" if host == "share.gemini.google" else "/gemini/share/"
        if not re.fullmatch(prefix + r"[a-zA-Z0-9_-]+/?", url.path):
            raise ValueError("Expected a public Gemini short link.")
        with urllib.request.urlopen(f"https://{host}{url.path}", timeout=timeout) as response:
            url = urlsplit(response.geturl())
    # Without JavaScript, the short link can redirect to a social preview.
    match = re.fullmatch(r"/(?:social_preview/)?share/([a-zA-Z0-9_-]+)/?", url.path)
    if url.netloc.lower() != "gemini.google.com" or not match:
        raise ValueError("Expected a public gemini.google.com/share/ link.")
    return match[1]


def snapshot(sid: str, timeout: int) -> tuple[list, str]:
    args = json.dumps([None, sid, [4]])
    form = urlencode({"f.req": json.dumps([[[RPC, args, None, "generic"]]])})
    url = f"https://gemini.google.com/_/BardChatUi/data/batchexecute?rpcids={RPC}&rt=c"
    request = urllib.request.Request(url, data=form.encode())
    with urllib.request.urlopen(request, timeout=timeout) as response:
        # Each frame is one JSON line preceded by its byte count.
        for line in response:
            if not line.startswith(b"[["):
                continue
            for row in json.loads(line):
                if not isinstance(row, list) or row[:2] != ["wrb.fr", RPC]:
                    continue
                if len(row) < 3 or not isinstance(row[2], str):
                    break
                match json.loads(row[2]):
                    case [[_, list(turns), metadata, str(key), *_], *_] if key == sid and turns:
                        title = metadata[1] if isinstance(metadata, list) and len(metadata) > 1 else None
                        return turns, title if isinstance(title, str) and title else "Gemini conversation"
    raise ValueError("No matching public conversation found.")


def citation_ids(node):
    """Gemini's rendered spans point to rows by ID, not by their position."""
    if not isinstance(node, list):
        return
    match node:
        case [int(), int(), [_, _, _, [_, list(ids), *_], *_], *_]:
            yield from (key for key in ids if isinstance(key, str))
        case _:
            for child in node:
                yield from citation_ids(child)


def answer_text(reply: list) -> str:
    choices, selected = reply[0], reply[3]
    if not isinstance(selected, str) or not selected:
        raise ValueError("Missing selected Gemini reply.")
    answer = next(choice for choice in choices if choice[0] == selected)
    parts = answer[1]
    if parts is None:
        return "[Answer omitted by the Gemini share]"
    if not isinstance(parts, list) or not parts or not all(isinstance(p, str) for p in parts):
        raise ValueError("Missing reply text.")
    text = "\n".join(parts)
    rows = {}
    if len(answer) > 2 and answer[2] and len(answer[2]) > 1:
        for claim in answer[2][1] or []:
            if len(claim) > 3 and isinstance(claim[3], str):
                rows[claim[3]] = claim[2]
    sources = {}
    for key in citation_ids(reply[12] if len(reply) > 12 else None):
        for source in rows.get(key) or []:
            url = source[0]
            if isinstance(url, str) and re.fullmatch(r"https?://[^<>\s]+", url):
                title = source[1] if len(source) > 1 else None
                sources[url] = re.sub(r"([\\\[\]])", r"\\\1", title) if isinstance(title, str) else None
    if sources:
        text += "\n\n**Sources**\n\n" + "\n".join(
            f"- [{title}](<{url}>)" if title else f"- <{url}>" for url, title in sources.items()
        )
    return text


def read_share(source: str, timeout: int) -> tuple[dict, list, str]:
    sid = share_id(source, timeout)
    turns, title = snapshot(sid, timeout)
    messages = []
    try:
        if all(len(turn) > 4 and isinstance(turn[4], list) for turn in turns):
            turns.sort(key=lambda turn: turn[4])
        for turn in turns:
            query = turn[2][0]
            if not isinstance(query, list) or not isinstance(query[0], str):
                raise ValueError("Missing prompt text.")
            messages.append({"role": "user", "content": query[0], "created_at": None})
            messages.append({"role": "assistant", "content": answer_text(turn[3]), "created_at": None})
    except (IndexError, KeyError, TypeError, StopIteration) as exc:
        raise ValueError("Unsupported Gemini conversation format.") from exc
    return {"title": title, "conversation_id": sid}, messages, f"https://gemini.google.com/share/{sid}"
