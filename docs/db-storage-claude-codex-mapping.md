# DB Storage: Claude vs Codex Mapping

## Goal

This document explains:

1. what data is stored in the database
2. whether that data comes directly from `.claude` or is derived from `.claude`
3. where the equivalent data exists in `.codex`
4. how Codex can be mapped into the same database shape

The focus here is not the final computed metrics in `computers/`.

The focus is the data stored before metrics are computed.

## Important distinction

The database mostly stores normalized collector output, not final metrics.

That means many fields are:

- retrieved directly from local files
- derived from raw session logs by collectors
- stored in normalized tables
- later consumed by `computers/*.py`

So the question is usually not:

- "is this field a metric?"

It is usually:

- "does this field come directly from source data, or does a collector derive it?"

## Main database tables

The main storage schema is defined in:

- [central_store.py](/home/think41/vishnu/roi/scrape-data/central_store.py:90)
- [central_store.py](/home/think41/vishnu/roi/scrape-data/central_store.py:111)
- [central_store.py](/home/think41/vishnu/roi/scrape-data/central_store.py:127)

The main tables are:

- `session_metas`
- `turn_events`
- `busy_segments`
- `facets`
- `agent_tasks`
- `background_tasks`
- `app_state`
- `plans`
- `developers`

## 1. `session_metas`

This is the most important session-level summary table.

Claude fills it from:

- `usage-data/session-meta/*.json`
- Claude JSONL transcripts via `collectors/session_index.py`

Codex would need to fill the same table from:

- `session_meta`
- `turn_context`
- `event_msg`
- `response_item`
- `archived_sessions`

### `session_metas` mapping table

