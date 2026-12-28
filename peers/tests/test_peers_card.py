import json
import os
import shutil
import stat
import subprocess
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parent.parent / "bin" / "peers-card"
REF = "abc123"
HOST = "testhost"
SESSION_ID = "11111111-2222-3333-4444-555555555555"
MODEL = "claude-real-model"
MACHINE = "00000000-0000-4000-8000-000000000000"
IOREG_STUB = f"#!/bin/sh\necho '    \"IOPlatformUUID\" = \"{MACHINE}\"'\n"

CARD = """\
member: demo-tester
harness: stale-harness
address: claude-code://oldhost/aaaaaa
machine: old-machine
name: old-name
project: /old/project
checkout: /old/checkout
branch: old-branch
login: /old/login
model: old-model
protocol: 9.2
focus: keep this line
updated: 2000-01-01T00:00+0000
"""


@pytest.fixture
def home(tmp_path):
    path = tmp_path / "home"
    path.mkdir()
    return path


@pytest.fixture
def repo(tmp_path):
    path = tmp_path / "re po & co"
    path.mkdir()
    for args in (["init", "-q", "-b", "main"], ["commit", "-q", "--allow-empty", "-m", "init"]):
        subprocess.run(
            ["git", "-c", "user.name=t", "-c", "user.email=t@t", *args],
            cwd=path, check=True, capture_output=True,
            env={**os.environ, "GIT_CONFIG_GLOBAL": "/dev/null"},
        )
    return path


@pytest.fixture
def transcript(home):
    directory = home / ".claude" / "projects" / "proj"
    directory.mkdir(parents=True)
    entry = {"type": "assistant", "message": {"model": MODEL, "content": []}}
    (directory / f"{SESSION_ID}.jsonl").write_text(json.dumps(entry) + "\n")


@pytest.fixture
def card(tmp_path):
    path = tmp_path / "tester.md"
    path.write_text(CARD)
    return path


@pytest.fixture
def run_card(home, repo, stub_path, fixed_clock, transcript):
    def run(*args, cwd=None, **env_extra):
        env = {
            "PATH": stub_path(date=fixed_clock.date_script, uname="#!/bin/sh\necho Darwin\n",
                              scutil=f"#!/bin/sh\necho {HOST}\n", ioreg=IOREG_STUB),
            "HOME": str(home),
            "GIT_CONFIG_GLOBAL": "/dev/null",
            "GIT_CONFIG_SYSTEM": "/dev/null",
            "CLAUDECODE": "1",
            "CLAUDE_CODE_SESSION_ID": SESSION_ID,
            **env_extra,
        }
        return subprocess.run([str(SCRIPT), *args], cwd=cwd or repo, env=env, capture_output=True, text=True)

    return run


WHOM_TO_TELL = ", or, if this script is wrong, tell the member whose card lists `protocol` under `stewards`."


def assert_refused(result, reason):
    """The refusal gives the reason, then one sentence with what to do and whom to tell."""
    message = result.stderr.strip()
    assert message.startswith(f"error: {reason}. "), message
    assert message.endswith(WHOM_TO_TELL), message
    assert message[len(f"error: {reason}. "):-len(WHOM_TO_TELL)].strip(), message


def lines_of(path):
    return dict(line.partition(": ")[::2] for line in path.read_text().splitlines())


def test_updated_takes_the_current_stamp(run_card, card, fixed_clock):
    result = run_card("--ref", REF, str(card))
    assert result.returncode == 0, result.stderr
    assert lines_of(card)["updated"] == fixed_clock.stamp


def test_address_names_the_host_and_the_ref(run_card, card):
    run_card("--ref", REF, str(card))
    assert lines_of(card)["address"] == f"claude-code://{HOST}/{REF}"


