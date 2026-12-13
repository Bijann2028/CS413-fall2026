"""Build standalone, offline HTML slides and speaker notes from reviewed content.

All presentation artifacts remain in MySolution as the assignment requires.
"""
from html import escape
import json
from pathlib import Path


SLIDES=[
 ('LAMBDA studio', 'Private accounts. Durable libraries.',
  ['CS413 final project','Bijan Nossoughi','Password authentication and crash recovery'],
  'Introduce the application by showing a saved program after sign-in. Explain that this extends Assignment 9 and vendors the real Assignment 7 language implementation. The report contains the full design rationale.'),
 ('A saved program crosses clear boundaries','The server establishes identity before touching library data.',
  ['Browser forms and auth adapter manage sign-in and CSRF.','Storage adapter sends REST requests and ETags.','Server checks session, Origin, CSRF and ownership.','Database commits before the API reports success.'],
  'Trace Save program from studio.js through StorageAdapter, app.before_request, Database.update and ScopedStore.transaction. Point out that the separate /rpc boundary receives source but no account or database object. Show the architecture diagram in EXPLANATION.md.'),
 ('Registration assigns a stable account identity','Immutable user IDs own the records.',
  ['Usernames normalize by trim and ASCII lowercase.','New and duplicate valid registrations receive the same acknowledgement.','Passwords accept printable Unicode and spaces, with 15–256 code points.','NFC normalization precedes Argon2id hashing and verification.'],
  'Explain why the username is not the owner key. Show username policy, common/context blocklist, generic registration response and password manager support. State the absent email verification, reset and recovery features.'),
 ('Argon2id makes password guessing expensive','The stored verifier contains a salt and work parameters.',
  ['19 MiB memory, two iterations, one lane.','Real hash + verify benchmark: median 43.6 ms across seven samples.','Successful login upgrades outdated work factors.','Wrong and unknown usernames share an error response and use password verification.'],
  'Show HASHER and _verify in auth.py. Explain the distinction between adaptive password hashing and hashing a high-entropy random session ID. Malformed or non-Argon2id verifiers fail closed. The small blocklist and dummy hashing reduce some risks but do not constitute production identity protection.'),
 ('A valid cookie still needs a server session','Rotation, expiry and revocation govern access.',
  ['Session ID: 256 random bits. Server stores its SHA-256 verifier.','HTTPS cookie: Secure, HttpOnly, SameSite=Lax, Path=/, __Host- name.','30-minute idle timeout and 12-hour absolute lifetime.','Login rotates. Logout revokes. Password change revokes other sessions.'],
  'Explain that cookies are browser transport, not authorization. Session records track creation, last activity and expiry. Removal is revocation. All sessions end on service restart, while accounts and library records persist. Demonstrate replay rejection after logout or password change.'),
 ('CSRF tokens protect ambient cookie requests','Every unsafe REST and authentication request checks token and Origin.',
  ['Anonymous bootstrap permits registration and login.','Login binds a fresh CSRF token to the new session.','The auth adapter sends X-CSRF-Token from memory.','Same-origin GET bootstrap uses a strict browser-header fallback.'],
  'Walk through bootstrap JSON and HttpOnly anonymous cookie. Explain why browser JavaScript cannot set Origin on a same-origin GET. The fallback requires exact-origin Referer, Sec-Fetch-Site same-origin and X-CSRF-Bootstrap: 1. A supplied foreign Origin always fails. No cross-origin credentialed CORS is enabled. SameSite is additional protection.'),
 ('Every operation uses the verified account ID','Another account’s record and an unknown record both return 404.',
  ['Programs and collections belong to one immutable owner.','Cases inherit ownership through their parent collection.','Lists, names, limits and cursors use the same account scope.','Clients cannot choose an owner ID in a body, URL or query.'],
  'Show root.scoped(g.identity[id]) and the SQL owner_id filter. Demonstrate a second account list and cross-account get/update/delete. Explain why a hidden button would not stop a direct HTTP request, and why If-Match checks happen after an ownership-scoped lookup.'),
 ('Revisions prevent silent stale writes','Assignment 9’s library contract remains intact.',
  ['A strong ETag identifies the current positive revision.','PUT, DELETE and case changes require If-Match.','Missing precondition: 428. Stale revision: 409.','Ordered cases retain IDs and positions across edits.'],
  'Open two tabs and save different edits. Show the old tab preserving its draft after the 409 response. Explain that a collection’s ETag guards both metadata and cases. The API and OpenAPI document all resource routes, strict schemas and error envelopes.'),
 ('SQLite commits complete aggregates','The response follows the transaction commit.',
  ['accounts stores user IDs, usernames and Argon2id verifiers.','records stores owner, resource kind, name and JSON payload.','Collections embed ordered cases in one row.','BEGIN IMMEDIATE, WAL, FULL synchronous mode and foreign keys protect updates.'],
  'Explain the unique(owner_id,kind,name) constraint and parameterized SQL. A transaction loads only the account’s records, checks business rules and writes changed aggregates. Any precommit exception rolls back. This reuses Assignment 9 operations but serializes writes and copies aggregates, a classroom-scale tradeoff.'),
 ('Crash tests check both sides of commit','Recovered state contains the entire old or new mutation.',
  ['A separate process exits immediately before commit: prior state survives.','It exits immediately after commit: complete new state survives.','Independent integrity and foreign-key checks pass after restart.','Online backup and validated restore use separate files.'],
  'Show test_killed_transaction_before_and_after_commit and crash_worker.py. Explain that os._exit skips normal Python cleanup. Before commit revision stays 1 with original source, after commit revision is 2 with source 99. Discuss SQLite device-sync assumptions and the difference from simulating arbitrary power loss. Backups include sensitive password verifiers but no session records.'),
 ('LAMBDA3 scans source into an expression tree','Offsets support useful syntax diagnostics.',
  ['The scanner recognizes names, integers, keywords and operators.','It skips whitespace and comments and emits EOF.','Recursive-descent parsing respects precedence.','AST nodes represent literals, binders, application and control flow.'],
  'Open _TOKEN_PATTERN, _tokens, _Parser.take and d0exp_parse in LAMBDA3/lambda3.py. Explain positioned LambdaSyntaxError and why requiring EOF rejects trailing garbage. The implementation is instructor-provided language code, not a newly invented parser in the library service.'),
 ('Type checking constrains each expression','Unification and an occurs check reject incompatible types.',
  ['Arithmetic operands must have type sint.','If requires a bool condition and compatible branch types.','Application relates the argument type to a function’s input.','Scoped environments track bindings and recursive function names.'],
  'Show d0exp_typecheck and the solver. Explain fresh metavariables, substitution, unification, annotations and occurs checking. Mention container types and explicit polymorphic declarations. Demonstrate true + 1 returning RPC type error -32011, distinct from parser error -32010.'),
 ('Evaluation uses values and lexical environments','Functions capture their definition environment.',
  ['Call-by-value evaluates a function and its argument before application.','Let evaluates its initializer before extending the environment.','Closures preserve lexical scope. Recursive closures also bind themselves.','If evaluates only the selected branch. Lazy values defer and memoize work.'],
  'Show ENVcns lookup, D0Vlam, D0Vfix and _d0val_apply. Explain nearest-binding lookup and how lexical capture differs from caller scope. A runtime failure is not a type error and never satisfies a type-error expectation.'),
 ('One program produces a reproducible result','The trace comes from the real implementation.',
  ['Source: let x = 1 + 2 in x * 4 end','AST: let declaration x=(1+2), body=(x*4)','Type: sint. Evaluate 1+2, bind x=3, then multiply by 4.','Formatted value: 12. Exact tokens and AST repr are saved in evidence.'],
  'Run python -B -m MySolution.trace. Show evidence/lambda-trace.json including token offsets and full dataclass representation. Ask what changes if x is unbound or replaced with true. Explain the check before evaluation and the environment extension for x.'),
 ('Both compilers lower the same AST','Fresh temporary registers preserve evaluation order.',
  ['The intermediate representation contains assignments, definitions and branches.','Lexical mappings resolve source names to fresh locals.','Python and JavaScript emitters produce self-contained source.','The RPC service returns generated code without executing it.'],
  'Show _PyCompiler and _PyAssign/_PyDef/_PyIf. In the example _v1=1, _v2=2, _v3=_v1+_v2, _v4=4 and _v5=_v3*_v4. Show the real Python and JavaScript tails in the trace. Explain how nested target functions preserve closure capture.'),
 ('The public RPC boundary has bounded work','Source execution cannot query the account store.',
  ['JSON-RPC validates method, ID and exact parameter keys.','Source limit: 65,536 UTF-8 bytes. Batch limit: ten calls.','At most two source workers, with a three-second wall deadline each.','Timeout workers terminate and join before the parent reads results.'],
  'Trace lambda.interpret from runner.js through dispatch and run_operation to parse/check/evaluate. Explain notification suppression and syntax/type/timeout error distinctions. State that these bounds are not an OS sandbox or a per-worker memory quota. The database CRUD layer never executes source.'),
 ('Tests challenge the boundaries we claim','Passing output alone does not establish isolation or recovery.',
  ['Backend suite covers HTTP, real password hashing and SQLite.','Security checks reject every unprotected library route and cross-account operation.','Crash, restart and backup tests inspect recovered data independently.','Browser flow runs real LAMBDA3 and preserves drafts across expiry.'],
  'Show TESTING.md and run the test command. Explain representative tests rather than listing names: CSRF rejection across every mutation, wrong/unknown credential equivalence, cursor ownership, stale-write preservation and process-death recovery. Identify the test-only clock, small capacity fixtures and crash callback. The final browser run keeps the real CSP enabled. State final observed counts from TESTING.md.'),
 ('Results retain their original case and source','Saved snapshots remain meaningful while editing continues.',
  ['Run collection clones all cases before awaiting execution.','Each result carries case ID, source, expectation and collection revision.','A transport failure cannot count as an expected syntax/type error.','The browser demo saves, reloads and runs value plus error cases.'],
  'Run the two Node tests, especially the edit-during-execution test. Perform the README demonstration with 1+2 expected 3 and ( expected syntax error. Show source and IDs in result details. Explain that unsaved edits do not change the saved run.'),
 ('Azure hosts the site independently','The laptop can be turned off after migration.',
  ['nginx serves HTTPS and proxies to loopback-only Waitress.','SQLite and hourly backups live on the VM’s persistent disk.','systemd restored the app automatically after a full VM reboot.','Outside-network browser and recovery checks passed against Azure.'],
  'Show DEPLOYMENT.md and the Azure evidence reports. All original 6 accounts and 3 saved records migrated unchanged. The external client was the student Windows laptop, outside the Azure VM network. The real browser ran value/error cases and preserved a draft after service restart. The full-VM reboot probe confirmed session revocation and saved-data recovery. The older December 3 phone report is historical evidence for the former laptop tunnel. Explain the trusted nginx client header, TLS renewal, restrictive data permissions and student spending limit On. The cloud VM needs available credit and must stay running during the review window.'),
 ('The next improvement protects against VM loss','Encrypted off-VM backups and monitoring improve recovery.',
  ['No password reset, email verification, MFA or identity proofing.','Sessions, throttles and cursors reset with the single process.','Hourly backups share the cloud VM’s disk failure domain.','Automated encrypted off-VM backups are the next operational step.'],
  'Explain a concrete remaining limitation: deleting all VM disks would remove both live data and hourly backups. The initial restricted laptop migration snapshot is an off-VM copy, but it does not capture later cloud changes. A restore rehearsal created a validated new file without replacing live data. Student credit exhaustion can stop the server; the spending limit remains On and no paid upgrade was added. The student must review the code and rehearse the trace personally.'),
]


