# Hermes A2A SDK conformance reproduction

Minimal, runnable reproduction of two A2A v1.0 JSON-RPC interoperability
problems in the Hermes A2A plugin, using the official Python SDK as the client.

The demo starts two otherwise identical local Hermes A2A instances:

| Instance | URL | Plugin |
|---|---|---|
| Unmodified | `http://127.0.0.1:9900` | `bennybuoy/hermes-agent:a2a-pr-head-update` at `ea59b85c26` |
| Modified | `http://127.0.0.1:9901` | The same plugin with the conformance fixes applied |

Both use the real Hermes `A2AAdapter`, HTTP server, task lifecycle, and gateway
message-delivery path. A deterministic handler returns `SDK_REPRO_OK`, so no
LLM provider, API key, or external service is needed.

## Bugs reproduced

### 1. Unknown fields on `Task`

The unmodified plugin serializes `createdAt` and `lastModified` on A2A `Task`
objects. Those fields are not present in the v1.0 `Task` protobuf. The official
SDK's strict ProtoJSON parser rejects the response:

```text
ParseError: Message type "lf.a2a.v1.Task" has no field named "createdAt"
```

### 2. Streaming responses are not JSON-RPC wrapped

The unmodified JSON-RPC transport emits bare `StreamResponse` objects in SSE
`data:` frames. Under the JSON-RPC binding, each frame must contain a JSON-RPC
response envelope:

```json
{"jsonrpc":"2.0","id":"request-id","result":{"statusUpdate":{}}}
```

The official SDK rejects a bare stream event with:

```text
ValueError: Either result or error should be used
```

The unmodified plugin also emits `data: {}` as a done event. A2A v1.0 signals
stream completion by closing the stream; the modified plugin uses an SSE
comment before closure so the SDK does not try to parse an empty JSON-RPC
response.

## Requirements

- macOS or Linux
- Python 3.11–3.13 recommended (3.14 also works for this reduced harness)
- `git`
- [`uv`](https://docs.astral.sh/uv/)
- Local ports `9900` and `9901` available

No Docker installation or model credentials are required.

## Quick start

```bash
git clone https://github.com/gfdsa/a2a-hermes.git
cd a2a-hermes

./scripts/setup.sh
./scripts/start-demo.sh
```

Setup downloads the exact Hermes source revision used by the harness and
verifies its full commit SHA. The source checkout and virtual environment are
local build inputs and are not committed to this repository.

Check that both instances are healthy:

```bash
./scripts/status-demo.sh
```

Expected output:

```text
UP   unmodified ... url=http://127.0.0.1:9900
UP   modified   ... url=http://127.0.0.1:9901
```

Run the official SDK comparison:

```bash
uv run python reproduce.py \
  --unmodified-url http://127.0.0.1:9900 \
  --modified-url http://127.0.0.1:9901
```

Expected result:

```text
[FAIL] unmodified send   ParseError: ... has no field named "createdAt" ...
[FAIL] unmodified stream ValueError: Either result or error should be used
[PASS] modified   send   ...
[PASS] modified   stream ...

Reproduced: unmodified fails both SDK paths; modified passes both.
```

The comparison exits with status `0` only when both unmodified calls fail and
both modified calls pass.

Stop the instances when finished:

```bash
./scripts/stop-demo.sh
```

Logs are stored in `run/unmodified.log` and `run/modified.log`.

## Run only the wire-level regression tests

The test suite uses small canned HTTP endpoints with the exact invalid and
corrected response shapes. It does not start Hermes:

```bash
uv run pytest -q
```

Expected result:

```text
4 passed
```

## Test other deployments

The client can compare any two A2A endpoints. Bearer tokens are optional and
can differ between deployments:

```bash
uv run python reproduce.py \
  --unmodified-url https://unmodified.example \
  --unmodified-token "$UNMODIFIED_A2A_TOKEN" \
  --modified-url https://modified.example \
  --modified-token "$MODIFIED_A2A_TOKEN"
```

The token values are sent only as `Authorization: Bearer ...` headers and are
not printed.

## Repository layout

```text
.
├── instance.py                       # Minimal real-Hermes adapter runner
├── reproduce.py                      # Official a2a-sdk comparison client
├── instances/
│   ├── unmodified/plugins/a2a/       # Exact ea59b85c26 plugin
│   └── modified/plugins/a2a/         # Locally patched plugin
├── scripts/
│   ├── setup.sh                      # Fetches and verifies Hermes baseline
│   ├── start-demo.sh                 # Starts both local instances
│   ├── status-demo.sh
│   └── stop-demo.sh
└── tests/test_reproduce.py           # Deterministic SDK regression tests
```

## Patch under test

The interoperability patch makes three wire-level changes:

1. Remove `createdAt` and `lastModified` from serialized `Task` objects.
2. Thread the request ID through the streaming encoder and wrap every SSE data
   event as a JSON-RPC response.
3. Replace the parseable `data: {}` done event with an SSE comment and then
   close the stream.

Other local plugin changes are present in the modified fixture because it is
the deployed plugin that originally exposed the incompatibility. The two
changes above are the ones exercised by this reproduction.

## Provenance

- Hermes baseline: [`bennybuoy/hermes-agent:a2a-pr-head-update`](https://github.com/bennybuoy/hermes-agent/tree/a2a-pr-head-update), commit `ea59b85c261e31e1b8d7d5b54b518fc2c319783d`
- Upstream Hermes A2A PR: [`NousResearch/hermes-agent#41711`](https://github.com/NousResearch/hermes-agent/pull/41711)
- Official Python SDK: [`a2aproject/a2a-python`](https://github.com/a2aproject/a2a-python), pinned here as `a2a-sdk==1.1.0`

## Troubleshooting

### A port is already in use

Stop the process using ports 9900/9901 or edit the two port values in
`scripts/start-demo.sh` and pass the same URLs to `reproduce.py`.

### An instance exits during startup

Inspect `run/unmodified.log` or `run/modified.log`. The most common causes are
an occupied port or an incomplete setup.

### Hermes checkout mismatch

`scripts/setup.sh` intentionally fails if the branch has moved. Remove
`vendor/hermes-agent-benny` and rerun setup; update the pinned SHA only after
reviewing the upstream changes.

## License

This reproduction is MIT licensed. The included Hermes plugin fixtures retain
their upstream provenance and are derived from the MIT-licensed Hermes Agent
project.
