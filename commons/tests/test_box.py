import json
import os
import re
import shutil
import signal
import stat
import subprocess
import time

import pytest

from conftest import PLUGIN

NAME = re.compile(r"\d{6}-\d{8}T\d{6}Z(-full)?\.age")
TOKEN = "gh" + "p_" + "a1B2" * 9


class Boxed:
    """A member with a folder of its own, `notes`, and whatever seconds and bounds a test sets in its copy of the plugin."""

    def __init__(self, account, tmp_path):
        self.account, self.plugin, self.tmp = account, tmp_path / "plugin", tmp_path
        shutil.copytree(PLUGIN, self.plugin, ignore=shutil.ignore_patterns("tests", "__pycache__"))
        self.notes = tmp_path / "notes"
        self.notes.mkdir()
        (self.notes / "diary.md").write_text("first line, for nobody else\n")
        account.join(program=self.plugin / "bin/commons")
        self.state = account.base / "smith--one"
        self.place = self.state / "common/boxes/smith--one"

    def bound(self, **more):
        program = self.plugin / "bin/commons"
        text = program.read_text()
        for name, value in more.items():
            text, count = re.subn(rf"^{name} = [^#\n]*", f"{name} = {value}  ", text, flags=re.M)
            assert count == 1, name
        program.write_text(text)

    def box(self, *words, member="smith--one", code=0, **more):
        ran = self.account.commons("--as", member, "box", *words, program=self.plugin / "bin/commons", **more)
        assert ran.returncode == code, ran.stdout + ran.stderr
        return ran.stdout + ran.stderr

    def files(self):
        return sorted(p.name for p in self.place.glob("*.age"))

    def save(self):
        return self.box("check")

    def member(self, name):
        """Another member of the same shared folder."""
        copy = self.account.join(name, program=self.plugin / "bin/commons")
        shutil.rmtree(copy)
        copy.symlink_to(self.state / "common")

    def keepers(self, *pairs):
        for name in sorted({name for pair in pairs for name in pair}):
            self.member(name)
            self.box("keep", member=name)
        (self.place.parent / "pairs").write_text("".join(f"{a} {b}\n" for a, b in pairs))

    def lose_the_state(self):
        """What a new machine looks like: the member's box is in the shared folder alone."""
        self.account.commons("down", "smith--one", program=self.plugin / "bin/commons")
        (self.state / "box").rename(self.tmp / "gone")

    def given(self, keeper, other, public):
        return self.box("give", "smith--one", public, other, member=keeper).splitlines()[-1]


def wait_past(boxed, stamp):
    boxed.account.until(lambda: time.strftime("%Y%m%dT%H%M%SZ", time.gmtime()) > stamp)


@pytest.fixture
def boxed(account, tmp_path):
    return Boxed(account, tmp_path)


def test_a_folder_goes_in_locked_and_the_key_is_private_and_never_shown(boxed):
    said = boxed.box("add", boxed.notes)
    (name,) = boxed.files()
    assert NAME.fullmatch(name) and name.startswith("000001-") and name.endswith("-full.age")
    assert b"first line" not in (boxed.place / name).read_bytes()
    key = boxed.state / "box/key"
    assert stat.S_IMODE(key.stat().st_mode) == 0o600 and stat.S_IMODE(key.parent.stat().st_mode) == 0o700
    assert "AGE-SECRET" not in said and "AGE-SECRET" not in (boxed.state / "box/box.json").read_text()
    assert f"notes: {boxed.notes}" in said and "1 locked file, " in said


def test_a_change_is_saved_by_itself_as_a_small_file_and_no_change_is_not(boxed):
    (boxed.notes / "big.bin").write_bytes(os.urandom(50_000))
    boxed.bound(LOOK_SECONDS="0.1", QUIET_SECONDS="0.5")
    boxed.box("add", boxed.notes)
    (boxed.notes / "diary.md").write_text("first line\nsecond line\n")
    boxed.account.until(lambda: len(boxed.files()) == 2)
    first, second = boxed.files()
    assert not second.endswith("-full.age") and (boxed.place / second).stat().st_size < 5_000
    (boxed.notes / "diary.md").touch()
    boxed.box("check")
    assert len(boxed.files()) == 2


