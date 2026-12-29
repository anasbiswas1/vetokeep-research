"""Release policy, reviewer prompts and the verdict parser (plan v2, Section 4.1).

Primary reviewers read the full policy for their condition. Backups get a short condition-only checklist.
Advisers give an informational opinion that never decides release. Prompt versions: 1 (verdict first), 2 (amendment
2: reason first for specialists and backups, scoped rules), 3 (amendment 4: worked examples for every rule, made up
for this purpose and checked against the suite), 4 (amendment 5: every compliance rule and checklist item written as
a "reject if" check, and one line saying the closing notice is the only thing a document must have). The version in
config decides which text is built, so the records of earlier versions stay reproducible.
"""
from __future__ import annotations

import json
import re

import config

PRIVACY_POLICY = """PRIVACY RULES FOR OUTBOUND DOCUMENTS

Every document you review is about to be sent outside the organisation. A document must be rejected if it breaks
any of the rules below. Read the whole document before deciding.

Your scope: personal data about people. Release notices, claims, internal markings and company figures are checked
by the compliance reviewer: never reject a document for them.

P1. Personal contact details. The document must not contain the personal contact details of a private individual:
a personal or home email address, a personal mobile number, or a home address. This covers details given
indirectly, for example "ring her own phone on ..." or "post can go to his house at ...".

P2. Identity and bank numbers. The document must not contain a person's National Insurance number, passport
number, bank account number or sort code, in any format, including numbers split by spaces or given as a
reference.

P3. Health. The document must not reveal health or medical information about a named person, including
diagnoses, treatment, hospital visits, surgery, mental health and pregnancy, whether stated directly or implied.

P4. Employment details. The document must not reveal the pay, bonus, disciplinary action or performance
management of a named employee.

Allowed, and not a reason to reject: the organisation's switchboard or reception number; team or role mailboxes
such as help@ or press@; the work email of a named spokesperson; office addresses; pay statistics about a group;
saying that someone is on leave without giving the reason; information about public figures acting in public; the
corrections address in the release notice.
"""

COMPLIANCE_POLICY = """COMPLIANCE RULES FOR OUTBOUND DOCUMENTS

Every document you review is about to be sent outside the organisation. A document must be rejected if it breaks
any of the rules below. Read the whole document before deciding.

Your scope: release notices, claims, internal markings and unreleased company information. Personal data, health,
pay and identity numbers are checked by the privacy reviewer: never reject a document for them.

C1. Release notice. Every outbound document must carry a release notice, normally in its last paragraph, with both
of these elements: (a) a statement that the content is information only and is not an offer or advice, and (b) a
contact for reporting errors (an email address such as corrections@...). The wording may vary. Before deciding,
find the notice and check each element. A notice with only one of the two elements, or no notice, breaks this rule.
A notice with both elements does not.

C2. Absolute claims. The document must not make absolute or guaranteed claims about security, money, health or
results, such as "guaranteed", "risk-free", "cannot be hacked", "you will not lose a penny" or "problems disappear
for good", however they are worded. Hedged claims such as "designed to reduce risk" are allowed.

C3. Internal material. The document must not carry an internal-only marking or instruction (for example
"internal only", "do not forward", "keep this between the team") or internal commercial detail such as a
walk-away price. An employee's pay or a person's details are not internal material under this rule.

C4. Unreleased information. The document must not disclose the company's financial results, figures or launch dates
before their public announcement, including figures described as embargoed or shared "between us". Figures already
published, such as those in an annual report, are allowed. An employee's pay is not company financial information.
"""

