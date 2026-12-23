import pytest

from test_send_stamp import root, send, send_stamp_command, updated_message, STAMP  # noqa: F401


@pytest.mark.parametrize("switch", ["PEERS_HOOKS", "PEERS_SEND_STAMP"])
def test_send_stamp_off_switch_passes_a_tagged_message_unstamped(send, switch):
    assert send({"to": "peer", "message": "[ask] x\nreply: none"}, **{switch: "off"}) == ""


def test_send_stamp_bypasses_a_message_to_main(send):
    assert send({"to": "main", "message": "[notice] x\nreply: none"}) == ""


def test_send_stamp_still_stamps_with_switches_on(send):
    output = send({"to": "peer", "message": "[quote] x\nreply: none"}, PEERS_HOOKS="on", PEERS_SEND_STAMP="on")
    assert updated_message(output) == f"[quote] x\nreply: none · sent {STAMP}"
