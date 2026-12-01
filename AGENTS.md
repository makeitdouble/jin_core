# AGENTS.md — JIN Core Engine

This file is the mandatory entry point for any coding agent working in this repository.

## Read order before changing code

1. Read `AGENTS.md`.
2. Read the relevant sections of `docs/JIN_ARCHITECTURE.md`.
3. Read `docs/JIN_DECISIONS.md` for product-intent constraints and rejected directions.
4. Read `docs/JIN_CURRENT_STATE.md` for transitional formats, stale legacy, known conflicts, and test status.
5. Inspect the current implementation end-to-end before editing it.

Do not treat README prose, historical docs/tests/comments, filenames, or search indexes as stronger evidence than the current source tree plus these documents. If sources conflict, report the conflict instead of silently choosing one.

## Source precedence

Use this order when deciding what is true:

1. Current source code for **what is implemented now**.
2. `docs/JIN_DECISIONS.md` for **what the product is intended to mean**.
3. `docs/JIN_CURRENT_STATE.md` for **known migrations/conflicts/temporary compatibility**.
4. Historical docs/tests/comments only as legacy evidence.

A current implementation can still violate a product decision. Do not hide that. State both sides and ask before changing product semantics.

## Architectural invariants

- JIN Core Engine is a model-agnostic cognitive runtime, not a chatbot skin and not a framework tied to one LLM.
- The normal model path is direct: user turn -> `AgentRuntime` -> `BrainNode`. Do not add a pre-Brain routing framework without an explicit task.
- Brain is the only foreground response route. `BrainNode` must resolve the canonical `brain` runtime/client; Service must never become a foreground response mode through `SERVICE_CONFIGURED`, model availability, or a legacy flag.
- Service is a logical background role. If no dedicated `SERVICE_API_BASE` is configured, `clients/registry.py` intentionally aliases the Service client to the Brain client; a dedicated Service endpoint changes only background execution.
- `USE_SERVICE_AS_BRAIN` is legacy config input only. `config_loader.py` may migrate it once and then removes the attribute from normalized config; launcher detection exists only to preserve old local configs during startup. Archived `SERVICE` roles/`RUNTIME_MODE=SERVICE` and the logger's old Service-output presentation are reader compatibility, not live routing.
- `RuntimeContext` is the in-process live state hub for a runtime session. Do not create parallel sources of truth for state it already owns.
- L2 and L3 are **removed architectural layers**. Do not restore them from old README/tests/indexes. Any surviving L2/L3 names must be classified as compatibility, stale tests/docs, UI residue, or dead legacy before touching them.
- Durable facts belong in L-T. FRAME is live operational memory; do not reintroduce a durable FRAME/L2/L3 hierarchy.
- Active Memory, Delayed Memory, L-T facts, persistent Files, live FRAME memory, and session/bootstrap state are different systems with different lifetimes. LOGS is a disk archive projection, not another memory layer. Do not collapse them into one generic memory store.
- D062 owner-approved heartbeat exception supersedes USER-only continuation wording below: visible autonomous output or an ACTION attempt (including failure) can own/save continuation without a USER row. Greeting-only and reasoning-only ticks cannot. Each tab has its own idle deadline and disk-restored interval; browser activity resets waiting, never the active chain. Only the initial tick carries HEARTBEAT_TICK_MESSAGE. CLEAR counts distinct meaningful heartbeat turns alongside USER rows; late completion does not lift it.
- Session continuity must distinguish a real USER move, a completed turn, an interrupted USER-only turn, an action-only completion, and a blank bootstrap tab. A real USER row can become the newest conversation move without a visible JIN row; a blank tab cannot.
- Bootstrap lifecycle is owner-locked: greeting only + close is not a saved session; any real USER send makes it saveable, including Stop before/after that send. A completed USER turn restores USER then its own JIN/reasoning, with one divider after the source session, never inside the pair. See D049 in `docs/JIN_DECISIONS.md`; do not change this flow or re-pair unrelated turns to hide corrupt logs.
- Normal continuation is disk-owned: JSONL dialogue/actions/tool checkpoints plus the latest saved `logs/.../frames` snapshot; Active/Delayed/L-T/Facts retain their existing disk owners. Browser cognitive storage is a page-local projection and must never hydrate the server or choose a source session (D057). The retired durable `jin.sessionCheckpoint.v2` browser value is cleared at page startup rather than used for reload continuity.
- Soft reconnect reuses the live server `RuntimeContext`. After backend restart, restore from disk again; never import `runtime_resume` contents. Explicit archive checkout sends only a source ID, which the server resolves again.
- A missing/deleted archive cannot be replaced by browser contents. Blank/greeting-only tabs cannot become continuation owners; the newest surviving real USER move owns normal bootstrap.
- Session CLEAR persists `logs/.continuation-cleared.json`, a disk barrier recording USER row counts. Passive completions/actions cannot lift it; a new real USER row can. Explicit archived restore remains available.
- Keep session lineage and original snapshot timestamps. Explicitly empty disk FRAME/tool results are authoritative; never revive them from a stale prompt or browser cache.
- Session-action history is structured continuity data. Preserve supported part metadata across persistence/bootstrap (for example JIN_COLOR `parts[].colors`), not only the visible action text.
- JIN color belongs to server `RuntimeContext` and its disk checkpoint/actions. Browser room state is only a projection; it never outranks disk on reload.
- Ordinary Brain turns include the previous successful reasoning block. Its projection keeps both edges and may replace only the middle with an explicit `CUTTED N chars` separator; action/recovery follow-ups build their own reasoning context and must not duplicate the ordinary block.
- `<PREVIOUS_CHAT_MESSAGES>` is bounded by the newest three pairs, not by a per-message character cap. Preserve each selected USER/JIN message in full; normalize physical newlines to literal `\\n` without silently truncating content.
- Archived restore intentionally stages historical resources and replays them through the real action path after the one-shot restore response. Do not add a second late apply path.
- Anonymous mode permits ASSET_ACTION writes to assets and explicitly linked folders under normal path/overwrite guards. Other restricted writes and shadow-mode restrictions remain in force; anonymous memory retains its separate profile.