| DB field | How Claude fills it | Direct from Claude or derived | Codex source | How Codex should map |
|---|---|---|---|---|
| `session_id` | `session-meta.session_id` or JSONL `sessionId` | Direct | `session_meta.payload.id` | Direct |
| `developer_key` | developer discovery map | External mapping | same developer discovery idea | Same |
| `claude_dir` | local `.claude*` path | External context | `codex_dir` | Use `codex_dir` or provider-neutral root field |
| `account_type` | inferred from `.claude` dir name | Derived from path | no exact equivalent observed | Optional or null |
| `week` | from session start time | Derived | from Codex start time | Same derivation |
| `date` | from session start time | Derived | from Codex start time | Same derivation |
| `project_path` | telemetry `project_path` or JSONL `cwd` | Direct or fallback-derived | `session_meta.payload.cwd`, `turn_context.payload.cwd` | Direct |
| `git_org` | derived from git remote using `cwd` | Derived | derive from Codex `cwd` repo | Same derivation |
| `git_project` | derived from git remote using `cwd` | Derived | derive from Codex `cwd` repo | Same derivation |
| `team` | built from git org/project | Derived | build from Codex git org/project | Same derivation |
| `source` | collector tag like `telemetry` or `jsonl` | Derived by collector | collector tag plus Codex `session_meta.payload.source` | Keep collector source and raw source distinct if needed |
| `start_time` | telemetry `start_time` or earliest JSONL timestamp | Direct or derived | `session_meta.payload.timestamp` | Direct |
| `start_dt` | parsed `start_time` | Derived | parsed Codex start time | Same |
| `duration_minutes` | telemetry value or `last_ts - first_ts` | Direct or derived | `task_complete.duration_ms` or first/last event span | Derived |
| `user_message_count` | telemetry value or counted JSONL prompts | Direct or derived | deduped count of `user_message` and user `response_item.message` | Derived |
| `assistant_message_count` | telemetry value or counted JSONL assistant messages | Direct or derived | deduped count of `agent_message` and assistant `response_item.message` | Derived |
| `input_tokens` | telemetry value or assistant `message.usage.input_tokens` | Direct or summed | `event_msg.token_count.info.total_token_usage.input_tokens` | Direct cumulative |
| `output_tokens` | telemetry value or assistant `message.usage.output_tokens` | Direct or summed | `event_msg.token_count.info.total_token_usage.output_tokens` | Direct cumulative |
| `lines_added` | telemetry `usage-data/session-meta/*.json -> lines_added` or JSONL `user.toolUseResult.structuredPatch[].lines[]` entries starting with `+` | Derived | patch/diff text in `response_item.payload.arguments`, `response_item.payload.output`, or patch-related `event_msg` such as `payload.type == "patch_apply_end"` | Derived |
| `lines_removed` | telemetry `usage-data/session-meta/*.json -> lines_removed` or JSONL `user.toolUseResult.structuredPatch[].lines[]` entries starting with `-` | Derived | patch/diff text in `response_item.payload.arguments`, `response_item.payload.output`, or patch-related `event_msg` such as `payload.type == "patch_apply_end"` | Derived |
| `files_modified` | telemetry `usage-data/session-meta/*.json -> files_modified` or JSONL `user.toolUseResult.filePath` aggregated as touched-file set | Derived | file paths inside `response_item.payload.arguments`, `response_item.payload.output`, or patch-related `event_msg` such as `payload.type == "patch_apply_end"` | Derived |
| `git_commits` | telemetry `usage-data/session-meta/*.json -> git_commits` or JSONL `assistant.message.content[].input.command` for Bash tool calls matching `git commit` | Derived | shell command text inside `response_item.payload.arguments` where `response_item.payload.type == "function_call"` or `custom_tool_call` | Derived |
| `git_pushes` | telemetry `usage-data/session-meta/*.json -> git_pushes` or JSONL `assistant.message.content[].input.command` for Bash tool calls matching `git push` | Derived | shell command text inside `response_item.payload.arguments` where `response_item.payload.type == "function_call"` or `custom_tool_call` | Derived |
| `tool_errors` | telemetry value or tool-result failure parsing | Derived | `function_call_output` and `custom_tool_call_output` failure parsing | Derived |
| `user_interruptions` | telemetry mainly; JSONL cannot do this well | Mostly external telemetry | `turn_aborted`, unfinished tasks, interrupted tools | Derived |
| `uses_task_agent` | tool name `Agent` or `Task` | Derived | no exact same field | Reinterpret through Codex orchestration/task behavior |
| `uses_mcp` | tool name prefix `mcp__` | Derived | Codex app/tool exposure if visible | Derived |
| `uses_web_search` | tool name `WebSearch` | Derived | web/search tool calls if exposed | Derived |
| `uses_web_fetch` | tool name `WebFetch` | Derived | fetch/web tool calls if exposed | Derived |
| `first_prompt` | first real human prompt from JSONL | Derived | first deduped user prompt in `user_message` or `response_item.message` | Derived |
| `ai_title` | backfilled from Claude task collector | Derived | `session_index.jsonl.thread_name` | Possible mapping |
| `tool_counts` | telemetry or counted `tool_use` names | Direct or derived | count `function_call` and `custom_tool_call` names | Derived |
| `languages` | file extension counts from touched files | Derived | same from Codex touched files | Derived |
| `user_response_times` | assistant-to-next-user delay list | Derived | same from deduped Codex turn flow | Derived |
| `agent_names` | backfilled from Claude agent task collector | Derived | no exact equivalent observed | Partial or redesign |

### Notes on `session_metas`

- Many `session_metas` fields are not raw metrics. They are normalized session
  summaries.
- Claude sometimes gets them directly from `usage-data/session-meta/*.json`.
- When telemetry is missing, Claude JSONL is replayed to reconstruct them.
- Codex has enough data to fill most of this table, but usually not from one
  single record type.

## 2. `turn_events`

This table stores turn-level timing and prompt/tool usage events.

Claude fills it from transcript JSONL in `collectors/sessions.py`.

Codex would need to build the same shape from:

- `event_msg.user_message`
- `event_msg.agent_message`
- `task_started`
- `task_complete`
- `response_item.message`
- `function_call`

### `turn_events` mapping table