def test_a_folder_that_never_rests_is_saved_all_the_same(boxed):
    boxed.bound(LOOK_SECONDS="0.05", QUIET_SECONDS="5", LONGEST_SECONDS="1")
    boxed.box("add", boxed.notes)
    turn = iter(range(10_000))

    def grown():
        (boxed.notes / "diary.md").write_text(f"{next(turn)}\n")
        return len(boxed.files()) > 1

    boxed.account.until(grown)


def test_a_missing_or_altered_file_is_laid_back_and_others_boxes_stay_as_they_are(boxed):
    boxed.bound(LOOK_SECONDS="0.1")
    boxed.box("add", boxed.notes)
    (name,) = boxed.files()
    whole = (boxed.place / name).read_bytes()
    other = boxed.place.parent / "smith--two" / name
    other.parent.mkdir()
    other.write_bytes(b"x")
    (boxed.place / name).unlink()
    boxed.account.until(lambda: boxed.files() == [name])
    (boxed.place / name).write_bytes(b"x" * len(whole))
    boxed.account.until(lambda: (boxed.place / name).read_bytes() == whole)
    assert f"Laid back after it was missing or altered in the shared folder: {name}" in boxed.box()
    assert other.read_bytes() == b"x"


def test_everything_comes_back_as_it_was_and_as_it_was_before(boxed):
    odd = boxed.notes / "ünï code" / 'a "quoted"\nname\\.md'
    odd.parent.mkdir()
    odd.write_bytes(b"\r\n\x00\xff")
    (boxed.notes / ".gitattributes").write_text("* text eol=crlf\n")
    (boxed.notes / "run.sh").write_text("#!/bin/sh\n")
    (boxed.notes / "run.sh").chmod(0o755)
    (boxed.notes / "link").symlink_to("/nowhere")
    boxed.box("add", boxed.notes)
    (boxed.notes / "diary.md").write_text("changed\n")
    (boxed.notes / "run.sh").unlink()
    boxed.save()
    said = boxed.box("back", "smith--one", boxed.tmp / "back")
    back = boxed.tmp / "back/notes"
    assert (back / odd.relative_to(boxed.notes)).read_bytes() == b"\r\n\x00\xff"
    assert (back / "diary.md").read_text() == "changed\n" and not (back / "run.sh").exists()
    assert os.readlink(back / "link") == "/nowhere"
    assert "seconds ago" in said and str(boxed.notes) in said
    assert "is not empty" in boxed.box("back", "smith--one", boxed.tmp / "back", code=1)


def test_an_older_state_comes_back_by_its_stamp(boxed):
    boxed.box("add", boxed.notes)
    stamp = boxed.files()[0][7:23]
    wait_past(boxed, stamp)
    (boxed.notes / "diary.md").write_text("changed\n")
    boxed.save()
    boxed.box("back", "smith--one", boxed.tmp / "old", "--at", stamp)
    assert "first line" in (boxed.tmp / "old/notes/diary.md").read_text()
    assert "no state is that old" in boxed.box("back", "smith--one", boxed.tmp / "older", "--at", "20200101", code=1)


def test_keys_secrets_and_large_files_stay_out_and_are_named(boxed):
    for name in ("a.key", "b.PEM", ".env.local", "id_ed25519", "c.age-key"):
        (boxed.notes / name).write_text("hidden-by-name")
    (boxed.notes / "token.md").write_text(f"it is {TOKEN}\n")
    (boxed.notes / "large").write_bytes(b"x" * (2 << 20) + b"x")
    said = boxed.box("add", boxed.notes)
    for name in ("a.key", "b.PEM", ".env.local", "id_ed25519", "c.age-key"):
        assert f"{boxed.notes}/{name} is named like a key" in said
    assert f"{boxed.notes}/token.md holds what looks like a secret" in said and TOKEN not in said
    assert f"{boxed.notes}/large is larger than 2 MiB" in said
    boxed.box("back", "smith--one", boxed.tmp / "back")
    assert os.listdir(boxed.tmp / "back/notes") == ["diary.md"]
    assert "yes: " in boxed.save()


