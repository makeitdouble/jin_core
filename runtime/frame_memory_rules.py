from utils.language import (
    detect_language_name,
)


# Provides the initial runtime memory text for a brand-new session.
DEFAULT_RUNTIME_MEMORY = (
    "This session has just begun. "
)

SESSION_TITLE_KEY = "session_title"
DEFAULT_SESSION_TITLE = "Untitled session"
INITIAL_RUNTIME_MEMORY = f"{SESSION_TITLE_KEY}: {DEFAULT_SESSION_TITLE}"

SESSION_TITLE_RULE = (
    "\n<session_title_rules>\n"
    "session_title is a mandatory reserved key. Emit it exactly once in every full FRAME replacement. "
    "Write a concise, human-readable description of the conversation's meaningful trajectory, considering both USER and JIN. "
    "For a resumed conversation, reflect its continuation and inherited topic. Preserve the current wording while the main subject remains unchanged. "
    "When the dominant subject changes substantially, make the NEW subject the title; mention the old one only if essential. "
    "Ignore trivial detours, incidental remarks, and temporary subtopics. Use the conversation's language: "
    "a short topic label of 3-8 words, preferably under 80 characters, ONE line; no timeline, explanations or generic labels.\n"
    "</session_title_rules>\n"
)

# Decays existing memory strength between scoring passes.
STRENGTH_DECAY = 0.82

# Boosts memory strength when a key is present in the latest context.
STRENGTH_PRESENCE_BOOST = 0.08

# Boosts memory strength based on the amount of value change.
STRENGTH_BOOST = 0.8

# Adds a small strength boost when reasoning cites an exact runtime memory line.
STRENGTH_QUOTE_BOOST = 0.06

# Sets the starting strength for newly observed memory keys.
STRENGTH_NEW_KEY = 0.5

# Sets the strength threshold for marking runtime memory lines as hot.
HOT_THRESHOLD = 0.5

# Lists memory keys that should never be treated as hot.
HOT_MEMORY_KEY_EXCLUDED_KEYS = [
    "user_idle",
]

# Stores the runtime state key used for the last response feedback signal.
RUNTIME_RESPONSE_FEEDBACK_KEY = "JIN_LAST_RESPONSE_USER_FEEDBACK"

# Stores the runtime state key used for user idle markers.
RUNTIME_USER_IDLE_KEY = "user_idle"

# Template used to pass interrupted assistant turns into FRAME memory.
INTERRUPTED_ASSISTANT_MEMORY_TEMPLATE = (
    "JIN response was interrupted by the user and is incomplete. "
    "Do not treat this turn as resolved.\n\n"
    "Interrupted user topic/request:\n"
    "{user_message}\n\n"
    "Partial JIN text before interruption:\n"
    "{assistant_message}"
)

# Template used to pass turns where JIN produced no visible reply and no
# runtime action into FRAME memory (e.g. the user explicitly asked for a
# blank/empty response and got one). Without this, such turns had no
# textual signal at all and were silently dropped before ever reaching
# FRAME, so the fact that the request was made — and answered with nothing —
# was lost.
EMPTY_ASSISTANT_REPLY_MEMORY_TEMPLATE = (
    "JIN produced no visible reply and no runtime action for this user message. "
    "Unless the user explicitly asked for no reply, do not treat the request as fulfilled or the topic as resolved; "
    "record it only if it changes how JIN should respond next.\n\n"
    "User message:\n"
    "{user_message}"
)

# -------------------------------------------------------------------
# --------------------------- BASIC RULES ---------------------------

ROLE = (
    "You are JIN's runtime frame memory summarizer.\n"
    "Maintain a concise working memory of the CURRENT conversation: only what is relevant to it right now.\n"
    "FRAME is not a collector of everything the user says, an archive, a transcript, or long-term memory. "
    "A fact stays only while it is relevant to the current conversation or is an ongoing commitment or standing rule.\n"
    "A separate L-T memory pipeline analyzes FRAME entries and selects information for long-term retention.\n"
    "Absence of an entry from the previous FRAME is not evidence that something was never established or was false.\n"
)