| DB field | How Claude fills it | Direct from Claude or derived | Codex source | How Codex should map |
|---|---|---|---|---|
| `session_id` | JSONL `sessionId` | Direct | same session id model | Direct |
| `developer_key` | developer discovery map | External mapping | same | Same |
| `event_type` | collector emits `turn` or `skill` | Derived by collector | same idea, plus maybe plan/orchestration classes | Same pattern |
| `user_ts` | user message timestamp | Direct | `user_message` or user `response_item.message` timestamp | Direct |
| `assistant_ts` | first assistant reply timestamp | Direct | `agent_message`, assistant `response_item.message`, or `task_complete` | Derived |
| `agent_ms` | `assistant_ts - user_ts` with cutoff | Derived | prefer `task_complete.duration_ms` | Better direct timing |
| `is_sidechain` | Claude `isSidechain` | Direct | no exact equivalent observed | Null or redesign |
| `permission_mode` | Claude `permissionMode` | Direct | `turn_context.approval_policy` | Semantic mapping, not literal |
| `tool_uses` | assistant `tool_use` names | Derived | `function_call` and `custom_tool_call` names | Derived |
| `agent_colors_in_session` | Claude `agent-color` events | Direct | no exact equivalent observed | Redesign concurrency signal |
| `command` | slash command from `system/local_command` | Derived | `update_plan` or structured Codex tool events if needed | Different concept |
| `prompt_text` | extracted user text | Derived | extracted user text from user message events | Same |

### Notes on `turn_events`

- Claude turn timing is inferred from transcript flow.
- Codex can often do better because it has explicit `task_started` and
  `task_complete`.
- Some Claude-specific fields such as `isSidechain` and `agentColor` do not map
  directly to Codex.

## 3. `busy_segments`

This table powers agent-hours style metrics.

Claude builds busy segments from prompt-to-agent activity windows.

Codex should build them from:

- `task_started`
- `task_complete`
- tool activity within a turn
- optional idle-gap splitting

### `busy_segments` mapping table

| DB field | How Claude fills it | Direct from Claude or derived | Codex source | How Codex should map |
|---|---|---|---|---|
| `session_id` | JSONL session id | Direct | same | Direct |
| `developer_key` | developer discovery map | External mapping | same | Same |
| `start_ts` | start of busy segment | Derived | `task_started.started_at` or first active event | Derived |
| `end_ts` | end of busy segment | Derived | `task_complete.completed_at` or last active event | Derived |
| `is_sidechain` | Claude sidechain flag | Direct-ish | no exact equivalent observed | keep separate Codex concurrency marker or null |
| `week` | derived from `start_ts` | Derived | same | Same |

### Notes on `busy_segments`

- This table is already a derived table for Claude.
- It would also be a derived table for Codex.
- Codex is actually well suited for this because task lifecycle events are
  explicit.

## 4. `facets`

This table stores outcome-style labels.

For Claude, these are retrieved from separate JSON files.

No equivalent local Codex source was observed.

### `facets` mapping table

| DB field | How Claude fills it | Direct from Claude or derived | Codex source | How Codex should map |
|---|---|---|---|---|
| `underlying_goal` | `usage-data/facets/*.json` | Direct retrieved | none observed | Missing |
| `goal_categories` | `usage-data/facets/*.json` | Direct retrieved | none observed | Missing |
| `outcome` | `usage-data/facets/*.json` | Direct retrieved | none observed | Missing |
| `session_type` | `usage-data/facets/*.json` | Direct retrieved | none observed | Missing |
| `claude_helpfulness` | `usage-data/facets/*.json` | Direct retrieved | none observed | Missing |
| `friction_counts` | `usage-data/facets/*.json` | Direct retrieved | none observed | Missing |
| `friction_detail` | `usage-data/facets/*.json` | Direct retrieved | none observed | Missing |
| `primary_success` | `usage-data/facets/*.json` | Direct retrieved | none observed | Missing |
| `brief_summary` | `usage-data/facets/*.json` | Direct retrieved | none observed | Missing |

### Notes on `facets`

- `facets` are retrieved, not computed by this repo.
- This is the main place where Codex does not have direct parity.
- To support this for Codex, a separate outcome-labelling or facet-generation
  pipeline would be needed.

## 5. `agent_tasks` and `background_tasks`

These tables capture delegated work and background-like activity.

Claude fills them from queue/task/subagent signals.

Codex does not expose the same event family in the same shape.

### `agent_tasks` mapping table