## Runtime actions

- `contracts/*.json` are the canonical model-facing contracts for concrete action schemas and action-specific rules. Every concrete contract keeps its human-readable `schema` lines before `rules`; failed action results reuse that schema instead of inventing a second error-format contract.
- Failed runtime actions are not completion. Render their tool result as readable text (status/reason, supplied payload when relevant, and the correct action schema), then use the shared failure follow-up so Brain continues from the failure rather than assuming the mutation happened.
- Keep `rules/runtime.py` for cross-action sequencing/loop invariants, not duplicated field-by-field action instructions.
- Every new action needs: contract -> parser/normalization -> guard if needed -> dispatcher/handler -> emitted state/result -> tests.
- Runtime action execution is source-ordered. For each emitted call, finish `prepare -> run` before touching the next call. Contract `runtime_order` orders model-facing instruction assembly only; do not reintroduce action stages, a visual collector, or another execution-priority layer.
- Streaming can split markers at arbitrary chunk boundaries. Always test complete, split, repeated, incomplete, false-prefix, and flush/stop cases.
- Do not let executable private action markers leak into visible answer text. A marker immediately preceded by an opening quote/backtick/bracket is a literal example: keep it visible and do not execute it, including across stream chunk boundaries.
- Canonical `JIN_COLOR` and `JIN_SIZE` syntax is paired XML with the payload in the body: `<JIN_COLOR> #00f2ff </JIN_COLOR>` and `<JIN_SIZE> w:120 h:120 </JIN_SIZE>`. Inline/colon forms are localized legacy compatibility only. Marker removal must preserve ordinary visible text on both sides of the marker.
- `JIN_SIZE` accepts positive decimal `px`, `vw`, `vh`, and `%` values; unitless values mean `px`. Preserve relative units through parsing/events and resolve them against the live browser viewport only when applying the action. `%` is axis-relative (width -> viewport width, height -> viewport height); `vw` and `vh` always use their named viewport axis. Persist the resulting rendered room geometry in pixels.
- JIN visual markers are ordinary source-ordered runtime actions, not a special collected sequence. Drop only a true no-op repetition in the same runtime-message scope; preserve alternation such as red -> blue -> red and allow the same color again in a later message.
- `JIN_REACTION` canonical syntax is paired XML with one emoji: `<JIN_REACTION> 😂 </JIN_REACTION>`. The older colon form is compatibility only.
- Skill loading is model-facing `<LOAD_SKILLS_CONTEXT> skill1, skill2 </LOAD_SKILLS_CONTEXT>` and unloading is `<UNLOAD_SKILLS_CONTEXT> skill1, skill2 </UNLOAD_SKILLS_CONTEXT>`; each comma-separated list expands to ordered internal `LOAD_SKILL`/`UNLOAD_SKILL` actions.
- MCP integrations live behind the one generic `CALL_MCP` action. Expose it only when a loaded skill has a valid canonical `<MCP_SERVER>...</MCP_SERVER>` declaration; keep semantic guidance in the skill and live tool names/input schemas in the discovered `<MCP_RUNTIME>` block. Preserve one MCP connection per loaded skill across follow-ups, never reuse cached MCP call results, and hydrate returned MCP images into the normal pinned-file/next-follow-up attachment path.
- Do not emit the same action twice because two parser paths recognized the same marker.
- Current Delayed save contract is `<SAVE_DELAYED_MEMORY>` with a JSON body. The old `<SAVE_DELAYED_MEMORY_CONTENT>` key/value format is legacy only.
- Current Active create/update model boundary is one flat structured JSON contract: `SAVE_ACTIVE_MEMORY`. If root `id` is present, the existing record with that exact `AM-xxxxxx` or child-owned `SUB-AM-xxxxxx` id is updated; without `id`, a new record is created. Create requires `conditions` and may add up to three custom root fields. Update uses the remaining root fields as changes; `conditions` may always change, while custom fields must already exist. Plain prose such as a trailing `(field: value)` remains conditions, not schema. Old `UPDATE_ACTIVE_MEMORY` markers and payload shapes are not accepted by the current Active Memory write parser.
- `WEB_SEARCH` is effective only when the configured provider is actually available (`settings.CAN_SEARCH`). `DEEP_RESEARCH` remains available for multi-agent analysis without a provider and may request web searches only when `settings.CAN_SEARCH` is true; do not invent client-side API-key shape regexes when the provider has no stable key-shape contract.
- `CLEAN_TOOL_RESULTS` is a paired block. `<CLEAN_TOOL_RESULTS> T1, T2, T3 </CLEAN_TOOL_RESULTS>` removes one or more modern results by exact comma-separated IDs, atomically; an empty `<CLEAN_TOOL_RESULTS></CLEAN_TOOL_RESULTS>` block clears everything, including legacy ID-less results. Unknown/malformed IDs fail without clearing anything. The old bare and `<CLEAN_TOOL_RESULTS: T1 >` forms are not executable.
- `BRAIN_MAX_FOLLOWUPS=0` means unlimited executable workflow follow-ups. A positive cap ends executable follow-ups at that count and then runs one final response tick with runtime actions disabled. Malformed-action recovery has one separate repair tick outside that ordinary budget; a second malformed attempt stops the repair loop and uses the same final non-executable response path.
- `SAVE_SESSION` is not a current runtime-action contract in this snapshot. Treat old references as legacy/session-restore compatibility until proven otherwise.