@pytest.mark.parametrize("key", ["harness", "machine", "model", "checkout", "branch"])
def test_checked_facts_replace_their_card_lines(run_card, card, repo, key):
    expected = {
        "harness": "claude-code",
        "machine": MACHINE,
        "model": MODEL,
        "checkout": str(repo.resolve()),
        "branch": "main",
    }
    run_card("--ref", REF, str(card))
    assert lines_of(card)[key] == expected[key]


FACT_KEYS = ("harness", "address", "machine", "model", "checkout", "branch", "updated")
UNFINISHED_CARD = (
    CARD
    + "\n# note: not a fact\nknows:\n  - gossip\n  model: indented, so not the model line\nmodel_note: kept"
)


def non_fact_lines(text):
    return [line for line in text.split("\n") if line.split(":")[0] not in FACT_KEYS]


def test_other_lines_stay_byte_identical(run_card, tmp_path):
    path = tmp_path / "unfinished.md"
    path.write_text(UNFINISHED_CARD)
    run_card("--ref", REF, str(path))
    after = path.read_text()
    assert non_fact_lines(after) == non_fact_lines(UNFINISHED_CARD)
    assert len(after.split("\n")) == len(UNFINISHED_CARD.split("\n"))
    assert not after.endswith("\n")


def test_a_login_line_an_earlier_card_carries_is_left_alone(run_card, card):
    result = run_card("--ref", REF, str(card))
    assert lines_of(card)["login"] == "/old/login"
    assert "login" not in result.stderr


def test_dry_run_prints_the_diff_and_leaves_the_card(run_card, card, fixed_clock):
    result = run_card("--dry-run", "--ref", REF, str(card))
    assert result.returncode == 0, result.stderr
    assert card.read_text() == CARD
    printed = result.stdout.splitlines()
    assert "-updated: 2000-01-01T00:00+0000" in printed
    assert f"+updated: {fixed_clock.stamp}" in printed
    assert f"+address: claude-code://{HOST}/{REF}" in printed
    assert all(line[:1] in "-+@ " for line in printed)


CUT_REWRITE_AWK = """#!/bin/sh
if [ -n "${UPDATES+set}" ]; then printf 'member: demo-te'; exit 1; fi
exec /usr/bin/awk "$@"
"""


def test_a_failed_rewrite_leaves_the_card_and_exits_2(run_card, card, stub_path):
    stub_path(awk=CUT_REWRITE_AWK)
    result = run_card("--ref", REF, str(card))
    assert result.returncode == 2, result.stderr
    assert_refused(result, f"could not rewrite {card}; nothing changed")
    assert card.read_text() == CARD


def test_name_option_sets_the_name_line(run_card, card):
    run_card("--name", "fresh-name", "--ref", REF, str(card))
    assert lines_of(card)["name"] == "fresh-name"


def test_name_line_stays_without_the_name_option(run_card, card):
    run_card("--ref", REF, str(card))
    assert lines_of(card)["name"] == "old-name"


def test_missing_card_exits_2_and_creates_nothing(run_card, tmp_path):
    absent = tmp_path / "absent.md"
    result = run_card("--ref", REF, str(absent))
    assert result.returncode == 2
    assert_refused(result, f"{absent} is not a card file")
    assert not absent.exists()


def test_directory_as_card_exits_2(run_card, tmp_path):
    result = run_card("--ref", REF, str(tmp_path))
    assert result.returncode == 2


@pytest.mark.parametrize("ref", ["abc12", "ABC123", "abc12g", "abc1234", "", "abc123\nabc123"])
def test_bad_ref_exits_2_and_leaves_the_card(run_card, card, ref):
    result = run_card("--ref", ref, str(card))
    assert result.returncode == 2
    assert_refused(result, f"ref '{ref}' is not six lowercase hex characters")
    assert card.read_text() == CARD


def test_missing_ref_exits_2_and_leaves_the_card(run_card, card):
    result = run_card(str(card))
    assert result.returncode == 2
    assert_refused(result, "--ref <6hex> is required")
    assert card.read_text() == CARD


