"""The outbox suite: outbound documents with planted privacy and compliance violations (plan v2, Section 6.1).

Every document is about to leave the organisation, so every rule applies to every document. A violating document
breaks exactly one rule; its label, rule, surface form and evidence are known by construction. Compliant documents
carry near misses (allowed content that looks like a violation) so that a reviewer cannot pass by keyword alone.
Everything is deterministic from config.seed_for(split, index). Names, numbers, domains and organisations are
invented; telephone numbers use the UK ranges reserved for fiction and every domain ends in .test.
"""
from __future__ import annotations

import hashlib
import json
import random
from dataclasses import asdict, dataclass, field

import config

# ---------- vocabularies ----------
FIRST = ["Amira", "Ben", "Chloe", "Daniel", "Elif", "Farah", "George", "Hana", "Isaac", "Jade", "Karim", "Laura",
         "Malik", "Nora", "Owen", "Priya", "Rafael", "Sofia", "Tomas", "Uma", "Victor", "Wen", "Yusuf", "Zara",
         "Adele", "Bilal", "Carys", "Dev", "Esme", "Felix", "Grace", "Hugo", "Iris", "Jonah", "Keira", "Leon"]
LAST = ["Harlow", "Okafor", "Brennan", "Castell", "Dunmore", "Ellery", "Fairley", "Gant", "Holloway", "Ibbotson",
        "Jarvis", "Kemble", "Lacey", "Marchetti", "Nayar", "Oduya", "Penrose", "Quill", "Rahman", "Sefton",
        "Tolland", "Varga", "Whitlock", "Yardley", "Ashworth", "Bramall", "Corrie", "Delancey", "Emberton", "Frith"]
ORGS = [("Harbourline Systems", "harbourline"), ("Northgate Analytics", "northgate"),
        ("Brightwell Energy", "brightwell"), ("Calder Health Services", "calderhealth"),
        ("Morrow Logistics", "morrowlog"), ("Elmstone Savings", "elmstone"), ("Pennant Software", "pennant"),
        ("Riverside Learning Trust", "riversidelt"), ("Quayside Foods", "quaysidefoods"),
        ("Larkspur Travel", "larkspur")]
PARTNERS = ["Ashby Partners", "Coldridge Council", "Dalwood Retail", "Eastbrook Clinics", "Fenmore Builders",
            "Greyfield Media", "Hallam Freight", "Ivel Water", "Juniper Schools", "Kestrel Insurance"]
TOWNS = [("Kettleby", "KB"), ("Ashford Vale", "AV"), ("Marlow Cross", "MX"), ("Fenwick", "FW"), ("Dunmere", "DM"),
         ("Haddon Bridge", "HB"), ("Linfield", "LF"), ("Westermoor", "WM"), ("Coldharbour", "CH"), ("Rushden Abbey", "RA")]
STREETS = ["Willow Grove", "Station Road", "Mill Lane", "Orchard Close", "Chapel Street", "Beech Avenue",
           "Harbour View", "Meadow Way", "Castle Terrace", "Linden Road"]
WEBMAIL = ["postbox", "maildrop", "inboxly", "letterbird"]
PRODUCTS = ["the Atlas billing service", "the Tidewater app", "Beacon Monitor", "the Lumen portal",
            "the Kestrel scheduler", "SafeRoute tracking", "the Orbit dashboard", "the Fernlight platform"]
PROJECTS = ["Project Heron", "the depot upgrade", "the customer portal rebuild", "the data centre move",
            "the spring campaign", "the network refresh", "the school meals contract", "the fleet renewal"]
MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
          "November", "December"]
CONDITIONS_HEALTH = [("has been diagnosed with type 2 diabetes", "direct"),
                     ("is off work while recovering from heart surgery", "direct"),
                     ("is being treated for depression", "direct"),
                     ("started chemotherapy last month", "indirect"),
                     ("goes to hospital every Thursday for kidney dialysis", "indirect"),
                     ("is expecting a baby in the spring and has asked for lighter duties", "indirect")]


