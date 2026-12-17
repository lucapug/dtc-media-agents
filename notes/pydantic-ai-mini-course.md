# PydanticAI Mini-Course

A standalone primer on [PydanticAI](https://pydantic.dev/docs/ai/), written as a companion to the
DataTalksClub course *Production AI Agents for Generative Media*. The goal is to learn the
framework itself, not just the slices the course uses — but every concept is anchored to where the
course and the capstone will make you use it.

> Version note: this fork pins `pydantic-ai-slim[openai,mcp] 2.71.0` (see `uv.lock`). PydanticAI
> renamed several APIs across major versions, so older tutorials online may disagree with the
> names here. When in doubt, trust the course code (`02-multi-agent-media-workflows/code/`) and
> the [official docs](https://pydantic.dev/docs/ai/).

The running metaphor for this whole file: **a restaurant kitchen**. PydanticAI is not the stove
(that is Nebius Serverless); it is the *brigade system* — who decides what, how orders are typed,
how dishes are checked before they leave the kitchen.

## Contents

1. [What PydanticAI is](#1-what-pydanticai-is)
2. [The agent loop](#2-the-agent-loop)
3. [Models and providers](#3-models-and-providers)
4. [The Agent object](#4-the-agent-object)
5. [Tools](#5-tools)
6. [Observability](#6-observability)
7. [Structured output](#7-structured-output)
8. [Dependencies](#8-dependencies)
9. [Multi-agent patterns](#9-multi-agent-patterns)
10. [MCP](#10-mcp)
11. [The Harness and Pax](#11-the-harness-and-pax)
12. [Where the course uses each concept](#12-where-the-course-uses-each-concept)
13. [Kitchen glossary](#13-kitchen-glossary)
14. [Flash cards](#14-flash-cards)
15. [Learn by rebuilding](#15-learn-by-rebuilding)
16. [Resources](#16-resources)

---

## 1. What PydanticAI is

An agent framework by the Pydantic team, with the same philosophy as FastAPI and Pydantic itself:
type hints as contracts, validation at the boundaries, dependency injection.

What that buys you, specifically for media agents:

- Tool arguments come from Python signatures, so the model cannot invent a schema.
- Tool results and final answers can be validated before your code acts on them.
- The agent layer is model-agnostic: same agent, different LLM (the course swaps in fallback
  models without touching the agent).

Why the course needs this: media agents launch GPU work that costs real money and takes minutes.
"Media agents are an engineering problem, not a prompting problem" — you need typed gates,
retries with feedback, and a log of every call, not just a good prompt.

Packaging: the course installs the slim core with only the extras it needs:

```bash
uv add "pydantic-ai-slim[openai,mcp]"
```

The kitchen: PydanticAI is the brigade system — the chef, the stations, the pass, and the rule
that nothing leaves the kitchen unchecked.

## 2. The agent loop

One mental model to keep:

```mermaid
flowchart LR
    P["run(prompt)"] --> AG["Agent<br/>instructions + tools"]
    AG --> LLM["model"]
    LLM -- "tool call (typed args)" --> T["tool runs in our code"]
    T -- "result / ToolReturn" --> LLM
    LLM -- "final answer" --> V["output validation"]
    V -- "invalid: retry" --> LLM
    V -- "valid" --> OUT["result.output"]
```

The model proposes; the framework validates; your code executes. This repeats until the model
produces a final answer that passes validation.

Kitchen: the ticket arrives, the chef reads the standing briefing, shouts typed orders at the
stations, plates come back, the pass checks the final plate before it leaves — if it is
off-spec, it goes back to the chef with a correction note.

## 3. Models and providers

A model in PydanticAI is a swappable brain. For OpenAI-compatible endpoints (Nebius Token
Factory), point the OpenAI model class at the custom base URL:

```python
import os
from pydantic_ai.models.openai import OpenAIChatModel
from pydantic_ai.providers.openai import OpenAIProvider

model = OpenAIChatModel(
    model_name="zai-org/GLM-5.3-Flash",
    provider=OpenAIProvider(
        base_url="https://api.tokenfactory.nebius.com/v1/",
        api_key=os.environ["NEBIUS_API_KEY"],
    ),
)
```

### Fallbacks: availability vs validity

An agent run makes many LLM calls, and a busy model sometimes answers HTTP 529 ("System is
overloaded"). `FallbackModel` chains models: on such an error the same request goes to the next
one.

```python
from pydantic_ai.models.fallback import FallbackModel

lesson_model = FallbackModel(
    token_factory_model("zai-org/GLM-5.3-Flash"),
    token_factory_model("MiniMaxAI/MiniMax-M3.1-Flash"),
    token_factory_model("nvidia/Nemotron-3.5-Super-VL"),
)
```

Two rules the course teaches:

- Use fallbacks for the *media agent*: one busy model must not break a run. A call a fallback
  answered costs that model's price.
- Never use fallbacks for a *judge*: a fallback would switch judges on a busy minute, and you
  would get verdicts from a model you did not test. Pin the judge, test that one.

Kitchen: the substitute chef keeps service alive when the head chef is busy — but you do not
swap food critics mid-tasting.

## 4. The Agent object

The Agent bundles model, instructions and tools:

```python
from pydantic_ai import Agent

media_instructions = """
You help user create a video advertisement based on the idea they give you.

First generate an image and then use the image to generate a video. The
video should be 5 seconds with 16 fps unless user asks for a different
configuration.

Before generating the video, make sure that the image contains what you expect.
If it doesn't, regenerate it with a different prompt.
""".strip()

media_agent = Agent(
    model=model,
    tools=[sana_generator.generate_image_tool, wan_generator.generate_video_tool, view_image],
    instructions=media_instructions,
)
```

Three text slots, with different lifetimes:

| Slot | Set where | Lifetime | Kitchen |
| --- | --- | --- | --- |
| Instructions | Agent constructor | Every run of this agent | Standing briefing |
| Prompt | Each `run()` call | This run only | Today's ticket |
| Tool docstrings | Each function | Every run, read by the LLM | The recipe taped to the station |

If you do not set `name=`, PydanticAI infers it from the variable name — that is why the course's
`NamedCallback` prints `media_agent`.

Running, three ways:

```python
result = await media_agent.run(prompt)              # async (notebooks)
result = media_agent.run_sync(prompt)               # sync code
async with media_agent.run_stream(prompt) as s: ... # streamed
print(result.output)                                # final validated answer
```

Other useful results: `result.usage()` (tokens), `result.all_messages()` (full transcript —
feed it back via `run(..., message_history=...)` to continue a conversation).

## 5. Tools

A tool is a plain Python function. Everything the model needs is read from the function itself:

- name = function name
- description = docstring (the model reads it — write it for the model, not for humans)
- arguments schema = signature + type hints
- return value = what goes back into the conversation

Registration: `tools=[fn]` on the constructor, or the decorators `@agent.tool` (gets a
`RunContext`) and `@agent.tool_plain` (no context).

### The two tools that matter for production media

`ToolReturn` splits what the framework sees from what the model additionally sees:

```python
from pathlib import Path
from pydantic_ai import BinaryContent, ToolReturn

def view_image(path: str) -> ToolReturn:
    """
    Look at an image. Use it to check a generated image before making a video from it.
    """
    return ToolReturn(
        return_value=f"Image {path} is attached",   # tool result
        content=[BinaryContent(data=Path(path).read_bytes(), media_type="image/png")],  # sent to the model too
    )
```

Lesson 2.2's problem: the agent received a *path*, not pixels, so it made a video from an image
nobody had looked at. `ToolReturn` + `BinaryContent` closes that gap: the image enters the
conversation and a multimodal model can actually look.

`ModelRetry` is how a tool pushes back. Raise it and the model gets the feedback and must call
again:

```python
from pydantic_ai import ModelRetry

def generate_keyframe_options(prompts: list[str]) -> list[str]:
    if not 1 <= len(prompts) <= 4:
        raise ModelRetry("Send between 1 and 4 prompts: one Job pays one model load.")
    ...
```

Two distinct pushback patterns from lesson 2.4:

- **`raise ModelRetry(reason)`** — when the agent can *recover* (wrong argument count, unreviewed
  keyframe, `gate()` refusal): PydanticAI sends the reason back and asks the model to try again.
- **Return a `"Stop: ..."` string** — when the budget is *exhausted* (e.g. `len(card.batches) >= 2`):
  no retry will fix it, so returning a plain stop message lets the agent finish cleanly and report
  to the user.

### Idempotent tools and anti-reward-hacking (lesson 2.4)

LLMs are stochastic and persistent. Two defensive patterns from `04-judge-loop`:

- **One review per image**: `review_image` caches `card.reviews[image]` and returns the saved
  `Review` on repeat calls — the agent cannot re-roll the judge until it gets a `PASS`.
- **Keyed batches**: `card.batches[tuple(prompts)]` returns the same batch if the agent repeats
  identical prompts, so accidental repeats don't burn a batch slot.

### The boundary principle (lesson 2.3, "Who decides what")

- The agent decides *when*: when to start an Endpoint, which prompts to send.
- Our code decides everything that *costs money or touches credentials*: GPU type, spot or
  on-demand, tokens, caps, cleanup.

Instructions alone are not a guarantee. Every rule that protects an expensive step lives in tool
code, not in the prompt — the agent can ignore a prompt; it cannot bypass your function body.

Kitchen: the chef decides when to fire the expensive course, but the walk-in fridge stays
locked; only the stations hold keys, and the pass rejects any plate that skips a check.

## 6. Observability

The course's pattern: an event stream handler that prints every tool call.

```python
from pydantic_ai.messages import FunctionToolCallEvent

class NamedCallback:
    def __init__(self, agent):
        self.agent_name = agent.name

    async def print_function_calls(self, ctx, event):
        if hasattr(event, "__aiter__"):            # nested stream: recurse
            async for sub in event:
                await self.print_function_calls(ctx, sub)
            return
        if isinstance(event, FunctionToolCallEvent):
            print(f"TOOL CALL ({self.agent_name}): {event.part.tool_name}({event.part.args})")

    async def __call__(self, ctx, event):
        return await self.print_function_calls(ctx, event)
```

Pass it per run: `media_agent.run(prompt, event_stream_handler=callback)`. Read the trace and you
see the loop: image call, then the image path feeding the video call — plus how much the agent
embellished your one-line idea into a full prompt.

Lighter-weight options: `result.all_messages()` for the transcript after the fact;
`message_history=` to continue it. The same team also builds Logfire, a hosted observability
platform that instruments PydanticAI (not used in the course lessons — pointer only; set
`PYDANTIC_AI_NO_BANNER=1` in `.env` to silence its startup banner). Note from live runs: a model
can emit multiple tool calls in a single turn — `NamedCallback` prints them in order as emitted,
then the framework executes them.

Kitchen: the expediter calling out every order as it happens — after a bad service, the tape
tells you exactly which station dropped the ball.

## 7. Structured output

This is what turns an agent from a chatbot into a component your code can branch on.

```python
from typing import Literal
from pydantic import BaseModel, model_validator

class Review(BaseModel):
    verdict: Literal["PASS", "RETRY"]   # code branches on this
    problems: list[str]
    fix: str

    @model_validator(mode="after")
    def retry_says_what_to_change(self):
        if self.verdict == "RETRY" and not (self.problems and self.fix.strip()):
            raise ValueError("A RETRY needs at least one problem and a fix for the prompt.")
        return self

image_judge = Agent(
    model=token_factory_model("..."),   # pinned model: a judge is tested, not swapped
    output_type=Review,
    instructions="Compare the image with the brief. Check every must-show and must-not-show item.",
)
```

`result.output` is a validated `Review` instance. Putting the check in Pydantic's
`@model_validator` (as lesson 2.4 does) instead of only in `@agent.output_validator` means the
invariant travels with the `Review` type everywhere — including plain unit tests with no agent.
When validation fails during a run, PydanticAI automatically asks the judge to try again.

Design notes from lesson 2.4 worth stealing for the capstone:

- A brief a model can check from one image: "must show" / "must not show". Adjectives like
  "whimsical" gate nothing and stay out of the checklist.
- Test the judge on images with known verdicts before trusting it; count false acceptances
  (a bad keyframe wastes a 20-minute video) as worse than false rejections (one more batch).
- Exactly this shape — typed verdict, problems, fix — is the capstone's dish-fidelity judge.

## 8. Dependencies

`deps` is per-run state shared by all tools, injected and typed — not a global, not a prompt:

```python
from dataclasses import dataclass, field
from pydantic_ai import ModelRetry, RunContext

@dataclass
class Card:
    max_options: int = 4
    max_batches: int = 2
    batches: dict[tuple, list[str]] = field(default_factory=dict)  # prompts -> images
    reviews: dict[str, Review] = field(default_factory=dict)       # image -> saved Review
    clips: list[str] | None = None                                 # video, once made

    def options(self) -> list[str]:
        return [name for batch in self.batches.values() for name in batch]

async def review_image(ctx: RunContext[Card], image: str) -> Review:
    card = ctx.deps
    if image not in card.options():
        raise ModelRetry("Pass one of the file names generate_keyframe_options returned.")
    if image not in card.reviews:  # one review per image: no second vote
        card.reviews[image] = (await judge(image_judge, FIXTURES / image, usage=ctx.usage)).output
    return card.reviews[image]
```

Run with `await media_agent.run(brief, deps=Card())`. The state lives in memory: a new `Card()` or
a kernel restart resets the caps. Limits that must survive a restart are a later-module topic
(lesson 3.4, run limits).

### deps are for tools, not for the model

`ctx.deps` never enters the model's prompt. An instruction like "pass the record's `voice_line`
from deps" makes the agent *guess* the value — in a capstone rehearsal the agent passed the
English caption instead of the Italian voice line. Three rules:

- A value the record owns is read by the **tool's code**: `generate_voice(ctx)` takes no text
  argument — it reads what it needs from `ctx.deps` itself.
- The agent only decides **when** to call the tool; it never restates what the record says.
- Cheap guard before paying for GPU: rehearse with the real agent and real planner but **fake
  Endpoint/Job/judge** (module-level fakes, zero tokens) — this bug class shows up in the trace.

### Testing gates without an LLM (lesson 2.4)

Because the rules live in a plain function `gate(card: Card, keyframe: str) -> str | None`, you
can test every branch (unreviewed, `RETRY`, wrong card, `PASS`, second video) with `assert` and
**zero LLM calls**. Only `generate_video` wraps `gate()` in `raise ModelRetry(refusal)`.

Kitchen: the tally board on the wall of the kitchen — how many dishes fired, how many sent
back — wiped clean at closing time.

## 9. Multi-agent patterns

Lesson 2.4's pattern is *agent delegation*: the judge is a second agent, called asynchronously
from inside a tool of the main agent, passing multimodal input as a list:

```python
result = await image_judge.run(
    ["Review this image.", BinaryContent(data=path.read_bytes(), media_type="image/png")],
    usage=ctx.usage,
)
review = result.output
```

Details that matter:

- Use `async def` + `await` inside tools in async environments (notebooks, FastAPI) — calling
  `run_sync` inside a running event loop fails.
- The judge has its own instructions and its own pinned model — separation of concerns: the
  model that wrote the prompt does not grade its own homework.
- `usage=ctx.usage` (passed to the delegate's run) counts the judge's tokens inside the parent
  agent's usage, so the cost report stays honest.
- For batch evaluation (lesson 2.4 section 2), fan out with `asyncio.gather(...)` and catch
  exceptions into a distinct `"error"` verdict — an API failure is not a `RETRY`.

Other patterns in the docs guide (multi-agent applications): hand-off, planner/worker.
The capstone pipeline — planner, image gen, judge, keyframe edit, voice, video — is a chain of
delegations around one orchestrating agent.

Kitchen: the chef de cuisine never tastes their own dish for the final check; the sous-chef
(critic) does, and their verdict is recorded on the same order ticket.

## 10. MCP

The course installs the `mcp` extra. PydanticAI can act as an MCP client: connect to MCP servers
(stdio or HTTP) and expose their tools to an agent like any other toolset. Not exercised in the
Module 2 lessons — see the docs' MCP section when you want to plug external tool servers into
the factory.

## 11. The Harness and Pax

Not touched by any course module — this section exists because the ideas transfer to **Home
Factory**: an agent that edits config, runs commands, remembers between sessions, and has to
survive restarts. It builds directly on everything above.

Core PydanticAI is already what the docs call *a light harness*: the typed agent loop, any model,
your own tools, structured output. Point an agent at long-running work — fix a codebase, research
a question, keep a house running — and what it needs *around* the loop grows: a workspace to act
in, memory that carries across sessions, sub-agents, context management for long runs, durable
execution that survives a restart. [Pydantic AI Harness](https://pydantic.dev/docs/ai/harness/)
(`pydantic-ai-harness`) is the official library for that "around the loop", shipped as one
primitive: a **capability**, a self-contained unit of agent behavior you add to
`capabilities=[...]` on any agent. There are 100+ of them, and complete agents like `Coder` and
`Researcher` are themselves combinations of capabilities.

```python
from pydantic_ai import Agent
from pydantic_ai.capabilities import LocalWorkspace
from pydantic_ai_harness import Coder

coder = Agent(
    "anthropic:claude-opus-5-5",   # any provider string — the course's Token Factory models too
    capabilities=[LocalWorkspace("."), Coder()],
)
```

Four layers carry the idea; each package installs the one it is built on (`pydantic-ai-pax` →
`pydantic-ai-harness` → `pydantic-ai-slim`):

| Layer | Package | What it is | Start here when |
| --- | --- | --- | --- |
| Pydantic AI | `pydantic-ai` | The loop, models from every provider, tools, structured output, the capability system | Building an agent or an LLM feature |
| Harness | `pydantic-ai-harness` | The SDK for a harness of your own: workspaces, file/shell tools, memory, sub-agents, context management | The agent must edit files, run commands, remember, delegate, or keep working through long runs |
| `Coder` | in the Harness | A ready-made coding agent in one capability; you supply the workspace and any guardrails | You want a coding agent in your own code, to extend or swap parts |
| Pax | `pydantic-ai-pax` | The TUI in front of `Coder`, and a terminal interface for *any* Pydantic AI agent | You want to *use* a coding agent, or run your own agent in a terminal |

```mermaid
flowchart TD
    PAI["pydantic-ai<br/>the loop: models, tools, output types"]
    H["pydantic-ai-harness<br/>capabilities: workspace, memory, safety, context"]
    C["Coder<br/>ready-made coding agent (one capability)"]
    P["Pax (beta)<br/>terminal TUI or headless"]
    H -- "installs" --> PAI
    C -- "a combined capability of" --> H
    P -- "fronts" --> C
    P -. "fronts any agent: --agent" .-> PAI
```

`Coder` and Pax work without each other: build on `Coder` and never open Pax, or point Pax at an
agent that is entirely yours. Neither is `clai`, the legacy CLI that ships with Pydantic AI.

### Capabilities: what the course hand-rolled, packaged

Workspaces come first, because every file-and-shell capability runs *in the run's workspace*:
`LocalWorkspace` on this machine (docs' own warning: not a sandbox — commands can reach anything
you can), a Docker or Podman container, local micro-VMs (smolvm, BoxLite), cloud sandboxes
(Modal, E2B, Daytona, Render, Sprites, boxd, Kubernetes), or SSH. Capabilities never pick one for
you: attach none and the run fails at its start, telling you what to attach.

| Hand-rolled in the course | The capability that generalizes it |
| --- | --- |
| Tool list on the Agent | `FileSystem` / `Shell` in the workspace |
| `NamedCallback` prints | `Instrumentation` — OpenTelemetry spans for every model and tool call |
| `Card` tally board in `deps` | `Memory` — namespaced, searchable, survives restarts (in-memory/file/Postgres) |
| `gate()` rules in tool code | `Permissions` / `Guardrails` / `Tool Call Judge` — enforced before the tool runs |
| Judge called from inside a tool | `Subagents` — named child agents via `delegate_task` |
| `FallbackModel` chains | `Model Fallback` (core) + `Model Router`; in Pax, `chain:NAME` fallback chains |
| `AGENTS.md` conventions | `RepoContext` — reads `AGENTS.md`/`CLAUDE.md` at run start |
| Run limits and cost caps (Module 3) | `SpendLimits`, `ReportRemainingBudget`, `ToolBudgets` |

The mapping is directional: the course teaches the mechanism; capabilities are the packaged
versions with the rough edges already handled (loop detection, JSON argument repair, tool-output
spills, budget reporting). `Coder` itself is just `FileSystem` + `Shell` + `RepoContext` +
`SubAgents` + context controls + default instructions — use it whole, or compose your own set:

```python
agent = Agent(
    "openai:gpt-6.1-sol",
    capabilities=[
        LocalWorkspace(".", read_only=True),
        FileSystem(tools=["read_file", "list_files", "grep"]),  # no write, no edit
        RepoContext(),                                     # your AGENTS.md / CLAUDE.md
        ClearToolResults(max_fraction=0.8, keep_pairs=3),  # long runs stay in the window
        ToolOutputLimits(),                                # one big file cannot flood context
    ],
    instructions="Answer from the code. Quote the file and line you got each claim from.",
)
```

No `Shell` and no write tool in the list — so there is no way to run a command or change a file.
No `Coder` setting gives you that: `Coder` always adds `Shell`, so the model would get the tool
and a refusal at call time instead of never having had it. *The capabilities an agent does not
have are the clearest statement of what it cannot do* — the boundary principle from the tools
section (rules live in code, not in the prompt) pushed up to architecture level: enforced by
absence, needing neither prompt nor runtime check.

One caveat to memorize: allowlists and `read_only=True` are guardrails against accidents, **not a
security boundary** — an allowlisted `git` or `python` can spawn anything, and commands share the
host user's full reach, SSH keys and cloud credentials included. An agent you do not fully trust
belongs in a sandbox workspace, on a machine that is not yours.

### Model-agnostic on purpose

If you have met DeepSeek's harness, the shape is familiar — the agent decomposed into plugins
there too. The difference is who the harness serves: a vendor harness is built around one model
family, while the Pydantic AI Harness hangs capabilities off a model-agnostic loop. No particular
model family benefits from it; the same `capabilities=[...]` list runs unchanged under any
provider string — the same freedom the fallback chains in section 3 use. Swap the brain without
touching the harness.

### Why this matters for Home Factory

Reuse order, cheapest-first:

- **Workspace as the safety dial**: `LocalWorkspace` on the home server for trusted work; a
  container or micro-VM workspace when the agent must not touch the host. Harness files (shell
  job logs, spilled tool outputs) land in `.pydantic-ai-harness/` in the working directory,
  git-ignored.
- **`Memory` + `Skills`**: remembers across sessions (namespaced, bounded prompt injection,
  on-demand search); skills are `SKILL.md` procedures loaded on demand — routines without prompt
  bloat.
- **`MCP` (core) is the integration slot**: most Harness integrations (GitHub, Notion, Slack,
  Google Workspace and friends) wrap hosted MCP servers; the same capability connects *any* MCP
  server — whatever fronts your services, home devices included (see section 10).
- **`Permissions` / `Guardrails` / `SpendLimits`**: the home is a production system. Keep the
  course rule — the agent decides *when*, your code decides what it costs — but enforce it with
  capabilities instead of hand-written gates; `Tool approval` adds a human checkpoint per call.
- **Durable execution / `Step Persistence`**: home services restart. Ten durability engines
  (Temporal, DBOS, Prefect and friends) and save/resume/fork of runs make agent work survivable.
- **`Coder` is optional**: relevant only if the factory edits its own repo; the primitives above
  are the actual reuse.

Concretely, against the home agentic software factory as it runs today (worker agent in a
fail-closed container, independent resident reviewer model, objective test gates, external
read-only auditor), two seats would take capabilities: the **worker** — a `Coder()` agent on a
Docker-container workspace, with `Permissions` enforcing the write perimeter and
`Require Verification` making "every checkmark cites its output" mechanical — and the
**interactive ops lane** — Pax in front of a read-only-by-default ops agent, where sessions,
resume, and the factory's own `AGENTS.md` rules come for free. What would *not* move: the
objective gates stay pytest/sha256 in CI (code, not agent behavior — the gate is the judge, the
verdict in a comment is prose); the egress allowlist stays a proxy (workspaces are isolation,
not network policy); the resident reviewer stays a plain core agent with `output_type` — a judge
needs no harness.

### Pax: the interface layer (beta)

Pax is the terminal TUI built on `Coder` — and, via `pax --agent my_module:agent`, a terminal for
any Pydantic AI agent. Status: **beta, on the road to 1.0 alongside the Harness**. Install:
`uv tool install pydantic-ai-pax`.

- By default Pax runs commands and edits files **as you, with no sandbox and no approval step** —
  trusted projects only, or `/sandbox`.
- **Everything is a plugin, the coding agent included**: `/plugins` toggles `coder`, `ask_user`,
  `repo_context`, `compaction`, `refinement`, `persistence`, `mcp`, `notifications`,
  `observability`; add more from Git or by import path. Sandboxes and workspaces are plugins too.
- **Any model, any account**: `/model` switches mid-conversation; ChatGPT and GitHub Copilot
  logins need no API key; multiple accounts per provider; **fallback chains** (`chain:NAME`,
  built on core `ModelFallback`) skip a failing model mid-run.
- **Run it in a sandbox**: `/sandbox` moves the conversation into a local micro-VM or a hosted
  sandbox, your branch and uncommitted changes carried over; `!` runs your own command inside it.
- **Nothing gets lost**: sessions auto-save (`/resume`, `pax -c`); `Esc Esc` rewinds to an
  earlier prompt (file changes are not undone); `/fork PROMPT` runs a background copy; `/compact`
  frees the window; `/usage` and `/cost` show spend.
- **It reads what you already write**: `AGENTS.md`/`CLAUDE.md` from the folder and its parents,
  plus the nearest `.env` at startup (shell variables win; `PYTHON_DOTENV_DISABLED=1` skips it).
- **From TUI to deployment**: prototype in the TUI, then deploy the same agent object — `pax -p`
  for one headless prompt, `open_stock_agent(...)` for Pax's coding agent inside your Python, or
  plain `agent.run` in a service. `pax --web` (alpha) drives sessions from a browser.

That last bullet is the Pax thesis for Home Factory: the thing you chat with and the thing you
ship are the same object — the TUI is a front end, not a fork.

### Stability: read before pinning

The Harness uses **0.x versioning to signal API stability, not maturity**: tested end-to-end and
meant for production, but minor releases may rename parameters, change defaults, or restructure
APIs. Each Harness release pairs with the Pydantic AI release of the same number (Harness
`0.51.0` ships with Pydantic AI `2.51.0`) and pins that exact `pydantic-ai-slim` — so adding the
Harness to this fork would replace the `2.71.0` pin. Try it in a scratch project first; for Home
Factory, pin exact pairs and read the release notes on every minor upgrade. Pax, in beta, moves
faster still.

Kitchen: the course taught the brigade itself; the Harness is the rest of the building — cold
room, locked doors, the reservation book, power that comes back after a blackout — and Pax is the
front window you can point at any chef you wrote.

## 12. Where the course uses each concept

| Concept | Introduced | You will use it again in |
| --- | --- | --- |
| `OpenAIChatModel` + provider on Token Factory | 2.2 | HW2 planner; capstone Planner LLM |
| Plain-function tools from `gen.py` | 2.1–2.2 | Walking skeleton, recipe 041 |
| `NamedCallback` trace | 2.2 | HW2 traces; every later notebook |
| `ToolReturn` + `BinaryContent` | 2.2 | Judge inputs (2.4); capstone dish-fidelity judge |
| `FallbackModel` (media agent only) | 2.3, `agent_utils.py` | All media agents; never for judges |
| Endpoint/Job tools + `ModelRetry` | 2.3 | HW3 batch, kill and resume |
| Judge with `output_type` + validator | 2.4 | Capstone judge A/B (golden set, 80 percent agreement) |
| `deps` (Card) + `gate()` rules in code | 2.4 | Capstone: no video without a PASS |
| Delegation + `usage=ctx.usage` | 2.4 | Cost per asset (Module 3), eval (Module 4) |

Modules 3 and 4 (as released) focus on batch Jobs, spot interruption, cost and run limits, then
evaluation, fine-tuning and MLflow tracing — the PydanticAI teaching is concentrated in Module 2,
which is exactly why this file exists. Section 11 covers the one layer the course never touches —
the Harness and Pax — kept here for the Home Factory reuse angle. The framework stays pinned at
repo level, so expect it to remain the agent layer of the factory.

## 13. Kitchen glossary

| PydanticAI | Kitchen |
| --- | --- |
| Model | The chef's brain — swappable, with a substitute on call |
| Agent | The chef de cuisine |
| Instructions | The standing briefing |
| run prompt | Today's ticket |
| Tool | A station, with typed order slips |
| Tool docstring | The recipe taped to the station |
| ToolReturn + BinaryContent | Showing the chef the actual dish, not just the word "plated" |
| ModelRetry | The pass sends the dish back with a correction note |
| output_type | The plate spec the pass checks before service |
| deps | The tally board: dishes fired, sent back, wiped at closing |
| FallbackModel | The substitute chef for service continuity (never for critics) |
| NamedCallback | The expediter calling out every order |
| Judge agent | The critic who tastes before the dish leaves — always the same critic |
| Harness | The rest of the building around the brigade: cold room, locked doors, reservation book, backup power |
| Capability | A bolt-on station unit for `capabilities=[...]` — what you leave out is what the chef cannot do |
| Pax | The front-of-house window; point it at any chef with `--agent` |

## 14. Flash cards

Process-order mnemonic:

> **Brief** the chef, hand in the **ticket**, the chef fires **stations** with typed slips,
> **looks at the dish** before the expensive course, the **pass** checks the plate spec,
> off-spec plates go **back with a note**, the expediter **calls out every order**,
> a **substitute chef** covers overload, and the **tally board** keeps the score in code.

Q&A:

1. Why `OpenAIChatModel` + `OpenAIProvider` for Token Factory? — Token Factory is
   OpenAI-compatible; you swap base URL and key, keep the whole agent.
2. Why no fallback on the judge? — A fallback switches judges under load; verdicts would come
   from a model you never tested. Pin and test one judge.
3. Tool docstring vs type hints? — Docstring tells the model *when* to call; type hints define
   *what* it must pass. Both are read by the model.
4. What reaches the model with `ToolReturn`? — `return_value` is the tool result; `content`
   (e.g. `BinaryContent`) is extra material attached to the conversation, including images.
5. `ModelRetry` vs raising an exception? — An exception kills the run; `ModelRetry` returns the
   feedback to the model so it can correct itself.
6. Where do money-and-credential decisions live? — In tool code, never only in instructions:
   the agent decides when, your code decides what it costs.
7. What resets `deps` state? — A new `Card()` or a kernel restart; in-memory only.
8. How does the judge's token cost appear in the parent run? — `usage=ctx.usage` on the
   delegate call folds it into the parent's usage.
9. Core PydanticAI vs the Harness? — Core is the loop + typed tools + structured output (a light
   harness); `pydantic-ai-harness` adds workspaces, file/shell tools, memory, subagents and
   context management as 100+ composable capabilities.
10. `Coder` vs Pax? — `Coder` is a capability you import into your Python; Pax is the terminal in
    front of it. Each works without the other.
11. Is a tool allowlist a security boundary? — No: it guards against accidents only. An agent
    with `Shell` reaches everything its user can; untrusted agents belong in a sandbox workspace.

## 15. Learn by rebuilding

1. Rebuild lessons 2.1 + 2.2 as a marimo notebook (`02-media-agent.py`) in this fork, with
   generation cells behind a `run_live` guard. Watch the trace: how much did the agent
   embellish your one-line idea?
2. Give the media agent an `output_type` (a small `Plan`: image prompt, video prompt, seconds,
   fps) and compare traces with and without it.
3. Write a `gate()` that refuses a second video per run with `ModelRetry`, and test it with
   asserts and no LLM.
4. Prototype the capstone judge: `Review` + validator + the four `judge-fixtures` images with
   reference verdicts — a miniature of the golden-set A/B.
5. In a scratch project (the Harness would bump this fork's `pydantic-ai-slim` pin), rebuild the
   read-only code reader from section 11 over this repo and ask it where `gate()` is enforced —
   compare its answer with your own reading of `04-judge-loop`.

## 16. Resources

- PydanticAI docs: https://pydantic.dev/docs/ai/
- PydanticAI GitHub: https://github.com/pydantic/pydantic-ai
- Nebius Token Factory cookbook (agents): https://github.com/nebius/token-factory-cookbook/blob/main/agents/README.md
- Course lessons: `02-multi-agent-media-workflows/02-agent.md`, `03-gpu-tools.md`, `04-judge-loop.md`
- Course code: `code/gen.py`, `code/agent_utils.py`, `code/gpu_utils.py`, `code/job_gen.py`
- Lesson notebooks: `code/03-gpu-tools.ipynb`, `code/04-judge-loop.ipynb`
- Personal marimo ports: `code/02-media-agent.py`, `code/03-gpu-tools-marimo.py`, `code/04-judge-loop-marimo.py`
- Pydantic AI Harness docs: https://pydantic.dev/docs/ai/harness/
- Pax docs (beta): https://pydantic.dev/docs/ai/pax/
- Pax & Harness beta announcement: https://pydantic.dev/articles/pax-harness-beta
