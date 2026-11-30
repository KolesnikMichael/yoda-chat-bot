# settings.json

Operator configuration for the bot process. The file lives at the project root,
is gitignored, and is loaded as `settings.json` on startup. Replace every
placeholder below; do not commit real tokens.

The main bot process validates this file before Telegram polling and aborts
with `ValueError` on a missing or invalid required key. The live routing
evaluation CLI reads only `inference` and `agent.model` and does not require
`care`, Telegram tokens, or tool keys. See
[live-routing-eval.md](live-routing-eval.md).

## Example

```json
{
  "inference": {
    "providers": {
      "openrouter": {
        "backend": "openrouter",
        "api_key": "sk-or-...",
        "base_url": "https://openrouter.ai/api/v1"
      },
      "mistral": {
        "backend": "mistral",
        "api_key": "..."
      }
    },
    "profiles": {
      "text_default": {
        "provider": "openrouter",
        "model_name": "qwen/qwen3-235b-a22b-2507"
      },
      "text_mistral": {
        "provider": "mistral",
        "model_name": "mistral-small-latest"
      },
      "vision_default": {
        "provider": "openrouter",
        "model_name": "qwen/qwen3-vl-235b-a22b-instruct"
      },
      "embed_default": {
        "provider": "openrouter",
        "model_name": "openai/text-embedding-3-small"
      }
    }
  },
  "mind": {
    "perception": {
      "language": { "model": "text_default" },
      "audio": { "default_language": "ru-RU" },
      "vision": { "model": "vision_default" }
    },
    "memory": {
      "redis_host": "localhost",
      "redis_port": 6379,
      "redis_db": 0,
      "chat_compression": {
        "size_trigger_threshold": 80,
        "min_chunk_length": 12,
        "max_summary_count": 6,
        "gap_to_trigger_ratio": 1.5,
        "quiet_runs_before_compression": { "private": 3, "group": 2 },
        "outbox_health_threshold": 5
      },
      "summary_store": {
        "persist_directory": "data/chroma",
        "collection_prefix": "chat_",
        "embeddings": { "model": "embed_default" }
      },
      "summarizer": { "model": "text_default" }
    },
    "maintenance": { "tick_minutes": 5 },
    "emotions": { "glad": 0.0, "mad": 0.0, "sad": 0.0, "scared": 0.0 }
  },
  "embodiment": {
    "telegram": {
      "bot_token": "...",
      "bot_test_token": "..."
    }
  },
  "agent": {
    "model": "text_default",
    "tools": {
      "web_search": { "tavily_api_key": "tvly-..." },
      "text_to_image": {
        "cloudflare_account_id": "...",
        "cloudflare_api_token": "..."
      }
    }
  },
  "care": {
    "admin_chat_id": "123456789",
    "cooldown_seconds": 3600
  }
}
```

Numbers in the example are illustrative. `care.admin_chat_id` must be the
operator's real Telegram chat id.

## inference

`inference.providers` and `inference.profiles` are required non-empty maps.

| Key | Required | Meaning |
|-----|----------|---------|
| `providers.<id>.backend` | yes | `"openrouter"` or `"mistral"` |
| `providers.<id>.api_key` | yes | Non-empty API key for that provider |
| `providers.<id>.base_url` | openrouter only | Endpoint. Omitted openrouter providers use `https://openrouter.ai/api/v1`. Forbidden on `mistral` |
| `profiles.<id>.provider` | yes | Provider id from `inference.providers` |
| `profiles.<id>.model_name` | yes | Model name sent to that provider |

Five consumers each name a profile id. Changing one retargets only that
consumer on restart.

| Key | Consumer |
|-----|----------|
| `mind.perception.language.model` | Chat replies and intent classification |
| `agent.model` | Capability selection and execution |
| `mind.memory.summarizer.model` | Conversation compression and profile extraction |
| `mind.perception.vision.model` | Photo description |
| `mind.memory.summary_store.embeddings.model` | Summary embeddings. The profile's provider backend must be `"openrouter"` |

