# Clyth HTTP applications

Define routes, parameterized handlers and middleware with the web module. Linux HTTP/1.1 and prior-knowledge HTTP/2 listeners share the application and router; choose the listener for the client protocol.

| Package | Compiler | Maturity | Direct package dependencies |
|---|---|---|---|
| `web@0.1.1` | Clyth V1.0.0 | Experimental | `h2wire@0.1.0` |

## Install with clythp

Once the official release assets and reviewed registry index are public, run these commands in your application directory. Keep the generated `clyth.lock` with the application's source to pin the package closure.

```sh
registry=https://raw.githubusercontent.com/mali5820k/clythp-public-registry/main/clyth-repo-store.json
clythp --registry "$registry" lock web@0.1.1 -o clyth.lock
clythp sync clyth.lock --dest .clythp
clythp verify clyth.lock --dest .clythp
```

## Try the example

The service example handles /hello/Mira and a middleware-controlled paused response. Its test sends independent HTTP/1.1 and HTTP/2 requests over real loopback sockets. See the [example source](examples/service.clyth).

Use the installed Clyth V1.0.0 SDK and Python 3.11 or later. Set `CLYTH_OFFLINE_REGISTRY` to the extracted official offline source registry. Permit local loopback connections for the test. Run from the repository root.

```sh
python3 tests/check.py --registry "$CLYTH_OFFLINE_REGISTRY"
```

The check compiles the current checkout, exercises the resulting executable and keeps the executable and application license metadata in `.build/check/`. 
The `--sources /path/to/checkouts` option resolves manually downloaded sibling package sources with the exact versions in release.lock and works without clythp.

## Build the example against a locked installation

From this repository, with `clythp` and `clythc` on PATH and the offline source mirror extracted, run the following commands. The public compiler verifies the local installation against `release.lock` before binding the modules.

```sh
mkdir -p .build
clythp --offline --registry "$CLYTH_OFFLINE_REGISTRY" sync release.lock --dest .clythp
clythc build examples/service.clyth --package-lock release.lock --package-dir .clythp -o .build/example
```

## Qualification and dependencies

Plaintext single-process operation requires h2wire. The optional Linux worker supervisor and experimental TLS service have separate packages, launch commands and platform requirements.

## Run the example service

```sh
.build/check/application --http1 8080 127.0.0.1 7
# From another terminal
curl --http1.1 http://127.0.0.1:8080/hello/Mira
```

For plaintext HTTP/2, omit `--http1` when starting the service and use a client that supports prior knowledge. The expected response body is `Hello Mira`.

HTTP/1.1 connections support sequential reuse and ordered pipelined requests. A client can close after a response with a case-insensitive `close` option in any Connection field. Framing errors close the peer; queued requests following that error or an explicit close are discarded. The listener accepts origin-form targets, a single DNS/IPv4 Host field, and either a fixed Content-Length or chunked body. The header limit is 16 KiB and 100 fields. The decoded body limit is 1 MiB. Chunked framing allows 4,096 data chunks, 256 bytes per size/extension line and 64 KiB total framing. Nonempty trailers, Expect and protocol upgrades are unsupported. The read deadline starts at accept and renews after each response; fragments of an incomplete request share the same deadline. A blocked response uses the write timeout.

Run the complete HTTP/1.1 wire tests with the same installed SDK and the h2wire source tree.

```sh
python3 tests/check_http1.py --h2wire ../clyth-h2o --out .build/http1-wire
```

## Application contract

- Register `HttpRouter.add(method, pattern, action)` with a positive application-defined action ID. Resolution takes the first full, case-sensitive method/path match in registration order. A segment such as `:name` captures one nonempty segment. `request.parameter("name")` reads the captured bytes. The raw path and query remain separate. Percent escapes retain their original spelling. Treat parameters as untrusted bytes and apply application-specific decoding and validation before using them as filenames or identifiers.
- `before(request, response)` runs before routing. Return `false` after writing a response to short-circuit the handler. Use `handle(action, request, response)` to dispatch positive IDs. An unmatched method or path produces 404. Exceptions raised by a handler or middleware produce a 500 response without exposing the exception message. Transport failures close the affected peer.
- The request owns a counted body and a snapshot of the decoded ordinary header fields. Use `header("lower-case-name")` for the first match or enumerate `headerCount()`, `headerName(i)`, and `headerValue(i)` for repeated fields. HTTP/2 pseudo fields arrive through typed properties such as `method` and `authority`. Views passed into handlers expire with the exchange.
- Use `response.text(status, body)`, `content(status, mediaType, bytes)` or `json(status, model)`. JSON requires a valid native `JSONModel`. The H2O engine emits content type and length, suppresses DATA for HEAD and schedules the response body under stream and connection flow control. Use `response.addHeader(lowercaseName, value)` to append ordinary response fields such as `location` or repeated `set-cookie`. The framework rejects transport-managed names, invalid names and field values, and limits a response to 100 application fields and 64 KiB of application field bytes. Explicit fields are emitted using HPACK never-index, including repeated long values. Status 204 and 304 omit content length, and these statuses and 205 reject a nonempty body. A handler error discards provisional fields before sending 500. Informational responses and trailers remain unsupported.
- `HttpServer.setTimeouts(idleMs, writeMs)` accepts positive millisecond values up to one day. Defaults are 10 seconds for an idle connection and 60 seconds while a write is blocked. Handlers run synchronously on the event-loop thread. Request and response bodies are buffered. Both listeners accept plaintext. Application state is private to each worker process.

## Reproduce a source release

From a clean checkout, run `python3 build-release.py --out .build/release` with the installed SDK on PATH and a new output directory. See [RELEASING.md](RELEASING.md) for the independent artifact and versioning procedure.

## Licensing & Implementation Provenance

| File | Description |
|---|---|
| [LICENSE](LICENSE) | MIT license covering original Clyth contributions, adaptations, and modifications. |
| [UPSTREAM_PROVENANCE.md](UPSTREAM_PROVENANCE.md) | Technical provenance, pinned upstream commits, original authors, applicable licenses, adapted components, and Clyth-specific modifications. |
| [ExternalLicenses.json](ExternalLicenses.json) | Canonical machine-readable external licensing records, including applicable license texts and copyright notices. |
| [ExternalLicenses.md](ExternalLicenses.md) | Generated human-readable representation of the external licensing records. |

Applicable upstream license terms and copyright notices remain in effect for their respective components. Retain original notices and the generated `.licenses.json` when redistributing compiled modules or applications. Run `python3 scripts/render-licenses.py --check` to verify the local inventory.


### Upstream Acknowledgment & Maintenance Responsibility

Clyth gratefully acknowledges the original developers, maintainers, and contributors whose open-source implementations have contributed to the development of its compiler, standard library, and package ecosystem.

Where an upstream implementation has been ported, translated, or adapted into Clyth, the resulting implementation is independently developed and maintained by the Clyth project. These adaptations are not official upstream releases and do not imply endorsement, affiliation, or maintenance responsibility on the part of the original developers.

Bug reports, feature requests, performance concerns, and support requests specific to Clyth implementations should be directed to the respective Clyth repository rather than to the original upstream maintainers.

All applicable upstream copyrights, licensing terms, and implementation provenance are preserved and acknowledged.