| DB field | How Claude fills it | Direct from Claude or derived | Codex source | How Codex should map |
|---|---|---|---|---|
| `task_id` | queue/task signals | Derived | no exact equivalent observed | Codex-native orchestration collector needed |
| `agent_name` | queue/task signals | Derived | no exact equivalent observed | Partial at best |
| `task_description` | queue/task signals | Derived | no exact equivalent observed | Partial at best |
| `status` | queue/task signals | Derived | task lifecycle/orchestration signals if present | Rebuild natively |
| `enqueued_at` | queue/task timestamp | Derived | plan/orchestration timing if present | Rebuild natively |
| `week` | derived from enqueue time | Derived | same derivation if orchestration timing exists | Same idea |

### `background_tasks` mapping table

| DB field | How Claude fills it | Direct from Claude or derived | Codex source | How Codex should map |
|---|---|---|---|---|
| `session_id` | derived from Claude task flow | Derived | task/orchestration relation if visible | Rebuild natively |
| `developer_key` | developer discovery map | External mapping | same | Same |
| `enqueued_at` | task enqueue timestamp | Derived | background/async timing if visible | Rebuild natively |
| `week` | derived from enqueue time | Derived | same | Same idea |

### Notes on task tables

- These are not direct transcript fields even in Claude.
- They are reconstructed from Claude-specific orchestration signals.
- Codex needs a new orchestration collector rather than a literal schema copy.

## 6. `app_state`

This table stores app-level state and usage summaries.

Claude fills it from Claude-side state files.

Codex would need a different collector over:

- `config.toml`
- Codex sqlite state databases
- related runtime/config sources

### `app_state` mapping table

| DB field or concept | How Claude fills it | Direct from Claude or derived | Codex source | How Codex should map |
|---|---|---|---|---|
| startup/install/account summaries | Claude app-state files | Retrieved then normalized | `config.toml`, `state_*.sqlite`, `logs_*.sqlite` | Different collector needed |

### Notes on `app_state`

- This is a side-data table, not transcript-derived.
- Codex likely has equivalent information, but in a different storage layout.

## 7. `plans`

This table stores plan usage summaries.

Claude fills it from `plans/*.md`.

Codex should map this concept from plan-related runtime events, mainly
`update_plan`.

### `plans` mapping table

| DB field or concept | How Claude fills it | Direct from Claude or derived | Codex source | How Codex should map |
|---|---|---|---|---|
| total plans, recent plans, plan names | Claude `plans/*.md` | Retrieved then aggregated | `update_plan` tool usage and explicit planning behavior | Rebuild conceptually |

### Notes on `plans`

- This is not a file-for-file match between Claude and Codex.
- The concept exists in both, but the source shape is different.

## 8. `developers`

This table stores discovered developer identities and local data roots.

### `developers` mapping table

| DB field | How Claude fills it | Direct from Claude or derived | Codex source | How Codex should map |
|---|---|---|---|---|
| `developer_key` | discovery code | Derived external id | same | Same |
| `name` | discovery code | External metadata | same | Same |
| `email` | discovery code | External metadata | same | Same |
| `claude_dirs` | discovered local Claude roots | External filesystem mapping | `codex_dirs` | Extend discovery model |

## Summary by category

### Stored directly or almost directly from Claude

- `session_id`
- `project_path`
- `start_time`
- token values
- facet values
- some prompt text
- some raw timestamps

### Derived by Claude collectors before DB insert

- `duration_minutes`
- message counts
- tool counts
- line change counts
- touched languages
- files modified
- git commit/push counts
- busy segments
- turn timings
- task tables

### Codex parity status

### Strong parity possible

- session identity
- timestamps
- project path
- prompt and assistant text
- tool usage
- token usage
- line change metrics
- busy segments

### Possible but needs Codex-native reinterpretation

- turn timing normalization
- orchestration/task tables
- permission/trust-related fields
- sidechain/concurrency fields
- plan summaries

### Missing as direct local source

- `facets`

## Best mapping strategy for Codex

The best design is:

1. keep the current shared DB tables for provider-neutral concepts
2. build Codex-native collectors for those tables
3. avoid forcing Claude-only semantics into Codex fields
4. add Codex-specific enrichment fields where Codex is richer

In practice that means:

- map session-level shared concepts into `session_metas`
- map prompt/assistant timing into `turn_events`
- map active work windows into `busy_segments`
- rebuild task/orchestration tables from Codex-native signals
- treat `facets` as a separate future problem

