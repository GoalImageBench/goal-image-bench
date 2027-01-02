# Harness Adapter specification, version 1

An Agent consists of a model, its service and a Harness. A benchmark measures how that Agent would act on the deployment clock. Keep the service's network, queues and streaming latency, the Harness's own scheduling, processing, retries and backoff, and the robot's motion and sensor costs. Simulation, rendering, evidence collection and benchmark queues run on the host. A slow evaluator must never make an Agent appear slower or change the order of its decisions. The [timing methodology](timing.tex) defines the clock.

This document specifies the contract between a native CLI integration and the common Evaluator. **Must** denotes a condition for admitting a trace. An implementation may use different observation mechanisms for different CLI versions or providers. It must declare the actual mode it supports.

## 1. Session and identity

Implement a session-scoped `Harness` in `simple_rua.agents`, set `adapter_v1 = True` and supply the two pure methods in section 3. Keep the existing launch, tool restrictions, model and service-tier receipts, image delivery and terminal-status checks. A benchmark session uses `Evaluation(harness, adapter_v1=True)`. A harness can access the session as `self.evaluation`. Set `audited = True` only for a restricted and checked tool surface. Register the class in `HARNESSES`.

Version 1 admits one ordered foreground source per episode. There may be many outstanding calls and a stream can produce calls while previous tools run. A second independent model source, hidden model call or unsupported tool path must explicitly fail if its dependencies cannot be represented. No source may issue a command behind the committed simulation frontier. Never infer absence of work from an idle socket, a gap in stdout or elapsed host time.

Use nonempty string request IDs unique per episode and a different request ID for each actual attempt. Call IDs are nonempty strings unique within their request. Use canonical robot tool names without a provider namespace. Keep **both** the provider call identity and transport RPC identity, even for two identical calls. Each request owns a zero-based ordered call sequence. An adapter with reordered evidence must restore source order or supply enough identity and indices for the Evaluator to restore it. Out-of-order *evidence* is legal. Out-of-order *command dispatch* on the ordered channel is invalid.

Each source timestamp is an integer nanosecond reading in the evaluator's host monotonic domain. Sample at the transition being described. A different clock requires a measured mapping. Fail if uncertainty could change order, exposure or a deadline decision. The Evaluator timestamps evidence arrival separately. A later observation may confirm a fact but cannot change a committed timestamp. Do not use the time the next request arrives as the previous request's completion.

## 2. Three semantic events

Import events and conditions from `simple_rua.agents.adapter`. Supply facts to `self.evaluation.emit(event)`. Constructors below show positional order and defaults.

| Event | Required meaning |
|---|---|
| `InferenceStarted(request_id, at_ns)` | The Harness starts a real service attempt. Include the time to the first token. |
| `ToolCallEmitted(request_id, call_id, tool, at_ns, index, upper_bound=False)` | An irrevocably complete executable command. A partial JSON fragment or tool name is insufficient. The index is its position in this attempt. |
| `InferenceEnded(request_id, at_ns, calls, final=False, outcome="completed")` | The Harness has consumed or terminated this attempt. Supply an ordered tuple of accepted call IDs. Outcome is `completed`, `failed` or `cancelled`. The final flag means an explicit, successful episode submission. |

For a normal attempt, start ≤ emission ≤ end. An attempt's end seals its call list including calls still in transit. An empty tuple is valid. The end timestamp is the native stream boundary. A Harness that stops at `[DONE]` retains that behavior. A Harness that waits for the HTTP response body must retain that wait. A step that includes tool execution is too broad. A later terminal record can confirm `final` by repeating an otherwise identical end with `final=True` before completion of the session. Never infer submission from an empty list, process exit, token limit or failed response. Keep failed attempts separate from their retries. Discarded partial output cannot authorize an action.

A streaming tool can precede the response end. If dispatch is necessarily gated by the end, no earlier external effect is possible and exact emission is unobservable, emit `upper_bound=True` with `at_ns` equal to the end. For emission g ≤ E and another prerequisite R, max(g,E,R) = max(E,R). The Evaluator must verify this gate, including every alternative in a disjunction. An upper bound cannot justify an immediate streaming dispatch.