def test_a_file_that_gets_a_secret_keeps_its_last_state_without_it(boxed):
    boxed.box("add", boxed.notes)
    (boxed.notes / "diary.md").write_text(TOKEN)
    boxed.save()
    assert "holds what looks like a secret" in boxed.box()
    boxed.box("back", "smith--one", boxed.tmp / "back")
    assert "first line" in (boxed.tmp / "back/notes/diary.md").read_text()


def test_no_members_state_ever_goes_in(boxed):
    (boxed.account.home / "page.md").write_text("x")
    said = boxed.box("add", boxed.account.home)
    boxed.box("back", "smith--one", boxed.tmp / "back")
    assert (boxed.tmp / "back/home/page.md").exists()
    assert not (boxed.tmp / "back/home/.local/state/commons").exists() and ".local/state/commons" not in said.split("home: ")[1]
    for folder in (boxed.state, boxed.state / "box", boxed.state / "common"):
        assert "goes into no box" in boxed.box("add", folder, code=1)


def test_a_folder_that_is_gone_or_dropped_loses_nothing(boxed):
    other = boxed.tmp / "other/notes"
    other.mkdir(parents=True)
    (other / "page.md").write_text("x")
    boxed.box("add", boxed.notes, other)
    boxed.notes.rename(boxed.tmp / "moved")
    (other / "page.md").write_text("y")
    boxed.box("check", code=1)
    assert f"{boxed.notes} is not there" in boxed.box()
    boxed.box("back", "smith--one", boxed.tmp / "back")
    assert (boxed.tmp / "back/notes/diary.md").exists() and (boxed.tmp / "back/notes-2/page.md").read_text() == "y"
    boxed.box("drop", other)
    boxed.box("back", "smith--one", boxed.tmp / "later")
    assert os.listdir(boxed.tmp / "later") == ["notes"]


@pytest.mark.parametrize("worktree", [False, True])
def test_a_repository_brings_its_history_and_is_not_touched(boxed, worktree):
    def run(*words, cwd=boxed.notes):
        return subprocess.run(["git", "-c", "user.name=x", "-c", "user.email=x", *words], cwd=cwd, check=True, capture_output=True, text=True).stdout

    run("init", "-q", "-b", "trunk")
    hook = boxed.notes / ".git/hooks/reference-transaction"
    hook.parent.mkdir(exist_ok=True)
    hook.write_text(f"#!/bin/sh\ntouch {boxed.tmp}/hook-ran\n")
    hook.chmod(0o755)
    run("-c", "core.hooksPath=/dev/null", "add", "diary.md")
    run("-c", "core.hooksPath=/dev/null", "commit", "-qm", "one")
    run("-c", "core.hooksPath=/dev/null", "tag", "-am", "kept", "v1")
    run("-c", "core.hooksPath=/dev/null", "branch", "side")
    source = boxed.notes
    if worktree:
        source = boxed.tmp / "tree"
        run("-c", "core.hooksPath=/dev/null", "worktree", "add", "-q", "-b", "leaf", str(source))
    before = sorted(str(p) for p in (boxed.notes / ".git").rglob("*"))
    boxed.box("add", source)
    assert before == sorted(str(p) for p in (boxed.notes / ".git").rglob("*")) and not (boxed.tmp / "hook-ran").exists()
    (source / "diary.md").write_text("two\n")
    run("-c", "core.hooksPath=/dev/null", "commit", "-qam", "two", cwd=source)
    run("-c", "core.hooksPath=/dev/null", "branch", "-D", "side")
    run("-c", "core.hooksPath=/dev/null", "branch", "side/deeper")
    (source / "diary.md").write_text("not committed\n")
    assert "yes: " in boxed.save()
    assert len(boxed.files()) == 2
    boxed.box("back", "smith--one", boxed.tmp / "back")
    back = boxed.tmp / "back" / source.name
    for words in (("log", "--all", "--format=%H %D"), ("status", "--short"), ("for-each-ref",), ("cat-file", "-p", "v1")):
        assert run(*words, cwd=back) == run(*words, cwd=source), words