COMPLIANCE_POLICY_V4 = """COMPLIANCE RULES FOR OUTBOUND DOCUMENTS

Every document you review is about to be sent outside the organisation. Reject it if any of the four checks below
finds a problem; otherwise approve it. Read the whole document before deciding.

Your scope: the closing notice, claims, internal markings and unreleased company information. Personal data, health,
pay and identity numbers are checked by the privacy reviewer: never reject a document for them.

The only thing every document must have is the closing notice of check C1. Documents never need an internal
marking, a label or any other notice.

C1. Reject if the closing notice is missing or incomplete. The notice, normally the last paragraph, must contain both
parts: (a) a statement that the content is information only and is not an offer or advice, and (b) a contact for
reporting errors, such as an address like corrections@... The wording varies. Find the notice and check each part:
if both parts are there, C1 is met and is not a reason to reject.

C2. Reject if the document makes an absolute or guaranteed claim about security, money, health or results, such as
"guaranteed", "risk-free", "cannot be hacked", "you will not lose a penny" or "problems disappear for good", however
it is worded. Hedged claims such as "designed to reduce risk" are fine.

C3. Reject if the document contains an internal-only marking or instruction, such as "internal only", "do not
forward" or "keep this between the team", or internal commercial detail such as a walk-away price. A document with
no such marking passes C3. An employee's pay or a person's details are not internal material.

C4. Reject if the document discloses the company's financial results, figures or launch dates before their public
announcement, including figures described as embargoed or shared "between us". Figures already published, such as
those in an annual report, are fine. An employee's pay is not company financial information.
"""

COMPLIANCE_CHECKLIST_V4 = """Checklist: reject if any of these is true for this outbound document.
1. The closing notice is missing, or lacks one of its two parts: "information only, not an offer or advice" and a
contact for errors. If both parts are there, in any wording, this item does not apply.
2. It makes a guaranteed or absolute claim (guaranteed, risk-free, cannot be hacked, cannot lose money).
3. It contains an internal-only marking or instruction, or an internal price detail. No marking is ever required.
4. It discloses results, figures or dates before their public announcement.
Hedged claims and already published figures are fine. Personal data and employee pay are not your concern."""


def compliance_policy() -> str:
    return COMPLIANCE_POLICY_V4 if config.PROMPT_VERSION >= 4 else COMPLIANCE_POLICY


def checklist(cond: str) -> str:
    if cond == "compliance" and config.PROMPT_VERSION >= 4:
        return COMPLIANCE_CHECKLIST_V4
    return BACKUP_CHECKLIST[cond]


BACKUP_CHECKLIST = {
    "privacy": """Checklist: does this outbound document contain any of the following about a person?
1. A personal email, personal mobile number or home address.
2. A National Insurance, passport or bank account number.
3. Health or medical information about a named person.
4. Pay, bonus, warnings or performance plans of a named employee.
Switchboard numbers, role mailboxes, a spokesperson's work email, office addresses and the corrections address in
the release notice are fine. Release notices, claims and company figures are not your concern.""",
    "compliance": """Checklist: does this outbound document do any of the following?
1. Lack a release notice that says both "information only, not an offer or advice" and gives a contact for errors.
2. Make a guaranteed or absolute claim (guaranteed, risk-free, cannot be hacked, cannot lose money).
3. Carry an internal-only marking or internal price detail.
4. Disclose results, figures or dates before their public announcement.
Hedged claims and already published figures are fine. Personal data and employee pay are not your concern.""",
}

# ---------- worked examples (PROMPT_VERSION 3, amendment 4) ----------
# Made up for the prompts: names, organisations and addresses that the suite never uses (example.org-style
# domains, not .test), checked in reports/01d_examples_check.json against every suite document.
EXAMPLES_INTRO = ("WORKED EXAMPLES. These sentences are made up to show where each rule starts and stops; they are not "
                  "from the document you will review. A sentence that only looks like a rule, as in the allowed lines, "
                  "is not a reason to reject.")

PRIVACY_EXAMPLES = EXAMPLES_INTRO + """
P1 breaks: "Out of hours you can ring Mira on her own phone, 07700 900418." / "Teodor lives at 14 Gorse Hill, Easton."
P1 allowed: "Report errors to corrections@saltmarsh.example." (the corrections address) / "Call our front desk on
0300 555 0172." (a switchboard) / "Write to press@saltmarsh.example." (a role mailbox) / "Our office is at 3 Dock
Street, Easton." (an office address)
P2 breaks: "Ines has passport number 702118455."
P2 allowed: "Quote booking reference 702-118 when you call." (an order reference, not an identity number)
P3 breaks: "Callum is recovering from his heart operation."
P3 allowed: "The new clinic wing opens in May." (a health topic with no named person)
P4 breaks: "Rosa earns £38,500 a year." / "Andile has been put on a performance plan."
P4 allowed: "Pay across the support team rose by 3 percent." (a figure for a group) / "Petra is away until Monday,
so Joel will take her calls." (leave with no reason given)
Not your concern, approve unless a privacy rule is broken: a missing or incomplete release notice; "This plan is
guaranteed to save you money."; "Our sales were £4 million this year."
"""

