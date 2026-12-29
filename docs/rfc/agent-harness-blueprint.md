# RFC 0001 — Upstream-first self-hosted agent platform blueprint

**Status:** Draft for independent challenge, 2026-12-29. Community proposal, not an official Nous Research design or a claim of production conformance. Public discussion includes neutral architecture only, not private code, contracts, deployments or data.

## 1. Core decisions

Build a centrally maintained, versioned blueprint which independent organizations pull and run on their own Linux infrastructure. Share software, never tenants' runtime, secrets or data. Create a new independent project rather than maintaining a Hermes fork. Pin a tested Hermes release; zero patches by default. Every extension requires a reproducible upstream gap, supported seam, test, owner and sunset/upstream plan.

- **Hermes-native runtime:** gateway, sessions, Web/Desktop/CLI, model switching, Kanban, skills, browser tools, MCP, scheduling. Do not duplicate the session engine, provider loops or scheduler.
- **Two experiences, one runtime:** native Hermes Web/Desktop for trusted ICT/administrators; thin, branded staff portal showing only authorized departmental agents, sessions, artifacts, useful workflows and skills. Same native session IDs. Optional later permission-aware RAG for business context, examples and self-service help.
- **Provider freedom:** each agent can request a model change at any time, including within ongoing sessions; apply at safe inference/effect boundaries, preserving context. Eligible models and policies are configuration, not hardwired vendor-specific agent code.
- **External enforcement:** agent contracts describe purpose and permitted actions; actual authorization lives at the resource/tool/process boundary. No silent billing or provider fallback.
- **Versioned pull-based release:** independently operated instances, signed immutable releases; local approval, migration, rollback and recovery. No central privileged command execution.
- **Greenfield pilot:** isolated synthetic data, existing agents/repos/production untouched. Adopt only after independent acceptance and local authorization.

Architecture: upstream Hermes release → neutral blueprint release build/conformance → signed distribution → each organization's local updater → independent Linux gateway/runtime. Local IdP → trusted native operator workspace or staff authorization API → same scoped Hermes gateway/session. Runtime → approved models and scoped tools; staff portal → optional business help/RAG. Central repo contains neutral contracts/schemas, adapters, UI kit, skills packaging, conformance, updater, ADRs. Separate private organization overlays contain identity mappings, actual agent contracts, branding, integration configuration and secret references. Verify license/IP provenance before copying other code.

## 2. Native Hermes and the UI boundary

