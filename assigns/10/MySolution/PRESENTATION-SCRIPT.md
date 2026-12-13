# Presentation narration and timed pauses

Read the paragraphs aloud. Bracketed PAUSE markers are silent instructions.
The pauses give the editor space for separately captured footage. Keep recording
through each pause, then continue reading. No window switching is needed while
recording this narration. Slide headings identify your place and are not spoken.


## Slide 1. LAMBDA studio

Hi, I'm Bijan Nossoughi. This is my CS413 final project, a password-authenticated
LAMBDA studio with private, durable program libraries and saved test collections.

The project extends Assignment 9's library API. It adds application-managed
accounts, secure sessions, CSRF protection, and account ownership. SQLite keeps
saved records across application restarts. The studio also connects to the real
Assignment 7 LAMBDA3 implementation for type checking, interpretation, and
compilation.

I'll explain the path from a browser action to a committed database change,
then walk through the language implementation from source text to a result.
I'll also demonstrate the application and discuss the tests supporting its
security and recovery claims.

The copied language implementation comes from the course materials. I used
Codex assistance for the project, as documented in AI-TRANSCRIPT.md. The report
and test evidence identify the implementation choices and verification results.

[PAUSE 3 SECONDS]


## Slide 2. A saved program crosses clear boundaries

I'll use saving a program to explain the architecture. The browser has an auth
adapter for account state and CSRF, and a storage adapter for REST requests and
revision headers. The studio coordinates these adapters when I click Save program.

The request reaches Flask. Before a protected library route runs, request_rules
validates the session and derives the account ID from the server's session
record. For a mutation, it also checks the request origin and CSRF token.
The server creates a database interface scoped to that verified account.

The database layer validates the operation and applies its business rules inside
a SQLite transaction. It checks the revision, writes the complete updated
record, and commits before returning success. The browser then uses the server's
response as its saved baseline. A failed save leaves the editor draft available.

Language execution takes a separate route through slash rpc. That service
receives source and language-operation parameters. It receives no account-store
object. This separation lets the library store even unfinished source without
executing it during a database operation.

[PAUSE 3 SECONDS]


## Slide 3. Registration assigns a stable account identity

Registration creates a stable account identity. Usernames contain three to
thirty-two permitted ASCII characters. The server trims surrounding whitespace
and uses lowercase keys for uniqueness. It keeps a display username separately.
A database uniqueness constraint backs up the application check.

Every account also gets an immutable UUID identifier. That identifier owns the
library records, so a username's capitalization does not change ownership.

Passwords support printable Unicode and spaces. Registration and password change
require at least fifteen normalized code points, with a maximum of two hundred
fifty-six. The server also bounds the original input length before normalization.
It normalizes to NFC so equivalent Unicode forms can verify consistently.
The blocklist rejects selected common and context-specific passwords. It is a
small explicit list with limited coverage.

The registration demonstration uses a dedicated account.

[PAUSE 15 SECONDS]

The response deliberately
uses the same acknowledgement for a new valid username and an existing valid
username. Both paths perform password hashing. That reduces direct account
enumeration through registration responses. Registration does not automatically
prove the username was available, so the next step is signing in.

[PAUSE 3 SECONDS]


## Slide 4. Argon2id makes password guessing expensive

The database stores an Argon2id password verifier. The library generates a salt,
and the encoded verifier includes its algorithm version, work parameters, salt,
and hash. Sign-in verifies the submitted password against this encoded value.

The configured parameters are nineteen mebibytes of memory, two iterations,
and one lane. Password guessing then requires repeating that work for each
candidate. Salts prevent identical passwords from sharing an identical verifier
and prevent reuse of one precomputed hash table across accounts.

The slide's forty-three-point-six millisecond median comes from seven real
hash-plus-verify samples on the original Windows host. A separate Azure run
measured thirty-eight-point-four milliseconds with the same policy. Those are
measurements on specific machines, rather than a universal response-time promise.

Successful login checks whether the stored work parameters need upgrading.
Malformed or unsupported verifiers fail closed. Wrong passwords and unknown
usernames receive the same credential error. Unknown usernames also take a dummy
verification path to reduce a cheap timing distinction.

Registration, login, and password change have separate sixty-second attempt
windows, bounded by both account and network. The limits are ten per account key
and forty per network key. Temporary throttling returns 429 and later recovers.
This limits guessing while avoiding a permanent account lockout.

[PAUSE 3 SECONDS]


## Slide 5. A valid cookie still needs a server session

