---
name: outbound
description: Research one target account, write a first-touch email draft, check it, and log it to the local CRM. Use when asked to run outbound on a company name or domain.
---

# Outbound agent

Input: a company domain or name. Read `seller.md` first. It says what you sell, who the ICP is and what you may claim.

Rules for the whole run: draft only, never send anything. Every fact needs a source URL you actually opened with WebFetch and a date. Never guess an email address. Never invent a person, number or date. If you cannot find something, leave it out and say so.

Let `<slug>` be the domain with dots turned into hyphens (acme.com becomes acme-com). Work in `runs/<slug>/`.

## 1. Research

Use WebSearch and WebFetch. Find:
- what the company does
- size and stage
- one recent trigger: funding, a launch, hiring for support or sales roles, expansion
- why the product in `seller.md` might matter to them. Check whether they already use a competing product, and if so, say so in `voice_ai_angle` and shape the ask as a comparison.

Write `runs/<slug>/research.json` with 3 to 5 facts:

```json
{
  "company": "", "domain": "", "slug": "",
  "what_they_do": "", "size_stage": "", "trigger": "", "voice_ai_angle": "",
  "facts": [
    {"fact": "", "source_url": "", "date": "YYYY-MM-DD", "hook_text": "short phrase from the fact that the email will repeat"}
  ],
  "persona": {"title": "", "name": null, "name_source_url": null}
}
```

## 2. Persona

Pick a target title from `seller.md`. Set `name` only if the company's own site or a press article names the person in that role. Then put that page in `name_source_url`. Otherwise leave both null.

## 3. First touch

Write `runs/<slug>/email.md` in this exact shape:

```
Subject: <subject line>
Hook-source: <source_url of the fact you open with>

<body>
```

Body, 90 words or fewer:
- Open on one specific researched fact from the hook source. Repeat its `hook_text` word for word.
- One line on why it matters to them.
- One low-friction ask from `seller.md`, written as the only question in the email.
- Plain, human voice. Short sentences. No dashes of any kind between clauses, no hype, no sign-off block.
- Only claim product features listed in `seller.md`.

## 4. Check

Run `python3 checks.py runs/<slug>/email.md`. If it prints FAIL, rewrite the email to fix every listed problem and run it again. Stop after 4 tries and report what fails.

## 5. Log

Run `python3 crm.py log runs/<slug>/research.json runs/<slug>/email.md`. Status is always "First touch drafted".

Finish by printing the subject, the body and the word count, and remind the user that nothing was sent.