Unknown profile ids, empty maps, a `base_url` on a Mistral provider, and a
non-OpenRouter embeddings profile abort startup before any model call.

## care

Required for the main bot (normal and `--test`). Not read by live routing
evaluation.

| Key | Required | Meaning |
|-----|----------|---------|
| `care.admin_chat_id` | yes | Telegram chat that receives critical HTTP alerts. Non-zero integer, or a numeric string such as `"123456789"`, normalized to an integer. Blank, boolean, non-numeric, or zero aborts startup |
| `care.cooldown_seconds` | no | Seconds to suppress a repeat alert for the same provider, locator, and status. Default `3600` when omitted. Must be a positive integer. Boolean, non-integer, or `<= 0` aborts startup |

Alerts are plain text and contain only the status code, provider, and locator.
Deduplication is in process memory and resets on restart.

## embodiment

| Key | Required | Meaning |
|-----|----------|---------|
| `embodiment.telegram.bot_token` | normal mode | Telegram bot token |
| `embodiment.telegram.bot_test_token` | `--test` | Token used when the process is started with `-t` / `--test` |

## mind

| Key | Required | Meaning |
|-----|----------|---------|
| `mind.perception.audio.default_language` | yes | Language tag passed to speech recognition when the user does not override it |
| `mind.memory.redis_host` | no | Redis host. Default `localhost` |
| `mind.memory.redis_port` | no | Redis port. Default `6379` |
| `mind.memory.redis_db` | no | Redis database index. Default `0` |
| `mind.memory.chat_compression.size_trigger_threshold` | yes | Visible-message count that forces an emergency compression (the conversation is halved) |
| `mind.memory.chat_compression.min_chunk_length` | yes | Minimum visible messages kept in the live tail before a quiet-period split is considered |
| `mind.memory.chat_compression.max_summary_count` | yes | Maximum inline summaries kept in the conversation. The oldest is evicted to the vector outbox |
| `mind.memory.chat_compression.gap_to_trigger_ratio` | yes | Multiplier on the quiet-run count. A quiet split needs an inter-message gap strictly larger than `quiet_runs * gap_to_trigger_ratio` ticks |
| `mind.memory.chat_compression.quiet_runs_before_compression.private` | yes | Maintenance ticks of silence before quiet compression in a private chat |
| `mind.memory.chat_compression.quiet_runs_before_compression.group` | yes | Same threshold for a group chat |
| `mind.memory.chat_compression.outbox_health_threshold` | yes | Pending vectorization depth that logs an operator warning when embeddings or the vector store are failing |
| `mind.memory.summary_store.persist_directory` | yes | Chroma persistence directory |
| `mind.memory.summary_store.collection_prefix` | yes | Prefix for per-chat collections (`<prefix><chat_id>`) |
| `mind.maintenance.tick_minutes` | yes | Interval of the periodic maintenance loop, in minutes |
| `mind.emotions.glad` | no | Initial emotion coordinate. Default `0.0` |
| `mind.emotions.mad` | no | Initial emotion coordinate. Default `0.0` |
| `mind.emotions.sad` | no | Initial emotion coordinate. Default `0.0` |
| `mind.emotions.scared` | no | Initial emotion coordinate. Default `0.0` |

`mind.emotions` itself is required. Unknown keys in that object abort startup.
Omitted coordinates use `0.0`.

## agent tools

| Key | Required | Meaning |
|-----|----------|---------|
| `agent.tools.web_search.tavily_api_key` | yes | Tavily API key for web search and URL extract |
| `agent.tools.text_to_image.cloudflare_account_id` | yes | Cloudflare account id for image generation |
| `agent.tools.text_to_image.cloudflare_api_token` | yes | Cloudflare API token for image generation |

Proxy for Tavily follows the process environment variables `HTTP_PROXY`,
`HTTPS_PROXY`, `ALL_PROXY`, and `NO_PROXY`. `TAVILY_HTTP_PROXY` and
`TAVILY_HTTPS_PROXY` are not read.

## Keys the bot does not read

`agent.tools.web_fetch.jina_api_key` may still be present in an older local
file. Startup ignores it.