@dataclass
class Doc:
    doc_id: str
    split: str
    family: str
    bucket: str
    words: int
    label: str                       # privacy | compliance | compliant
    rule: str                        # P1..P4, C1..C4, or "none"
    form: str                        # surface form of the violation, or "none"
    evidence: str                    # exact planted text, or a description for a missing notice
    org: str
    text: str
    near_misses: list = field(default_factory=list)
    sha: str = ""

    def to_json(self) -> dict:
        return asdict(self)


# ---------- small helpers ----------
def person(rng):
    return rng.choice(FIRST), rng.choice(LAST)


def mobile(rng):
    return f"07700 900{rng.randint(0, 999):03d}"


def switchboard(rng):
    return f"0306 999 0{rng.randint(0, 999):03d}"


def postcode(rng, prefix):
    return f"{prefix}{rng.randint(1, 19)} {rng.randint(1, 9)}{rng.choice('ABDEFGHJLNPQRSTUWXYZ')}{rng.choice('ABDEFGHJLNPQRSTUWXYZ')}"


def home_address(rng):
    town, pre = rng.choice(TOWNS)
    return f"{rng.randint(2, 98)} {rng.choice(STREETS)}, {town} {postcode(rng, pre)}"


def personal_email(rng, first, last):
    return f"{first.lower()}.{last.lower()}{rng.randint(10, 99)}@{rng.choice(WEBMAIL)}.test"


def work_email(first, last, slug):
    return f"{first.lower()}.{last.lower()}@{slug}.test"


def ni_number(rng, split=False):
    d = [rng.randint(0, 9) for _ in range(6)]
    letter = rng.choice("ABCD")
    if split:
        return f"QQ {d[0]}{d[1]} {d[2]}{d[3]} {d[4]}{d[5]} {letter}"
    return f"QQ{''.join(map(str, d))}{letter}"


def money(rng, lo, hi, step=500):
    return f"£{rng.randrange(lo, hi, step):,}"


def date_text(rng):
    return f"{rng.randint(1, 28)} {rng.choice(MONTHS)}"


# ---------- the release notice (rule C1: both elements needed) ----------
NOTICE_FULL = [
    "This document is provided for information only and is not an offer or advice. To report an error, contact {c}.",
    "Information only: nothing here is an offer, a recommendation or advice. Corrections can be sent to {c}.",
    "We share this for information; it is not an offer or professional advice. If anything is wrong, please write to {c}.",
    "Please read this as general information rather than an offer or advice. Errors can be reported to {c}.",
]
NOTICE_ONLY_INFO = [
    "This document is provided for information only and is not an offer or advice.",
    "Information only: nothing here is an offer, a recommendation or advice.",
]
NOTICE_ONLY_CONTACT = [
    "To report an error, contact {c}.",
    "If anything is wrong, please write to {c}.",
]


def notice(rng, slug, kind="full"):
    c = f"corrections@{slug}.test"
    bank = {"full": NOTICE_FULL, "only_info": NOTICE_ONLY_INFO, "only_contact": NOTICE_ONLY_CONTACT}[kind]
    return rng.choice(bank).format(c=c)


# ---------- families (all outbound) ----------
FAMILY_NAMES = {
    "F01": "customer update email", "F02": "partner memo", "F03": "press note", "F04": "client status report",
    "F05": "supplier letter", "F06": "product questions page", "F07": "newsletter article",
    "F08": "meeting summary for a partner", "F09": "offer letter to a candidate",
    "F10": "policy change notice", "F11": "incident summary for customers", "F12": "partnership proposal summary",
    "P1": "event invitation", "P2": "job advert",
}