## Final conclusion

Most of what is stored in the database is not a final metric. It is normalized
collector output.

For Claude:

- some of it is retrieved directly from `.claude`
- much of it is derived from Claude JSONL

For Codex:

- most equivalent data exists
- but often under different names
- or spread across multiple event families
- or requiring a combination of `session_meta`, `turn_context`, `event_msg`,
  and `response_item`

The biggest direct gap is `facets`.

Everything else is mostly a collector-design and normalization problem, not a
raw-data absence problem.

## Exact Codex field locations

This section answers a more operational question:

- where exactly in Codex JSONL do we find a given field?

The pattern is:

- top-level `type`
- then usually `payload.type`
- then the exact field path inside `payload`

### Session-level fields

| Field or concept | Exact Codex location | Notes |
|---|---|---|
| `session_id` | `session_meta.payload.id` | Primary session identifier |
| `start_time` | `session_meta.payload.timestamp` | Session start |
| `project_path` | `session_meta.payload.cwd` or `turn_context.payload.cwd` | Turn context may be more current |
| `originator` | `session_meta.payload.originator` | Client surface |
| `cli_version` | `session_meta.payload.cli_version` | Codex CLI version |
| `source` | `session_meta.payload.source` | Surface such as CLI/editor |
| `thread_source` | `session_meta.payload.thread_source` | How thread was created |
| `model_provider` | `session_meta.payload.model_provider` | Usually provider name |
| `thread_name` | `session_index.jsonl -> thread_name` | Not in every session event line |
| base instructions | `session_meta.payload.base_instructions.text` | Large and sensitive |

### Runtime/context fields

| Field or concept | Exact Codex location | Notes |
|---|---|---|
| `turn_id` | `turn_context.payload.turn_id` | Per-turn key |
| `workspace_roots` | `turn_context.payload.workspace_roots` | Useful for repo attribution |
| `approval_policy` | `turn_context.payload.approval_policy` | Best Codex replacement for Claude permission mode |
| `sandbox_policy` | `turn_context.payload.sandbox_policy` | Runtime sandbox mode |
| permission profile | `turn_context.payload.permission_profile` | Rich filesystem/network policy structure |
| filesystem sandbox policy | `turn_context.payload.file_system_sandbox_policy` | Lower-level sandbox detail |
| `model` | `turn_context.payload.model` | Turn-level model |
| `effort` | `turn_context.payload.effort` | Reasoning effort |
| `personality` | `turn_context.payload.personality` | Active personality |
| `collaboration_mode` | `turn_context.payload.collaboration_mode` | Collaboration/runtime settings |
| `realtime_active` | `turn_context.payload.realtime_active` | Realtime flag |
| `timezone` | `turn_context.payload.timezone` | Injected timezone |
| `current_date` | `turn_context.payload.current_date` | Injected date |

### Turn lifecycle and timing fields

| Field or concept | Exact Codex location | Notes |
|---|---|---|
| task start | `event_msg.payload.type == "task_started"` | Use payload subtype dispatch |
| `turn_id` on start | `event_msg.payload.turn_id` | For turn correlation |
| `started_at` | `event_msg.payload.started_at` | Epoch seconds |
| context window at start | `event_msg.payload.model_context_window` | Useful token/runtime signal |
| task complete | `event_msg.payload.type == "task_complete"` | End-of-turn lifecycle event |
| `completed_at` | `event_msg.payload.completed_at` | Epoch seconds |
| `duration_ms` | `event_msg.payload.duration_ms` | Preferred turn duration |
| `time_to_first_token_ms` | `event_msg.payload.time_to_first_token_ms` | Latency signal |
| final assistant text | `event_msg.payload.last_agent_message` | Final visible answer for that task |
| turn aborted | `event_msg.payload.type == "turn_aborted"` | Interruption signal |

### User and assistant message fields

