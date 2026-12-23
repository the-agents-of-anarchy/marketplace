import json
import re
from pathlib import Path

PLUGIN = Path(__file__).resolve().parent.parent
SKILL = PLUGIN / "skills" / "transport" / "SKILL.md"
MARKETPLACE = PLUGIN.parent / ".claude-plugin" / "marketplace.json"
TERMS_TAG = "take-the-terms"
BLOCKS = ["open-it", "know-whom-it-reaches", "deliver-by-it", "read-what-it-keeps", "add-its-keys"]


def manifest():
    return json.loads((PLUGIN / ".claude-plugin" / "plugin.json").read_text())


def marketplace_entry():
    (entry,) = [e for e in json.loads(MARKETPLACE.read_text())["plugins"] if e["name"] == "transport-sendmessage"]
    return entry


def test_the_skill_has_the_five_blocks_in_order_each_with_a_sentence():
    head, body = SKILL.read_text().split("---", 2)[1:]
    assert "name: transport\n" in head
    blocks = re.findall(r"^<([a-z-]+)>\n(.*?)\n</\1>$", body, re.M | re.S)
    assert [tag for tag, _ in blocks] == [TERMS_TAG, *BLOCKS]
    for tag, text in blocks:
        assert re.search(r"[A-Z].*\.$", text, re.M), tag


def test_the_version_equals_the_marketplaces():
    assert manifest()["version"] == marketplace_entry()["version"]


def test_both_manifests_depend_on_peers():
    expected = [{"name": "peers", "version": ">=0.11.0"}]
    assert manifest()["dependencies"] == expected == marketplace_entry()["dependencies"]