After successful password verification, the server creates a session identifier
with two hundred fifty-six random bits. The browser receives it in a cookie.
The server indexes its session map using a SHA-256 digest of that random value.
Random session tokens have high entropy, so this use of a fast digest serves a
different purpose from the adaptive hashing required for human passwords.

[PAUSE 10 SECONDS]

On HTTPS, the cookie uses a Host-prefixed name, Secure, HttpOnly, SameSite Lax,
and a root path, with no Domain attribute. HttpOnly keeps the session token out
of JavaScript. The application avoids putting it in local storage or URLs.

Each protected request still needs a valid server session. Sessions expire
after thirty minutes of inactivity or twelve hours absolutely. The current-user
route returns public account information after validation. Merely keeping a
cookie cannot override server expiry or revocation.

Login replaces the prior session for that browser. Logout removes the server
record and clears the cookie. Password change verifies the current password,
updates the durable verifier, revokes the account's sessions, and issues a fresh
session for the current browser. Restarting the application ends all sessions
because they live in process memory. Accounts and saved records remain in SQLite.

[PAUSE 3 SECONDS]


## Slide 6. CSRF tokens protect ambient cookie requests

Browsers attach cookies automatically, which creates the risk of cross-site
request forgery. Another page might try to trigger an action using a victim's
existing session. This application requires an additional synchronizer token
and an exact allowed origin for unsafe authentication and library requests.

The browser first obtains an anonymous CSRF context for registration and login.
After login, a fresh CSRF token belongs to the authenticated session. The auth
adapter keeps it in memory and sends it in the X-CSRF-Token header. The server
compares it against the corresponding server context with compare_digest.
Logout and password change use the same protection.

The bootstrap GET handles a browser detail explicitly. Browsers can omit Origin
on a same-origin GET. In that specific situation, the server requires an
exact-origin Referer, Sec-Fetch-Site set to same-origin, and the custom bootstrap
header together. An explicitly foreign Origin fails. The server does not grant
cross-origin credentialed CORS access.

SameSite adds another layer, while the token and origin checks protect mutations
directly. Without these checks, knowing that a cookie represents a legitimate
user would still leave the server unable to establish that the request came
through the intended application context.

[PAUSE 3 SECONDS]


## Slide 7. Every operation uses the verified account ID

Authentication establishes an account. Authorization then determines which data
that account can use. The server constructs the library scope from its validated
session identity. A client cannot choose a different owner in the request body.

The demonstration saves this program and then loads it back from the server. The separate
browser context uses a different account and has its own library. A hidden UI
control would not be sufficient protection, so the same account scope also
applies to direct API requests.

[PAUSE 20 SECONDS]

Programs and collections have immutable owners. Cases inherit their parent's
ownership. Lists, name uniqueness, capacity checks, and pagination cursors all
use that same account scope.

A lookup for another account's record returns the same 404 response as an
unknown record. The ownership-scoped lookup happens before revision checks,
so those checks do not expose a foreign record's revision. The cross-account
tests attempt reads, updates, deletes, and nested case operations directly.
They demonstrate the server boundary beyond the separate lists visible here.

[PAUSE 3 SECONDS]


## Slide 8. Revisions prevent silent stale writes

The REST API uses strong ETags representing positive record revisions.
Updates and deletes require If-Match. A collection's revision also guards
changes to its nested cases.

The resource routes cover creating, listing, reading, updating, and deleting
programs and collections, with nested case mutations under a collection.
Creation returns a resource envelope with an ETag and Location. Errors have
a structured code and message. Validation rejects unexpected fields, malformed
input, and values outside the contract's bounds. API.md and OpenAPI document
the exact routes, request schemas, and response formats.

Both tabs loaded the same revision. The first save commits a newer revision.
The second tab still holds the old ETag, so its save conflicts. The API returns
409 rather than silently overwriting the newer server state. The UI preserves
the second tab's draft so I can decide how to reconcile it.

[PAUSE 20 SECONDS]

A missing precondition returns 428, and a malformed one returns 400. Successful
mutations advance the relevant revision. Case edits preserve their identity and
position, while creation appends to the ordered collection.

Pagination also has a consistency contract. A cursor binds an account, resource
kind, page size, and immutable snapshot. Replaying it returns the same page
until expiry or application restart. Snapshot and token budgets bound memory.
Another account cannot reuse the cursor. Snapshot cursors last ten minutes,
subject to restart. The implementation bounds live records to one thousand per
account, including cases, and one hundred cases per collection. Snapshot memory
has a separate budget. These behaviors preserve Assignment
9's API contract while adding account isolation and durable storage.

[PAUSE 3 SECONDS]


## Slide 9. SQLite commits complete aggregates