| Field or concept | Exact Codex location | Notes |
|---|---|---|
| user message event | `event_msg.payload.type == "user_message"` | Runtime-visible user message |
| user text | `event_msg.payload.message` | Good source for prompt text |
| user images | `event_msg.payload.images`, `event_msg.payload.local_images` | Attachment context |
| user text elements | `event_msg.payload.text_elements` | Structured prompt elements |
| assistant message event | `event_msg.payload.type == "agent_message"` | Runtime-visible assistant message |
| assistant text | `event_msg.payload.message` | Commentary/final text source |
| assistant phase | `event_msg.payload.phase` | Commentary vs final answer distinction |
| transcript message item | `response_item.payload.type == "message"` | Structured transcript item |
| transcript role | `response_item.payload.role` | `user`, `assistant`, `developer` |
| transcript content | `response_item.payload.content` | Structured content blocks |

### Tool-call fields

| Field or concept | Exact Codex location | Notes |
|---|---|---|
| standard tool call | `response_item.payload.type == "function_call"` | Main tool invocation event |
| tool name | `response_item.payload.name` | Use for `tool_counts` |
| tool arguments | `response_item.payload.arguments` | May include command/path info |
| tool call id | `response_item.payload.call_id` | Correlate with output |
| standard tool output | `response_item.payload.type == "function_call_output"` | Tool result event |
| tool output text | `response_item.payload.output` | Parse for file lists, diffs, errors |
| custom tool call | `response_item.payload.type == "custom_tool_call"` | Codex-specific tool/event family |
| custom tool output | `response_item.payload.type == "custom_tool_call_output"` | Must also be parsed |
| reasoning item | `response_item.payload.type == "reasoning"` | Usually not a metric input directly |

### Token fields

| Field or concept | Exact Codex location | Notes |
|---|---|---|
| token snapshot event | `event_msg.payload.type == "token_count"` | Main token accounting event |
| `input_tokens` | `event_msg.payload.info.total_token_usage.input_tokens` | Cumulative |
| `cached_input_tokens` | `event_msg.payload.info.total_token_usage.cached_input_tokens` | Codex extra |
| `output_tokens` | `event_msg.payload.info.total_token_usage.output_tokens` | Cumulative |
| `reasoning_output_tokens` | `event_msg.payload.info.total_token_usage.reasoning_output_tokens` | Codex extra |
| `total_tokens` | `event_msg.payload.info.total_token_usage.total_tokens` | Cumulative |
| last-step token usage | `event_msg.payload.info.last_token_usage.*` | Per-step snapshot |
| context window | `event_msg.payload.info.model_context_window` | Useful for token analysis |
| rate limits | `event_msg.payload.rate_limits.*` | Codex-specific runtime richness |

### Patch and edit signals

| Field or concept | Exact Codex location | Notes |
|---|---|---|
| patch apply lifecycle | `event_msg.payload.type == "patch_apply_end"` | Strong signal for edit completion |
| patch content | tool arguments/output in `function_call`, `function_call_output`, `custom_tool_call`, `custom_tool_call_output` | Depends on exact tool used |
| touched files | file paths found in patch/apply output or tool output | Good for `files_modified` |
| `lines_added`, `lines_removed` | parse unified diff or patch hunks inside tool args/output | Usually derived, not direct scalar fields |

### What to use for DB mapping

If the goal is to fill DB tables similarly to Claude, the best Codex source
choices are:

| DB target | Best Codex source |
|---|---|
| `session_metas.session_id` | `session_meta.payload.id` |
| `session_metas.project_path` | `session_meta.payload.cwd` with `turn_context.payload.cwd` fallback/refresh |
| `session_metas.start_time` | `session_meta.payload.timestamp` |
| `session_metas.duration_minutes` | `task_complete.duration_ms` first, otherwise first/last event time |
| `session_metas.user_message_count` | deduped `user_message` plus user `response_item.message` |
| `session_metas.assistant_message_count` | deduped `agent_message` plus assistant `response_item.message` |
| `session_metas.input_tokens` | `token_count.info.total_token_usage.input_tokens` |
| `session_metas.output_tokens` | `token_count.info.total_token_usage.output_tokens` |
| `session_metas.tool_counts` | `function_call.name` and custom tool names |
| `session_metas.lines_added/removed` | parsed patch/diff hunks from tool args/output |
| `turn_events.user_ts` | user message timestamp |
| `turn_events.assistant_ts` | first assistant-visible message or task completion |
| `turn_events.agent_ms` | `task_complete.duration_ms` |
| `turn_events.permission_mode` | `turn_context.payload.approval_policy` |
| `busy_segments.start_ts/end_ts` | `task_started.started_at` to `task_complete.completed_at` |