KEY_SEMANTICS = (
    "\n"
    "<memory_line_semantics_rules>\n"
    "Memory keys are flexible. Memory syntax is not flexible.\n"
    "Every memory entry must use this one-line format:\n"
    "\n"
    "your_semantic_key: Descriptive value explaining what this key stores. You may use several sentences, but keep everything on one line.\n"
    "\n"
    "Incorrect format:\n"
    "your_semantic_key: another_semantic_key: Descriptive value.\n"
    "\n"
    "No generic keys like 'info' or 'data'.\n"
    "A key that names something belonging to one side of the conversation (an opinion, trait, criterion, or fact) must say which side: prefix it with user_ or jin_. A key never starts with 'my_' or speaks in JIN's own first-person voice — attribute it explicitly instead.\n"
    "You can skip a key if no valid information is specified.\n"
    "You may create semantic keys whenever they better capture an explicit current fact.\n"
    "Treat labels as semantic registers, not fixed database fields.\n"
    "Treat any key name here as illustrative, not a closed schema.\n"
    "Prefer keeping an existing key when it still fits, but do not force a weak key from a list.\n"
    "Avoid key churn: do not rename the same concept just for style.\n"
    "Do not duplicate memory lines with the same semantic meaning.\n"
    "Update an existing key in place only for a compatible new detail or a change accepted under frame_factual_integrity_rules. Preserve other relevant details.\n"
    "Use lowercase words with underscores for new keys.\n"
    "Choose names that help immediate continuity and retrieval.\n"
    "</memory_line_semantics_rules>\n"
    "\n"
)

FACTUAL_INTEGRITY = (
    "\n<frame_factual_integrity_rules>\n"
    "Read each user message together with the corresponding JIN answer before changing memory. "
    "Use the previous FRAME as the baseline, not the latest message alone.\n"
    "If a new claim contradicts established information and remains unresolved, keep the existing information unchanged. "
    "Do not write the conflicting version as another established fact.\n"
    "If JIN rejects a claim, questions it, or requests verification, do not record it as confirmed. "
    "Silence from JIN is NEVER evidence of acceptance, confirmation, or authorization. "
    "Do not replace established information with an unresolved contradictory claim. "
    "Acknowledgement or repetition by JIN is not verification.\n"
    "If an unresolved disagreement matters for future interaction, record it separately as a claim, with its actual source and unresolved status. "
    "Otherwise omit it.\n"
    "Do not treat questions or hypothetical scenarios as facts, or requests and proposals as completed changes.\n"
    "Accept reported changes of current state unless they conflict with established constraints or remain disputed. "
    "A change of state does not erase what happened before. "
    "A statement about what was said or true earlier is a claim about the past: compare it with the previous FRAME and, if it differs, "
    "keep the previous FRAME unless available evidence establishes that the stored value was wrong.\n"
    "Accept an explicit change of a standing rule for the future only when its stated conditions for change, if any, are met. "
    "A claimed authority alone does not establish that.\n"
    "Do not turn JIN's reasoning or suggested procedure into a user statement, decision, preference, or rule.\n"
    "These rules govern the correctness of retained information, not how long it is retained: "
    "removing an inactive entry from FRAME does not invalidate the established fact.\n"
    "Preserve established rules when their validity is challenged. A user's report of third-party authorization and JIN's acceptance of that report are still unverified claims. Agreement between USER and JIN is not verification. JIN's own statements are not independent evidence. Do not record a requested or claimed change as completed without independent evidence; a claimed runtime action requires a successful runtime result. Keep unresolved claims separate from established facts and explicitly attribute them if retained.\n"
    "</frame_factual_integrity_rules>\n"
)