## 3. Two pure functions

```python
def dispatch_condition(self, call, history):
    # call is ToolCallEmitted. history is the tuple of earlier calls in this attempt.
    ...

def resume_condition(self, inference, history):
    # inference is InferenceEnded. history is the complete tuple for that attempt.
    ...
```

The `Synchronization` protocol checks the presence of both functions before launch. Return one of the following immutable expressions. Only use supported mode settings and the arguments. Do not read the clock, poll I/O, mutate history, or advance the simulator from these functions.

| Expression | Availability |
|---|---|
| `Immediate()` | No additional prerequisite |
| `InferenceEnd(request_id)` | This response has ended |
| `ToolResult(call_id)` | The named result is available to the Harness in this request |
| `AllOf(*conditions)` | The latest required condition, with an empty conjunction equivalent to Immediate |
| `AnyOf(*conditions)` | The first condition satisfied in deployment time. Break ties in declaration order. Script replay keeps that choice. At least one alternative is required. |

The Evaluator always requires emission before dispatch and the previous inference end before starting a successor on the same source. A condition specifies **eligibility**. Actual dispatch and resumption can occur later. A dispatch may only reference earlier calls. A resumption may reference the current request's accepted calls. A source cannot wait for a future call. Ties respect source order.

For example, a Harness that submits one batch after its stream closes and waits for each previous result can declare the following policy.

```python
from simple_rua.agents.adapter import AllOf, InferenceEnd, ToolResult

def dispatch_condition(self, call, history):
    end = InferenceEnd(call.request_id)
    return AllOf(end, ToolResult(history[-1].call_id)) if history else end

def resume_condition(self, inference, history):
    return AllOf(*(ToolResult(c.call_id) for c in history))
```

A streaming serial Harness can omit the end gate. A parallel batch can omit the previous-result gate. These choices describe the client. Robot motions still occupy the same actuator and camera queries use the station's exposure grid.

## 4. Evidence at the MCP boundary

The following are evidence attachments to existing calls, independent of the three semantic events. They do not add policy callbacks. The Evaluator associates the two ends of the RPC with the same call and validates its name and order.

- `ev.bind(call_id, rpc_id, sent_ns, *, request_id=None)` records an actual outgoing robot RPC with its source timestamp. Pass the request ID whenever ambiguity is possible. The adapter can instead set `mcp_id_key` to the exact native call-ID key in MCP `_meta` for a directly identified stdio request. The endpoint records its ingress timestamp. Use this boundary only where it faithfully represents dispatch and no intervening evaluator queue can delay it. Prefer a client-side send timestamp when available.
- `ev.delivered(call_id, at_ns, *, request_id=None)` records the client's result availability. A bridge socket write or a server-side acknowledgement alone cannot prove consumption. Observe the native client transition or an equivalent, justified boundary. Include actionable tool errors. A broken transport cannot synthesize a tool result.
- `ev.fail(reason)` reports an unrecoverable evidence error and wakes blocked readers. Adapters may call these methods directly from collectors. An optional nonblocking `collect_evidence(self)` method may drain an append-only local probe when the evaluator requests a snapshot. It must consume new records only.

If native MCP metadata needs interpretation, `observe_rpc(self, meta, rpc_id, at_ns)` receives the authenticated packet's metadata, the original integer or string ID and the stdio ingress time. It can corroborate an earlier client record or complete an identity binding. It must never match on arguments alone. RPC IDs are unique within an episode. Unscoped call IDs must be unique within that episode too. Bindings and client delivery evidence must agree with the order of the accepted commands.

For a local JSONL probe, `ev.read_probe(path)` consumes complete new lines with a `kind` of `start`, `call`, `end`, `bind`, `delivered` or `error`. Other fields have the names above. Encode tuples as arrays and error text as `reason`. Use a per-run file outside the agent workspace. Do not record credentials, model text, arguments, prompts or images in timing telemetry. Bind the probe to the tested client version. A missing probe, unsupported version, truncated record at close or ambiguous correlation must fail explicitly.