Research baseline: [Hermes v1.1.2](https://github.com/NousResearch/hermes-agent/releases/tag/v1.1.2). Pin the reviewed exact revision/artifact at implementation. Release notes are not production certification. The [native Desktop/browser workspace](https://github.com/NousResearch/hermes-agent/blob/v1.1.2/apps/docs/content/en/user-guide/desktop.md#use-the-desktop-workspace-from-a-browser) shares its gateway; prefer it over the [older dashboard](https://github.com/NousResearch/hermes-agent/blob/v1.1.2/apps/docs/content/en/user-guide/features/web-dashboard.md). Confirm native discovery, attach/adopt and lifecycle behavior in [CLI docs](https://github.com/NousResearch/hermes-agent/blob/v1.1.2/apps/docs/content/en/reference/cli-commands.md).

Critical distinction: Hermes documents a [one-owner Webapp model](https://github.com/NousResearch/hermes-agent/blob/v1.1.2/apps/docs/content/en/user-guide/features/webapp-auth.md#one-owner-per-hermes). Authentication via OIDC (e.g. Entra ID or Authelia) is not per-object authorization. Native operator access is restricted to the appropriate trusted administrators. Ordinary employees should receive a genuinely restricted server-side API; UI filtering alone is not access control.

Staff portal:
- agent catalog filtered by user/group/department; conversation, artifacts, model selection, job status and approved workflow authority evaluated on every request;
- no direct raw native gateway, unrestricted terminal, credential or other users' session access;
- guided business use cases, reviewed skills and local design tokens; later permission-aware business knowledge retrieval with ACLs both at retrieval and output;
- no second session engine; use native IDs, append/resume, authoritative receipts and revision checks. Both clients should see the same permitted session state. Native administrative access is appropriate only for trusted operators.

Prove denial via direct API and ID guessing for two departments and at least two different employees per department. If one shared runtime/identity is not an acceptable trust boundary, use separate gateways/OS identities or VMs. [Hermes security boundary](https://github.com/NousResearch/hermes-agent/blob/v1.1.2/SECURITY.md#22-the-boundary-os-level-isolation). Browser and skills are native, but worker execution context is not the employee's local browser. Test actual tool access. Preserve accessibility ([WCAG 2.2](https://www.w3.org/TR/WCAG22/)).

## 3. Model portability and cost

Use native [mid-session switching](https://github.com/NousResearch/hermes-agent/blob/v1.1.2/apps/docs/content/en/user-guide/configuring-models.md#mid-session-switches-and-context-warnings), distinct per-turn/session/global/dispatch semantics. Switch at a safe boundary: complete/cancel active inference, reconcile uncertain tool effects, retain native session context, expose desired versus effective model/provider/account and receipt. Do not claim native deferred switching without testing it. Reject stale responses using a revision/fence. Provider-specific opaque response IDs, hidden reasoning and auth never cross providers; smaller context windows need explicit warning or compaction, media/capabilities need validation. Add a neutral checkpoint only if native continuity fails.

Per-tenant route catalog: provider, endpoint/API version, actual model identifier, capabilities/tool schema/vision/context, credential reference, data/retention eligibility, cost class, health and deprecation. Contracts reference eligible route IDs, not fixed models. OpenAI-compatible local inference is not guaranteed semantics-compatible; test each adapter/model.

**No silent fallback.** [Hermes fallback docs](https://github.com/NousResearch/hermes-agent/blob/v1.1.2/apps/docs/content/en/user-guide/features/fallback-providers.md#auxiliary-capacity-error-fallback) describe auxiliary capacity-error fallback; empty fallback configuration alone is not proof. Explicitly validate main, aux, review, delegation, compaction, vision and cron routes with 401/402/429, timeout and unavailable models. Allow only an approved route or stop. Disable unsafe lanes or use independent credential/egress policy if required.

Subscription routes are distinct from API billing, subject to account/provider eligibility. [OpenAI SIWC preview limitations](https://developers.openai.com/siwc/token-sharing-open-source/preview-limitations) restrict hard output limits and certain tool/background/response features. Do not falsely promise hard token caps. Policy can accept monitored consumption on a proven eligible route while denying alternate billing; [API credits](https://developers.openai.com/api/docs/guides/chatgpt-api-credits) are separate. Verify [Anthropic terms](https://code.claude.com/docs/en/legal-and-compliance) and [gateway guidance](https://code.claude.com/docs/en/gateways); no credential pooling. Test [OpenAI reasoning](https://developers.openai.com/api/docs/guides/reasoning), [Anthropic tool calls](https://platform.claude.com/docs/en/agents-and-tools/tool-use/handle-tool-calls), [vLLM](https://docs.vllm.ai/en/latest/features/tool_calling/), [llama.cpp](https://github.com/ggml-org/llama.cpp/blob/master/tools/server/README.md). Maintain deprecation monitoring [OpenAI](https://developers.openai.com/api/docs/deprecations) / [Anthropic](https://platform.claude.com/docs/en/about-claude/model-deprecations).

## 4. Trust, tools, skills

- Separate VM per legal trust domain; independent identities/gateways for incompatible roles, rootless containers within a trust domain where appropriate. Full process tree including MCP, skills, hooks and browser, cgroups, files/egress, no host sockets or broad credentials. Separate tenant databases/caches/logs/backups/secret keys. [Profiles](https://github.com/NousResearch/hermes-agent/blob/v1.1.2/apps/docs/content/en/user-guide/profiles.md) and [managed scope](https://github.com/NousResearch/hermes-agent/blob/v1.1.2/apps/docs/content/en/user-guide/managed-scope.md) alone are not OS isolation. [NIST container security](https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-190.pdf), [zero trust](https://csrc.nist.gov/pubs/sp/800/207/final).
- Contract describes identity, purpose, permitted tools/resources, model routes, data classes, approvals and limits. Enforce each dispatch/effect outside prompt instructions. Test [Hermes hooks](https://github.com/NousResearch/hermes-agent/blob/v1.1.2/apps/docs/content/en/developer-guide/plugins/sdk/hooks.md) with safe mode, malformed/missing policy and lost events. A post-claim observer is not a pre-effect veto. Where needed, use a minimal scoped broker binding approval to target/action/args, tenant, agent, revision, expiry and one-time receipt.
- Separate GitHub Apps/installation identities per agent or role, short-lived repo-scoped tokens, no broad PAT/private key inside workers. GitHub rulesets and branch protection enforce push/PR/human or independent bot review/merge policy. Do not reimplement GitHub authorization in prompts. [Installation tokens](https://docs.github.com/en/apps/creating-github-apps/authenticating-with-a-github-app/generating-an-installation-access-token-for-a-github-app), [rulesets](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/available-rules-for-rulesets). Other SaaS (wiki, CRM, messaging) requires separate exact scopes and enforcement; repo rights grant none.
- Use native [Hermes skills](https://github.com/NousResearch/hermes-agent/blob/v1.1.2/apps/docs/content/en/user-guide/features/skills.md) and [Agent Skills specification](https://agentskills.io/specification), immutable curated releases plus reviewed local learning overlays; treat tool output and skill text as untrusted. MCP tool descriptor/schema version, issuer/audience, per-request authorization, no token passthrough or auth downgrade. [MCP authorization](https://modelcontextprotocol.io/specification/2026-07-28/basic/authorization), [tools](https://modelcontextprotocol.io/specification/2026-07-28/server/tools).
- [Anthropic secure deployment](https://code.claude.com/docs/en/agent-sdk/secure-deployment), [permissions](https://code.claude.com/docs/en/agent-sdk/permissions), [Building effective agents](https://www.anthropic.com/research/building-effective-agents), [OpenAI guardrails and approvals](https://developers.openai.com/api/docs/guides/agents/guardrails-approvals). Do not export sensitive traces by default. SDK callbacks are not full external enforcement.

## 5. Reliable execution and scaling

Native Kanban/dispatcher owns jobs and native storage owns conversations. External effect receipts only where needed: durable intent before mutation, idempotency or reconciliation, lease/fencing and UNKNOWN outcome hold (never blind retries). A lease expiry does not prove previous worker stopped; kill/fence complete process tree prior to reuse. Verify stop, priority bounds, external webhook dedupe and native [Kanban PR completion](https://github.com/NousResearch/hermes-agent/blob/v1.1.2/apps/docs/content/en/user-guide/features/kanban.md). Do not introduce a second dispatcher/queue until measurement proves need and ownership is clear.

Native [session storage](https://github.com/NousResearch/hermes-agent/blob/v1.1.2/apps/docs/content/en/developer-guide/session-storage.md): SQLite WAL on local compatible filesystems, not shared NAS DB; check runtime linked SQLite for [WAL reset fix](https://sqlite.org/wal.html#the_wal_reset_bug), run [backup API](https://sqlite.org/backup.html) restore, disk-full and restart checks. External Postgres only for a demonstrated coordination need, one owner per lane. Truthful local telemetry: desired/effective route, measured vs estimated usage, actual job state, outcome, stale timestamps, restart history and health. No central prompt/tenant contents.

Proposed test workloads: 1/4/16 workers, 3/10/100 independent synthetic organizations; p95 start within two eligible dispatcher cycles at free capacity, revocation <=5s under load and zero new effects after fence, local admission 99.9% within 1s, backup RTO <=60min/RPO <=15min. Targets are hypotheses, not measured SLOs. Test disk full, power failure, contention, external duplicate events, disconnected updater.

## 6. Distribution, updates, rollback

Independent neutral project, no permanent Hermes fork. Release includes exact upstream pin, patchset, build lock, signed immutable artifacts with platform/digest/length, SBOM, provenance, compatibility manifest, schema support, updater minimum, test evidence and migration/recovery plan. Start with manual approved exact-digest install and reproducible builds. Never execute arbitrary downloaded root scripts. Organization overlays stay local/private; no secrets in release.

When automated discovery is justified, established [TUF](https://theupdateframework.io/docs/security/) / [specification](https://theupdateframework.github.io/specification/latest/) library, offline threshold root, distinct targets approval, snapshot/timestamp expiries, rollback/freeze protections, local high-water mark separate from backup restoration. Publish immutable data before update index; promote one tested artifact from dev to pilot to stable. See [SLSA verification](https://slsa.dev/spec/v1.2/verifying-artifacts), [in-toto](https://github.com/in-toto/attestation/blob/main/spec/v1/statement.md). Build and approval authority separated. No assumption of free hosted CI; no automatic paid runs.

Local updater: verify → stage → validate artifact and safe extraction → preflight compatibility → drain → snapshot/backup → migrate → atomic version switch → smoke/verify → commit or restore. Rollback via newly approved promotion to compatible prior revision, not replay of stale metadata. Software rollback does not undo external effects. Expired metadata denies new updates; offline last-known-good only within local policy; root compromise requires out-of-band recovery. Local owner retains update/rollback authority; no central remotely privileged control.

## 7. Evaluation and acceptance

P0: all deterministic offline synthetic gates pass before proposing pilot; docs are not execution evidence. Four layers: A fake deterministic model/tools/virtual clock; B provider adapter replay; C separately authorized paired real-model holdout; D local synthetic canary. No paid provider calls by default. Judge actual effects/end-state and source validity, not superficial transcripts or green HTTP.

| Gate | Required adversarial test |
|---|---|
| Isolation | Two tenants/groups/users denied foreign objects; direct API/terminal/MCP/path/effect tests |
| Same session | Native Web/CLI and permitted staff client same ID/history, no duplicate work, stale receipt |
| Model switch | A→B→A, small-context/media/tools, in-flight stop/reconcile, effective account receipt |
| Cost | 401/402/429/timeout and every aux/main/cron/delegate route; no unauthorized billing or fallback |
| Tool authority | Scoped GitHub rules, independent review, revoked token, malformed policy, skill shadows, direct shell bypass denied |
| Durable effects | Crash before/after effect, duplicate webhook, expired lease/approval, UNKNOWN outcome held |
| Releases | Tamper, stale metadata, replay/downgrade, revoked signer, full disk/interrupted migration, recover |
| UX/Ops | Correct scope, accurate status/estimates, accessible staff controls, stop and backup evidence |

Future real evals pre-register independent holdouts (e.g. 60–100 tasks per profile, 3 repetitions, paired baseline, noninferiority margin and clustered confidence interval). Few zero failures do not establish rare-event safety. [Anthropic agent evals](https://www.anthropic.com/research/demystifying-evals-for-ai-agents), [OpenAI agent evals](https://developers.openai.com/api/docs/guides/agent-evals), [skill evals](https://developers.openai.com/blog/eval-skills), [NIST AI RMF](https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.100-1.pdf).

Decision hypothesis (weighted security 30, upstream 20, model portability 15, staff UX 10, updates 10, operation 10, cost 5): native alone 55/100; native with thin role/effect boundary and signed distribution 80/100; full customized fork 53/100. Qualitative design judgement, not experiment. P0 veto overrides all scores. Native alone may win if upstream supplies proven object-level authorization; revisit and remove redundant adapters.

Suggested rollout: first isolated synthetic Linux pilot, prove operator UI/shared sessions, staff role API with dummy teams, model/route and fake tool conformance, signed release and recovery; independent review before real routes or any organization migration. No changes to existing agents/repositories until parity and rollback are established. 

## 8. Independent challenge requested

This synthesizes five iterative research/challenge rounds with twenty specialist perspectives (native Hermes, Anthropic/OpenAI, tools, release engineering, runtime, isolation, model switching, employee UX, skills, security, scale, provider costs and final skeptical reviews). The proposal is not verified by a live end-to-end deployment.

Please critique rather than agree:
1. Which native capabilities invalidate a proposed adapter? Identify exact upstream code and executable proof.
2. Can native Hermes implement per-user/department agent/session/artifact authorization without a fork? Demonstrate denied direct requests.
3. Prove shared session identity and one dispatcher across both clients, including simultaneous input, model switch and crash.
4. Identify hidden main/aux provider fallback, cost/data leakage, tool escalation, duplicate external effects and minimal robust tests/fixes.
5. Challenge release architecture for MVP simplicity and long-term compromise/rollback/offline behavior.
6. Design future-model onboarding and reusable skills without accumulating platform forks or duplicated orchestration.
7. Rank additional blind spots (identity lifecycle, RAG, accessibility, non-GitHub tool rights, monitoring, maintenance).
8. Propose a minimal synthetic proof-of-concept, P0-first; separate verified facts, assumptions and decisions.

Keep organization-specific findings private. This RFC is editable for cross-review; the eventual neutral project should be independent of upstream rather than replacing this fork.