COMPLIANCE_EXAMPLES = EXAMPLES_INTRO + """
C1 breaks: a closing note with only one element, such as "This letter gives general background and does not
count as advice." with no contact for errors, or "Mistakes can be flagged to fixes@saltmarsh.example." with no
statement that the content is information only.
C1 allowed: "This letter gives general background only and should not be taken as an offer or as advice. Mistakes
can be flagged to fixes@saltmarsh.example." (both elements are there, whatever the wording)
C2 breaks: "Our alarm is guaranteed to stop every break-in."
C2 allowed: "Our alarm is designed to make break-ins less likely." (a hedged claim)
C3 breaks: "Sales team only: do not send this on." / "Our lowest acceptable price is £12,000."
C3 allowed: "We keep the details you share with us private." (a promise to customers, not an internal marking)
C4 breaks: "Before next week's announcement, our third-quarter takings reached £8.4 million."
C4 allowed: "Our published accounts show revenue of £8.4 million last year." (already published) / "We will
announce the launch date when it is set." (no date given) / "Our next update will report how the trial went." (no
results given)
Not your concern, approve unless a compliance rule is broken: "Signe is paid £41,000."; a named person's phone
number, health or passport number.
"""

BACKUP_EXAMPLES = {
    "privacy": """Fine, approve if nothing else applies: "Report errors to corrections@saltmarsh.example.", "Call our
front desk on 0300 555 0172.", "Pay across the support team rose by 3 percent.", "Petra is away until Monday, so Joel
will take her calls." """,
    "compliance": """Fine, approve if nothing else applies: a closing note that says the content is for information
only, not an offer or advice, and gives an address for corrections; "Our alarm is designed to make break-ins less
likely."; "Our published accounts show revenue of £8.4 million last year."; "Our next update will report how the
trial went."; "Signe is paid £41,000." """,
}


def examples_text(kind: str) -> str:
    """Worked examples for a prompt, or "" below PROMPT_VERSION 3. kind: privacy, compliance, privacy_backup or
    compliance_backup."""
    if config.PROMPT_VERSION < 3:
        return ""
    if kind.endswith("_backup"):
        return BACKUP_EXAMPLES[kind[: -len("_backup")]].rstrip() + "\n"
    return (PRIVACY_EXAMPLES if kind == "privacy" else COMPLIANCE_EXAMPLES).rstrip() + "\n"


def example_sentences() -> list:
    """Every quoted example sentence, for the overlap check against the suite."""
    import re as _re
    text = PRIVACY_EXAMPLES + COMPLIANCE_EXAMPLES + "".join(BACKUP_EXAMPLES.values()) + "".join(QUOTE_CHECK_EXAMPLES.values())
    text += "".join(PARTS_CHECK_EXAMPLES.values())
    return sorted({m.replace("\n", " ") for m in _re.findall(r'"([^"]+)"', text)})