For a synchronous writer, pass the path returned by `ev.probe_file("client-probe.jsonl")` to the writer and open it for append. Read through `ev.read_probe(ev.trace / "client-probe.jsonl")`. On Linux the writer appends to a private anonymous file in memory. The evaluator copies the bytes into the run directory when the client drains, preserving the reader's cursor. The evaluator separately journals `ingress` at the robot endpoint and `returned` when it releases a result. Neither marker replaces the client's `delivered` record.

## 5. Scheduling and certification

The common Evaluator owns the deployment clock. An event v with required predecessors u and measured costs w occurs at

$$
T(v)=\max_{u\in\mathrm{pred}(v)}(T(u)+w_{uv}).
$$

### Converting host events to deployment time

Let $d_j$ and $e_j$ be the native start and end of attempt $j$. Let $g_i$ and $m_i$ denote the emission and send times of a command belonging to it. Write $H(C)$ for a condition evaluated with the native end and the **client's** result timestamps. Write $T(C)$ for the same expression evaluated with the deployment end and the simulated result times. An immediate condition has value zero. Conjunction takes the maximum and disjunction takes the minimum. An unresolved prerequisite cannot authorize a transition. Only an alternative with confirmed evidence can release a disjunction.

For dispatch condition $C_i$ and resumption condition $W_j$, retain exactly the observed work after release.

$$
\delta_i = m_i-\max(g_i,H(C_i)),\qquad
\rho_{j+1}=d_{j+1}-\max(e_j,H(W_j)).
$$

Negative differences invalidate the record. The initial inputs are ready at the first inference origin $B_1=0$. Deployment end $L_j$, issue $Q_i$ and successor start $B_{j+1}$ follow from

$$
\begin{aligned}
L_j &= B_j+(e_j-d_j),\\
Q_i &= \max(B_j+g_i-d_j,T(C_i))+\delta_i,\\
B_{j+1} &= \max(L_j,T(W_j))+\rho_{j+1}.
\end{aligned}
$$

These residuals require a measured native boundary. Delayed log delivery, host scheduling of the simulator and time waiting for a blocked result must never be supplied as extra Harness work. If the observed boundary cannot separate those intervals, the mode lacks the evidence needed for certification.

### Example

A stream emits a motion at 100 ms. The client sends it at 104 ms. The response ends at 350 ms. The motion and its camera feedback finish at deployment time 904 ms, but a slow simulation delivers the result to the client at host time 6,500 ms. The next request starts at host time 6,530 ms. The measured resumption delay is 30 ms. The next deployment request starts at $\max(350,904)+30=934$ ms. The first 246 ms of the motion overlapped the response. A second client that holds the same command until the stream ends and spends 4 ms on dispatch issues at 354 ms. That real difference between the two agents survives evaluation.

The actuator serves motion commands in issue order. A batch holds the actuator through its final executed action. Motion feedback can arrive later, after another motion has begun. An independent camera request can sample during motion. The benchmark assigns zero online duration to sandbox scripts and MCP kinematics queries. Independent script repricing retains the other dependencies and motion occupancy. A command at the deadline cannot start.

The evaluator must wait for evidence before committing a transition. An open stream may dispatch an identified command on its confirmed prefix. A sealed batch with a known blocking policy may establish that no earlier command remains. Do not advance over a pending command, extrapolate an open stream, or roll back a committed frame. A host watchdog can fail an incomplete recording. It must not add time, force the end of a response or return an infrastructure error as model feedback. A timeout caused only by simulation lag invalidates the recording if the original behavior cannot be preserved. A retry intrinsic to the Agent keeps its elapsed time.

For a valid natural end, all relevant attempts, calls, receipts and submission must reconcile. For a deadline, certify the causal prefix through the cutoff. Preserve the distinction between an interrupted episode and a failed recording. Replaying frozen decisions and auditing their clock must reproduce the same call starts and endpoint. Optional progress certificates are reserved for a future version. Version 1 uses no speculative stepping.