SQLite gives this classroom-scale application a durable store without operating
a separate database server. Schema version one has two tables. Accounts stores
account IDs, normalized usernames, display usernames, and password verifiers.
Records stores each resource's owner, kind, name, and JSON payload.

A program occupies one record. A collection stores its ordered cases inside
one aggregate. Cases keep their own IDs and revisions in that payload. A foreign
key connects each record to its owner, and a unique constraint on owner, kind,
and name enforces naming within the correct scope.

The transaction acquires the store lock and starts BEGIN IMMEDIATE. It loads the
current owner's records, applies the business operation to temporary mappings,
and writes the changed aggregates using parameterized SQL. Successful context
exit commits before the HTTP response. Exceptions roll back, so a failed
operation cannot legitimately report an uncommitted record as saved.

The database uses write-ahead logging, FULL synchronous mode, and foreign keys
on each connection. These choices support atomic updates and durable commits
under the filesystem's synchronization guarantees. The tradeoff is serialized
writes and aggregate copying. That is manageable here, but would require a
different design for heavy write volume.

[PAUSE 3 SECONDS]


## Slide 10. Crash tests check both sides of commit

Recovery needs evidence about the saved data. The crash test starts a separate
process and uses os dot exit to stop it immediately around the commit boundary.
That skips ordinary Python cleanup.

When it exits before commit, reopening the database shows revision one and the
original source. When it exits after commit, the complete new mutation survives
as revision two with source ninety-nine. The parent independently checks the
record, database integrity, and foreign keys. This tests actual process death
around a transaction. It does not reproduce every possible hardware power fault.

Backups use SQLite's online backup API to create a separate file. Validation
checks integrity, foreign keys, expected tables, and schema version. Restore
validates the backup and creates a new validated destination. The operator stops
the application before selecting a restored file for service.

Backups contain account verifiers and private source, so their file permissions
matter. They contain no persisted sessions. Application restart after recovery
therefore requires signing in again. A successful restore rehearsal checked a
separate destination without overwriting the live Azure database.

[PAUSE 3 SECONDS]


## Slide 11. LAMBDA3 scans source into an expression tree

I'll now follow the actual language implementation. This is the instructor's
LAMBDA3 code vendored into the submission. The RPC adapter connects it to the
studio, so the application uses the real parser, checker, and evaluator.

The scanner first turns source characters into tokens. Its regular expression
recognizes decimal integers, names, punctuation, operators, whitespace, and
comments. It skips whitespace and comments, classifies reserved words, and
retains source offsets. An unexpected character produces a positioned syntax
error. The scanner also emits an end-of-file token.

The parser uses recursive descent. Different parsing functions represent
precedence levels, so multiplication binds more tightly than addition.
The take method consumes an expected token or reports where the input differs.
Parsing constructs dataclass nodes for literals, variables, operators, functions,
application, conditionals, tuples, and let expressions. Declaration lists keep
their order in the course's functional-list representation.

The parser requires the complete expression followed by end of file. That
prevents it from accepting a valid prefix while silently ignoring trailing
garbage. At the end of this stage, an abstract syntax tree represents the
program's structure. No expression has executed yet. I'll show the exact tokens
and tree for a small program after explaining the next two stages.

[PAUSE 3 SECONDS]


## Slide 12. Type checking constrains each expression

The type checker recursively inspects the expression tree using a type
environment and a constraint solver. Integer literals have type sint, and
Boolean literals have type bool. Arithmetic constrains its operands to integer
types. A conditional requires a Boolean condition and compatible branch types.

Function application connects the argument's type to the function's input type
and determines its result type. A binder extends the environment for its scope.
Recursive definitions also make the function's own name available in the body.

Fresh type metavariables represent types that are not known yet. Unification
solves constraints by making compatible types agree. Substitution follows those
solutions. The occurs check prevents solving a type variable as a type containing
itself, which would create an infinite type. Explicit annotations supply further
constraints. The implementation also handles tuples, containers, lazy values,
and explicit polymorphic declarations used by its libraries.

For example, true plus one parses as an addition expression, but the Boolean
operand violates the arithmetic rule. The service reports type error minus
thirty-two-thousand-eleven. An incomplete parenthesis instead fails parsing and
reports syntax error minus thirty-two-thousand-ten. A runtime or transport
failure belongs to a different category. Keeping these outcomes distinct matters
when a saved case expects a particular kind of error.

[PAUSE 3 SECONDS]


## Slide 13. Evaluation uses values and lexical environments

After successful type checking, interpretation evaluates the expression into a
runtime value. The environment is a chain of bindings. Variable lookup searches
from the nearest binding outward, which implements shadowing.

