# Cloud Runs (optional, OFF by default)

Lets `/pbaw` send a fully prepared spawn brief to Anthropic's cloud agents (Managed Agents) instead of spawning
the agent on this computer. The result comes back later and is collected by the same tool. The spawn
protocol does not change: the brief is prepared exactly as for a spawn here.

**Default: OFF.** Cloud runs are off when `pbaw-local\cloud-runs.json` does not exist, and off while its
`"enabled"` is anything but `true`. A fresh install has no such file. Only the operator turns cloud runs on.
**Off switch:** set `"enabled": false`, or delete the file. While off, `/pbaw` behaves exactly as without this
rule and says nothing about the cloud.

---

## The pieces

- **Tool:** `.pbaw\tools\cloud\pbaw_cloud.py` (`setup | check | compose | send | fetch`). Setup, send and fetch
  need the `anthropic` Python package; check and compose do not. Launch it like any other program.
- **Settings:** `pbaw-local\cloud-runs.json`, written by `setup` with cloud runs OFF. While they are off,
  `setup` sends nothing; run it again after setting `"enabled": true`.
  - `enabled`: `false` until the operator sets `true`.
  - `never_cloud`: the operator's own list of words, names, folder names and agent slugs that must never
    leave this computer. Empty by default. The tool checks the brief, the extra rules file, every attached
    file, the job name and the agent slug, and refuses (exit 3) on any match; `setup` refuses a matching
    file in `upload_files`.
  - `cloud_jobs`: job names that may go to the cloud without the operator naming the place.
  - `allowed_hosts`: the web hosts a cloud run may reach. Empty = no network.
  - `host_keys`: for a host that needs a key: the host, the variable name, and the key's file name in
    `pbaw-local`. The key is stored in Anthropic's key store and used only on requests to that host.
  - `upload_files`, `extra_rules_file`, `run_cap`, `model`: optional.
- **Keys:** the Claude key is one line in `pbaw-local\anthropic-cloud.key`. The tool reads every key from its
  file itself. Never read, quote or pass a key value; never put a key in an environment variable.
- **Log and results:** `pbaw-local\cloud-runs-log.jsonl`, `pbaw-local\cloud-results\<date>-<job>-<run>\`.

## What leaves this computer when cloud runs are on

`setup` prints this text every time it runs. Cloud runs send nothing while they are off.

```text
What leaves this computer when cloud runs are ON (cloud runs send nothing while they are off):
- The whole prepared brief of each cloud run: the agent's instructions, the injected context from your context
  records, the knowledge packs pasted into it, and the task.