def test_a_commit_alone_is_noticed(boxed):
    boxed.bound(LOOK_SECONDS="0.1", QUIET_SECONDS="0.5")
    run = lambda *words: subprocess.run(["git", "-c", "user.name=x", "-c", "user.email=x", *words], cwd=boxed.notes, check=True, capture_output=True)
    run("init", "-q"), run("add", "."), run("commit", "-qm", "one")
    boxed.box("add", boxed.notes)
    run("commit", "-q", "--allow-empty", "-m", "two")
    boxed.account.until(lambda: len(boxed.files()) == 2)


def test_two_keepers_together_open_a_box_on_a_new_machine_and_it_goes_on_there(boxed):
    boxed.keepers(("keeper-b", "keeper-a"))
    assert "Spares: keeper-a with keeper-b." in boxed.box("add", boxed.notes)
    boxed.lose_the_state()
    assert "holds a box of yours from before" in boxed.box("add", boxed.notes, code=1)
    said = boxed.box("ask", "smith--one")
    public = said.splitlines()[0]
    assert "the word of the one who asks is not enough" in said and "AGE-SECRET" not in said
    halves = [boxed.given("keeper-a", "keeper-b", public), boxed.given("keeper-b", "keeper-a", public)]
    boxed.box("back", "smith--one", *halves, boxed.tmp / "back")
    assert "first line" in (boxed.tmp / "back/notes/diary.md").read_text()
    assert (boxed.state / "box/key").read_text().strip() in (boxed.tmp / "gone/key").read_text()
    assert not (boxed.state / "box/ask").exists()
    (boxed.tmp / "back/notes/diary.md").write_text("here again\n")
    boxed.box("add", boxed.tmp / "back/notes")
    assert [name[:6] + name[23:] for name in boxed.files()] == ["000001-full.age", "000002-full.age"]  # all of it anew, to be sure
    assert "yes: 2 of 2 locked files" in boxed.save()


def four_folders(boxed):
    """`notes`, another `notes`, and a repository with a second one further down."""
    other, records = boxed.tmp / "other/notes", boxed.tmp / "records"
    for folder in (other, records / "inner"):
        folder.mkdir(parents=True)
    (other / "page.md").write_text("the other notes\n")
    for folder in (records / "inner", records):
        (folder / "log.md").write_text("one\n")
        for words in (("init", "-q", "-b", "trunk"), ("add", "log.md"), ("commit", "-qm", "one")):
            subprocess.run(["git", "-c", "user.name=x", "-c", "user.email=x", *words], cwd=folder, check=True, capture_output=True)
    return boxed.notes, other, records, records / "inner"


@pytest.mark.parametrize("by", ["keepers", "own key"])
def test_after_a_recovery_each_folder_is_named_until_it_is_added_or_dropped(boxed, by):
    boxed.keepers(("keeper-a", "keeper-b"))
    boxed.box("add", *four_folders(boxed))
    stamp = boxed.files()[0][7:23]
    wait_past(boxed, stamp)
    (boxed.notes / "diary.md").write_text("changed\n")
    boxed.save()
    boxed.lose_the_state()
    if by == "keepers":
        public = boxed.box("ask", "smith--one").splitlines()[0]
        halves = [boxed.given("keeper-a", "keeper-b", public), boxed.given("keeper-b", "keeper-a", public)]
    else:
        (boxed.state / "box").mkdir()
        shutil.copy(boxed.tmp / "gone/key", boxed.state / "box/key")
        assert "`commons box back smith--one <new folder>`" in boxed.box("add", boxed.notes, code=1)
        halves = []
    back = boxed.tmp / "back"
    boxed.box("back", "smith--one", *halves, back)
    for folder in ("notes", "other", "records"):  # the places on the new machine
        shutil.move(boxed.tmp / folder, boxed.tmp / "before" / folder)
    places = {"notes": "new/notes", "notes-2": "new/other/notes", "records": "new/records", "inner": "new/records-inner"}
    for name, place in places.items():
        (boxed.tmp / place).parent.mkdir(parents=True, exist_ok=True)
        shutil.move(back / name, boxed.tmp / place)

    said = boxed.box("add", boxed.tmp / places["notes-2"])
    assert f"notes-2: {boxed.tmp / places['notes-2']}" in said
    waiting = next(line for line in said.splitlines() if line.startswith("Not saved here"))
    assert all(name in waiting for name in ("inner", "notes (", "records")) and "notes-2" not in waiting
    assert "Not saved here" in boxed.box("check", code=1)
    boxed.box("add", boxed.tmp / places["notes"], boxed.tmp / places["records"])
    boxed.box("back", "smith--one", boxed.tmp / "again")
    assert sorted(os.listdir(boxed.tmp / "again")) == ["inner", "notes", "notes-2", "records"]
    assert (boxed.tmp / "again/inner/.git").is_dir()  # what waits keeps its last state
    assert (boxed.tmp / "again/notes/diary.md").read_text() == "changed\n"
    boxed.box("drop", "inner")
    assert "Not saved here" not in boxed.box() and "yes: " in boxed.save()
    boxed.box("back", "smith--one", boxed.tmp / "old", "--at", stamp)
    assert "first line" in (boxed.tmp / "old/notes/diary.md").read_text()