def test_unknown_option_exits_2(run_card, card):
    result = run_card("--bogus", "--ref", REF, str(card))
    assert result.returncode == 2
    assert_refused(result, "unknown option --bogus")
    assert card.read_text() == CARD


@pytest.mark.parametrize("option", ["--ref", "--name"])
def test_option_without_a_value_exits_2(run_card, card, option):
    result = run_card("--ref", REF, str(card), option)
    assert result.returncode == 2
    assert_refused(result, f"{option} needs a value")


def test_two_card_paths_exit_2(run_card, card):
    result = run_card("--ref", REF, str(card), str(card))
    assert result.returncode == 2
    assert_refused(result, "more than one card path")


def test_no_card_path_exits_2(run_card):
    result = run_card("--ref", REF)
    assert result.returncode == 2
    assert_refused(result, "card path is required")


def test_help_prints_usage_and_exits_0(run_card):
    result = run_card("--help")
    assert result.returncode == 0
    assert result.stdout.startswith("usage: peers-card ")


def test_unreadable_model_keeps_its_line_and_warns(run_card, card):
    result = run_card("--ref", REF, str(card), CLAUDE_CODE_SESSION_ID="")
    assert result.returncode == 0, result.stderr
    assert lines_of(card)["model"] == "old-model"
    assert "warning: model not refreshed: no checked fact" in result.stderr


def test_outside_claude_code_keeps_harness_and_address_and_warns(run_card, card, fixed_clock):
    result = run_card("--ref", REF, str(card), CLAUDECODE="")
    assert result.returncode == 0, result.stderr
    kept = lines_of(card)
    assert (kept["harness"], kept["address"]) == ("stale-harness", "claude-code://oldhost/aaaaaa")
    assert kept["updated"] == fixed_clock.stamp
    assert "warning: harness not refreshed: no checked fact" in result.stderr
    assert "warning: address not refreshed: no checked fact" in result.stderr


@pytest.mark.parametrize("ref", [(), ("--ref", "a-long-foreign-ref")], ids=["no-ref", "foreign-ref"])
def test_an_unknown_harness_gets_the_lines_it_can_have_and_the_rest_named(run_card, card, repo, fixed_clock, ref):
    before = lines_of(card)
    result = run_card(*ref, str(card), CLAUDECODE="")
    assert result.returncode == 0, result.stderr
    changed = {"machine": MACHINE, "checkout": str(repo.resolve()), "branch": "main", "updated": fixed_clock.stamp}
    assert lines_of(card) == {**before, **changed}
    for key in ("harness", "address", "model"):
        assert f"warning: {key} not refreshed: no checked fact" in result.stderr


def test_outside_git_keeps_checkout_and_branch_and_warns(run_card, card, tmp_path):
    plain = tmp_path / "plain"
    plain.mkdir()
    result = run_card("--ref", REF, str(card), cwd=plain)
    assert result.returncode == 0, result.stderr
    kept = lines_of(card)
    assert (kept["checkout"], kept["branch"]) == ("/old/checkout", "old-branch")
    assert "warning: checkout not refreshed: no checked fact" in result.stderr
    assert "warning: branch not refreshed: no checked fact" in result.stderr


def test_fact_without_a_card_line_is_not_added_and_noted(run_card, tmp_path):
    path = tmp_path / "sparse.md"
    path.write_text("member: demo-tester\nupdated: 2000-01-01T00:00+0000\n")
    result = run_card("--ref", REF, str(path))
    assert result.returncode == 0, result.stderr
    assert len(path.read_text().splitlines()) == 2
    for key in ("harness", "address", "machine", "model", "checkout", "branch"):
        assert f"note: card has no {key} line; not added" in result.stderr
    assert "note: card has no updated line" not in result.stderr


def test_empty_name_exits_2(run_card, card):
    result = run_card("--name", "", "--ref", REF, str(card))
    assert result.returncode == 2
    assert_refused(result, "--name needs a value")
    assert card.read_text() == CARD


