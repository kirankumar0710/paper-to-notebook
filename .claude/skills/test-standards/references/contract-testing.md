# Contract testing against external APIs

Unit tests usually replace an SDK client with a mock object that accepts
any call and returns any shape. They cannot notice the SDK renaming a
parameter, the API changing a reply field, or our code sending a body the
API would reject. A contract test runs the **real SDK** and fakes only the
network, answering in the API's documented wire format.

## The pattern

1. Build the real client with a custom HTTP client whose transport is a
   mock: a function that records each request and returns queued
   responses. (Python: `httpx`/`httpx2.MockTransport` passed as
   `http_client=`; JS: MSW or `nock`.) Check which HTTP library the SDK
   actually uses for custom clients: it can change between versions.
2. Turn on the SDK's **strict response validation** where it has one, so
   a reply missing a required field fails here instead of in production.
3. Hand that client to our provider/adapter and call it as the app does.

## What to assert

- **Request:** method and path; the headers that matter (auth, beta
  flags, API version); the body fields our code sets (model, prompt,
  attachments decoded back to the original bytes, schema, options).
- **Reply:** our code's result, and what it extracts (token usage, served
  model, stop reason).
- **Errors:** real HTTP statuses (401, 429, 5xx, 400) through the SDK's own
  exceptions to our error type, retryable or not; fallbacks (e.g. a
  rate-limited fast mode retried at standard speed).
- **Security:** the key appears only in its auth header, never in the URL
  or body; privacy flags are set (e.g. "don't store").

## Wire formats

Write minimal but complete replies in the API's format (JSON body, or an
event stream for streaming APIs: `event: …\ndata: {json}\n\n`). Keep them
in the test file as small builder functions with parameters for the
variants (stop reason, refusal, incomplete). If strict validation rejects
a reply, the fix is a more complete reply, which is exactly what the test
is for.

Label these tests `contract` (and `integration`: a real SDK is involved).
They need no key and no network, so they run in CI.