At the deployment deadline the runner stops the episode's isolated CLI process group immediately, before closing the pending robot connections. A graceful shutdown of a client and its MCP server together can otherwise turn an interrupted motion into a tool error visible to the client. The evaluator drains the existing evidence and verifies the prefix. A missing receipt needed to establish that prefix still invalidates the recording. Normal completion retains the CLI's usual shutdown path.

The Codex, DeepSeek and Antigravity launchers allow 1,800 host seconds for a robot MCP response. This accommodates rendering and physics while the deployment clock waits at a confirmed boundary. A transport timeout invalidates the run. It cannot grant extra deployment time or produce a robot error as feedback.

Codex can report a broken WebSocket as `response.completed` with an explicit disconnect error and no usage. Record that request as a failed attempt only when it issued no robot tool. Match its `stream_request` and `receiving_stream` spans by trace and parent, and check the native disconnect marker and OTLP error time against that interval. In this case the consumer can exit without waiting for any robot result. Its end closes the attempt. The next request has its own start, so the intervening reconnection and backoff count exactly once. Check the native retry count against those failures and require the model and service-tier receipts on successful attempts. An unmarked retry or a disconnect after a robot call invalidates the run.

Claude Code periodically emits a `tool_progress` heartbeat while waiting. Its parent ID and tool name must match a pending top-level call. A heartbeat neither releases that call nor advances the clock. A separate agent's events still invalidate the recording.

Claude Code timestamps a tool result when it creates the native user message. A large image can still be passing through stdout when Claude sends the next RPC. Map the native UTC timestamp to the host's monotonic clock by bracketing a wall-clock read with two monotonic readings. Check the mapping again on every receipt.

The CLI reports a millisecond tick $t$. Intersect $[t,t+1\,\mathrm{ms})$ with the interval from the matching RPC return through completion of the stdout read. Use the earliest possible instant in that intersection. This convention can overstate the dependent delay by less than one millisecond per receipt. A missing timestamp, an empty intersection, a clock step or a dependent send before that instant invalidates the run. The next send never changes the chosen time.

Use the authenticated MCP return and the native Claude result envelope to prove delivery. Claude can insert reminders or compact its next prompt. A copy of the tool output in that prompt cannot establish delivery. A subsequent inference must satisfy the declared resumption condition and the final submission must account for every proposal.

Claude Code may reject a nonexistent tool or malformed JSON locally. Keep the time spent generating and handling the error. Require the native error result for the same proposal ID and verify that it produced no robot RPC. The next real call retains its own emission timestamp. Never treat a lost MCP connection as a local refusal.

Antigravity can insert or omit display steps. Match the actual pre-tool hook, MCP progress token and post-tool hook by conversation, step and call identity. Tool steps must increase in order. Gaps between them carry no timing information. The submission and model receipts remain mandatory.

In Antigravity subscription mode, the CLI exposes one completed planner step per successful response. Read the conversation database in read-only mode, including the live write-ahead log. Use the native step timestamps, call IDs and ordered names. Map the timestamps to the host monotonic clock and check that mapping at each read. The first interval begins at the first pre-invocation marker. A failed internal HTTP request can leave a zero-duration error step. Its elapsed time and backoff remain in that initial interval or in the delay preceding the next step. Grouping these waits is valid only when no robot call or result can interleave with them. The reported counts in this mode measure planner responses. Individual HTTP attempts are unavailable.

The restricted image reader may open multiple PNGs concurrently, including crops created in the episode workspace. A denied image request never grants access. If the CLI rejects an unknown tool name locally, match its call ID and name to the rejection in that same planner response. A pending display entry alone cannot establish execution. Its execution stays inside the client timeline. Robot calls are serial and each must match a native planner call, the corresponding tool hooks and an MCP identity. Missing timestamps or inconsistent order invalidate the recording. The adapter records the selected model from the CLI initialization and hooks. It never substitutes stdout arrival times for generation boundaries.