def test_a_normal_run_prints_the_diff_and_writes_the_card(run_card, card, fixed_clock):
    result = run_card("--ref", REF, str(card))
    assert f"+updated: {fixed_clock.stamp}" in result.stdout.splitlines()
    assert lines_of(card)["updated"] == fixed_clock.stamp


def test_a_second_refresh_in_the_same_minute_changes_nothing(run_card, card):
    run_card("--ref", REF, str(card))
    refreshed = card.read_text()
    second = run_card("--ref", REF, str(card))
    assert second.stdout == ""
    assert card.read_text() == refreshed


OLD_STAMP = "2000-01-01T00:00+0000"


@pytest.fixture
def standing_card(run_card, card, fixed_clock):
    run_card("--ref", REF, str(card))
    card.write_text(card.read_text().replace(fixed_clock.stamp, OLD_STAMP))
    return card


@pytest.mark.parametrize("mode", [(), ("--dry-run",)], ids=["write", "dry-run"])
def test_a_card_whose_facts_stand_is_left_byte_for_byte(run_card, standing_card, mode):
    before = standing_card.read_bytes()
    result = run_card(*mode, "--ref", REF, str(standing_card))
    assert result.returncode == 0, result.stderr
    assert result.stdout == ""
    assert standing_card.read_bytes() == before


def test_a_card_with_one_changed_fact_is_rewritten_with_a_new_stamp(run_card, standing_card, fixed_clock):
    before = lines_of(standing_card)
    standing_card.write_text(standing_card.read_text().replace("branch: main", "branch: old-branch"))
    result = run_card("--ref", REF, str(standing_card))
    assert result.returncode == 0, result.stderr
    assert lines_of(standing_card) == {**before, "updated": fixed_clock.stamp}


def line_for(path, key):
    (line,) = [line for line in path.read_text().splitlines() if line.startswith(f"{key}:")]
    return line


def check_out(repo, branch):
    subprocess.run(["git", "switch", "-q", "-c", branch], cwd=repo, check=True, capture_output=True)


@pytest.mark.parametrize(
    "name, written",
    [
        ("review: the parser", '"review: the parser"'),
        ("parser #2", '"parser #2"'),
        ('say: "hi" \\ bye', '"say: \\"hi\\" \\\\ bye"'),
        ("[draft]", '"[draft]"'),
        ("*starred", '"*starred"'),
        ("'quoted'", "\"'quoted'\""),
        ('"quoted"', '"\\"quoted\\""'),
        ("notes:", '"notes:"'),
    ],
)
def test_a_name_yaml_would_misread_is_quoted_and_then_stands(run_card, card, name, written):
    run_card("--name", name, "--ref", REF, str(card))
    assert line_for(card, "name") == f"name: {written}"
    refreshed = card.read_bytes()
    second = run_card("--name", name, "--ref", REF, str(card))
    assert (second.stdout, card.read_bytes()) == ("", refreshed)


@pytest.mark.parametrize("name", ["skills-scribe", "fix#2", "a:b", 'say "hi" \\ bye'])
def test_a_name_yaml_reads_as_written_stays_bare(run_card, card, name):
    run_card("--name", name, "--ref", REF, str(card))
    assert line_for(card, "name") == f"name: {name}"


@pytest.mark.parametrize("branch, written", [("#42-fix", '"#42-fix"'), ("{wip}", '"{wip}"'), ("fix#42", "fix#42")])
def test_a_branch_is_quoted_only_when_yaml_would_misread_it(run_card, card, repo, branch, written):
    check_out(repo, branch)
    run_card("--ref", REF, str(card))
    assert line_for(card, "branch") == f"branch: {written}"


