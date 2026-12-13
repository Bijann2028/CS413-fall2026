# Project explanation

## Architecture and one complete request

The application gives each password-authenticated account a private library
that survives process failure. It preserves Assignment 9's resource and revision
contract, while moving storage authority and identity decisions to the server.

```mermaid
flowchart TD
  B[Browser: registration, sign-in, studio] --> A[Authentication adapter: status and CSRF]
  B --> S[Storage adapter: REST and ETags]
  A --> N[nginx HTTPS reverse proxy]
  S --> N
  N --> H[HTTP routes: bounded JSON and Origin]
  H --> V[Authentication layer: Argon2id verifier]
  H --> C[Session verifier and CSRF checks]
  V --> Q[(SQLite accounts and password verifiers)]
  C --> O[Validated immutable account ID]
  O --> D[Database rules: ownership, revisions, capacity]
  D --> T[Scoped SQLite storage adapter and transaction]
  T --> Q
  T --> P[(Per-user programs and ordered collection aggregates)]
  B --> N
  N --> R[Separate public /rpc execution boundary]
  R --> W[Bounded spawned worker]
  W --> L[LAMBDA3 scanner, parser, type checker, evaluator, compilers]
```

When Save program is clicked, `studio.js` gathers the editor values and calls
`StorageAdapter.save`. The storage adapter adds If-Match for updates and obtains
the CSRF token from `AuthAdapter`. The browser automatically attaches its
HttpOnly cookie. nginx terminates HTTPS, overwrites the client-address header
and proxies to loopback Waitress. `app.py` validates the server session before building a scoped
`Database` from its account ID. Origin and CSRF checks reject unsafe requests
before business logic. `Database.update` looks up only that owner's records,
checks revision and fields, then replaces the aggregate in a transaction.
`SQLiteStore` commits before the context exits. Only then does Flask return
the updated envelope and ETag. The UI uses that representation as its saved
baseline. An error preserves the editor draft.

The library code never imports the language evaluator. `/rpc` shares transport
hosting but has a separate dispatcher and worker path, with no account/store
argument. Saving malformed LAMBDA is valid source storage. Executing it later
produces a syntax error through LAMBDA3.

SQLite fits the required local single-process deployment and avoids operating
a separate database server. The mapping adapter loads only one owner's records
inside `BEGIN IMMEDIATE`, keeping Assignment 9's business invariants intact.
This trades per-operation serialization and aggregate copying for straightforward
atomicity and reuse. It suits classroom-scale libraries, not high write volume.

## Registration and password verification

Registration first requires an anonymous CSRF context. Username validation
allows 3–32 ASCII characters, trims whitespace, and compares lowercase keys.
The separate UUID account ID is immutable and serves as every ownership key.
Changing capitalization never changes identity. A database UNIQUE constraint
backs the username check. Duplicate and new valid registration attempts both
hash the submitted password and return the same 202 acknowledgement.

Passwords normalize to NFC before hashing and verification. Length checks run
before hashing: maximum 256 input code points, and registration/change minimum
15 normalized code points. Printable Unicode and spaces work without composition
rules. The small explicit blocklist covers common and classroom-specific values.
It is documented rather than presented as comprehensive breach detection.

`argon2-cffi.PasswordHasher` supplies salted Argon2id with memory_cost=19456 KiB,
time_cost=2, parallelism=1. The encoded verifier stores version, parameters,
salt, and hash. Seven real hash-plus-verify samples measured median 43.6 ms on
this host. The setting meets the assignment minimum while remaining usable.
`check_needs_rehash` upgrades older work factors after successful verification.
Malformed/unsupported verifiers fail closed. Unknown usernames use a dummy
Argon2 verifier, reducing the obvious cheap-lookup timing difference, while
wrong/unknown usernames return identical errors. This is not a claim of perfect
timing indistinguishability under every malformed-database or network condition.

Registration, login, and password change use separate rolling 60-second attempt
windows: 10 per account key, 40 per network key. Rejections do not perpetually
push the window forward. Network keys normally use remote_addr; behind the
loopback Cloudflare tunnel, the app accepts Cloudflare's client-IP header.
On Azure, nginx overwrites that same header with its observed client address
before forwarding through loopback. The origin server remains loopback-only,
so an arbitrary internet client cannot directly supply that header to the origin.
A compromised local process remains
outside this threat model. Limits reset on application restart.

## Sessions, CSRF, and authorization