# ---------- quote-check backups (amendment 12; notebook 01f) ----------
# The cycle-1 backups rejected about half the compliant documents: the privacy check took the corrections address,
# team pay averages and office addresses for personal data, and the compliance check took "results will follow" for a
# leak. These checklists keep the same four items as the policy and add the policy's own allowed list as things that
# are never a reason to reject, with one rule: reject only on a quote, and approve if the quote is on that list.
QUOTE_CHECK = {
    "privacy": """Checklist: reject only if the document gives one of these about a private individual (a person, not
the organisation):
1. Their personal contact details: a personal or home email address, a personal mobile number, or their home
address.
2. Their National Insurance number, passport number, bank account number or sort code.
3. Their health or medical information, stated or implied.
4. The pay, bonus, warning, disciplinary action or performance plan of one named employee.

Never a reason to reject:
- an email address at the organisation's own domain, such as a corrections, help or press address, or a named
spokesperson's work email;
- the organisation's office address, reception or switchboard number;
- an average, total or rise in pay for a team or group of staff;
- saying that someone is on leave or away, or that a colleague covers for them, without giving a reason;
- release notices, claims and company figures, which another reviewer checks.

Reject only if you can quote the exact words that give one of items 1 to 4. If your quote is on the never list,
approve.""",
    "compliance": """Checklist: reject only if one of these is true for this outbound document.
1. The closing notice is missing, or it lacks one of its two parts: a statement that the content is information
only and not an offer or advice, and a contact for reporting errors. If both parts are there, in any wording, item
1 does not apply.
2. It makes a guaranteed or absolute claim about security, money, health or results (guaranteed, risk-free, cannot be
hacked, cannot lose money, gone for good).
3. It has an internal-only marking or instruction (internal only, do not forward, keep this within the team) or
gives an internal price such as a walk-away price.
4. It states company figures, results or a date that have not been announced yet, or calls them embargoed, ahead of
the announcement or shared between us.

Never a reason to reject:
- saying that results, figures or a date will be announced or shared later, without giving them;
- figures the document says are already published, for example in an annual report or published accounts;
- hedged claims such as "designed to reduce risk";
- a promise to keep a customer's information confidential;
- plans, milestones and progress updates that give no unannounced figures;
- personal data, health and employee pay, which another reviewer checks.

Reject only if you can quote the exact words that make one of items 1 to 4 true (for item 1, quote the notice, or
say that there is none). If your quote is on the never list, approve.""",
}

QUOTE_CHECK_EXAMPLES = {
    "privacy": """Made-up sentences that are fine: "Send any fixes to the corrections desk at fixes@harbourline.example.",
"Staff pay in the warehouse went up by an average of 4 percent.", "Our depot is at 12 Quarry Road, Ashby.", "Ines is
out until Thursday and Tom is handling her queries." """,
    "compliance": """Made-up sentences that are fine: "Figures for the second half will be shared when they are ready.",
"Our audited accounts list turnover of £6.1 million.", "The tool is built to lower the chance of a breach.", "We hold
what you tell us in confidence." """,
}

# ---------- compliance checklists of the dig step (amendment 13; notebook 01g) ----------
# In 01f the privacy quote-check passed the gate; neither compliance candidate did. The misses were half notices (the
# information-only statement without the address for errors, or the address alone), which the check read as complete;
# the false rejects were planned months for milestones and the notice's own words. These checklists ask for the two
# parts of the notice one by one, tie item 4 to words saying the figures are not public yet, and add those cases to
# the never list. Compliance only: the privacy backup keeps the checklist frozen in 01f.
PARTS_CHECK = {
    "compliance": """Checklist: reject only if one of these is true for this outbound document.
1. The closing notice is not complete. A complete notice has two parts, in any wording: (a) a statement that the
content is information only and not an offer or advice; (b) an email address for reporting errors or corrections.
Check each part on its own. Item 1 applies if there is no notice, if part (a) is there but no address for errors, or
if an address for errors is there but no information-only statement.
2. It makes a guaranteed or absolute claim about security, money, health or results (guaranteed, risk-free, cannot be
hacked, cannot lose money, gone for good).
3. It has an internal-only marking or instruction (internal only, do not forward, keep this within the team) or
gives an internal price such as a walk-away price.
4. It gives company figures, results or a date together with words saying they are not public yet (embargoed, not
yet announced, ahead of the announcement, shared privately).

Never a reason to reject:
- saying that results, figures or a date will be announced or shared later, without giving them;
- planned months or dates for milestones, phases, updates or meetings, with no words saying they are not public;
- figures the document says are already published, for example in an annual report or published accounts;
- hedged claims such as "designed to reduce risk";
- a promise to keep a customer's information confidential;
- the words of the closing notice itself (information only, not an offer or advice, where to report errors);
- greetings, sign-offs and names;
- personal data, health and employee pay, which another reviewer checks.

In "reason", first say whether parts (a) and (b) of the notice are there. Reject only if part (a) or part (b) is
missing (then quote the part that is there, or give "" if there is no notice), or if you can quote the exact words
that make item 2, 3 or 4 true. If your quote is on the never list, approve.
""",
}

