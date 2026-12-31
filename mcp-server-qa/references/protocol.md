# Protocol and client checks

## Transport and test data

Identify the actual protocol revision from the implementation and clients. Consult the matching [MCP specification](https://modelcontextprotocol.io/specification) and [JSON-RPC 2.0](https://www.jsonrpc.org/specification) where applicable. Track SDK version, protocol revision, JSON Schema dialect and registry manifest schema separately. Record requested and negotiated revisions separately when a handshake is used.

| Target | Exercise | Evidence |
| --- | --- | --- |
| Stdio | Launch the installed executable with a clean environment. Use the supported startup sequence. For an initialization-based client, send `initialize`, await the response, send `notifications/initialized`, then discover tools. Close stdin and interrupt an active request. | Parse each stdout message as JSON-RPC. Check matching IDs, diagnostics on stderr, no hanging children or background requests after exit. |
| Streamable HTTP | Use a supported client against an authorized test endpoint. Verify negotiated content types, session handling when offered, stream interruption and cleanup. Exercise configured authentication with test identities of different permissions. | Capture status, redacted headers and final events. Confirm denied operations have no effect. Check session isolation and avoid recording tokens. |
| In-memory SDK | Connect the real server factory to its supported client, list before calling and use deterministic provider fixtures. | Verify client-side validation and returned values. Repeat critical paths over the shipped transport to catch startup and framing defects. |

For other transports, use the project's supported client and test the corresponding lifecycle. Avoid imposing a handshake, session, authorization scheme or feature that the selected revision does not provide.

## Inspector and discovery

Check [client and server access requirements](access.md) before connecting. A local client can trigger paid upstream calls.

Use the project's pinned [MCP Inspector](https://github.com/modelcontextprotocol/inspector) or a verified local CLI. Check its help for the installed version. For a trusted Node stdio build, set `INSPECTOR` to the executable, `ENTRY` to the server path and `READ_TOOL` to a fixture-safe, zero-argument tool. Capture stdout separately from diagnostics. Each invocation can start a new process.

```sh
"$INSPECTOR" --cli node "$ENTRY" --method tools/list > candidate.json
"$INSPECTOR" --cli node "$ENTRY" --method tools/call --tool-name "$READ_TOOL"
```

Read stderr even on exit 0. If the installed Inspector offers `--strict`, use it to locate portability warnings. A legal JSON Schema construct may be unsupported by a particular host. Verify that host before reporting a compatibility failure.

Adapt the launcher and arguments for the target. For session-bound workflows, keep a single SDK connection open across calls. Test the default listing and any opt-in modes independently. Follow all pages, detect repeated cursors, and preserve page order and duplicate names for diagnosis. For each permission level, confirm disallowed operations remain unavailable when called directly. Hidden tools may intentionally be callable.

### Offline listing comparison

Run from the skill directory or use the absolute helper path. Supply a complete result object with a `tools` array or a successful JSON-RPC result envelope. For paged listings, collect and concatenate all tool arrays into a single result after verifying the last cursor. Remove transport-specific fields consistently for both samples. Never compare a partial capture against a complete listing.

```sh
python3 scripts/compare_tools.py candidate.json
python3 scripts/compare_tools.py candidate.json --baseline previous.json --fail-on-change
python3 scripts/compare_tools.py candidate.json --max-tools 12 --max-bytes 60000
```

These limits illustrate the flags. Choose budgets from the target's requirements. The helper measures compact UTF-8 JSON for the decoded result, excluding the JSON-RPC envelope. Actual transport bytes, tokens and latency require separate measurement. It reports changed top-level tool fields, including descriptions, without printing their contents. Tool order is ignored for comparison. Review schema changes for compatibility manually. The helper checks listing shape and uniqueness, leaving full schema and protocol validation to the client and applicable suite.

Exit 0 indicates valid input within the selected limits. Exit 1 indicates a budget violation or changes with `--fail-on-change`. Exit 2 indicates invalid input or usage. An intentional change still needs compatibility review before accepting a new baseline.

## Behavior to verify

- Check each tool's name, purpose, required fields, defaults, types, bounds, enums and handling of unknown properties. Test representative omissions, boundary values and invalid input. Use the schema dialect declared by the server or the revision's specified default. The [2025-11-25 basic specification](https://modelcontextprotocol.io/specification/2025-11-25/basic) specifies JSON Schema 2020-12 by default.
- Verify response types, `structuredContent` against advertised `outputSchema`, and text equivalence where promised. Inspect empty arrays, null fields, Unicode, long results, optional metadata and partial failures. Validate protocol-level errors independently of tool-level `isError`. Follow an error with a valid call.
- Compare read-only, destructive, idempotent and open-world annotations with observed file, network and state changes. A hint cannot enforce permission. Test dry-run or preview behavior when offered.
- If the server advertises resources, verify discovery and representative reads, URI templates, MIME types and access scope. For prompts, check required arguments and returned message roles. Exercise subscriptions, change notifications or progress only when supported. Verify cancellation stops underlying work and leaves completed results readable where promised.
- With incremental results, alternate progress-only polls and full pages through revisions, duplicates and removals. Compare the reconstructed output with the final snapshot. Check retries, expired IDs and simultaneous sessions. Ensure an observation cannot advance an undelivered cursor.
- For each supported host, run the same realistic task and a negative control. Record host build, selected tool, arguments, timeouts, visible result and side effects. Separate a host choosing the wrong tool from the server returning an incorrect result.