## UI / visual language

Before introducing any visual state, find and reuse the closest existing JIN UI primitive.

- Do not invent new highlight colors, glows, banners, badges, icons, gradients, or interaction patterns without explicit owner approval.
- Reuse existing DOM structure, CSS variables, typography, radius, spacing, animation, and semantic states whenever possible.
- Color already carries runtime meaning. A new decorative color is not harmless.
- Loaded context, mere ID reference, pin state, pause state, inspect/modal open, and delete/restore are different semantics. Do not map all of them to one generic `highlight()` call.
- For UI fixes, verify the actual rendered DOM/event path, not only data/state mutation.
- Bubble skins are `dark`, `light`, and `bamboo`. Normal theme defaults to dark and Win95 to light; a user-selected skin that differs from the theme default is pinned across theme changes. Preserve `jin_bubble_skin` / `jin_bubble_skin_pinned` semantics.
- Live Avatar scaffold rings do not rotate. Scaffold rings/rays use the same context-pressure color as the context meter; ray peak opacity scales from about 0.10 to 0.70 with pressure and breathes to zero on a 30-second cycle. Center hide must include scaffold, runtime/memory rings, file ring/dots, and center rings, then enter dormant mode after the 420 ms fade so hidden animations stop.
- For bootstrap/restore visual fixes, locate every writer and prove there is one authoritative final apply path.
- Normal bootstrap renders at most the three newest real USER moves with their JIN/reasoning when present, followed by a divider dated to the last message in that source session (JIN completion, otherwise USER; omit it when timestamps are unavailable). Preserve USER-only interrupted/action-only moves without manufacturing an empty JIN bubble, and do not duplicate this tail during explicit archived restore.
- The first bootstrap color transition is the one 2-second transition; ordinary/live color changes use the shared 333 ms avatar-and-scene transition. Do not restore an old tint queue or add a second transition writer.
- Session-action interruption telemetry is causal UI state: validator/reasoning loops and context/output-limit recovery entries must be recorded/emitted when detected, before automatic follow-up/recovery starts.
- L-T rows use a short default preview (currently 50 characters), but a fact that is bubbled by reference/citation/context-loaded state must show its full value rather than a truncated citation.
- L-T facts absorbed by Delayed reports are hidden in the default active view unless context-loaded; the L-T counter toggles `show all` / `show active`. Keep normal fact sorting in both modes, and keep report-linked fact IDs opening the existing Delayed report modal.
- Memory inspector editing is value-only: double-click opens the existing hover card as an editor; FRAME edits only the latest frame value, Active edits conditions/value while preserving metadata/custom fields, and L-T edits only the fact value. Keys/IDs are not editable. Drafts remain page-local until the checkmark succeeds; rollback restores the last acknowledged value.
- Active and L-T explicit edits must surface the server `updated_at` immediately. Active pause/resume writes must synchronize the canonical Active store before later edits so a UI status change cannot be overwritten by stale backend state.
- FRAME values follow the detected language of the current user message while FRAME keys remain structural English `snake_case`; do not turn localized values into localized keys.
- Composer attachment chips are projections of already-pinned persistent files: click opens the existing preview, hold detaches from the message/context, and detach must not delete the persistent file or auto-expand Console.
- The panel has six navigation tabs: the five memory views `FRAME`, `ACTIVE`, `DELAYED`, `L-T`, `FILES`, plus `LOGS`. `session_title` is a protected FRAME field and is the archive title source. LOGS short-click opens restore in a new tab; the shared 1500 ms hold/delete interaction removes only that saved disk archive and may remove its now-empty date directory. Never let a still-open writer resurrect a deleted archive.
- Completed assistant output uses the explicit `Copy all` control under the avatar/message shell. Do not restore invisible bubble double-click/long-hold copy-or-retry gesture zones; answer rating remains release-gated off.
- Live Avatar L-T facts fan out in batches of 100 over additional outer lanes. Keep Active Memory between the outermost L-T lane and the file ring, and reuse the existing memory-row hover zoom/reference highlighting rather than adding a competing ring effect.
- Hover/detail metadata must survive non-semantic refreshes: counter-only runtime-action updates and bootstrap normalization must not silently erase tooltip/swatch data.
- Do not add `backdrop-filter`/blur or new translucent effects casually. Existing shadow/tint depth is deliberate.