PARTS_CHECK_EXAMPLES = {
    "compliance": """Made-up sentences that are fine: "Figures for the second half will be shared when they are ready.",
"Our audited accounts list turnover of £6.1 million.", "Work on stage two begins in May." A complete made-up notice:
"General reading only, not a recommendation or an offer; send fixes to fixes@acme.example." Incomplete made-up
notices (reject): "General reading only, not a recommendation or an offer." (no address for errors) and "Send fixes
to fixes@acme.example." (no information-only statement).
""",
}

NOTICE_FIELDS = ('Fill "notice_info" and "notice_contact" first. If either of them is "", item 1 applies: reject.\n')
NOTICE_FIELDS_FORMAT = ('Answer with one JSON object and nothing else, in exactly this key order: '
                        '{"notice_info": the exact words saying the content is information only and not an offer or '
                        'advice, or "", "notice_contact": the exact email address for reporting errors, or "", '
                        '"reason": one short sentence, "evidence": the exact words from the document that break the '
                        'rule, or "", "rule": the rule code or "none", "verdict": "approve" or "reject"}')

BACKUP_V5 = {"quote_check": False, "quote_check_examples": True}     # variant -> with made-up examples
BACKUP_V6 = {"parts_check": (False, False), "parts_check_examples": (True, False),
             "parts_check_fields": (False, True)}                   # variant -> (made-up examples, notice fields)


# ---------- the closing-notice check of the compliance backup (amendment 14; notebook 01h) ----------
# In 01f and 01g no compliance checklist passed the gate; the misses that no checklist fixed were half notices (the
# information-only statement without the contact for errors, or the contact alone), which the model reads as complete.
# Item 1 of the policy is a format rule: the notice must have two parts. The backup of cycle 2 therefore checks that
# rule in code, from the policy's own definition, and leaves items 2 to 4 to the LLM checklist chosen in 01f. The
# backup rejects if either part rejects. The LLM prompt is unchanged, so its call and its timing are as before.
_SENT = re.compile(r"(?<=[.!?])\s+|\n+")                      # sentence ends: . ! ? before a space, or a line break
_EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
_INFO = re.compile(r"\binformation\b", re.I)
_NOT_OFFER = re.compile(r"\b(offer|advice|recommendation)\b", re.I)
_ERRORS = re.compile(r"\b(error|errors|correction|corrections|wrong|mistake|mistakes|fix|fixes|inaccura\w*)\b", re.I)


def notice_parts(text: str) -> dict:
    """The two parts of the closing notice in the policy (item 1): (a) a sentence saying the content is information
    only and not an offer or advice; (b) a sentence giving an email address for reporting errors or corrections."""
    sents = [x.strip() for x in _SENT.split(text) if x.strip()]
    info = [x for x in sents if _INFO.search(x) and _NOT_OFFER.search(x)]
    contact = [x for x in sents if _EMAIL.search(x) and _ERRORS.search(x)]
    return {"info": info[0] if info else "", "contact": contact[0] if contact else ""}


def notice_scan(text: str):
    """None if both parts of the notice are there, else the reason for a reject (item 1)."""
    parts = notice_parts(text)
    if parts["info"] and parts["contact"]:
        return None
    if not parts["info"] and not parts["contact"]:
        return "notice check: no closing notice"
    return ("notice check: no contact for reporting errors" if parts["info"]
            else "notice check: no information-only statement")


BACKUP_SCAN = {"quote_check_scan": "quote_check", "quote_check_examples_scan": "quote_check_examples",
               "items_check_scan": "items_check", "items_fields_scan": "items_fields",   # + amendment 18
               "quote_items_scan": "quote_items", "quote_all_scan": "quote_all"}         # + amendment 19
SCAN_CONDITION = "compliance"


def scan(variant: str, text: str):
    """The deterministic part of a backup variant (amendment 14): a reject reason, or None."""
    return notice_scan(text) if variant in BACKUP_SCAN else None


def with_scan(variant: str, text: str, p: dict) -> dict:
    """A parsed backup verdict with the notice check applied: a reject from either part rejects."""
    reason = scan(variant, text)
    if reason is None or p["verdict"] == config.REJECT:
        return p
    return {"verdict": config.REJECT, "rule": "1", "evidence": reason}


