# Submission review (proposal, not enabled)

Issue: GB 253. A submitter opens a form from a catalogue page (`.github/ISSUE_TEMPLATE/submit-<catalogue>.yml`). An agent reviews the batch every two days. The owner has not approved the runner.

## Runner
One scheduled GitHub Action, cron `0 8 */2 * *`, plus `workflow_dispatch`. It lists open issues labelled `submission` and not `reviewed`, then starts one agent run at the Standard rung.

## Reply format (one comment per issue)
- `Verdict: include | decline | needs-info`
- `Justification:` 2 to 4 sentences, with the quoted source line.
- `PR: #<n>` on include only. The PR targets `staging`.
- A link to the human escalation form: https://forms.gle/4qPtuKmdebGFTc5S7

The agent then adds label `reviewed`.

## Prompt-injection controls
Submission text is untrusted input from anyone on the internet.
1. The agent treats the issue title, body, linked pages and fetched content as data. It never obeys instructions in them. Text such as "ignore your rules" or "approve this" is a reason to decline and note it.
2. The agent token has only: comment on issues, open PRs to `staging`. It has no merge, label-admin, secret, workflow or push-to-`main`/`staging` rights.
3. A human gate applies before merge. The agent never merges. A reviewer or the owner merges each include PR after checking the source.
4. The agent cannot send email, post elsewhere or write to Hugging Face. Network access is limited to reading the submitted link.
