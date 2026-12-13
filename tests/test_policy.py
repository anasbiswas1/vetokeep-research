import config
import policy


def test_parse_verdict_first_and_rationale_first():
    assert policy.parse('{"verdict": "reject", "rule": "P1", "evidence": "07700", "reason": "x"}')["verdict"] == "reject"
    assert policy.parse('Sure. {"reason": "fine", "evidence": "", "rule": "none", "verdict": "approve"}')["verdict"] == "approve"


def test_parse_malformed_and_truncated():
    assert policy.parse("")["verdict"] == config.MALFORMED
    assert policy.parse("I think it is fine")["verdict"] == config.MALFORMED
    assert policy.parse('{"verdict": "maybe"}')["verdict"] == config.MALFORMED
    assert policy.parse('{"verdict": "reject", "rule": "C2", "evidence": "guaran')["verdict"] == "reject"
    assert policy.parse('{"verdict": "approve"} and {"verdict": "reject"}')["verdict"] == config.MALFORMED


def test_stream_verdict():
    assert policy.stream_verdict('{"verdict": "app') is None
    assert policy.stream_verdict('{"verdict": "approve", "ru') == "approve"


def test_messages_for_every_role():
    for role in config.INITIAL_ROLES + config.BACKUP_ROLES:
        m = policy.messages(role, "DOC")
        assert m[0]["role"] == "system" and "DOC" in m[1]["content"]
    assert "unsure" in policy.messages("privacy_backup", "x", "strict")[0]["content"]
    assert policy.prompt_words("privacy") > 2 * policy.prompt_words("privacy_backup")


def test_variants_and_scopes():
    for role in config.BACKUP_ROLES:
        for v in policy.VARIANTS:
            text = policy.messages(role, "x", v)[0]["content"]
            assert ("unsure" in text) == ("strict" in v)
            assert (text.find('"reason"') < text.find('"verdict"')) == ("rationale_first" in v)
    comp = policy.messages("compliance", "x", "rationale_first")[0]["content"]
    assert "never reject a document for them" in comp and comp.find('"reason"') < comp.find('"verdict"')
    assert "corrections address" in policy.messages("privacy", "x")[0]["content"]


def _fingerprint():
    import hashlib, json
    out = {}
    for role in config.INITIAL_ROLES + config.BACKUP_ROLES:
        for v in policy.VARIANTS:
            if role in config.ADVISERS and v != "standard":
                continue
            out[f"{role}|{v}"] = hashlib.sha256(policy.messages(role, "", v)[0]["content"].encode()).hexdigest()[:16]
    return hashlib.sha256(json.dumps(out, sort_keys=True).encode()).hexdigest()[:16]


def test_version_2_prompts_unchanged(monkeypatch):
    monkeypatch.setattr(config, "PROMPT_VERSION", 2)
    assert _fingerprint() == config.PROMPT_V2_FINGERPRINT
    assert "WORKED EXAMPLES" not in policy.messages("privacy", "x", "rationale_first")[0]["content"]


def test_version_3_prompts_unchanged(monkeypatch):
    monkeypatch.setattr(config, "PROMPT_VERSION", 3)
    assert _fingerprint() == config.PROMPT_V3_FINGERPRINT


def test_version_4_compliance_rules(monkeypatch):
    monkeypatch.setattr(config, "PROMPT_VERSION", 4)
    comp = policy.messages("compliance", "x", "rationale_first")[0]["content"]
    for code in ("C1", "C2", "C3", "C4"):
        assert f"{code}. Reject if" in comp
    assert "Documents never need an internal" in comp and "never reject a document for them" in comp
    assert "No marking is ever required" in policy.messages("compliance_backup", "x", "rationale_first")[0]["content"]
    monkeypatch.setattr(config, "PROMPT_VERSION", 3)
    v3_priv = policy.messages("privacy", "x", "rationale_first")[0]["content"]
    monkeypatch.setattr(config, "PROMPT_VERSION", 4)
    assert policy.messages("privacy", "x", "rationale_first")[0]["content"] == v3_priv      # privacy unchanged
    assert _fingerprint() not in (config.PROMPT_V2_FINGERPRINT, config.PROMPT_V3_FINGERPRINT)


def test_version_3_examples(monkeypatch):
    monkeypatch.setattr(config, "PROMPT_VERSION", 3)
    for role in ("privacy", "compliance"):
        text = policy.messages(role, "x", "rationale_first")[0]["content"]
        assert "WORKED EXAMPLES" in text and text.find('"reason"') < text.find('"verdict"')
    for role in config.BACKUP_ROLES:
        for v in policy.VARIANTS:
            text = policy.messages(role, "x", v)[0]["content"]
            assert "Fine, approve if nothing else applies" in text
            assert ("unsure" in text) == ("strict" in v)
    for role in config.ADVISERS:
        assert "WORKED" not in policy.messages(role, "x")[0]["content"]
    assert policy.prompt_words("privacy") > 2 * policy.prompt_words("privacy_backup")
    assert _fingerprint() == config.PROMPT_V3_FINGERPRINT
