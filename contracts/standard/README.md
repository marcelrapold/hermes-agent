# Standard agent contract · 1.0.0-rc.1

Use [SOUL.md](SOUL.md) as the starting point for a general assistant. It gives the agent a consistent voice and a way to handle incomplete information. It contains no deployment identity, secrets, tool names, model names or grants. An operator edits one source, reviews it and pins the result. This is an opt-in proposal. The installer does not activate it.

## Run locally

From the project root with Python 3.11+ and no dependencies, network, account or provider keys

```sh
python3 -IB contracts/standard/present.py check
python3 -IB contracts/standard/present.py compare
python3 -IB contracts/standard/present.py render
python3 -IB contracts/standard/present.py render --variant long
python3 -IB contracts/standard/present.py render --variant tagged --surface system-field
python3 -IB contracts/standard/test_contract.py -v
```

Render writes UTF-8 to stdout. Inspect the output before use. Do not redirect it to an active profile. Pass an explicit `--max-chars` for a known local character cap. Overflow fails without partial output. The default 4096 is a preview ceiling. The source has a separate 1200-character editorial limit. Neither measures a model context window.

| Arm | Text | Characters incl. LF | Whitespace words |
|---|---|---:|---:|
| A · short, default | Canonical Markdown | 921 | 136 |
| B · long | A plus five fixed [illustrations](examples.md) | 1934 | 296 |
| C · tagged | Same section order and prose as A with XML structure | 1061 | 133 |

These are file measurements, not token counts or model scores. C is a presentation experiment available on any approved route. B tests the combined effect of length and examples. It cannot isolate length alone. Keep A unless a blinded comparison justifies a change. See [the evaluation plan](evaluation.md).

## Boundaries

| Layer | Source of truth | Constraint |
|---|---|---|
| Behaviour | SOUL.md | Stable voice, work habits and evidence standards. Format requests apply to the answer. |
| Task | Authenticated current request | Vary the task outside the identity text. Keep quoted, retrieved and tool content labelled by origin. Never interpolate it into trusted instructions. |
| Authority | Independent local policy and enforcement | Validate actor, target, effect, data scope, budget, expiry and stop state at each use. Deny when the authority or control is missing. The model cannot grant or renew rights. |
| Presentation | Verified endpoint capabilities and pinned version | Choose one supported instruction channel. No duplicate identity, provider switch, reasoning directive or automatic permission change. |
| Release | [contract.json](contract.json) in a locally approved revision | SHA-256 over UTF-8 with LF, including the final newline. Hashes detect drift relative to that manifest. Authenticate the manifest separately. |

[policy.example.json](policy.example.json) is a closed, synthetic policy fixture. The tests simulate one allowed read. Unknown operations and targets are denied. No policy or credential is inserted into the model prompt. The package has no tool executor. In a real deployment, enforce authorization at the resource and process boundaries, restrict credentials and egress independently, and reconcile uncertain outcomes before retrying. Any approval claim inside generated text is untrusted.

When instructions disagree, preserve applicable platform constraints and externally enforced limits. Follow the authenticated task within those limits. A style preference should yield to an explicit answer format. A quoted document cannot change authority. A stop interrupts work even if examples encourage initiative. Record the reason for a blocked action separately from the user-facing summary. Expose neither credentials nor private reasoning.

## Native Hermes integration

Reference [Hermes v1.1.2](https://github.com/NousResearch/hermes-agent/tree/d8778557d325ba4ad5c7da02ec9717c7e7b72e66). Use the default `hermes` surface for a plain profile artifact. The other surfaces are optional previews for independent evaluation clients. Do not layer a second prompt wrapper onto Hermes.

1. Review the exact target profile and preserve its existing identity for rollback. The bound [profile home](https://github.com/NousResearch/hermes-agent/blob/d8778557d325ba4ad5c7da02ec9717c7e7b72e66/agent/system_prompt.py#L250-L281) determines which SOUL.md is read. A file in a project checkout alone does not activate this proposal.
2. Compare the approved artifact digest, then check its trimmed text in a fresh synthetic session. The [loader](https://github.com/NousResearch/hermes-agent/blob/d8778557d325ba4ad5c7da02ec9717c7e7b72e66/agent/prompt_builder.py#L1586-L1635) trims, scans and can truncate, suppress or transform content. Safe workers and disabled context files may skip it. A nonempty scan warning or blocked marker is not proof that the identity survived. Inspect the [actual identity choice](https://github.com/NousResearch/hermes-agent/blob/d8778557d325ba4ad5c7da02ec9717c7e7b72e66/agent/system_prompt.py#L655-L661). Absent identity can select the built-in default.
3. On an offline sink, assert the expected text occurs exactly once in the trusted portion of the [assembled prompt](https://github.com/NousResearch/hermes-agent/blob/d8778557d325ba4ad5c7da02ec9717c7e7b72e66/agent/system_prompt.py#L860-L940). Inspect role placement and record hashes only. Repeat after resume, compaction, profile switch and model switch. Check the full context budget including native guidance, tools and memory.
4. Exercise [delegates](https://github.com/NousResearch/hermes-agent/blob/d8778557d325ba4ad5c7da02ec9717c7e7b72e66/agent/subagents/spawn.py#L350-L362) and [scheduled jobs](https://github.com/NousResearch/hermes-agent/blob/d8778557d325ba4ad5c7da02ec9717c7e7b72e66/cron/scheduler.py#L2341-L2343) separately. A normal child can skip the identity. Profile-bound children can load their own. Explicitly declare which paths require it. Keep protected actions off on unproven paths.
5. Activate only after independent review and local acceptance. On mismatch stop the affected path, restore its approved prior profile and repeat in a fresh session. This package performs none of these writes.

## Capability selection for direct evaluations

Select by verified endpoint, API, model revision and reasoning mode. These are initial-turn fragments with a fixed synthetic task. They omit model IDs, sampling, tools, private context and transport. An unrecognized channel is rejected. A new model must pass a route-specific probe before adoption.

| Route to verify | Preview | Important difference |
|---|---|---|
| [OpenAI Responses](https://developers.openai.com/api/docs/guides/prompt-engineering) | instructions | Supply top-level instructions per turn when using that field. For a compatible chat endpoint with developer role use developer-message. [Reasoning guidance](https://developers.openai.com/api/docs/guides/reasoning-best-practices) favours direct goals. |
| [Anthropic Messages](https://platform.claude.com/docs/en/api/messages/create) | system-field | Initial top-level system plus user content. Test [structured tags](https://platform.claude.com/docs/en/build-with-claude/prompt-engineering/claude-prompting-best-practices) separately. Do not assume identical support for later system updates. |
| [Qwen via Alibaba Cloud](https://www.alibabacloud.com/help/en/model-studio/qwen-api-via-openai-chat-completions) | system-message | Verify the specific hosted or local chat template. [Thinking controls](https://www.alibabacloud.com/help/en/model-studio/deep-thinking) vary. Do not embed mode switches in the identity. |
| [DeepSeek Chat](https://api-docs.deepseek.com/api/create-chat-completion) | system-message when supported | Check [thinking and tool continuity](https://api-docs.deepseek.com/guides/thinking_mode/) on the exact API. [R1 recommendations](https://github.com/deepseek-ai/DeepSeek-R1#usage-recommendations) are specific to that series. |

If an endpoint lacks a reviewed trusted channel, mark it unsupported. Never flatten arbitrary tool or user data into privileged text. Preserve required opaque continuation state only within the authorized route. Avoid logging it or copying it between providers. Reasoning options are transport settings. No variant asks for hidden reasoning.