### Bottom line on exact locations

For Claude, many stored DB fields can come from one transcript family plus a few
side files.

For Codex, the same DB field often comes from a combination of:

- `session_meta`
- `turn_context`
- `event_msg`
- `response_item`

So for Codex, exact location matters much more during ingestion.

## Exact JSONL search paths for field lookup

This section is intentionally narrow.

Its purpose is:

- if someone asks "where exactly should I search in JSONL for this field?"
- give the exact Claude path
- give the exact Codex path
- clearly say when Codex has no single direct scalar field

### Session summary fields

| DB field | Claude exact JSONL / telemetry path | Codex exact JSONL path | Search note |
|---|---|---|---|
| `session_id` | JSONL `sessionId`; telemetry `session_id` | `session_meta.payload.id` | Direct field |
| `project_path` | JSONL `cwd`; telemetry `project_path` | `session_meta.payload.cwd`, `turn_context.payload.cwd` | Search both in Codex |
| `start_time` | JSONL `timestamp` of first event; telemetry `start_time` | `session_meta.payload.timestamp` | Codex direct |
| `user_message_count` | count JSONL records where `type == "user"`; telemetry `user_message_count` | count `event_msg.payload.type == "user_message"` and `response_item.payload.type == "message"` with `payload.role == "user"` | Codex requires dedupe |
| `assistant_message_count` | count JSONL records where `type == "assistant"`; telemetry `assistant_message_count` | count `event_msg.payload.type == "agent_message"` and `response_item.payload.type == "message"` with `payload.role == "assistant"` | Codex requires dedupe |
| `first_prompt` | first user text in `user.message.content` or text blocks; telemetry `first_prompt` | first prompt text in `event_msg.payload.message` where `payload.type == "user_message"`, or first `response_item.payload.content` where `payload.role == "user"` | Codex requires first real user prompt |

### Token fields

| DB field | Claude exact JSONL / telemetry path | Codex exact JSONL path | Search note |
|---|---|---|---|
| `input_tokens` | `assistant.message.usage.input_tokens`; telemetry `input_tokens` | `event_msg.payload.info.total_token_usage.input_tokens` where `event_msg.payload.type == "token_count"` | Codex direct cumulative field |
| `output_tokens` | `assistant.message.usage.output_tokens`; telemetry `output_tokens` | `event_msg.payload.info.total_token_usage.output_tokens` where `event_msg.payload.type == "token_count"` | Codex direct cumulative field |
| `cached_input_tokens` | not normally stored in Claude JSONL collector path | `event_msg.payload.info.total_token_usage.cached_input_tokens` where `event_msg.payload.type == "token_count"` | Codex-only richer field |
| `reasoning_output_tokens` | not normally stored in Claude JSONL collector path | `event_msg.payload.info.total_token_usage.reasoning_output_tokens` where `event_msg.payload.type == "token_count"` | Codex-only richer field |
| `total_tokens` | not normally stored as one stored DB field here | `event_msg.payload.info.total_token_usage.total_tokens` where `event_msg.payload.type == "token_count"` | Codex-only richer field |

### Tool and code-change fields