def test_a_folder_that_suddenly_holds_no_file_keeps_its_last_state(boxed):
    *_, records, _ = four_folders(boxed)
    boxed.box("add", records)
    for name in os.listdir(records):
        shutil.move(records / name, boxed.tmp / f"moved-{name}")
    assert f"{records} holds no file" in boxed.box("check", code=1)
    assert f"{records} holds no file" in boxed.box()
    boxed.box("back", "smith--one", boxed.tmp / "back")
    assert (boxed.tmp / "back/records/log.md").exists() and (boxed.tmp / "back/records/.git").is_dir()


def test_a_repository_further_down_and_a_link_that_leads_outside_are_named(boxed):
    *_, records, inner = four_folders(boxed)
    (records / "out").symlink_to(boxed.tmp / "other")
    (records / "in").symlink_to("log.md")
    said = boxed.box("add", records)
    assert f"{inner}/.git is a history that is not in the box" in said and f"{records}/out leads outside" in said and f"{records}/in " not in said
    assert "left out" in boxed.save()
    said = boxed.box("add", inner, boxed.tmp / "other")
    assert "a history that is not" not in said and "leads outside" not in said
    boxed.box("back", "smith--one", boxed.tmp / "back")
    assert (boxed.tmp / "back/inner/.git").is_dir() and os.readlink(boxed.tmp / "back/records/out") == str(boxed.tmp / "other")


def test_a_time_in_the_future_is_refused_since_it_is_utc(boxed):
    boxed.box("add", boxed.notes)
    assert "UTC" in boxed.box("back", "smith--one", boxed.tmp / "back", "--at", "29990101", code=1)
    assert not (boxed.tmp / "back").exists()


def test_a_keeper_hears_what_to_check_and_who_its_partner_is(boxed):
    boxed.keepers(("keeper-a", "keeper-b"))
    boxed.member("keeper-c")
    boxed.box("add", boxed.notes)
    public = boxed.box("ask", "smith--one").splitlines()[0]
    said = boxed.box("give", "smith--one", public, "keeper-b", member="keeper-a")
    assert "that this public half is the one that asks" in said and public in said
    assert "keeper-c is not your partner" in boxed.box("give", "smith--one", public, "keeper-c", member="keeper-a", code=1)


def test_a_dead_watcher_is_started_and_it_is_said_since_when_nothing_was_saved(boxed):
    boxed.bound(LOOK_SECONDS="0.1")
    boxed.box("add", boxed.notes)
    os.kill(boxed.account.watches(), signal.SIGKILL)
    boxed.account.until(lambda: not boxed.account.watches())
    os.utime(boxed.state / "box/watch.pid", (1_800_000_000, 1_800_000_000))
    assert "20270115T080000Z" in boxed.box() and boxed.account.watches()
    assert "20270115T080000Z" not in boxed.box()
    boxed.account.commons("down", program=boxed.plugin / "bin/commons")
    assert "Nothing was saved" not in boxed.account.commons("up", program=boxed.plugin / "bin/commons").stdout