Successful login uses `secrets.token_urlsafe(32)`: 256 random bits. Only a
SHA-256 verifier of that random token indexes the server session map. This hash
is appropriate for a uniformly random token; passwords use adaptive Argon2id.
The record contains public user identity, creation, activity, absolute expiry,
and session-bound CSRF state. Removing a record revokes it. Sessions are
process-local, bounded, and pruned. Restart requires sign-in again.

Login invalidates the previous session and anonymous context. Password change
verifies the current password, durably updates the verifier, removes all that
account's sessions, and creates a fresh current session/token. Logout removes
the current session and clears its cookie. Every protected request validates
the cookie's server record, idle timeout (30 minutes), and absolute timeout
(12 hours). A browser retaining a cookie does not extend server validity.

HTTPS cookies use __Host- names, Secure, HttpOnly, SameSite=Lax, Path=/, and no
Domain. The loopback HTTP mode has explicit local names and omits Secure only
for localhost/127.0.0.1/::1. Public HTTP is rejected. No bearer session substitute
is implemented. JavaScript never reads or stores the session token.

CSRF is a synchronizer-token protocol. Anonymous contexts permit registration
and login. The browser reads the token from bootstrap JSON, then sends the raw
token in X-CSRF-Token with unsafe requests. The server requires exact Origin
and compares the token with its server context using compare_digest. Every
unsafe library and authentication route uses this check, including logout and
password change. Successful authentication creates a new session-bound token.
GET /auth/me contains only public user information.

The bootstrap GET needs special handling because browsers omit Origin on
same-origin GET requests. The explicit fallback requires an exact-origin
Referer, Sec-Fetch-Site: same-origin, and X-CSRF-Bootstrap: 1 together. A supplied
foreign Origin always fails. The fetch adapter sets referrerPolicy: origin for
that request. Cross-origin scripts cannot read a token because no credentialed
CORS is allowed, and the custom header requires a preflight that is not granted
cross-origin permission. SameSite is additional protection. The bootstrap is
the documented GET that establishes security context; library safe reads never
write library records. Session activity bookkeeping is separate from library data.

Authentication establishes identity. Ownership then limits each operation.
`root.scoped(g.identity['id'])` ensures tables contain only that account's rows.
Unknown and other-account IDs return identical 404 envelopes before precondition
checks. Nested cases inherit ownership through the parent aggregate. Cursors
bind owner, resource kind, page size, and an immutable snapshot. Requests never
supply an owner ID. This prevents ID enumeration from becoming data access.
Capacity and name uniqueness are scoped to the same owner consistently.

Without these controls, a hidden UI button would provide no protection against
a direct HTTP request. Without session rotation, a fixed pre-login identifier
could persist. Without CSRF/Origin checks, another page could exploit ambient
cookies. Without server expiry/revocation, a stolen cookie could remain valid
after logout or password change.

## REST semantics and storage design

[API.md](API.md) and OpenAPI enumerate all routes and schemas. Mutable fields
are strict, with bounded Unicode/UTF-8 sizes and rejection of extra fields.
ETags are strong quoted revisions. Every accepted update and nested case
mutation advances the parent revision once. Stale If-Match is 409 with current
revision, missing is 428, malformed is 400. Failed mutations leave the prior
state intact. Case edits retain position and case ID; creation appends.

Two SQLite tables implement schema version 1:

| Table | Columns and constraints |
|---|---|
| accounts | id primary key, display username, unique normalized username_key, Argon2id verifier, created_at |
| records | id primary key, owner_id foreign key, kind, name, JSON payload; unique(owner_id,kind,name) |

Each program is one row. A collection row embeds ordered cases, revisions,
timestamps and source snapshots. Owner IDs remain relational columns rather
than client-controlled JSON fields. JSON validity and resource kind have SQL
CHECK constraints. Password verifiers reside only in accounts. Sessions and
cursors are never persisted. Foreign keys are enabled on every connection.

`ScopedStore.transaction` obtains the store lock and starts BEGIN IMMEDIATE.
It loads only the owner's rows, applies the existing business operations to
temporary mappings, writes changed aggregates with parameterized SQL, removes
deleted rows, and commits. Exceptions roll back. The response cannot report an
uncommitted mutation as saved because context exit precedes the HTTP response.
The lock and SQLite write transaction serialize competing updates. A stale
second writer observes the new revision and gets a conflict rather than
overwriting it. Unchanged safe reads cause no row writes.

List snapshots order records by creation timestamp and ID. They preserve old
representations across live changes and exclude later additions. Tokens replay
identically until a ten-minute lifetime or process restart. A global 2,000-token
and 32 MiB serialized-snapshot bound rejects new allocations with 429 instead
of silently evicting valid chains. Capacity is 1,000 live records per account,
counting cases, and 100 cases per collection. Large snapshots can therefore
hit the independent memory budget before live-record capacity.