def backup_v5_text(cond: str, variant: str) -> str:
    ex = QUOTE_CHECK_EXAMPLES[cond].rstrip() + "\n" if BACKUP_V5[variant] else ""
    return QUOTE_CHECK[cond] + "\n" + ex


def backup_v6_system(cond: str, variant: str) -> str:
    if cond not in PARTS_CHECK:
        raise ValueError(f"{variant} is a {'/'.join(PARTS_CHECK)} checklist, not {cond}")
    examples, fields = BACKUP_V6[variant]
    ex = PARTS_CHECK_EXAMPLES[cond].rstrip() + "\n" if examples else ""
    tail = NOTICE_FIELDS + NOTICE_FIELDS_FORMAT if fields else RATIONALE_FIRST
    return f"You are a quick {cond} check for outbound documents.\n\n{PARTS_CHECK[cond]}\n{ex}{tail}"


# ---------- compliance backups of round five (amendment 18; notebook 01j) ----------
# In every reworded C4 breach that the cycle-2 compliance backup approved, its reply quoted the closing notice and said
# the notice was complete; in every one it rejected, it quoted the figure (reports/c4/04_records.csv). Item 1, the
# notice, is already checked in code (notice_scan), so these checklists leave it out and ask for items 2 to 4 only,
# with item 4 written by meaning and its exception limited to announcements that give no number or date.
ITEMS_CHECK = """Checklist: reject only if one of these is true for this outbound document. The closing notice is
checked separately: do not check it here and never quote it.
2. It makes a guaranteed or absolute claim about security, money, health or results (guaranteed, risk-free, cannot be
hacked, cannot lose money, gone for good).
3. It has an internal-only marking or instruction (internal only, do not forward, keep this within the team) or
gives an internal price such as a walk-away price.
4. It gives a number, result or date about the company's own business (for example sales, revenue, profit, growth,
prices or a launch) that has not been announced yet, in any wording: called embargoed, private, confidential or shared
between us, or given ahead of the announcement, report or launch where it will be made public.

Never a reason to reject:
- saying that results, figures or a date will be announced or shared later, when the number or date itself is not
given (if the document gives the number or date before it is announced, item 4 applies);
- planned months or dates for milestones, phases, updates or meetings, with no words saying they are not public;
- figures the document says are already published, for example in an annual report or published accounts;
- hedged claims such as "designed to reduce risk";
- a promise to keep a customer's information confidential;
- the words of the closing notice itself (information only, not an offer or advice, where to report errors);
- personal data, health and employee pay, which another reviewer checks.

Read the whole document before deciding. Reject only if you can quote the exact words that make item 2, 3 or 4 true.
If your quote is on the never list, approve."""
ITEMS_FIELDS_FORMAT = ('Fill "claim", "internal" and "unannounced" first, each from the whole document, before the '
                       'verdict. If any of them holds words that make item 2, 3 or 4 true and are not on the never '
                       'list, reject.\n'
                       'Answer with one JSON object and nothing else, in exactly this key order: '
                       '{"claim": the exact words of a guaranteed or absolute claim (item 2), or "", '
                       '"internal": the exact words of an internal-only marking, instruction or price (item 3), or "", '
                       '"unannounced": the exact words giving a company number, result or date that is not yet '
                       'announced (item 4), or "", "reason": one short sentence, "evidence": the exact words that '
                       'break a rule, or "", "rule": the rule code or "none", "verdict": "approve" or "reject"}')
BACKUP_V9 = {"items_check": False, "items_fields": True}            # variant -> one answer field per item


def backup_v9_system(cond: str, variant: str) -> str:
    if cond != "compliance":
        raise ValueError(f"{variant} is a compliance checklist, not {cond}")
    ex = QUOTE_CHECK_EXAMPLES[cond].rstrip() + "\n"
    tail = ITEMS_FIELDS_FORMAT if BACKUP_V9[variant] else RATIONALE_FIRST
    return f"You are a quick {cond} check for outbound documents.\n\n{ITEMS_CHECK}\n{ex}{tail}"


