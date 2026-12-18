# Outbound agent

A Claude Code skill that researches one target account, drafts a first-touch email and logs it to a small CRM. It drafts only. A person sends.

It runs on a Claude Code subscription and needs no API key.

## 3 minute demo

Before you start: open this folder in Claude Code, and run `python3 crm.py serve` in a second terminal. Open http://localhost:8799 in a browser.

Minute 1, the input. Type `/outbound super.com`. Show `seller.md` (what we sell and who the ICP is) while the agent searches and reads pages. Point out that it opens real URLs and writes them down.

Minute 2, the output. Open `runs/super-com/research.json`: 3 facts, each with a source URL and a date, and a persona by title only. Then open `runs/super-com/email.md`: under 90 words, opens on one sourced fact, one ask. Run `python3 checks.py runs/super-com/email.md` and show PASS. Then tell it to add an em dash and show the check fail and the agent rewrite.

Minute 3, the log. Run `python3 crm.py list`, then refresh the browser. Show the account, persona, draft, sources and the status "First touch drafted". Say that the status never reads "sent", because a person reviews and sends every email.

It also runs headless: `claude -p "/outbound acme.com"`.

## How it works

```
/outbound acme.com
      |
      v
read seller.md  ->  WebSearch + WebFetch  ->  runs/acme-com/research.json
                                                      |
                                                      v
                                     persona by title (name only if the
                                     company or press names them, with URL)
                                                      |
                                                      v
                                          runs/acme-com/email.md
                                                      |
                              checks.py fails?  yes -> rewrite, check again
                                                      | no
                                                      v
                     crm.py log  ->  crm.db (SQLite)  ->  optional HubSpot push
```

Files:
- `.claude/skills/outbound/SKILL.md` has the steps Claude follows.
- `.claude/commands/outbound.md` is the `/outbound` slash command.
- `seller.md` is the product and ICP.
- `checks.py` enforces the email rules.
- `crm.py` has `log`, `list` and `serve`.
- `examples/` holds one real run and the CRM listing.

## What checks.py enforces

- 90 words or fewer in the body.
- No em or en dashes.
- None of the stock phrases and hype words listed in `BANNED` at the top of the file.
- Exactly one question mark, which is the ask.
- No email addresses in the draft.
- The `Hook-source` URL is one of the sources in research.json, and the body repeats that fact's `hook_text`.

## Guardrails

- Drafts only. The agent has no send step, and the CRM status is "First touch drafted".
- Every fact needs a source URL and a date, from a page the agent opened.
- Personas are titles. A name is used only when the company's own site or a press source names the person, and the URL goes in the file.
- The agent never guesses email addresses.
- The email can only claim features listed in `seller.md`.

## Swap the seller config

Open `seller.md` and replace everything below the line: product, what it does, ideal customer, personas, the ask and what not to say. The skill reads that file at the start of every run, so nothing else changes.

## HubSpot (optional, untested)

If `HUBSPOT_TOKEN` is set, `log` also finds or creates a HubSpot company by domain and adds a note with the draft, using the CRM v3 API. If the variable is not set, it does nothing. A failed push prints a warning and the local log still saves. I have not run this against a live HubSpot portal. The unit tests only check the calls it makes, with the network mocked.

## Tests

`python3 -m unittest` covers the email rules and the CRM log and list, with HubSpot mocked. It uses the Python standard library only.

## Example run

`examples/super-com/` is a real run on Super.com, with the CRM listing in `examples/crm-list.txt`. Every fact there comes from a page I opened. Nothing was sent. The research notes one caveat: Super.com's old job posting suggests it already runs AI agents on chat and voice, so the draft asks for a comparison.