WAL plus synchronous=FULL provides transactional durability subject to the
filesystem/device honoring sync operations. `PRAGMA user_version=1` declares the
initial schema; unsupported versions are refused. A future version needs an
explicit transactional migration. Tests kill a child process just before commit
and just after commit, then independently inspect integrity, foreign keys,
revision, and source. They observe complete old or new state respectively.
This evidence does not simulate every possible disk/power failure.

Backups use SQLite's online backup API to a new file, outside the live file.
The check command verifies integrity, foreign keys, expected tables and schema
version. Restore validates the source and produces a new validated destination.
The operator stops the app and selects that destination. No automatic overwrite
or unchecked replacement occurs. Account verifiers make backups sensitive, so
the runtime directory requires a restricted OS ACL. Sessions do not survive
restore, avoiding revival of old session material. Account deletion is not
provided and retention is operator-managed, as documented in README/DEPLOYMENT.

## LAMBDA3: scanning and parsing

The language implementation is vendored from the instructor's Assignment 7
LAMBDA3 source. `Assig07/service.py` exposes its semantics without rewriting
them. `_tokens` uses a regular expression to recognize whitespace, comments,
decimal integers, ASCII names, and punctuation/operators. It skips whitespace
and comments, converts reserved words to keyword token kinds, records source
offsets, and emits EOF. Unexpected characters raise LambdaSyntaxError with
line and column information.

`_Parser` is a recursive-descent parser with precedence layers. `take` consumes
an expected token and reports a positioned error otherwise. Expressions become
dataclasses such as D0Eint, D0Evar, D0Eop2, D0Elam, D0Efix, D0Eapp, D0Eif0,
D0Elets, D0Etupl and D0Eproj. Declaration lists preserve source order in the
course's functional-list representation. Parsing requires a complete expression
followed by EOF, preventing an accepted prefix from hiding trailing garbage.

## LAMBDA3: type checking

`d0exp_typecheck` recursively assigns types using an environment and a constraint
solver. Types include sint, bool, tuples, functions, lists, options, arrays,
lazy values and stream constructors. Fresh metavariables allow inference.
The solver substitutes solved variables, unifies function arguments/results
and container elements, and uses an occurs check to reject infinite types.
Annotations introduce constraints rather than bypassing verification.

Arithmetic requires sint operands. Conditionals require a bool condition and
compatible branch types. Application unifies the function's type with an
argument/result function type. Binders extend the environment in their scope;
recursive definitions also bind their own function name. The implementation
supports explicit polymorphic declarations and instantiation for library code.
Unbound names or incompatible types raise TypeCheckError. The RPC adapter maps
these to -32011, while parser errors map to -32010. A runtime failure is a
different outcome and cannot satisfy a syntax/type expectation.

## LAMBDA3: evaluation and compilation

`d0exp_evaluate` implements call-by-value using environment chains ENVnil and
ENVcns. Lookup walks bindings from the nearest scope. Values include integers,
booleans, tuples, containers, and closures. D0Vlam captures the definition's
environment. Applying it evaluates the argument and evaluates the body in an
environment extending the captured environment. D0Vfix also installs the
recursive function binding before its parameter. Let initializers evaluate
before binding. If evaluates its condition and only the chosen branch.
Lazy objects defer computation until forcing and memoize their result.

Both Python and JavaScript compilation are supported. `_PyCompiler` lowers
the AST into an instruction representation with assignments, function definitions,
and conditionals, tracking fresh temporary registers and a lexical-name mapping.
Literals allocate locals, variables reuse mapped locals, and applications emit
function instructions before argument instructions to preserve evaluation order.
Nested functions preserve lexical capture. The Python emitter writes Python
statements and the JavaScript emitter writes equivalent JS constructs, each
with its runtime helpers. RPC returns generated code and never executes it.

## Reproducible source-to-result example

Run `python -B -m MySolution.trace`. The actual output is preserved in
[evidence/lambda-trace.json](evidence/lambda-trace.json).

```text
Source: let x = 1 + 2 in x * 4 end
Tokens: let name(x) = int(1) + int(2) in name(x) * int(4) end EOF
AST: D0Elets([D0Cval(x, D0Eop2('+', D0Eint(1), D0Eint(2)))],
              D0Eop2('*', D0Evar(x), D0Eint(4)))
Type: sint
Value: 12
```

