# The brief: how an entity deep-dive answers in chat

An entity deep-dive ends with a **brief**, written in the reply before any
report is offered. The report is the evidence. The brief is what an analyst
reads first, in about a minute, and acts on.

A brief is not a summary of the report. It is the answer, and it must be
readable without opening anything.

## Shape

Use these five headings, in this order, in prose and short lists. Target 250 to
350 words. No tables.

### Situation

Three or four sentences, starting with the data horizon ("As of 13:54 UTC 6 Dec"). Who or what, which surfaces, when, how many runs, the sequence in
one line, and the verdict with its confidence. Name the one thing that most
changes how worried to be. If the data cannot distinguish an attack from an
authorized exercise, say so here, not at the end.

### Timeline

Five to eight lines, `time UTC: what happened`, in order. Each line says what
**succeeded**, not what was attempted. If the same sequence ran more than once,
say so on the first line it appears ("22 Nov and again 29 Nov").

### What stands out

Three to five items. Include, as they apply:

- what has **no detection** (found by looking beyond the detections);
- what a detection claimed that the operation rows **did not confirm** (an
  attempt that failed, names listed but no values read);
- anything that points toward an authorized exercise or a lab, **stated as
  evidence, never as grounds to skip or soften** the response (guardrail 4).

### How to resolve

Three groups, each a short list of questions or steps the analyst can do now:

1. **Confirm authorization.** Who can say this was approved, and what would
   they have to confirm (accounts, addresses, apps)?
2. **Verify what persists.** The footholds that survive a password reset, with
   their live state where you read it. Say `history` where you could not.
3. **Establish how it started.** The initial access path, if still unknown.

### Likely benign if

Two to four conditions. Each is something the owner can confirm that would
change the verdict. Mirror the report's "Would change if" lines. This is the
section that keeps a confident verdict honest.

End with one line: the smallest first response action and where the cards are
("Response plan: E1, E3, E4, M2, Z7, all plan-only because the connector is
read-only. Approve in this chat."). If the user asked for the report, add the
line about the report after it, never instead of it.

## Rules

- **Lead with what is true, then what is unknown.** Never describe a detection
  title as an event. "11910 fired on a role-assignment attempt that ended in
  Failure" is correct. "It granted itself Key Vault Administrator" is wrong
  when the terminal row says Failure.
- **Verdict wording matches the evidence on authorization.** "Compromised" is
  for cases where the evidence rules out an approved activity. Otherwise write
  "attack or unannounced simulation: treat as an attack until the owner says
  otherwise." Do not hedge the response because of it.
- **Say what you could not read.** One clause is enough ("AWS live state not
  read: SSO expired").
- **Patterns, not forecasts.** "Ran on three Sundays" is a pattern; say it
  with its count. "Will run on 6 Dec" is a forecast; do not. The horizon rule
  matters more: write "no activity after <time>", never "no activity".
- **Plain text identifiers.** UTC times. No JSON, no tool names except where an
  analyst needs them to repeat a query.

## Where the brief goes

- Always in the chat reply, at the end of the deep-dive.
- In the report, as its first section, when the case file carries the same
  text. Until the renderer has a `brief` section, put the Situation sentences
  in `answer` and the Likely benign if lines in each decision's `would_change`.
- Never as a replacement for the report when the user asked for the report.
