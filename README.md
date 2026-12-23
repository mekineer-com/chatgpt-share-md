# chatgpt-share-md

Save a **public ChatGPT or Gemini conversation** as Markdown, with optional JSON.
Use the command line, the local web interface, or the Claude Code plugin.

This standalone fork of [Schneider Joseph's chatgpt-share-md](https://github.com/schneiderjoseph/chatgpt-share-md)
uses Python 3.10+ and its standard library. From the checkout:

```bash
python -m chatgpt_share_md "https://chatgpt.com/share/<id>"
python -m chatgpt_share_md "https://share.gemini.google/<token>"
```

After installation, `chat-share-md` and `chatgpt-share-md` run the same converter.
Gemini also accepts `https://gemini.google.com/share/<id>` and `https://g.co/gemini/share/<id>`.

## Claude Code plugin

Install the marketplace, then the plugin:

```shell
/plugin marketplace add mekineer-com/chatgpt-share-md
/plugin install chatgpt-share-md@chat-share-md
```

If the install summary asks for it, run `/reload-plugins`.

Paste a public ChatGPT or Gemini share URL. The plugin includes both readers,
so the Python package does not need to be installed separately.

Manual skill:

```shell
/chatgpt-share-md:convert-share https://chatgpt.com/share/<id>
```

Local plugin test (no marketplace):

```bash
claude --plugin-dir ./plugins/chatgpt-share-md
```

## Install (Python CLI)

```bash
# From this repo
pip install -e .

# Or run without installing
python -m chatgpt_share_md "https://chatgpt.com/share/<id>"
```

## Web Interface

Run the built-in web server with zero external dependencies:

```bash
chatgpt-share-md --serve
# Or
python -m chatgpt_share_md --serve --port 8080
# Or
chatgpt-share-md-server
```

Open `http://localhost:8080` in your browser. Paste a ChatGPT or Gemini link
to preview, copy or download the Markdown. The server listens on your computer
only, unless you choose another address with `--host`.

You can also call the API programmatically:

```bash
curl -X POST http://localhost:8080/api/convert \
  -H "Content-Type: application/json" \
  -d '{"url": "https://chatgpt.com/share/<id>"}'
```

## Usage

```bash
# Write <slugified-title>.md. Repeated titles get numbered filenames.
chatgpt-share-md "https://chatgpt.com/share/6a793ced-ed18-83ea-b2e6-66d3cf2917fb"

# Choose the output path
chatgpt-share-md "https://chatgpt.com/share/<id>" -o conversation.md

# Print to stdout
chatgpt-share-md "https://chatgpt.com/share/<id>" --stdout

# Also emit a sibling .json file
chatgpt-share-md "https://chatgpt.com/share/<id>" --json

# Convert a saved share-page HTML file (View Source → Save)
chatgpt-share-md share-page.html -o conversation.md
```

### Options

| Flag | Description |
|---|---|
| `-o`, `--output` | Output `.md` path |
| `--stdout` | Print Markdown instead of writing a file |
| `--json` | Also write structured JSON next to the Markdown |
| `--include-tools` | Keep tool/plugin messages (skipped by default) |
| `--include-system` | Keep system messages (skipped by default) |
| `--timeout` | HTTP timeout in seconds (default: `30`) |

## Output format

```markdown
# Conversation title

- Source: https://chatgpt.com/share/...
- Conversation ID: `...`
- Created: 2026-08-10T02:52:29Z
- Updated: 2026-08-10T02:52:30Z
- Messages: 13

## 1. User

...

## 2. Assistant

...
```

Interactive ChatGPT widgets (entity chips, image carousels, citations) are cleaned up so the Markdown stays readable.

## How it works

1. For ChatGPT links the converter first asks for the public conversation as JSON.
2. Expected network, JSON, or schema failures fall back to fetching the share HTML and using the existing React Router stream parser (`__reactRouterContext.streamController.enqueue(...)`), including legacy `__NEXT_DATA__` support and indexed JSON graph decoding.
3. Read `linear_conversation` through the same message extraction and Markdown renderer. Explicitly visually hidden messages are excluded even with system/tool inclusion enabled.

Gemini links use the public conversation data requested by the share page.
The reader selects the published draft and lists the sources cited in it.
Saved ChatGPT HTML is read offline. The timeout applies to each request separately.

## Repository layout

```text
.claude-plugin/marketplace.json   # Claude Code marketplace catalog
plugins/chatgpt-share-md/         # Installable Claude Code plugin
chatgpt_share_md/                 # Python package / CLI
```

## Limitations

- Works with **public** share links only.
- Private `/c/...` conversations and authenticated pages are not supported.
- If a ChatGPT fetch fails, save the share page's HTML and pass the file to the CLI.
- Generated images / attachments are not downloaded; only text content is exported.

## Development

```bash
python -m chatgpt_share_md --help
python -m unittest discover -s tests
claude plugin validate .
```

The Claude plugin ships separately. After editing the readers, copy
`chatgpt_share_md/converter.py` to `plugins/chatgpt-share-md/bin/chatgpt_share_md.py`
and `chatgpt_share_md/gemini.py` to the same directory as `gemini.py`. Tests check both copies.

## License

MIT