## Change discipline

- Respect the requested scope. If asked to analyze only, do not edit.
- Prefer the smallest coherent fix over architectural tourism.
- Do not duplicate an existing listener, timer, writer, parser, storage path, or style primitive just to make a symptom disappear.
- Do not mass-format files or change line endings for a narrow fix.
- Do not add dependencies without a concrete need.
- Preserve existing user changes. Do not overwrite unrelated dirty work.
- Compatibility belongs in a localized adapter, not scattered across runtime/UI/rules.
- Do not guess IDs, state owners, ordering, or root causes.

## Required investigation before a patch

Trace the affected flow through all relevant stages:

`source -> normalization -> canonical owner -> persistence -> bootstrap/restore -> prompt/action path -> emitted event -> UI projection -> tests`

For stateful bugs, find **all readers and all writers**. For visual bugs, find every writer of the relevant CSS variable/DOM state. For runtime actions, find every parser and dispatcher path that can emit the same action.

## Verification

At minimum, run the checks that apply to the change:

- syntax/import check;
- targeted unit/client-contract tests;
- `git diff --check` when git metadata is available;
- targeted search for the removed/renamed format;
- duplicate writer/listener/timer search;
- serialize -> reload -> hydrate round trip for restore/state changes;
- explicit-empty-vs-missing tests for disk bootstrap fields, plus page-local projection timestamp/lineage invariance for field-only cleanup;
- blank-tab vs completed vs interrupted USER-only vs action-only latest-session selection, separately for normal and anonymous log roots;
- dialogue-tail freshness independent of runtime `saved_at`, disk-source selection after physical deletion, write-failure preservation, and the disk USER-count clear barrier across multiple tabs;
- structured session-action metadata round trip (including JIN_COLOR swatch/hex hover);
- JIN_COLOR server-context -> raw runtime log/checkpoint event -> disk bootstrap -> one `session_actions_update` reconciliation round trip, including physical-reload and stale-source replacement;
- full-text recent-message context tests beyond the former character cap, including physical-newline escaping and the three-pair limit;
- ordinary-turn previous-reasoning inclusion and middle-crop tests, plus absence of duplicate ordinary reasoning in action/recovery follow-ups;
- chunk-boundary tests for stream/action parsing;
- legacy-record + modern-record tests for compatibility/timestamps;
- real DOM/render-path check for UI behavior;
- search capability tests with configured/blank/placeholder provider credentials when touching search contracts or prompt exposure;
- patch apply check against the exact source snapshot when delivering `.patch`.

Do not claim the repository is green unless the relevant tests actually pass. See `docs/JIN_CURRENT_STATE.md` for the full-suite status of the exact inspected snapshot.

## Handoff format

When you finish a coding task, report:

1. root cause;
2. files changed;
3. exact behavior changed;
4. checks/tests run and their result;
5. remaining assumptions/risks;
6. any conflict between current code and documented product intent.

Keep this file short. Put architecture detail in `docs/JIN_ARCHITECTURE.md`, durable decisions in `docs/JIN_DECISIONS.md`, and migrations/known conflicts in `docs/JIN_CURRENT_STATE.md`.

## Self-reflection — D064

RUN_SELF_REFLECTION is optional and initial-heartbeat-only, with its hint/contract
hidden when no eligible archives exist. Errors/Stop never request immediate
follow-up or move its cursor. Exclude every live session and anonymous archives;
anonymous Brain contexts may read the shared intuition block. See
`docs/SELF_REFLECTION.md` for stable evidence indexes and atomic ownership.