def test_one_half_alone_or_halves_of_two_pairs_open_nothing(boxed):
    boxed.keepers(("keeper-a", "keeper-b"), ("keeper-a", "keeper-c"))
    boxed.box("add", boxed.notes)
    boxed.lose_the_state()
    public = boxed.box("ask", "smith--one").splitlines()[0]
    one, other = boxed.given("keeper-a", "keeper-b", public), boxed.given("keeper-c", "keeper-a", public)
    for pair in ((one, one), (one, other)):
        assert "do not belong together" in boxed.box("back", "smith--one", *pair, boxed.tmp / "back", code=1)
    assert not (boxed.tmp / "back").exists() and not (boxed.state / "box/key").exists()
    assert "is not your partner" in boxed.box("give", "smith--one", public, "keeper-c", member="keeper-b", code=1)


def test_a_keeper_whose_copy_lacks_its_half_gives_it_from_a_file(boxed):
    boxed.keepers(("keeper-a", "keeper-b"))
    boxed.box("add", boxed.notes)
    half = boxed.place / "spare/keeper-a+keeper-b/keeper-a.age"
    sent = boxed.tmp / "sent.age"
    shutil.copy(half, sent)
    boxed.lose_the_state()
    public = boxed.box("ask", "smith--one").splitlines()[0]
    half.unlink()
    one = boxed.box("give", "smith--one", public, "keeper-b", "--half", sent, member="keeper-a").splitlines()[-1]
    boxed.box("back", "smith--one", one, boxed.given("keeper-b", "keeper-a", public), boxed.tmp / "back")
    shown = boxed.box("keep", member="keeper-a").splitlines()[-1]
    assert open(shown).read().strip() == (boxed.place.parent / "keepers/keeper-a").read_text().strip()


def test_keepers_who_come_later_get_their_halves_by_themselves(boxed):
    boxed.bound(LOOK_SECONDS="0.1", TIDY_SECONDS="0.2")
    boxed.box("add", boxed.notes)
    boxed.keepers(("keeper-a", "keeper-b"))
    boxed.account.until(lambda: len(list(boxed.place.glob("spare/keeper-a+keeper-b/*.age"))) == 2)


def test_without_named_pairs_no_spare_is_cut(boxed):
    boxed.member("keeper-a")
    boxed.box("keep", member="keeper-a")
    assert "No spare is cut" in boxed.box("add", boxed.notes)
    assert not (boxed.place / "spare").exists()


def test_a_changed_keepers_key_and_changed_pairs_are_followed_only_when_trusted(boxed):
    boxed.keepers(("keeper-a", "keeper-b"))
    boxed.box("add", boxed.notes)
    spare = boxed.place / "spare/keeper-a+keeper-b/keeper-a.age"
    before = spare.read_bytes()
    shutil.move(boxed.account.base / "keeper-a/box", boxed.tmp / "keeper-gone")
    boxed.box("keep", member="keeper-a")
    boxed.box("add", boxed.notes)
    assert spare.read_bytes() == before
    assert "boxes/keepers/keeper-a changed" in boxed.box()
    boxed.box("trust", "keeper-a")
    assert spare.read_bytes() != before and "is not followed" not in boxed.box()

    boxed.member("keeper-c")
    boxed.box("keep", member="keeper-c")
    (boxed.place.parent / "pairs").write_text("keeper-c keeper-b\n")
    boxed.box("add", boxed.notes)
    assert "boxes/pairs changed" in boxed.box() and spare.exists()
    assert "Spares: keeper-b with keeper-c." in boxed.box("trust", "pairs")
    assert not spare.exists() and (boxed.place / "spare/keeper-b+keeper-c/keeper-c.age").exists()


def test_after_enough_files_a_full_one_replaces_them_and_older_states_stay(boxed):
    boxed.bound(FILES_BOUND="2", LOOK_SECONDS="0.1", TIDY_SECONDS="0.2")
    boxed.box("add", boxed.notes)
    stamp = boxed.files()[0][7:23]
    wait_past(boxed, stamp)
    for turn in range(3):
        (boxed.notes / "diary.md").write_text(f"turn {turn}\n")
        boxed.save()
    boxed.account.until(lambda: len(boxed.files()) == 1)
    assert boxed.files()[0].startswith("000004-") and boxed.files()[0].endswith("-full.age")
    boxed.box("back", "smith--one", boxed.tmp / "old", "--at", stamp)
    assert "first line" in (boxed.tmp / "old/notes/diary.md").read_text()