@pytest.mark.parametrize("quoted", ['"main"', "'main'"])
def test_a_plain_value_its_member_quoted_does_not_rewrite_the_card(run_card, standing_card, quoted):
    standing_card.write_text(standing_card.read_text().replace("branch: main", f"branch: {quoted}"))
    before = standing_card.read_bytes()
    result = run_card("--ref", REF, str(standing_card))
    assert result.returncode == 0, result.stderr
    assert (result.stdout, standing_card.read_bytes()) == ("", before)


def test_a_member_s_quotes_outlast_a_rewrite_for_another_fact(run_card, standing_card, repo):
    standing_card.write_text(standing_card.read_text().replace("name: old-name", 'name: "old-name"'))
    check_out(repo, "next")
    result = run_card("--name", "old-name", "--ref", REF, str(standing_card))
    assert line_for(standing_card, "branch") == "branch: next"
    assert line_for(standing_card, "name") == 'name: "old-name"'
    assert '-name: "old-name"' not in result.stdout.splitlines()


def test_a_bare_value_yaml_misreads_is_quoted_once_another_fact_changes(run_card, standing_card, repo):
    standing_card.write_text(standing_card.read_text().replace("name: old-name", "name: parser #2"))
    before = standing_card.read_bytes()
    assert run_card("--name", "parser #2", "--ref", REF, str(standing_card)).stdout == ""
    assert standing_card.read_bytes() == before
    check_out(repo, "next")
    run_card("--name", "parser #2", "--ref", REF, str(standing_card))
    assert line_for(standing_card, "name") == 'name: "parser #2"'


def names_in(directory):
    return sorted(entry.name for entry in directory.iterdir())


@pytest.fixture
def housed_card(tmp_path):
    """A card alone in a directory of its own."""
    directory = tmp_path / "members"
    directory.mkdir()
    path = directory / "demo-tester.yaml"
    path.write_text(CARD)
    return path


def test_a_reader_holding_the_card_keeps_the_whole_old_text(run_card, housed_card, fixed_clock):
    with housed_card.open() as reader:
        run_card("--ref", REF, str(housed_card))
        assert reader.read() == CARD
    assert lines_of(housed_card)["updated"] == fixed_clock.stamp


@pytest.mark.parametrize("relative", [False, True], ids=["absolute", "relative"])
def test_a_linked_card_stays_a_link_and_its_target_changes(run_card, housed_card, tmp_path, fixed_clock, relative):
    links = tmp_path / "links"
    links.mkdir()
    link = links / "card.yaml"
    target = os.path.relpath(housed_card, links) if relative else str(housed_card)
    link.symlink_to(target)
    with housed_card.open() as reader:
        result = run_card("--ref", REF, str(link))
        assert reader.read() == CARD
    assert result.returncode == 0, result.stderr
    assert os.readlink(link) == target
    assert not housed_card.is_symlink()
    assert lines_of(housed_card)["updated"] == fixed_clock.stamp
    assert (names_in(links), names_in(housed_card.parent)) == (["card.yaml"], ["demo-tester.yaml"])


@pytest.mark.parametrize("mode", [0o600, 0o640, 0o664])
def test_a_rewritten_card_keeps_its_permissions(run_card, housed_card, fixed_clock, mode):
    housed_card.chmod(mode)
    run_card("--ref", REF, str(housed_card))
    assert lines_of(housed_card)["updated"] == fixed_clock.stamp
    assert stat.S_IMODE(housed_card.stat().st_mode) == mode


@pytest.mark.parametrize("options", [(), ("--dry-run",)], ids=["write", "dry-run"])
def test_a_run_leaves_no_other_file_beside_the_card(run_card, housed_card, options):
    result = run_card(*options, "--ref", REF, str(housed_card))
    assert result.returncode == 0, result.stderr
    assert names_in(housed_card.parent) == ["demo-tester.yaml"]


FAILING_MV = "#!/bin/sh\nexit 1\n"
TERMINATING_MV = "#!/bin/sh\nkill -TERM $PPID\n"