Ordinary function application uses call-by-value. The evaluator computes the
function and its argument before applying the function. A lambda produces a
closure containing the parameter, body, and definition environment. Application
extends that captured environment with the argument binding and evaluates the
body there.

That captured environment establishes lexical scope. If a function closes over
x equal to three, calling it from a scope with another x does not change which
binding the function captured. A recursive closure additionally binds its own
function name so its body can call itself.

A let expression evaluates the initializer before adding its binding for the
body. A conditional evaluates its condition and only the selected branch.
Lazy values intentionally defer their computation and memoize a result when
forced. This gives the implementation explicit lazy operations within its
ordinary call-by-value evaluation model.

Type checking and evaluation answer different questions. A well-typed expression
can still fail during execution or exceed a time limit. The service and case
runner preserve that distinction instead of counting every failure as a type
or syntax error.

[PAUSE 3 SECONDS]


## Slide 14. One program produces a reproducible result

Here is a complete source-to-result example: let x equal one plus two, in x
times four, end. This trace calls the actual language implementation.

The scanner emits let, the name x, equals, integer one, plus, integer two, in,
the name x, times, integer four, end, and end of file. The recorded offsets tie
each token back to its position in the source.

The tree's outer node is D-zero-E-lets. Its declaration binds x to a binary
addition of two integer nodes. Its body is a multiplication node containing a
variable reference to x and the integer four. The evidence file shows the full
dataclass representation, including the functional-list declaration structure.

The checker assigns sint to one and two, so their addition also has type sint.
It extends the type environment with x of type sint. Multiplication then checks
x and four as integers and assigns sint to the entire expression.

The evaluator computes one plus two as three, extends the runtime environment
with x equal to three, looks up that binding in the body, and multiplies it by
four. The resulting integer value formats as twelve.

[PAUSE 10 SECONDS]

If x were unbound, checking would reject the variable reference. Replacing its
initializer with true would make the multiplication ill-typed. These variations
show why recognizing valid syntax alone cannot establish that the program is
ready to evaluate.

[PAUSE 3 SECONDS]


## Slide 15. Both compilers lower the same AST

LAMBDA3 can also compile a checked expression into Python or JavaScript source.
The compiler lowers expressions into an intermediate instruction representation
containing assignments, function definitions, and conditionals. It tracks lexical
names and creates fresh temporary variables.

The example makes the lowering easy to inspect. Temporary v-one contains one,
v-two contains two, and v-three adds them. The binding for x refers to that
computed value. Temporary v-four contains four, and v-five multiplies v-three
by v-four. The generated main function returns v-five.

The Python and JavaScript tails show the same operation sequence with their
target syntax. More complicated expressions also require runtime helpers for
language values and operations. Function generation preserves lexical capture,
and compiling an application emits the function's instructions before the
argument's instructions, preserving evaluation order.

Interpretation directly computes a language value from the tree. Compilation
produces target source for later use. The RPC compile operation returns that
source without executing it on the server. The stored source remains the input
to either operation. This keeps compilation an explicit language-service action
and keeps database saves independent of execution.

[PAUSE 3 SECONDS]


## Slide 16. The public RPC boundary has bounded work

The studio's language adapter sends a JSON-RPC request to slash rpc with a
method, request ID, and source parameters. The dispatcher validates the envelope,
method, and parameter keys. A response echoes a valid request ID, while a
notification suppresses the response as the protocol requires.

For interpretation, a spawned worker parses and type checks the source before
evaluating it. A successful response contains a formatted type and value.
Syntax errors and type errors retain their distinct codes. Malformed JSON,
invalid method requests, execution timeouts, and internal failures also have
separate handling.

The public Flask endpoint bounds source to sixty-five-thousand-five-hundred-
thirty-six UTF-eight bytes and batches to ten calls. At most two source workers
run concurrently. Each source-bearing operation has a three-second wall deadline
in this deployment, including parsing, checking, and compilation. The parent
terminates and joins an overdue worker so it does not continue running after
the timeout response.

These bounds limit public resource use. They do not provide a complete operating
system sandbox or a separate memory quota for each worker. The RPC path receives
no account database object. Conversely, storing a program or case never invokes
the evaluator. That separation limits what a database operation needs to trust.

[PAUSE 3 SECONDS]


## Slide 17. Tests challenge the boundaries we claim

The verification record reports thirty-five passing Python test methods.
They use real password hashing, SQLite, the HTTP route layer, and the language
implementation. Their purpose is to challenge specific claims about the system.