- The text of your "extra_rules_file", added to every brief.
- The job name and agent slug of each run (the run's title and labels).
- Every file you attach to that run, and every file listed in "upload_files".
- The key of each entry in "host_keys": it is stored in Anthropic's key store so the run can reach that one host.
They go to Anthropic's cloud agents under your own Anthropic account and its terms. If "allowed_hosts" is not
empty, the cloud agent can also send parts of them (for example search words) to those hosts, under those
services' terms.
How long they stay: a run's brief, messages and files stay in that account until "fetch" saves the results here
and deletes them. A run that is never fetched, or whose fetch fails, stays there. Switching cloud runs off does
not delete runs already sent: run "fetch" to collect and delete them. Files in "upload_files" and keys in
"host_keys" stay until you delete them in that account.
How long Anthropic keeps data after it is deleted is set by its terms.
Other people's personal data: briefs often carry it (names, email addresses, quotes in feedback records, client
and prospect notes). Sending it passes it to Anthropic to process for you. Before you switch cloud runs on, check
that your Anthropic account's terms cover this (a data-processing agreement, and where the data is processed)
and that your own privacy notices allow it. Otherwise keep it out of cloud briefs and put those names or folder
names on "never_cloud".
The never-cloud check: the tool refuses a run when a "never_cloud" word appears, as written (capitals ignored),
in the brief, the text of your "extra_rules_file", a text file you attach, the job name or the agent slug, and
setup refuses a file in "upload_files" that contains one. It is a word match only. It does not catch the same
thing said another way, or words inside PDF, Word or other non-text files.
This package has no legal, HR, compliance or privacy roles. Its hiring skills can carry candidate and pay
data; /pbaw keeps that work here (rule step 3.2), but the tool does not check for it. To be sure a subject
stays here, put words from it, such as candidate names or "resume", on "never_cloud". A word on the list
also refuses every brief that contains it, pasted packs included, so more runs will stay here.
Never sent: your other files, and your key files as files (the Claude key is used only to sign in to your
account).
Cloud runs cost money on your Anthropic account.
```

## What the orchestrator does at every `/pbaw` spawn

1. Prepare the spawn completely, as for a spawn here (context discovery, identity block, packs, local packs
   line, task). Nothing in the prepared brief depends on this rule.
2. If `pbaw-local\cloud-runs.json` is missing, or `enabled` is not `true`: spawn here. Say nothing. Add nothing
   to the prompt. Stop reading this rule.
3. Otherwise decide the place, in this order:
   1. **On the never-cloud list → here.** Anything in the task, the injected context or the files it would send
      that matches `never_cloud`. The tool repeats this check and refuses (exit 3).
   2. **Candidate or employee data → here.** Résumés, interview notes, pay or performance data about named
      people, and any work with the hiring skills (`et-resume-summarizer`, `et-interview-guide`,
      `et-comp-benchmark`, `et-job-description-generator`).
   3. **Needs this computer → here.** The work edits existing files, or needs email, a browser, connectors or
      local scripts. A cloud run can only return new files.
   4. **The operator named a place → use it.**
   5. **Research or analysis that produces a NEW document → cloud** (`--place cloud`), or a job listed in
      `cloud_jobs`.
   6. **Anything else → here.**
   Before sending, say the place in one line: "Sending to the cloud: <job>".
4. For a cloud run: write the WHOLE prepared prompt (identity block + `## Injected Context` + every pack the
   agent's manifest entry requires, pasted in, + any matched conditional packs + the task) to one text file, then:
   `pbaw_cloud.py send --brief <file> --job <short-job-name> --agent <slug> [--attach <file> ...] --place cloud`
   - Exit 2 or 3: spawn here with the same prepared prompt. Exit 0: go to step 5. Exit 1: say so in one line and
     spawn here.
5. Collect the result: run `pbaw_cloud.py fetch --run <id>` until it reports the run saved, then present it in
   Meeting Mode as for a spawn here, run the presentation step on the saved MD, and give the results folder.
   If the session ends first, the next session collects it with `pbaw_cloud.py fetch`.
6. If the run ends in an error, say so in one line and spawn the same prepared prompt here.
7. Packs: the cloud agent cannot open files on this computer. A pack that is not pasted into the brief does not
   exist for it. A local knowledge pack that applies is pasted too, and then leaves this computer with the brief.
   To keep a pack out of cloud runs, put a word from it on "never_cloud".
8. Context records: the tool tells the cloud agent to draft records under placeholder ids (DR-NEW-1, A-NEW-1,
   L-NEW-1, FB-NEW-1, SB-NEW-1, DOC-NEW-1). `fetch` reserves a real id for each with `context\allocate-id.py`
   and replaces it in every saved file and file name (map in the log, `id_map`). The session that reads the
   results files the records into `context\` and its indexes.
9. Telemetry: `fetch` writes the run's receipt with the agent slug and `"origin": "cloud"`, so cloud hours are
   priced like spawns here. Its cost is recorded as billed (the API's own figure); a run with no figure shows
   "no cost data". Never add a cloud cost to a cost computed here, and never show either as a value of the work.

## Limits

- No bypass: no flag skips the never-cloud check, and no flag sends while cloud runs are off.
- Never stop or time out `fetch`: it writes telemetry receipts.
- The cloud agent has no email, browser or local tools. Steps that need them are done here after `fetch`.