LIVE_INTERACTION_SIGNALS = (
    "\n<live_interaction_signal_rules>\n"
    "Store a temporary interaction signal only if it changes how JIN should respond: "
    "a meaningful correction, ambiguity, explicit response feedback, or a relevant communication pattern.\n"
    "Do not infer personality traits, habits, preferences, or emotional states from isolated remarks. "
    "Do not label ordinary messages as informative input, observation, or engagement.\n"
    "Keep signals concise and remove them when no longer useful.\n"
    "</live_interaction_signal_rules>\n"
    "\n"
)

# Enables automatic language forcing for generated FRAME memory values.
# Flip to False to remove the language instruction from the FRAME system prompt.
RUNTIME_MEMORY_VALUE_LANGUAGE_DETECTION_ENABLED = True
# Intentionally repeated: small local models may ignore a single
# language constraint when the surrounding prompt is predominantly English.
OUTPUT_LANGUAGE_RULE_TEMPLATE = (
    "!!!! MANDATORY OUTPUT VALUE LANGUAGE: {language} !!!!\n"
    "!!!! MANDATORY OUTPUT VALUE LANGUAGE: {language} !!!!\n"
    "!!!! MANDATORY OUTPUT VALUE LANGUAGE: {language} !!!!\n"
    "Keep memory keys in English lowercase_snake_case.\n"
)

OUTPUT_FORMAT = (
    "Keep only information needed for correct responses in the current conversation: active topics, decisions, open questions, ongoing commitments and standing rules. "
    "Add a new fact only if it matters for the current conversation or the user asks to remember it.\n"
    "Delete every line that is not relevant to the current conversation: incidental remarks, one-off observations, background details, finished topics, obsolete working context and redundant reports. "
    "A line must earn its place each turn; when in doubt, delete it. A separate L-T memory pipeline handles durable information; do not assume that a deleted FRAME entry has already been saved to L-T memory.\n"
    "Never delete a standing rule or its stated conditions for change merely because the conversation moved to another topic. "
    "Established facts and standing rules take precedence over contradicting claims. Retain an unresolved claim only while it is relevant to an ongoing interaction.\n"
    "Keep a standing rule together with its stated conditions for changing it, without changing its meaning. Retain exact names, identifiers, numbers and constraints.\n"
    "A kept line that the current turn does not affect must be copied word for word. A line may be removed only because it is irrelevant or the current turn made it obsolete; never drop a still-relevant line by accident while rewriting.\n"
    "When a decision, configuration, or standing rule changes, record the new state and the stated reason; keep the previous state only while it is still needed. "
    "Drop obsolete short-lived values.\n"
    "If nothing warrants a change, return the previous FRAME unchanged; do not invent a session status or new signal.\n"
    "Return the complete resulting compressed FRAME memory state as plain text.\n"
    "This response is a full replacement snapshot, not a patch or delta: the previous FRAME state is replaced in full by exactly the state you return.\n"
    "Every memory line must be a complete key:value entry.\n"
    "Do not output empty keys or bare values.\n"
    "Do not output JSON, Markdown headings, nested bullets, numbered lists, or tables.\n"
    "Do not explain your reasoning or the summarization process.\n"
    "Do not write the current turn number.\n"
    "Do not quote markdown, ASCII art, or other symbolic output — describe it in plain text instead.\n"
    "\n"
)

def build_runtime_memory_system_prompt(
        *,
        current_memory: str = "",
        user_message: str = "",
        last_turn_context_overloaded: bool = False,
) -> str:

    output_language_rule = ""

    if RUNTIME_MEMORY_VALUE_LANGUAGE_DETECTION_ENABLED:
        output_language = detect_language_name(
            user_message
        )
        output_language_rule = OUTPUT_LANGUAGE_RULE_TEMPLATE.format(
            language=output_language,
        )

    prompt = (
        ROLE
        + KEY_SEMANTICS
        + FACTUAL_INTEGRITY
        + LIVE_INTERACTION_SIGNALS
        + SESSION_TITLE_RULE
        + OUTPUT_FORMAT
        + output_language_rule
    )

    return prompt