The CSRF matrix sends authenticated mutations with missing or invalid tokens
and foreign origins. Rejection shows that a valid session alone cannot authorize
those mutations. The unauthenticated route matrix checks protected resource
routes directly, including nested cases.

The cross-account tests create records for one user and attempt access as a
second user. They check reads and mutations, comparing foreign-record responses
with unknown-record responses. They also exercise cursor ownership and attempts
to inject an owner. That supports server-enforced isolation.

Revision tests check that stale or missing preconditions cannot mutate state.
Restart tests check that saved data remains while old sessions fail. Process
death and backup tests independently inspect recovered records and integrity.
Language tests use real value, syntax-error, type-error, and compilation paths.

There are several verification layers. Flask's test client checks server behavior
without an external TCP connection. The real browser test adds HTTP, JavaScript,
cookies, and CSP. Public probes add the actual HTTPS deployment.

Test-only clocks make expiry deterministic. Small configured limits make
capacity boundaries reachable, and explicit crash hooks exercise commit edges.
Production requests cannot enable those hooks. These tests cover representative
invariants. They do not prove the absence of every timing race, input bug, or
denial-of-service path.

[PAUSE 3 SECONDS]


## Slide 18. Results retain their original case and source

I'll demonstrate the complete saved-case execution flow. This collection has a
successful arithmetic case expecting three and an incomplete expression expecting
a syntax error. Both cases are saved before running the collection.

The run fetches the saved collection and uses its case sources. Each result
shows which source and expectation it used, along with the case ID and collection
revision. For the arithmetic case, the real language service should return three.
For the parenthesis case, the expected outcome is the specific syntax-error
category. The displayed outcomes determine whether the demonstration succeeds.

[PAUSE 30 SECONDS]

The runner clones all cases before awaiting execution. Editing the live case
while a request is running therefore cannot relabel that request's result.
One Node test deliberately changes the case ID, source, and collection revision
during execution. The assertions require the result to retain its original
identity and snapshot.

The second Node test checks that a transport or runtime failure cannot satisfy
an expected syntax error. The documented run passed both tests. Together, these
checks make the displayed outcome meaningful even while editing continues.

The browser verification also exercised reauthentication while retaining an
unsaved draft. That draft lives in the current page's memory. Reloading or
closing the page can discard it, so durable saved data and unsaved editor state
have different lifetimes.

[PAUSE 3 SECONDS]


## Slide 19. Azure hosts the site independently

The current public host is an Azure Ubuntu virtual machine. Nginx terminates
HTTPS and forwards to Waitress on loopback. Systemd starts and supervises the
application. The database lives on persistent storage, and an hourly timer
creates validated online backups. Certificate renewal has its own timer.

The production application keeps the same password verification, session checks,
CSRF rules, and account ownership as the tested implementation. Nginx overwrites
the client-address header used by the loopback-trusted application, which matters
for network throttling. The application port is not directly public.

Migration verification compared the original six account rows and three library
records with the cloud backup and found them unchanged. Those are migration
counts, rather than a claim about today's number of accounts. A full VM reboot
test confirmed automatic startup, rejection of old sessions, and recovery of
saved data.

The automated Azure browser and security checks ran from the Windows laptop,
outside the Azure hosting network. I also repeated the browser verification
on cellular data and confirmed every check passed after the operator restarted
the application. The download failed, so that newer file explicitly records my
attestation and the observed operator restart. It is a manual evidence record.
The older downloaded phone report describes the former tunnel deployment.

Azure runs independently of my laptop using student credit. The VM needs to
remain available throughout the instructor's review window.

[PAUSE 3 SECONDS]


## Slide 20. The next improvement protects against VM loss

The implementation has deliberate limits. It does not provide email verification,
password reset, account recovery, or MFA. Sessions, throttles, and cursors belong
to one application process and reset when it restarts. Scaling to multiple
application workers would require shared coordination.

Hourly backups help recover from application and record failures, but they share
the VM's storage failure domain. The initial restricted laptop snapshot is an
off-VM copy, but it cannot contain later changes. My next operational improvement
would be automated encrypted off-VM backups, with restore rehearsals and
monitoring. That addresses loss of the whole VM or disk, beyond an application
restart. Student credit exhaustion can also affect availability.

The project demonstrates an authenticated user saving private source, recovering
committed records, and running saved cases through the real language
implementation. The explanation report, API contract, and verification record
connect those behaviors to the corresponding code and test evidence.

AI-TRANSCRIPT.md discloses the assistance used to build and verify the project.
The course language implementation retains its attribution. Thank you for
watching.

[PAUSE 5 SECONDS]