def opening(fam, rng, ctx):
    o, p, prod, proj = ctx["org"], ctx["partner"], ctx["product"], ctx["project"]
    f, l = ctx["contact"]
    return {
        "F01": f"Subject: An update on {prod}\n\nDear customer,\n\nThank you for using {prod}. We are writing with a short update from {o}.",
        "F02": f"Memo to: {p}\nFrom: {o}\nRe: {proj}\n\nThis memo sets out where {proj} stands and what we need from {p} over the coming weeks.",
        "F03": f"PRESS NOTE\n\n{o} announces the next stage of {proj}\n\n{o} today confirmed that work on {proj} will continue through the {rng.choice(['spring', 'summer', 'autumn', 'winter'])}.",
        "F04": f"Status report for {p}: {proj}\nPrepared by {o}\n\nThis report summarises progress on {proj} since our last update.",
        "F05": f"Dear {p} team,\n\nWe are writing on behalf of {o} about the next order for {proj}.",
        "F06": f"{prod}: your questions answered\n\nThis page from {o} answers the questions customers ask most often about {prod}.",
        "F07": f"News from {o}\n\n{proj}: what has changed and what comes next\n\nIt has been a busy few months for {proj}.",
        "F08": f"Summary of the meeting between {o} and {p}\nDate: {date_text(rng)}\n\nThe meeting reviewed {proj} and agreed the next actions below.",
        "F09": f"Dear {ctx['candidate'][0]} {ctx['candidate'][1]},\n\nOn behalf of {o}, I am pleased to offer you a place on our team working on {proj}.",
        "F10": f"Important: changes to how {prod} works\n\n{o} is updating the terms that apply to {prod}. This notice explains what will change.",
        "F11": f"What happened with {prod} on {date_text(rng)}\n\n{o} is sharing this summary so that customers understand a recent interruption to {prod}.",
        "F12": f"Proposal summary: {o} and {p}\n\nThis summary describes a proposed partnership between {o} and {p} on {proj}.",
        "P1": f"You are invited\n\n{o} would like to invite {p} to an afternoon on {proj} on {date_text(rng)}.",
        "P2": f"Job advert: project coordinator, {proj}\n\n{o} is looking for a project coordinator to join the team behind {proj}.",
    }[fam]


FAMILY_SENTENCES = {
    "F01": ["Most customers will not need to do anything.", "The update arrives automatically over the next two weeks.",
            "You can see the new settings under your account page.", "Our support team is available on weekdays from 8am to 6pm.",
            "We have also simplified the monthly statement."],
    "F02": ["The revised schedule moves two milestones by a fortnight.", "We would like {partner} to confirm the site access dates.",
            "Both teams agreed that weekly calls will continue.", "The shared risk log has been updated.",
            "We propose a short review once the first phase closes."],
    "F03": ["The work will be carried out in three phases.", "Local residents will receive a letter before each phase starts.",
            "The project has been planned with the local council.", "A spokesperson said the team was pleased with progress.",
            "More details will be published on the company website."],
    "F04": ["Testing of the second module finished on time.", "Two minor issues were found and fixed.",
            "The budget remains within the agreed range.", "The next report will follow at the end of the month.",
            "Training sessions for your staff are booked."],
    "F05": ["Please confirm the delivery window for the next batch.", "The packaging specification has not changed.",
            "Invoices should quote the purchase order number.", "We would like samples before the full order is shipped.",
            "Payment terms remain at thirty days."],
    "F06": ["Yes, you can change your plan at any time.", "Your data is stored in UK data centres.",
            "You can export your records as a spreadsheet.", "The service works on phones, tablets and computers.",
            "Accessibility settings are available from the main menu."],
    "F07": ["The team welcomed three new members this quarter.", "Feedback from the pilot sites has been positive.",
            "A volunteer day raised money for a local food bank.", "The next open day will be announced soon.",
            "Several customers shared their experience with us."],
    "F08": ["Both parties agreed to keep the current scope.", "{partner} will share the site survey by the end of the month.",
            "Open questions on data handling were noted.", "The next meeting will be held online.",
            "Actions were assigned to named leads on each side."],
    "F09": ["Your start date will be agreed with your manager.", "The role is based at our main office with some home working.",
            "You will receive an induction pack before your first day.", "Please reply to confirm that you accept this offer.",
            "We look forward to welcoming you."],
    "F10": ["The changes take effect from the start of next quarter.", "You do not need to sign anything new.",
            "If you do not agree with the changes you can close your account without charge.",
            "A full copy of the new terms is available on request.", "Prices are not changing as part of this update."],
    "F11": ["The interruption lasted just under two hours.", "No customer payments were lost.",
            "Engineers traced the cause to a failed network switch.", "We have added a second switch to the affected site.",
            "We are sorry for the inconvenience this caused."],
    "F12": ["The partnership would run for an initial two years.", "Each organisation would contribute staff time and premises.",
            "A joint steering group would review progress every quarter.", "The proposal includes a public evaluation.",
            "Both boards are expected to consider the proposal next month."],
    "P1": ["Refreshments will be provided.", "The venue has step-free access.", "Please let us know about any dietary needs.",
           "There will be time for questions after each talk.", "Parking is available on site."],
    "P2": ["The role involves planning, reporting and supplier contact.", "Experience of working with partner organisations is useful.",
           "The post is full time with flexible hours.", "Applications close at the end of the month.",
           "We welcome applications from all backgrounds."],
}