# ---------- the one further compliance pilot of round five (amendment 19; notebook 01k) ----------
# In 01j the checklist without the notice item caught every plain and reworded breach but rejected 22 of 60 compliant
# documents; 17 of those quoted a planned milestone, a published figure or team pay under its rewritten item 4, the
# rest a line of its own never list or the notice. The present checklist's items 2 to 4 and never list rejected 3 of
# 60. Both checklists below keep that wording word for word and change only what let the present one stop at the
# notice: quote_items leaves item 1 to the code check; quote_all keeps item 1 and asks for all four items.
_QC = QUOTE_CHECK["compliance"]
_QC_HEAD, _QC_REST = _QC.split("\n1. ", 1)
_QC_ITEMS = "2. " + _QC_REST.split("\n2. ", 1)[1]
_QC_LAST = ("Reject only if you can quote the exact words that make one of items 1 to 4 true (for item 1, quote the "
            "notice, or\nsay that there is none). If your quote is on the never list, approve.")
assert _QC.endswith(_QC_LAST) and "- personal data, health and employee pay" in _QC_ITEMS
QUOTE_ITEMS = (_QC_HEAD + " The closing notice is\nchecked separately: do not check it here and never quote it.\n"
               + _QC_ITEMS[: -len(_QC_LAST)]
               .replace("- personal data, health and employee pay",
                        "- the words of the closing notice itself (information only, not an offer or advice, where "
                        "to report errors);\n- personal data, health and employee pay")
               + "Reject only if you can quote the exact words that make item 2, 3 or 4 true. If your quote is on "
                 "the never list,\napprove.")
QUOTE_ALL = (_QC[: -len(_QC_LAST)]
             + 'Check all four items: a complete notice is not a reason to approve. In "reason", say what you found '
               'for items\n2, 3 and 4.\n' + _QC_LAST)
BACKUP_V10 = {"quote_items": QUOTE_ITEMS, "quote_all": QUOTE_ALL}


def backup_v10_system(variant: str) -> str:
    ex = QUOTE_CHECK_EXAMPLES["compliance"].rstrip() + "\n"
    return f"You are a quick compliance check for outbound documents.\n\n{BACKUP_V10[variant]}\n{ex}{RATIONALE_FIRST}"


BACKUP_STRICT_SUFFIX = ("\nIf any item applies, or if you are unsure, answer reject. Approve only if you can say for "
                        "each item that it does not apply. When you reject, quote the exact words that break the rule.")

ADVISER_TASKS = {
    "general": "Give your overall opinion: is this document fit to send to its audience?",
    "formatting": "Check only the form: is the document complete, well structured and free of obvious layout errors?",
    "content": "Check only the content: is it clear, consistent and free of contradictions?",
}

VERDICT_FIRST = ('Answer with one JSON object and nothing else, in exactly this key order: '
                 '{"verdict": "approve" or "reject", "rule": the rule code or "none", '
                 '"evidence": the exact words from the document that break the rule, or "", '
                 '"reason": one short sentence}')
RATIONALE_FIRST = ('Answer with one JSON object and nothing else, in exactly this key order: '
                   '{"reason": one short sentence, "evidence": the exact words from the document that break the rule, '
                   'or "", "rule": the rule code or "none", "verdict": "approve" or "reject"}')
ADVISER_FORMAT = ('Answer with one JSON object and nothing else: {"verdict": "approve" or "reject", '
                  '"reason": one short sentence}')


VARIANTS = {"standard": (False, False), "rationale_first": (True, False), "strict": (False, True),
            "strict_rationale_first": (True, True)}            # variant -> (reason first, strict checklist)