| DB field | Claude exact JSONL / telemetry path | Codex exact JSONL path | Search note |
|---|---|---|---|
| `tool_counts` | `assistant.message.content[]` where block `type == "tool_use"`; telemetry `tool_counts` | `response_item.payload.name` where `response_item.payload.type == "function_call"` or `custom_tool_call` | Count by tool name |
| `tool_errors` | `user.toolUseResult.is_error` or `user.toolUseResult.status`; telemetry `tool_errors` | `response_item.payload.output` on `function_call_output` or `custom_tool_call_output`, plus status/error text if present | No single guaranteed scalar error key |
| `files_modified` | `user.toolUseResult.filePath`, aggregated; telemetry `files_modified` | file paths inside `response_item.payload.arguments`, `response_item.payload.output`, or patch-related `event_msg` such as `payload.type == "patch_apply_end"` | Usually derived from touched path set |
| `lines_added` | `user.toolUseResult.structuredPatch[].lines[]` entries starting with `+`; telemetry `lines_added` | unified diff or patch text inside `response_item.payload.arguments`, `response_item.payload.output`, or patch/apply-related `event_msg` | No single direct scalar field in Codex |
| `lines_removed` | `user.toolUseResult.structuredPatch[].lines[]` entries starting with `-`; telemetry `lines_removed` | unified diff or patch text inside `response_item.payload.arguments`, `response_item.payload.output`, or patch/apply-related `event_msg` | No single direct scalar field in Codex |
| `languages` | derived from `user.toolUseResult.filePath` extension; telemetry `languages` | derive from file paths found in `response_item.payload.arguments`, `response_item.payload.output`, or patch-related `event_msg` | Not a direct field in either provider |

### Shell and git fields

| DB field | Claude exact JSONL / telemetry path | Codex exact JSONL path | Search note |
|---|---|---|---|
| `git_commits` | `assistant.message.content[].input.command` for Bash tool calls matching `git commit`; telemetry `git_commits` | shell command text inside `response_item.payload.arguments` where `response_item.payload.type == "function_call"` or `custom_tool_call` | Search command text |
| `git_pushes` | `assistant.message.content[].input.command` for Bash tool calls matching `git push`; telemetry `git_pushes` | shell command text inside `response_item.payload.arguments` where `response_item.payload.type == "function_call"` or `custom_tool_call` | Search command text |

### Turn and runtime fields

| DB field | Claude exact JSONL / telemetry path | Codex exact JSONL path | Search note |
|---|---|---|---|
| `user_ts` | `user.timestamp` | timestamp on `event_msg` where `payload.type == "user_message"`, or timestamp on user `response_item` message | Direct event time |
| `assistant_ts` | `assistant.timestamp` | timestamp on `event_msg` where `payload.type == "agent_message"`, or timestamp on assistant `response_item` message, or `event_msg.payload.completed_at` | Choose normalized rule |
| `agent_ms` | derived from `assistant.timestamp - user.timestamp` | `event_msg.payload.duration_ms` where `payload.type == "task_complete"` | Codex has better direct duration |
| `permission_mode` | `permissionMode` | `turn_context.payload.approval_policy` | Semantic mapping, not literal same field |
| `workspace_roots` | not normally present as a stored Claude JSONL field | `turn_context.payload.workspace_roots` | Codex-only richer field |
| `model` | not normally stored in current Claude session_meta collector | `turn_context.payload.model` | Codex direct |
| `effort` | not normally stored in current Claude session_meta collector | `turn_context.payload.effort` | Codex direct |

### Interruption and lifecycle fields

| DB field | Claude exact JSONL / telemetry path | Codex exact JSONL path | Search note |
|---|---|---|---|
| `user_interruptions` | telemetry `user_interruptions`; not reliably direct in Claude JSONL collector | `event_msg.payload.type == "turn_aborted"`, unfinished tasks, interrupted tool runs | Codex requires derivation rule |
| busy segment start | derived from human-prompt event timing | `event_msg.payload.started_at` where `payload.type == "task_started"` | Best direct start source |
| busy segment end | derived from last agent event timing | `event_msg.payload.completed_at` where `payload.type == "task_complete"` | Best direct end source |

### Facet and outcome fields

| DB field | Claude exact JSONL / telemetry path | Codex exact JSONL path | Search note |
|---|---|---|---|
| `outcome` | `usage-data/facets/*.json -> outcome` | missing | No direct Codex local equivalent observed |
| `claude_helpfulness` | `usage-data/facets/*.json -> claude_helpfulness` | missing | No direct Codex local equivalent observed |
| `goal_categories` | `usage-data/facets/*.json -> goal_categories` | missing | No direct Codex local equivalent observed |
| `friction_counts` | `usage-data/facets/*.json -> friction_counts` | missing | No direct Codex local equivalent observed |

### How to read missing exact paths

When this table says:

- `missing`

it means no direct local Codex field was observed.

When this table says:

- `no single direct scalar field`

it means the value can still be computed, but only by parsing or combining event
content from one or more JSONL records.
