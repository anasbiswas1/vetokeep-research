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