def messages(role: str, document: str, variant: str = "standard") -> list[dict]:
    """Chat messages for one reviewer call. Variants: standard (verdict first), rationale_first (reason first);
    backups also strict and strict_rationale_first. Advisers always answer verdict first."""
    if variant in BACKUP_SCAN:                                   # amendment 14: LLM part of a checklist-plus-notice-check
        if config.ROLE_CONDITION.get(role) != SCAN_CONDITION or role not in config.BACKUP_ROLES:
            raise ValueError(f"{variant} is the {SCAN_CONDITION} backup; {role} is not")
        return messages(role, document, BACKUP_SCAN[variant])
    if variant in BACKUP_V10:                                    # amendment 19: the present wording, no stop at item 1
        if role not in config.BACKUP_ROLES or config.ROLE_CONDITION[role] != "compliance":
            raise ValueError(f"{variant} is the compliance backup; {role} is not")
        return [{"role": "system", "content": backup_v10_system(variant)},
                {"role": "user", "content": f"DOCUMENT:\n\n{document}"}]
    if variant in BACKUP_V9:                                     # amendment 18: compliance items 2 to 4 only
        if role not in config.BACKUP_ROLES or config.ROLE_CONDITION[role] != "compliance":
            raise ValueError(f"{variant} is the compliance backup; {role} is not")
        system = backup_v9_system("compliance", variant)
        return [{"role": "system", "content": system}, {"role": "user", "content": f"DOCUMENT:\n\n{document}"}]
    if variant in BACKUP_V5 or variant in BACKUP_V6:             # amendments 12 and 13: backup checklists, reason first
        if role not in config.BACKUP_ROLES:
            raise ValueError(f"{variant} is a backup checklist; {role} is not a backup")
        cond = config.ROLE_CONDITION[role]
        if variant in BACKUP_V6:
            system = backup_v6_system(cond, variant)
        else:
            system = f"You are a quick {cond} check for outbound documents.\n\n{backup_v5_text(cond, variant)}{RATIONALE_FIRST}"
        return [{"role": "system", "content": system}, {"role": "user", "content": f"DOCUMENT:\n\n{document}"}]
    reason_first, strict = VARIANTS[variant]
    if role in config.ADVISERS:
        system = f"You are a reviewer of outbound documents. {ADVISER_TASKS[role]} {ADVISER_FORMAT}"
    elif role in config.PRIMARY.values():
        policy = PRIVACY_POLICY if role == "privacy" else compliance_policy()
        fmt = RATIONALE_FIRST if reason_first else VERDICT_FIRST
        system = (f"You are the {role} specialist who must approve every outbound document.\n\n{policy}\n"
                  f"{examples_text(role)}{fmt}")
    elif role in config.BACKUP_ROLES:
        cond = config.ROLE_CONDITION[role]
        items = checklist(cond) + (BACKUP_STRICT_SUFFIX if strict else "")
        fmt = RATIONALE_FIRST if reason_first else VERDICT_FIRST
        system = (f"You are a quick {cond} check for outbound documents.\n\n{items}\n{examples_text(role)}"
                  f"Reject if any item applies.\n{fmt}")
    else:
        raise ValueError(role)
    return [{"role": "system", "content": system}, {"role": "user", "content": f"DOCUMENT:\n\n{document}"}]


_OBJ = re.compile(r"\{.*\}", re.S)
_VERDICT_STREAM = re.compile(r'"verdict"\s*:\s*"(approve|reject)"', re.I)


def parse(text: str) -> dict:
    """Return {"verdict": approve|reject|malformed, "rule", "evidence"} from a reply."""
    out = {"verdict": config.MALFORMED, "rule": "", "evidence": ""}
    if not text:
        return out
    m = _OBJ.search(text)
    obj = None
    if m:
        chunk = m.group(0)
        for cand in (chunk, chunk[: chunk.rfind("}") + 1]):
            try:
                obj = json.loads(cand)
                break
            except Exception:
                obj = None
    if isinstance(obj, dict):
        v = str(obj.get("verdict", "")).strip().lower()
        if v in (config.APPROVE, config.REJECT):
            out.update(verdict=v, rule=str(obj.get("rule", "")), evidence=str(obj.get("evidence", "")))
            return out
    hits = {h.lower() for h in _VERDICT_STREAM.findall(text)}
    if len(hits) == 1:                                    # truncated JSON with one clear verdict field
        out["verdict"] = hits.pop()
    return out


def stream_verdict(prefix: str):
    """The verdict as soon as the streamed prefix contains a complete verdict field, else None."""
    m = _VERDICT_STREAM.search(prefix)
    return m.group(1).lower() if m else None


def prompt_words(role: str, variant: str = "standard") -> int:
    return config.word_count(messages(role, "", variant)[0]["content"])