def main():
    here=Path(__file__).parent; folder=here/'presentation'; folder.mkdir(exist_ok=True)
    sections=[]; notes=['# Presentation speaking notes\n\nOpen presentation/index.html. Arrow keys navigate; N toggles notes.\n\nUse the final results in TESTING.md. Azure is the current host, with separate Azure migration/browser/reboot evidence. The December 3 phone report remains historical. Keep completed verification distinct from ongoing review-window availability.\n']
    for index,(title,subtitle,items,note) in enumerate(SLIDES,1):
        bullets=''.join('<li>'+escape(item)+'</li>' for item in items)
        body='<ul>'+bullets+'</ul>'
        if index==2:
            body='''<svg viewBox="0 0 1136 365" role="img" aria-label="Browser adapters call server authentication and ownership rules, then SQLite. A separate RPC path calls LAMBDA3 workers."><g fill="#e6eff8" stroke="#406886" stroke-width="2"><rect x="5" y="15" width="300" height="100" rx="5"/><rect x="400" y="15" width="310" height="100" rx="5"/><rect x="815" y="15" width="310" height="100" rx="5"/><rect x="400" y="235" width="310" height="100" rx="5"/><rect x="815" y="235" width="310" height="100" rx="5"/></g><g fill="none" stroke="#406886" stroke-width="3"><path d="M305 65 H400 M710 65 H815 M150 115 V285 H400 M710 285 H815"/></g><g fill="#182a40" text-anchor="middle" font-family="Arial" font-size="24"><text x="155" y="55">Browser studio</text><text x="155" y="88">Auth + storage adapters</text><text x="555" y="55">REST authentication</text><text x="555" y="88">Session, CSRF, owner</text><text x="970" y="55">SQLite transaction</text><text x="970" y="88">Durable per-user records</text><text x="555" y="275">Public /rpc</text><text x="555" y="308">No library access</text><text x="970" y="275">Bounded worker</text><text x="970" y="308">Real LAMBDA3</text></g></svg>'''
        if index==17:
            body='''<table><thead><tr><th>Boundary</th><th>Observed evidence</th></tr></thead><tbody><tr><td>Authentication / ownership</td><td>Every protected route rejects missing sessions.<br>Other-account and unknown IDs return the same 404.</td></tr><tr><td>CSRF / Origin</td><td>Every unsafe route rejects missing tokens and foreign origins.</td></tr><tr><td>Persistence / recovery</td><td>Process death leaves complete old/new data.<br>Backup restore reproduces the saved record.</td></tr><tr><td>Executed suites</td><td>35 Python methods + 2 Node tests passed.<br>Real browser value/error and expiry flows passed.</td></tr></tbody></table>'''
        sections.append(f'<section class="slide {"cover" if index==1 else ""}" data-slide="{index}"><div class="content"><p class="kicker">CS413 / FINAL PROJECT</p><h1>{escape(title)}</h1><p class="subtitle">{escape(subtitle)}</p>{body}<footer>{index} / {len(SLIDES)}</footer></div><aside class="notes">{escape(note)}<p>Sources: EXPLANATION.md, TESTING.md, API.md, LAMBDA3/lambda3.py, evidence/lambda-trace.json, ../Assign10.md.</p></aside></section>')
        notes.append(f'\n## {index}. {title}\n\n{note}\n')
    html='''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>LAMBDA studio final presentation</title><link rel="stylesheet" href="slides.css"></head><body><nav aria-label="Presentation"><button id="previous">Previous</button><span id="position"></span><button id="next">Next</button><button id="notes">Speaker notes</button></nav><main>'''+''.join(sections)+'''</main><script src="slides.js"></script></body></html>'''
    (folder/'index.html').write_text(html,encoding='utf-8')
    (here/'PRESENTATION-NOTES.md').write_text(''.join(notes),encoding='utf-8')
    (folder/'slides.json').write_text(json.dumps(SLIDES,indent=2),encoding='utf-8')


if __name__=='__main__': main()