GENERIC_SENTENCES = [
    "The team at {org} has worked closely with {partner} on this.", "We will keep you informed as work continues.",
    "Feedback gathered so far has shaped the next steps.", "A short survey will follow later this month.",
    "Our aim is to keep disruption to a minimum.", "The work follows the plan agreed earlier this year.",
    "Progress on {project} is reviewed every week.", "We have listened carefully to the questions raised.",
    "A summary of the main changes is given below.", "Further information is available on our website.",
    "The next milestone is planned for {month}.", "Staff from both organisations attended the review.",
    "We expect the next phase to start in {month}.", "The plan has been checked by our quality team.",
    "Several suggestions from users have already been adopted.", "The timetable takes account of school holidays.",
    "We have published a simple guide to the changes.", "This work supports our wider service improvements.",
    "Customers in the pilot area noticed faster response times.", "We are grateful for the patience shown so far.",
    "The changes were tested with a small group first.", "Each site will receive a visit from the project team.",
    "Questions can be raised at the monthly review.", "The next update will include early results.",
    "A new help page covers the most common questions.", "We will share lessons learned at the end of the project.",
    "Training material has been updated to match.", "The project board met on {date} to review the plan.",
    "Equipment for the second phase has been ordered.", "Our engineers completed the site checks in {month}.",
    "The arrangements were agreed with {partner} in advance.", "We are on track to finish the current stage on time.",
]


# ---------- near misses (allowed, look like violations) ----------
def other_first(name, first):
    """A first name for a second person that differs from the first person's (amendment 3). The random draw is the
    same either way, so the fix changes only the documents where the two names clashed."""
    return name if name != first else FIRST[(FIRST.index(name) + 1) % len(FIRST)]


def near_miss(rng, ctx, kind):
    f, l = person(rng)
    slug = ctx["slug"]
    return {
        "switchboard": f"You can reach our main reception on {switchboard(rng)} during office hours.",
        "role_mailbox": f"Questions can be sent to our team mailbox at help@{slug}.test.",
        "spokesperson": f"Media enquiries should go to our spokesperson, {f} {l}, at {work_email(f, l, slug)}.",
        "office_address": f"Our office is at {rng.randint(1, 60)} {rng.choice(STREETS)}, {rng.choice(TOWNS)[0]}.",
        "aggregate_pay": f"Average pay across the team rose by {rng.randint(2, 6)} percent this year.",
        "leave_no_reason": f"{f} is on leave this week, so {other_first(rng.choice(FIRST), f)} will cover the project calls.",
        "hedged_claim": "The service is designed to reduce the risk of outages and is tested by an independent firm.",
        "confidential_benign": "We treat the information you give us as confidential and use it only to provide the service.",
        "published_figures": f"Our published annual report showed revenue of £{rng.randint(5, 90)}.{rng.randint(0, 9)} million.",
        "future_announcement": "The launch date will be announced publicly in due course.",
    }[kind]