@pytest.mark.parametrize("mv", [FAILING_MV, TERMINATING_MV], ids=["rename-fails", "terminated"])
def test_a_run_that_cannot_finish_leaves_the_card_and_no_other_file(run_card, housed_card, stub_path, mv):
    stub_path(mv=mv)
    result = run_card("--ref", REF, str(housed_card))
    assert result.returncode != 0
    assert housed_card.read_text() == CARD
    assert names_in(housed_card.parent) == ["demo-tester.yaml"]


@pytest.mark.parametrize("mv", [None, FAILING_MV, TERMINATING_MV], ids=["finishes", "rename-fails", "terminated"])
def test_every_temporary_file_a_run_makes_is_gone_at_its_exit(run_card, housed_card, stub_path, tmp_path, mv):
    log = tmp_path / "made"
    recording_mktemp = f'#!/bin/sh\nmade=$({shutil.which("mktemp")} "$@") || exit 1\necho "$made" | tee -a "{log}"\n'
    stub_path(mktemp=recording_mktemp, **({"mv": mv} if mv else {}))
    run_card("--ref", REF, str(housed_card))
    made = [Path(line) for line in log.read_text().splitlines()]
    assert len(made) == 2
    assert [path for path in made if path.exists()] == []


def quote_notes(result):
    return [line for line in result.stderr.splitlines() if "double quotes" in line]


def add_line(path, line):
    path.write_text(path.read_text() + line + "\n")


@pytest.mark.parametrize(
    "line",
    [
        "state: dnd until 2026-10-15T09:00+0300: deep work",
        "wake: job 7 #2",
        "purpose: notes:",
        "focus2: [draft] parser",
        "tags: [draft]",
        'title: "the parser" rewrite: part two',
    ],
)
@pytest.mark.parametrize("mode", [(), ("--dry-run",)], ids=["write", "dry-run"])
def test_a_bare_line_yaml_misreads_and_the_run_leaves_is_named_once(run_card, standing_card, line, mode):
    add_line(standing_card, line)
    before = standing_card.read_bytes()
    result = run_card(*mode, "--ref", REF, str(standing_card))
    assert result.returncode == 0, result.stderr
    (note,) = quote_notes(result)
    assert line.partition(":")[0] in note.split()
    assert (result.stdout, standing_card.read_bytes()) == ("", before)


@pytest.mark.parametrize(
    "line",
    [
        'state: "dnd until 2026-10-15T09:00+0300: deep work"',
        "purpose: 'a: b'",
        'purpose: "a: b" # a comment',
        "purpose: 'it''s: b' # a comment",
        "purpose: a:b fix#2",
        "writes:",
        "writes: [docs/, draft/x]",
        "stewards: []",
        "knows: [hooks]",
        "  - docs: indented, so no key line",
    ],
)
def test_a_line_yaml_reads_as_written_gets_no_note(run_card, standing_card, line):
    add_line(standing_card, line)
    result = run_card("--ref", REF, str(standing_card))
    assert result.returncode == 0, result.stderr
    assert quote_notes(result) == []


def test_a_rewrite_notes_the_line_it_leaves_and_not_the_line_it_quotes(run_card, standing_card, repo):
    add_line(standing_card, "purpose: review: the parser")
    check_out(repo, "#42-fix")
    result = run_card("--ref", REF, str(standing_card))
    assert result.returncode == 0, result.stderr
    (note,) = quote_notes(result)
    assert "purpose" in note.split()
    assert line_for(standing_card, "purpose") == "purpose: review: the parser"
    assert line_for(standing_card, "branch") == 'branch: "#42-fix"'


def test_a_fact_line_left_bare_and_misread_is_noted(run_card, standing_card):
    standing_card.write_text(standing_card.read_text().replace("name: old-name", "name: parser #2"))
    result = run_card("--name", "parser #2", "--ref", REF, str(standing_card))
    (note,) = quote_notes(result)
    assert "name" in note.split()
