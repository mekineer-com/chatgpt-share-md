# chatgpt-share-md (Claude Code plugin)

Converts public ChatGPT and Gemini share links into Markdown.

## Install from this marketplace

```shell
/plugin marketplace add mekineer-com/chatgpt-share-md
/plugin install chatgpt-share-md@chat-share-md
```

If prompted, run `/reload-plugins`.

## Behavior

Whenever the user pastes a ChatGPT or Gemini share URL, the `convert-share` skill should run automatically and write a `.md` file.

Manual invoke:

```shell
/chatgpt-share-md:convert-share https://chatgpt.com/share/<id>
```

## Local test

```bash
claude --plugin-dir ./plugins/chatgpt-share-md
```