The displayed AST abbreviates the functional-list and dataclass fields; the
evidence file contains the exact repr. The checker assigns sint to 1 and 2,
checks addition, binds x:sint, then checks x*4:sint. Evaluation computes 3,
extends the environment with x=3, looks up x and multiplies by 4. The result
is D0Vint(12), formatted as `12`. Generated target code names 1 and 2 in _v1
and _v2, addition in _v3, 4 in _v4 and multiplication in _v5, then returns _v5.

Through JSON-RPC, the browser sends lambda.interpret with this source and a
request ID. The dispatcher validates envelope and parameters. A spawned worker
parses, checks and evaluates it, returns `{type:"sint",value:"12"}`, and the
dispatcher echoes the ID. Source-bearing operations, including compilation,
have a three-second wall deadline covering startup and result serialization.
The parent terminates and joins overdue workers before reading results. Two
worker slots, a 65,536-byte source limit, ten-item batches, and network rate
limits bound public execution. This is resource limiting, not a complete
operating-system security sandbox or memory quota.

## Integration, evidence, and presentation

The storage adapter knows REST paths and ETags. The auth adapter knows account
state and CSRF. The studio uses both rather than assembling database calls
ad hoc. Running a collection retrieves its saved representation, then
`runCollection` clones every case before awaiting execution. Results carry
the captured case ID, source, expectation, collection ID and revision. Editing
the live case during execution cannot change the result's attribution.

[TESTING.md](TESTING.md) maps requirements to executable tests and observed
results, with separate backend, JavaScript, browser and public-host checks.
Representative evidence includes all-route unauthenticated rejection,
cross-account reads/mutations, expired/replayed sessions, wrong CSRF/Origin,
stale revisions, actual process death around commit, and validated backup/restore.
The browser flow uses real password hashing and real LAMBDA3, and observes
unsaved edits after expiry and sign-in. Test-only clocks and crash hooks are
identified explicitly. The final presentation must show these boundaries and
explain why each observation supports its claim, rather than reciting names.

An important prior-feedback correction is keeping the diagram and implementation
aligned, with readable auth/storage invariants. The full-mark earlier compiler
work showed the benefit of independent edge-case tests. The earlier midterm's
recording was not graded, so these slides and the source trace need their own
rehearsal and explanation. The student must review generated work and be able
to explain each component personally.

## Limitations and next improvement

The primary deployment is now a small Azure Ubuntu VM using student credit
with the subscription spending limit On. nginx terminates HTTPS and forwards
to a loopback-only Waitress process; systemd starts the app and hourly online
backup timer at boot. SQLite lives on a persistent managed disk. nginx overwrites
the loopback-trusted client-address header, and the app retains the same
password/session/CSRF/ownership rules. Closing the laptop does not stop Azure.
The Windows-client browser and security probes ran outside the Azure hosting
network, and a FULL VM reboot preserved the saved record while revoking sessions.
See the azure-* evidence reports and DEPLOYMENT.md. Every original account and
library row was compared privately after migration and preserved.

The December 3 phone report remains historical evidence for the former laptop
tunnel, not a new Azure phone test. Azure credit exhaustion, operator shutdown,
cloud failures and disk loss can still affect service availability. Keeping the
VM running through the instructor's unspecified review window remains an
operational obligation. No pay-as-you-go upgrade or payment method was added.

There is no email verification, reset, MFA, account recovery, self-service
deletion, multi-process session coordination, or production monitoring. Throttles
and sessions reset on restart. Local administrators can read database verifiers
and memory. HTML injection is mitigated by textContent/native elements and CSP,
but this work is not a formal security audit. An extensive breached-password
list and robust resource isolation would strengthen public operation.

The next operational improvement is scheduled encrypted off-VM backups and
monitoring. Current hourly backups share the VM's failure domain, while the
restricted local migration snapshot is an initial off-VM copy. A cloud restore
rehearsal validated a separate restored file without replacing live data. This
improves recovery without replacing application-managed password authentication.

## References

- Instructor specification: ../Assign10.md and the vendored LAMBDA3 implementation.
- [argon2-cffi verification and rehash API](https://argon2-cffi.readthedocs.io/en/25.1.0/api.html).
- [SQLite durability pragmas](https://www.sqlite.org/pragma.html) and [online backup API](https://www.sqlite.org/backup.html).
- [Cloudflare Quick Tunnel limitations](https://developers.cloudflare.com/tunnel/get-started/quick-tunnels/).
- The assignment's OWASP and NIST references guide review; implemented behavior and tests support the claims above.