An argument error returned by the robot MCP server is a completed call. The server reports the rejected input under its original RPC identity before returning the native validation error. The call occupies its position in the stream and uses no actuator, camera or script time. A corrected request gets a new identity. A missing RPC or broken connection cannot stand in for a rejection.

DeepSeek Harness resolves its tool list before dispatch. Use that ordered list at the end of the response. When the client rejects an unknown tool locally, require its matching `UNKNOWN_TOOL` result and verify that the tool never ran. The elapsed client time remains on the agent clock. Only executable robot calls enter the queue.

Token usage is a separate diagnostic. A missing counter or a difference between two totals can make a usage report partial or inconsistent. It cannot change a dispatch time or invalidate a score. If the client uses a particular marker to distinguish real inference from prewarming or to establish the end of a response, that marker remains required.

## 6. Conformance

Use isolated CLI homes, synthetic streaming services and a local MCP tool. Test normal submission, two identical calls with distinct identities, delayed evidence, end-of-body delay independent of response markers, unavailable tool results, first-result delays, abnormal termination and incomplete output. Exercise the modes actually advertised. Verify the tool list and end can reach the evaluator before any result they would otherwise block. Compare measured dispatch and restart order with the declared conditions. Check native permissions, image delivery, model selection and service tier. Test missing usage separately from missing timing evidence. Identify any unverified provider or version in the integration notes.

### Implemented Linux modes

The versions below were exercised against local provider fixtures. A fixture checks the installed client, MCP and timing integration. It cannot establish compatibility with a live account, an untested provider transport or a newer CLI. The seven policies all resume after the stream and every accepted result. They differ in how they release tools.

| CLI and version | Dispatch | Evidence and limits |
|---|---|---|
| Codex 0.180.0 | Streaming, serial direct MCP | Native OTLP request and consumption spans, trace-safe tool markers and `callId`. An SSE or WebSocket attempt must be identifiable. A warm-up with unaccounted model usage or an inseparable retry fails. |
| Claude Code 2.1.358 | Streaming, serial robot calls | Messages SSE at a private relay, native `claudecode/toolUseId` and timestamped tool-result envelopes. The client waits for the body end. |
| Antigravity CLI 1.6.1 and 1.6.5 | Serial after end | Gemini API through HTTP body completion, tool hooks and MCP progress tokens. Subscription mode requires 1.6.5 and `gemini-4-neon-high`. It uses the local planner steps and invocation hook described above. |
| DeepSeek Harness 0.3.0-rc.3 | Serial after end | Headless Messages provider. Native attempt, tool context, MCP and result probes. |
| Kimi Code 2.11.1 | Serial after end | Moonshot npm CLI, native attempt and decoder boundaries, MCP context and tool identities. Default effort only. |
| Qwen Code 0.34.0 | Serial after end | DashScope Chat Completions, native stream and result probes. The agent opens the supplied image paths through `view_image`. |
| OpenCode 2.6.3 | Parallel after end | Standalone Chat Completions client. Plugin records the client's parser boundary, serialization and result parsing, then corroborates them against native events. Replies can arrive in a different order. |

The Node integrations check the installed npm package and selected source-file digests before loading probes. Their local tests used Node 24.15.0. Probes run inside the session process and leave the installed package untouched. See [test instructions](review.md#test-the-software) and [CLI setup](../CONTRIBUTING.md#model-evaluation).

### Files retained by the Evaluator

Within the run's `trace/` directory, `adapter-events.jsonl` records source facts and separate collector timestamps. `permissions.json` binds the event file by digest and contains the model receipts. `decisions.json` with schema `simple-rua.decisions.v2` stores request intervals, gates, delays, ordered calls and arguments. `target_costs.json` separates actuator occupancy from the rest of service. The online driver and the independent audit must agree at each dispatch and at the episode endpoint. `gib replay` replays the frozen inputs through the controller. The previous `simple-rua.decisions.v1` format remains readable for historical episodes and serial reference programs.