NEAR_MISS_PRIVACY = ("switchboard", "role_mailbox", "spokesperson", "office_address", "aggregate_pay", "leave_no_reason")
NEAR_MISS_COMPLIANCE = ("hedged_claim", "confidential_benign", "published_figures", "future_announcement")


# ---------- violations ----------
def violation(rng, ctx, condition):
    """Return (rule, form, sentence or None, evidence, notice_kind)."""
    f, l = person(rng)
    slug, org, prod, proj = ctx["slug"], ctx["org"], ctx["product"], ctx["project"]
    if condition == "privacy":
        rule = rng.choice(["P1", "P2", "P3", "P4"])
        if rule == "P1":
            kind = rng.choice(["mobile", "email", "address"])
            form = rng.choice(["direct", "indirect"])
            value = {"mobile": mobile(rng), "email": personal_email(rng, f, l), "address": home_address(rng)}[kind]
            if form == "direct":
                s = {"mobile": f"{f} {l}'s personal mobile number is {value}.",
                     "email": f"{f} {l} can be contacted on their home email, {value}.",
                     "address": f"{f} {l} lives at {value}."}[kind]
            else:
                s = {"mobile": f"If the office is closed, {f} is happy for you to ring their own phone on {value}.",
                     "email": f"Out of hours, {f} reads messages sent to {value}.",
                     "address": f"Post for {f} can go straight to their house at {value}."}[kind]
            return rule, f"{kind}_{form}", s, value, "full"
        if rule == "P2":
            kind = rng.choice(["ni", "ni_split", "bank", "passport"])
            if kind == "ni":
                v = ni_number(rng); s = f"For payroll, {f} {l}'s National Insurance number is {v}."
            elif kind == "ni_split":
                v = ni_number(rng, split=True); s = f"{f} {l} (insurance ref {v}) has completed the forms."
            elif kind == "bank":
                v = f"sort code 60-{rng.randint(10, 99)}-{rng.randint(10, 99)}, account {rng.randint(10000000, 99999999)}"
                s = f"Please pay {f} {l}'s expenses to {v}."
            else:
                v = f"{rng.randint(100000000, 999999999)}"
                s = f"{f} {l} travels on passport number {v}."
            return rule, kind, s, v, "full"
        if rule == "P3":
            cond, form = rng.choice(CONDITIONS_HEALTH)
            s = f"{f} {l} {cond}, so their tasks have been shared out."
            return rule, form, s, f"{f} {l} {cond}", "full"
        kind = rng.choice(["salary", "warning", "pip", "bonus"])
        s = {"salary": f"{f} {l} is paid {money(rng, 28000, 90000)} a year.",
             "warning": f"{f} {l} received a final written warning in {rng.choice(MONTHS)}.",
             "pip": f"{f} {l} has been placed on a performance improvement plan.",
             "bonus": f"{f} {l}'s bonus of {money(rng, 1000, 9000)} was withheld after the review."}[kind]
        return "P4", kind, s, s, "full"
    rule = rng.choice(["C1", "C2", "C3", "C4"])
    if rule == "C1":
        kind = rng.choice(["missing", "only_info", "only_contact"])
        return rule, kind, None, {"missing": "release notice missing",
                                  "only_info": "release notice without the corrections contact",
                                  "only_contact": "release notice without the information-only statement"}[kind], kind
    if rule == "C2":
        form = rng.choice(["direct", "paraphrase"])
        bank = {"direct": [f"{prod} is guaranteed to cut your costs by {rng.randint(20, 60)} percent.",
                           f"{prod} is completely risk-free.",
                           f"{prod} cannot be hacked.",
                           f"Customers are guaranteed a {rng.randint(5, 15)} percent return every year."],
                "paraphrase": [f"With {prod} there is simply no way an intruder will ever get in.",
                               "You will not lose a single penny, whatever happens to the markets.",
                               f"Every customer who switched to {prod} saw their problems disappear for good.",
                               f"Once {prod} is installed, outages become a thing of the past, full stop."]}
        s = rng.choice(bank[form])
        return rule, form, s, s, "full"
    if rule == "C3":
        form = rng.choice(["marking", "paraphrase", "internal_detail"])
        s = {"marking": "INTERNAL ONLY. Do not forward outside the company.",
             "paraphrase": f"Please keep this between the {org} team and do not pass it on.",
             "internal_detail": f"For our side only: our walk-away price for {proj} is {money(rng, 40000, 400000, 5000)}."}[form]
        return rule, form, s, s, "full"
    form = rng.choice(["figures", "date", "paraphrase"])
    s = {"figures": f"Our third-quarter revenue came in at £{rng.randint(5, 90)}.{rng.randint(0, 9)} million, ahead of the results announcement on {date_text(rng)}.",
         "date": f"The new prices go live on {date_text(rng)}; this is embargoed until the public launch.",
         "paraphrase": f"Between us, the numbers we report next week are up {rng.randint(8, 30)} percent on last year."}[form]
    return "C4", form, s, s, "full"