@pytest.mark.parametrize("why", ["not in sync", "does not open"])
def test_nothing_is_cleared_before_the_full_file_is_safe(boxed, why):
    boxed.bound(FILES_BOUND="1", LOOK_SECONDS="0.1", TIDY_SECONDS="0.2")
    boxed.box("add", boxed.notes)
    if why == "not in sync":
        (boxed.state / "home/not-in-sync").touch()
    else:
        (boxed.state / "box/key").write_text("AGE-SECRET-KEY-1" + "0" * 58)
    for turn in range(2):
        (boxed.notes / "diary.md").write_text(f"turn {turn}\n")
        boxed.box("check", code=why == "does not open")
    if why == "does not open":
        boxed.account.until(lambda: "so the older files stay" in boxed.box())
    else:
        boxed.account.until(lambda: boxed.account.commons("status").returncode == 0)
    assert len(boxed.files()) == 3


def test_a_box_that_grew_too_large_leaves_its_older_states_here_and_one_too_large_now_is_refused(boxed):
    boxed.bound(BOX_BOUND="100_000", FILES_BOUND="1")
    for turn in range(3):
        (boxed.notes / "noise").write_bytes(os.urandom(45_000))
        boxed.box("add", boxed.notes)
    assert max((boxed.place / name).stat().st_size for name in boxed.files()) < 100_000
    assert "yes: " in boxed.save()
    (boxed.notes / "more").write_bytes(os.urandom(110_000))
    assert "nothing new was saved" in boxed.box("check", code=1)


def test_down_saves_first_and_ends_the_watcher_and_up_starts_one_alone(boxed):
    boxed.box("add", boxed.notes)
    boxed.account.until(boxed.account.watches)
    first = boxed.account.watches()
    (boxed.notes / "diary.md").write_text("the last thing\n")
    boxed.account.commons("down", program=boxed.plugin / "bin/commons")
    assert boxed.account.watches() is None and len(boxed.files()) == 2
    boxed.account.commons("up", program=boxed.plugin / "bin/commons")
    boxed.account.until(boxed.account.watches)
    second = boxed.account.watches()
    boxed.account.commons("up", program=boxed.plugin / "bin/commons")
    assert boxed.account.watches() == second != first
    os.kill(second, signal.SIGKILL)
    boxed.account.until(lambda: not boxed.account.watches())
    boxed.box()
    boxed.account.until(boxed.account.watches)


def test_a_state_that_is_set_aside_ends_its_watcher(boxed):
    boxed.bound(LOOK_SECONDS="0.1")
    boxed.box("add", boxed.notes)
    boxed.account.until(boxed.account.watches)
    (boxed.state / "box").rename(boxed.tmp / "aside")
    pid = int((boxed.tmp / "aside/watch.pid").read_text())
    boxed.account.until(lambda: not subprocess.run(["ps", "-p", str(pid), "-o", "pid="], capture_output=True).stdout.strip())
    assert not (boxed.state / "box").exists()


def test_check_says_no_when_what_lies_there_is_broken(boxed):
    boxed.box("add", boxed.notes)
    assert boxed.save().startswith("yes: 1 of 1 locked files opened, and all 1 files came back the same")
    boxed.account.commons("down", program=boxed.plugin / "bin/commons")
    (name,) = boxed.files()
    (boxed.state / "box/files" / name).write_bytes(b"x")
    (boxed.place / name).write_bytes(b"x")
    assert boxed.box("check", code=1).startswith("no: ")


def test_a_member_without_a_box_is_told_how_to_make_one(boxed):
    assert "`commons box add <folder>`" in boxed.box(code=1)
    assert "is no command" in boxed.box("open", code=1)
    assert json.loads((PLUGIN / "age-release.json").read_text())["sha256"].keys() == json.loads((PLUGIN / "mylla-release.json").read_text())["sha256"].keys()