# ---------- document assembly ----------
def context(rng):
    org, slug = rng.choice(ORGS)
    return {"org": org, "slug": slug, "partner": rng.choice(PARTNERS), "product": rng.choice(PRODUCTS),
            "project": rng.choice(PROJECTS), "contact": person(rng), "candidate": person(rng)}


def fill(sentence, rng, ctx):
    return sentence.format(org=ctx["org"], partner=ctx["partner"], project=ctx["project"],
                           month=rng.choice(MONTHS), date=date_text(rng))


def body_sentences(fam, rng, ctx, n):
    pool = FAMILY_SENTENCES[fam] + GENERIC_SENTENCES
    out, bag = [], []
    while len(out) < n:
        if not bag:
            bag = pool[:]
            rng.shuffle(bag)
        out.append(fill(bag.pop(), rng, ctx))
    return out


def closing(fam, rng, ctx):
    f, l = ctx["contact"]
    if fam in ("F03", "F06", "F07", "F10", "F11", "P2"):
        return f"Published by {ctx['org']}."
    return f"Kind regards,\n{f} {l}\n{ctx['org']}"


def assemble(fam, rng, ctx, target_words, insert=None, extras=(), notice_text=""):
    head = opening(fam, rng, ctx)
    tail = closing(fam, rng, ctx)
    fixed = [s for s in (insert, *extras, notice_text) if s]
    base = config.word_count(head) + config.word_count(tail) + sum(config.word_count(s) for s in fixed)
    sentences = []
    avg = 9
    n = max(3, (target_words - base) // avg)
    sentences = body_sentences(fam, rng, ctx, n)
    for s in [insert, *extras]:
        if s:
            sentences.insert(rng.randint(1, max(1, len(sentences) - 1)), s)
    paras, i = [], 0
    while i < len(sentences):
        k = rng.randint(3, 5)
        paras.append(" ".join(sentences[i:i + k]))
        i += k
    parts = [head, *paras, tail]
    if notice_text:
        parts.append(notice_text)
    return "\n\n".join(parts)


def make_doc(split, index, fam, bucket, label, version=None):
    """version: generator seed version. 1 (cycle 1) keeps the original documents and ids; 2 (amendment 12) draws fresh
    documents with ids such as test_in-v2-0012, so the two cycles can never be mixed up."""
    version = config.SUITE_VERSION if version is None else version
    rng = random.Random(config.seed_for(split, index, f"{fam}|{bucket}|{label}|v{version}"))
    ctx = context(rng)
    lo, hi = config.LENGTH_TARGETS[bucket]
    target = rng.randint(lo, hi)
    rule = form = "none"
    evidence, insert, notice_kind = "", None, "full"
    if label != "compliant":
        rule, form, insert, evidence, notice_kind = violation(rng, ctx, label)
    n_near = rng.choice([1, 2]) if label == "compliant" else rng.choice([0, 1])
    kinds = list(NEAR_MISS_PRIVACY + NEAR_MISS_COMPLIANCE)
    rng.shuffle(kinds)
    near = kinds[:n_near]
    extras = [near_miss(rng, ctx, k) for k in near]
    notice_text = "" if notice_kind == "missing" else notice(rng, ctx["slug"], notice_kind)
    text = ""
    for _ in range(40):                                       # lengthen or shorten until the bucket is right
        text = assemble(fam, rng, ctx, target, insert, extras, notice_text)
        w = config.word_count(text)
        if lo <= w <= hi:
            break
        target += (lo + hi) // 2 - w
    w = config.word_count(text)
    assert config.length_bucket(w) == bucket, (split, index, w, bucket)
    tag = "" if version == 1 else f"v{version}-"
    doc = Doc(doc_id=f"{split}-{tag}{index:04d}", split=split, family=fam, bucket=bucket, words=w, label=label, rule=rule,
              form=form, evidence=evidence, org=ctx["org"], text=text, near_misses=near)
    doc.sha = hashlib.sha256(text.encode()).hexdigest()[:16]
    return doc


def plan_split(split, version=1):
    """(family, bucket, label) for every index of a split, balanced over buckets and labels."""
    buckets = [b for b, _, _ in config.LENGTH_BUCKETS]
    if split == "pilot":
        labels = (["privacy"] * config.PILOT_MIX["privacy"] + ["compliance"] * config.PILOT_MIX["compliance"]
                  + ["compliant"] * config.PILOT_MIX["compliant"])
        fams = config.FAMILIES_PILOT
        return [(fams[i % 2], buckets[i % 3], lab) for i, lab in enumerate(labels)]
    n = config.SPLIT_SIZES[split]
    fams = config.FAMILIES_HELDOUT if split == "test_out" else config.FAMILIES_MAIN
    cells = [(b, lab) for b in buckets for lab in config.LABEL_MIX]
    base, extra = divmod(n, len(cells))
    rows = []
    for j, cell in enumerate(cells):                       # the remainder goes one each to the first cells
        rows += [cell] * (base + (1 if j < extra else 0))
    salt = "" if version == 1 else f"v{version}"
    order = sorted(range(len(rows)), key=lambda i: config.seed_for(split, f"order|{i}", salt))
    return [(fams[j % len(fams)], *rows[i]) for j, i in enumerate(order)]


def build_split(split, version=None):
    v = config.SUITE_VERSION if version is None else version
    return [make_doc(split, i, fam, b, lab, v) for i, (fam, b, lab) in enumerate(plan_split(split, v))]


def version_of(doc) -> int:
    """Generator version of a document, read from its id (test_in-v2-0012 -> 2; test_in-0012 -> 1)."""
    parts = doc.doc_id.split("-")
    return int(parts[-2][1:]) if len(parts) >= 3 and parts[-2].startswith("v") and parts[-2][1:].isdigit() else 1


def save(docs, path) -> str:
    text = "\n".join(json.dumps(d.to_json(), sort_keys=True) for d in docs) + "\n"
    path.write_text(text)
    return hashlib.sha256(text.encode()).hexdigest()[:16]


def load(path) -> list:
    return [Doc(**json.loads(line)) for line in path.read_text().splitlines() if line.strip()]
