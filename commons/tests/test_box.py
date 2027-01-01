import fcntl
import hashlib
import json
import os
import re
import shutil
import signal
import stat
import subprocess
import sys
import threading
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

    def half_of(self, keeper):
        """`<keeper>=<public half>`, as the keeper hands it on in a letter."""
        if not (self.account.base / keeper).is_dir():
            self.member(keeper)
        return self.box("keep", member=keeper).splitlines()[0]

    def spare(self, *pairs, **more):
        for pair in pairs:
            said = self.box("spare", *map(self.half_of, pair), **more)
        return said

    def halves(self):
        """What the two keepers give for the key that the new machine asks with."""
        public = self.box("ask", "smith--one").splitlines()[0]
        return [self.given("keeper-a", "keeper-b", public), self.given("keeper-b", "keeper-a", public)]

    def age(self, *words, give=b"", program="age"):
        (folder,) = (self.account.home / ".local/share/commons/bin").iterdir()
        return subprocess.run([folder / program, *map(str, words)], input=give, capture_output=True, check=True).stdout

    def new_machine(self, name="machine"):
        """What to give `box` so that it runs on another machine of the same member, with the same shared folder and the same key."""
        state = self.tmp / name
        self.account.bases.append(state / "commons")
        self.account.join(program=self.plugin / "bin/commons", XDG_STATE_HOME=str(state))
        own = state / "commons/smith--one"
        shutil.rmtree(own / "common")
        (own / "common").symlink_to(self.state / "common")
        (own / "box").mkdir(mode=0o700)
        shutil.copy(next(p for p in (self.state / "box/key", self.tmp / "gone/key") if p.is_file()), own / "box/key")
        return {"XDG_STATE_HOME": str(state)}

    def lose_the_state(self):
        """What a new machine looks like: the member's box is in the shared folder alone."""
        self.account.commons("down", "smith--one", program=self.plugin / "bin/commons")
        (self.state / "box").rename(self.tmp / "gone")
        self.account.commons("up", "smith--one", program=self.plugin / "bin/commons")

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
    boxed.box("add", boxed.notes)
    assert "Spares: keeper-a with keeper-b." in boxed.spare(("keeper-b", "keeper-a"))
    boxed.lose_the_state()
    assert "holds a box of yours from before" in boxed.box("add", boxed.notes, code=1)
    said = boxed.box("ask", "smith--one")
    assert "the word of the one who asks is not enough" in said and "AGE-SECRET" not in said
    boxed.box("back", "smith--one", *boxed.halves(), boxed.tmp / "back")
    assert "first line" in (boxed.tmp / "back/notes/diary.md").read_text()
    assert (boxed.state / "box/key").read_text().strip() in (boxed.tmp / "gone/key").read_text()
    assert not (boxed.state / "box/ask").exists()
    (boxed.tmp / "back/notes/diary.md").write_text("here again\n")
    boxed.box("add", boxed.tmp / "back/notes")
    assert boxed.files()[-1].startswith("000002-") and boxed.files()[-1].endswith("-full.age")  # all of it anew, to be sure
    assert "yes: " in boxed.save()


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
    boxed.box("add", *four_folders(boxed))
    boxed.spare(("keeper-a", "keeper-b"))
    stamp = boxed.files()[0][7:23]
    wait_past(boxed, stamp)
    (boxed.notes / "diary.md").write_text("changed\n")
    boxed.save()
    boxed.lose_the_state()
    if by == "keepers":
        halves = boxed.halves()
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


def test_a_keeper_hears_what_to_check_and_gives_for_its_own_pair_alone(boxed):
    boxed.box("add", boxed.notes)
    boxed.spare(("keeper-a", "keeper-b"))
    boxed.member("keeper-c")
    public = boxed.box("ask", "smith--one").splitlines()[0]
    said = boxed.box("give", "smith--one", public, "keeper-b", member="keeper-a")
    assert "that this public half is the one that asks" in said and public in said
    assert "is not there" in boxed.box("give", "smith--one", public, "keeper-c", member="keeper-a", code=1)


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
    boxed.box("add", boxed.notes)
    boxed.spare(("keeper-a", "keeper-b"), ("keeper-a", "keeper-c"))
    boxed.lose_the_state()
    public = boxed.box("ask", "smith--one").splitlines()[0]
    one, other = boxed.given("keeper-a", "keeper-b", public), boxed.given("keeper-c", "keeper-a", public)
    for pair in ((one, one), (one, other)):
        assert "do not belong together" in boxed.box("back", "smith--one", *pair, boxed.tmp / "back", code=1)
    assert not (boxed.tmp / "back").exists() and not (boxed.state / "box/key").exists()


def test_a_keeper_whose_copy_lacks_its_half_gives_it_from_a_file(boxed):
    boxed.box("add", boxed.notes)
    boxed.spare(("keeper-a", "keeper-b"))
    half = boxed.place / "spare/keeper-a+keeper-b/keeper-a.age"
    sent = boxed.tmp / "sent.age"
    shutil.copy(half, sent)
    boxed.lose_the_state()
    public = boxed.box("ask", "smith--one").splitlines()[0]
    half.unlink()
    shutil.rmtree(boxed.account.base / "keeper-a/box/kept", ignore_errors=True)
    assert "is not there" in boxed.box("give", "smith--one", public, "keeper-b", member="keeper-a", code=1)
    one = boxed.box("give", "smith--one", public, "keeper-b", "--half", sent, member="keeper-a").splitlines()[-1]
    boxed.box("back", "smith--one", one, boxed.given("keeper-b", "keeper-a", public), boxed.tmp / "back")


def test_what_the_shared_folder_says_of_keepers_counts_for_nothing(boxed):
    for keeper in ("keeper-a", "keeper-b"):
        half = boxed.half_of(keeper).partition("=")[2]
        (boxed.place.parent / "keepers").mkdir(parents=True, exist_ok=True)
        (boxed.place.parent / "keepers" / keeper).write_text(f"{half}\n")
    (boxed.place.parent / "pairs").write_text("keeper-a keeper-b\n")
    assert "No spare is cut" in boxed.box("add", boxed.notes)
    boxed.save()
    assert not (boxed.place / "spare").exists()


def test_the_member_names_its_keepers_adds_pairs_and_ends_all(boxed):
    boxed.box("add", boxed.notes)
    boxed.spare(("keeper-a", "keeper-b"))
    said = boxed.spare(("keeper-c", "keeper-b"))
    assert "Spares: keeper-a with keeper-b, keeper-b with keeper-c." in said
    assert len(list(boxed.place.glob("spare/*/*.age"))) == 4
    one, two = boxed.half_of("keeper-a"), boxed.half_of("keeper-b")
    half = one.partition("=")[2]
    for words in ((one,), (one, one), (one, f"keeper-b={half}"), (one, f"smith--one={two.partition('=')[2]}"), (one, "keeper-b=age1")):
        boxed.box("spare", *words, code=1)
    assert "No spare is cut" in boxed.box("spare", "--none")
    assert not list(boxed.place.glob("spare/*/*.age"))


def test_a_pair_that_fails_is_named_and_hinders_nothing_else(boxed):
    boxed.box("add", boxed.notes)
    boxed.spare(("keeper-a", "keeper-b"))
    boxed.account.commons("down", program=boxed.plugin / "bin/commons")
    noted = json.loads((boxed.state / "box/box.json").read_text())
    noted["pairs"] = {"keeper-c+keeper-d": {"keeper-c": "--bad", "keeper-d": "--bad"}} | noted["pairs"]
    noted["cut"] = {}
    (boxed.state / "box/box.json").write_text(json.dumps(noted))
    shutil.rmtree(boxed.place)
    said = boxed.box("add", boxed.notes)
    assert "Spares: keeper-a with keeper-b." in said and "no spare for keeper-c with keeper-d" in said
    assert len(boxed.files()) == 1 and len(list(boxed.place.glob("spare/*/*.age"))) == 2


def test_a_half_that_names_another_member_is_refused(boxed):
    boxed.box("add", boxed.notes)
    boxed.spare(("keeper-a", "keeper-b"))
    shutil.copytree(boxed.place / "spare", boxed.place.parent / "mallory/spare")
    public = boxed.box("ask", "mallory").splitlines()[0]
    for keeper, other in (("keeper-a", "keeper-b"), ("keeper-b", "keeper-a")):
        assert "is not a half of mallory's key" in boxed.box("give", "mallory", public, other, member=keeper, code=1)
        assert not list((boxed.account.base / keeper / "box").glob("given/*"))


def test_nobody_else_can_read_the_public_key_that_files_are_locked_to(boxed):
    (programs,) = (boxed.account.home / ".local/share/commons/bin").iterdir()
    calls = boxed.tmp / "calls"  # the command lines, which every account of a machine can read
    (programs / "age").rename(programs / "age-itself")
    (programs / "age").write_text(f'#!/bin/sh\necho "$@" >>"{calls}"\nexec "{programs}/age-itself" "$@"\n')
    (programs / "age").chmod(0o755)
    boxed.bound(LOOK_SECONDS="0.1", QUIET_SECONDS="0.1")
    said = boxed.box("add", boxed.notes) + boxed.spare(("keeper-a", "keeper-b"))
    (boxed.notes / "diary.md").write_text("two\n")
    boxed.account.until(lambda: len(boxed.files()) == 2)
    public = (boxed.state / "box/key.pub").read_text().strip()
    opened = [boxed.age("-d", "-i", boxed.account.base / keeper / "box/keeper", give=(boxed.place / f"spare/keeper-a+keeper-b/{keeper}.age").read_bytes()) for keeper in ("keeper-a", "keeper-b")]
    assert [json.loads(half)["key"] for half in opened] == [hashlib.sha256(public.encode()).hexdigest()] * 2
    said += boxed.box() + boxed.box("check") + boxed.half_of("keeper-a") + (boxed.state / "box/watch.log").read_text()
    hook = [sys.executable, boxed.plugin / "hooks/session_start.py"]
    said += subprocess.run([*map(str, hook)], input=json.dumps({"cwd": str(boxed.account.work)}), capture_output=True, text=True, env=boxed.account.env(COMMONS_MEMBER="smith--one")).stdout
    boxed.lose_the_state()
    asked = boxed.box("ask", "smith--one")
    said += asked + boxed.box("give", "smith--one", asked.splitlines()[0], "keeper-b", member="keeper-a")
    said += boxed.box("back", "smith--one", *boxed.halves(), boxed.tmp / "back")
    shared = [file for file in (boxed.state / "common").rglob("*") if file.is_file()]
    places = {"what is printed": said, "a command line": calls.read_text(), "a name": str(shared), "a half": str(opened)}
    places |= {f"{file}": file.read_bytes().partition(b"\n")[2].decode("latin-1") for file in shared}  # the stand-in's first line, which age does not write, names the key
    assert "Your copy of the society's shared folder" in said and [where for where, text in places.items() if public in text] == []


def false_half(boxed, keeper):
    """A half of a key of the attacker's own, for the right member and pair, locked to the right keeper."""
    half = {"member": "smith--one", "pair": "keeper-a+keeper-b", "key": "0" * 64, "part": "00" * 74}
    return boxed.age("-r", boxed.half_of(keeper).partition("=")[2], give=json.dumps(half).encode())


def test_a_keeper_keeps_the_first_half_it_sees_by_itself_and_gives_that_one(boxed):
    boxed.bound(LOOK_SECONDS="0.1")
    boxed.box("add", boxed.notes)
    boxed.spare(("keeper-a", "keeper-b"))
    kept = [boxed.account.base / keeper / "box/kept/smith--one.keeper-a+keeper-b.age" for keeper in ("keeper-a", "keeper-b")]
    boxed.account.until(lambda: all(half.is_file() for half in kept))
    boxed.lose_the_state()
    public = boxed.box("ask", "smith--one").splitlines()[0]
    assert "now holds another half" not in boxed.box("give", "smith--one", public, "keeper-b", member="keeper-a")
    for keeper in ("keeper-a", "keeper-b"):
        (boxed.place / f"spare/keeper-a+keeper-b/{keeper}.age").write_bytes(false_half(boxed, keeper))
    assert "now holds another half" in boxed.box("give", "smith--one", public, "keeper-b", member="keeper-a")
    boxed.box("back", "smith--one", *boxed.halves(), boxed.tmp / "back")
    assert "first line" in (boxed.tmp / "back/notes/diary.md").read_text()


def test_a_spare_cut_anew_fits_the_halves_that_were_kept_before(boxed):
    boxed.box("add", boxed.notes)
    boxed.spare(("keeper-a", "keeper-b"))
    public = boxed.box("ask", "smith--one").splitlines()[0]
    one = boxed.given("keeper-a", "keeper-b", public)
    boxed.box("spare", "--none")
    shutil.rmtree(boxed.account.base / "keeper-b/box/kept", ignore_errors=True)
    boxed.spare(("keeper-a", "keeper-b"))
    other = boxed.given("keeper-b", "keeper-a", public)
    (boxed.state / "box/ask").rename(boxed.tmp / "ask")
    boxed.lose_the_state()
    (boxed.state / "box").mkdir()
    (boxed.tmp / "ask").rename(boxed.state / "box/ask")
    boxed.box("back", "smith--one", one, other, boxed.tmp / "back")


@pytest.mark.parametrize("by", ["keepers", "own key"])
def test_a_key_that_leaves_a_file_shut_is_not_taken_over(boxed, by):
    boxed.box("add", boxed.notes)
    boxed.spare(("keeper-a", "keeper-b"))
    boxed.lose_the_state()
    junk = "000002-20270101T000000Z-full.age"
    (boxed.place / junk).write_bytes(b"x")
    halves = boxed.halves() if by == "keepers" else []
    if by == "own key":
        (boxed.state / "box").mkdir()
        shutil.copy(boxed.tmp / "gone/key", boxed.state / "box/key")
    said = boxed.box("back", "smith--one", *halves, boxed.tmp / "back", code=1)
    assert f"{junk} did not open" in said and "nothing is set up" in said
    assert "first line" in (boxed.tmp / "back/notes/diary.md").read_text()
    assert not any((boxed.state / "box" / name).exists() for name in ("git", "key.pub", "files", *(["key"] if halves else [])))
    (boxed.place / junk).unlink()
    boxed.box("back", "smith--one", *halves, boxed.tmp / "again")
    assert (boxed.state / "box/git").is_dir()


def test_back_writes_nothing_into_the_shared_folder_or_the_state(boxed):
    boxed.box("add", boxed.notes)
    (boxed.tmp / "link").symlink_to(boxed.state / "common")
    for target in (boxed.state / "common/mine", boxed.state / "mine", boxed.tmp / "link/mine", boxed.account.base):
        assert "goes into no" in boxed.box("back", "smith--one", target, code=1)
    assert "goes into no" in boxed.box("back", "smith--one", "mine", code=1, cwd=boxed.state / "common")
    assert not (boxed.state / "common/mine").exists() and not (boxed.state / "mine").exists()


def test_a_name_in_a_locked_state_leads_to_no_other_folder(boxed):
    boxed.box("add", boxed.notes)
    boxed.lose_the_state()
    shutil.rmtree(boxed.place)
    boxed.place.mkdir()
    run = lambda *words, **more: subprocess.run(["git", "-c", "user.name=x", "-c", "user.email=x", *words], cwd=boxed.tmp / "false", check=True, capture_output=True, **more).stdout
    (boxed.tmp / "false").mkdir()
    run("init", "-q", "-b", "box")
    run("commit", "-q", "--allow-empty", "-m", json.dumps({"../outside": {"path": "/x"}}))
    run("bundle", "create", "-q", "../false.bundle", "refs/heads/box")
    half = boxed.age("-y", give=(boxed.tmp / "gone/key").read_bytes(), program="age-keygen").decode().strip()
    (boxed.place / "000001-20270101T000000Z-full.age").write_bytes(boxed.age("-r", half, give=(boxed.tmp / "false.bundle").read_bytes()))
    (boxed.state / "box").mkdir()
    shutil.copy(boxed.tmp / "gone/key", boxed.state / "box/key")
    assert "no name for a folder" in boxed.box("back", "smith--one", boxed.tmp / "in/back", code=1)
    assert not (boxed.tmp / "in/outside").exists()


def test_it_is_said_from_when_on_states_are_in_the_box(boxed):
    boxed.bound(BOX_BOUND="100_000", FILES_BOUND="1")
    (boxed.notes / "noise").write_bytes(os.urandom(45_000))
    boxed.box("add", boxed.notes)
    first = boxed.files()[0][7:23]
    assert f"go back to {first}" in boxed.box()
    for turn in range(2):
        wait_past(boxed, boxed.files()[-1][7:23])
        (boxed.notes / "noise").write_bytes(os.urandom(45_000))
        boxed.save()
    said = boxed.box()
    assert first < re.search(r"go back to (\w+)", said)[1] and "on this machine alone" in said


def test_two_machines_on_one_box_say_so_and_leave_each_others_spare(boxed):
    boxed.bound(LOOK_SECONDS="0.1", QUIET_SECONDS="0.2", TIDY_SECONDS="0.2")
    boxed.box("add", boxed.notes)
    boxed.spare(("keeper-a", "keeper-b"))
    there = boxed.new_machine()
    boxed.box("back", "smith--one", boxed.tmp / "back", **there)
    assert "nother machine" not in boxed.box()
    boxed.box("add", boxed.tmp / "back/notes", **there)
    boxed.account.until(lambda: "nother machine" in boxed.box())
    wait_past(boxed, time.strftime("%Y%m%dT%H%M%SZ", time.gmtime()))
    (boxed.notes / "diary.md").write_text("the old machine\n")
    boxed.account.until(lambda: "nother machine" in boxed.box(**there))
    boxed.spare(("keeper-a", "keeper-b"), **there)
    half = boxed.place / "spare/keeper-a+keeper-b/keeper-a.age"
    seen = set()
    for _ in range(20):
        seen.add(half.read_bytes())
        time.sleep(0.1)
    assert len(seen) == 1
    boxed.account.commons("down", program=boxed.plugin / "bin/commons")
    time.sleep(1)
    assert boxed.files()[0].startswith("000001-")  # what the other machine's file needs to open is not cleared
    boxed.account.commons("up", program=boxed.plugin / "bin/commons")
    said = boxed.box("back", "smith--one", boxed.tmp / "both")
    assert "does not descend" in said and (boxed.tmp / "both/notes/diary.md").read_text() == "the old machine\n"


def test_a_file_that_somebody_else_laid_is_named_and_hinders_no_spare(boxed):
    boxed.bound(LOOK_SECONDS="0.1")
    boxed.box("add", boxed.notes)
    boxed.spare(("keeper-a", "keeper-b"))
    junk = "000000-20200101T000000Z.age"
    (boxed.place / junk).write_bytes(b"x")
    boxed.account.until(lambda: junk in boxed.box())
    assert "nother machine" not in boxed.box()
    half = boxed.place / "spare/keeper-a+keeper-b/keeper-a.age"
    before = half.read_bytes()
    half.write_bytes(b"x")
    boxed.account.until(lambda: half.read_bytes() == before)


def test_the_watcher_goes_on_after_a_turn_that_failed(boxed):
    boxed.bound(LOOK_SECONDS="0.1", QUIET_SECONDS="0.1", AGAIN_SECONDS="0.3")
    boxed.box("add", boxed.notes)
    watcher, box = boxed.account.watches(), boxed.state / "box"
    box.chmod(0o500)
    try:
        (boxed.notes / "diary.md").write_text("while nothing can be written\n")
        boxed.account.until(lambda: "Permission denied" in (box / "watch.log").read_text())
    finally:
        box.chmod(0o700)
    boxed.account.until(lambda: len(boxed.files()) == 2)
    assert boxed.account.watches() == watcher


def test_it_is_said_when_the_watchers_turns_fail(boxed):
    boxed.bound(LOOK_SECONDS="0.1", QUIET_SECONDS="0.1", STALE_SECONDS="0.5", AGAIN_SECONDS="1")
    boxed.box("add", boxed.notes)
    (boxed.state / "box").chmod(0o500)
    try:
        (boxed.notes / "diary.md").write_text("while nothing can be written\n")
        boxed.account.until(lambda: "last whole turn" in boxed.box() and "Permission denied" in boxed.box())
    finally:
        (boxed.state / "box").chmod(0o700)
    boxed.account.until(lambda: "last whole turn" not in boxed.box())


def test_the_watcher_needs_nothing_of_the_plugins_folder_once_it_runs(boxed):
    boxed.bound(LOOK_SECONDS="0.1", QUIET_SECONDS="0.1")
    boxed.box("add", boxed.notes)
    boxed.plugin.rename(boxed.tmp / "plugin-gone")
    (boxed.notes / "diary.md").write_text("after the update\n")
    boxed.account.until(lambda: len(boxed.files()) == 2)


def test_the_watcher_clears_what_a_killed_program_left_unlocked(boxed):
    boxed.box("add", boxed.notes)
    boxed.account.commons("down", program=boxed.plugin / "bin/commons")
    left = boxed.state / "box/tmpabc/back/notes"
    left.mkdir(parents=True)
    (left / "diary.md").write_text("unlocked")
    boxed.box()
    boxed.account.until(lambda: not (boxed.state / "box/tmpabc").exists())


def test_a_watcher_outlasts_a_mere_look_at_its_lock(boxed):
    boxed.box("add", boxed.notes)
    boxed.account.commons("down", program=boxed.plugin / "bin/commons")
    with open(boxed.state / "box/watch.lock") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        words = [sys.executable, boxed.plugin / "bin/commons", "--as", "smith--one", "box", "watch", boxed.state / "box"]
        watcher = subprocess.Popen([*map(str, words)], env=boxed.account.env())
        time.sleep(0.5)
    boxed.account.until(lambda: boxed.account.watches() == watcher.pid or watcher.poll() is not None)
    assert watcher.poll() is None


def test_another_file_in_the_folder_does_not_touch_the_numbers(boxed):
    boxed.box("add", boxed.notes)
    (boxed.place / "999999-20270101T000000Z.age").write_bytes(b"x")
    (boxed.notes / "diary.md").write_text("two\n")
    boxed.box("add", boxed.notes)
    assert [name[:6] for name in boxed.files()] == ["000001", "000002", "999999"]


def test_an_old_file_under_a_newer_name_brings_no_old_state_back(boxed):
    boxed.box("add", boxed.notes)
    (boxed.notes / "diary.md").write_text("new\n")
    boxed.save()
    shutil.copy(boxed.place / boxed.files()[0], boxed.place / "000900-20270101T200000Z-full.age")
    boxed.lose_the_state()
    (boxed.state / "box").mkdir()
    shutil.copy(boxed.tmp / "gone/key", boxed.state / "box/key")
    boxed.box("back", "smith--one", boxed.tmp / "back")
    assert (boxed.tmp / "back/notes/diary.md").read_text() == "new\n"


def test_the_numbers_go_on_past_six_digits(boxed):
    boxed.box("add", boxed.notes)
    boxed.lose_the_state()
    (boxed.place / boxed.files()[0]).rename(boxed.place / "999999-20270101T000000Z-full.age")
    there = boxed.new_machine()
    boxed.box("back", "smith--one", boxed.tmp / "back", **there)
    for text in ("two\n", "three\n"):
        (boxed.tmp / "back/notes/diary.md").write_text(text)
        boxed.box("add", boxed.tmp / "back/notes", **there)
    boxed.box("back", "smith--one", boxed.tmp / "last", **there)
    assert (boxed.tmp / "last/notes/diary.md").read_text() == "three\n"


def test_after_a_recovery_add_waits_until_the_copy_is_in_sync(boxed):
    boxed.bound(SYNC_SECONDS="1")
    boxed.box("add", boxed.notes)
    there = boxed.new_machine()
    boxed.box("back", "smith--one", boxed.tmp / "back", **there)
    marker = boxed.tmp / "machine/commons/smith--one/home/not-in-sync"
    marker.touch()
    assert "not in sync" in boxed.box("add", boxed.tmp / "back/notes", code=1, **there)
    assert len(boxed.files()) == 1
    boxed.bound(SYNC_SECONDS="30")
    threading.Timer(1, marker.unlink).start()
    boxed.box("add", boxed.tmp / "back/notes", **there)
    assert len(boxed.files()) == 2


def test_past_the_bound_of_a_day_a_save_comes_once_an_hour_and_the_cause_is_named(boxed):
    boxed.bound(LOOK_SECONDS="0.1", QUIET_SECONDS="0.1", DAY_BOUND="100_000")
    boxed.box("add", boxed.notes)
    for turn in range(2):
        (boxed.notes / "restless.db").write_bytes(os.urandom(60_000))
        boxed.account.until(lambda: len(boxed.files()) == turn + 2)
    (boxed.notes / "restless.db").write_bytes(os.urandom(60_000))
    time.sleep(1.5)
    assert len(boxed.files()) == 3
    assert re.search(rf"once an hour.*{boxed.notes}/restless.db", boxed.box())
    noted = json.loads((boxed.state / "box/box.json").read_text())
    for laid in noted["day"]:
        laid[0] -= 3601
    boxed.account.commons("down", program=boxed.plugin / "bin/commons")
    assert len(boxed.files()) == 4  # the last one before the end waits for no hour


@pytest.mark.parametrize("broken", [("refs/heads/box", "refs/sent"), ("refs/heads/box",), ("refs/sent",)])
def test_a_ref_cut_to_nothing_is_set_back_from_the_locked_files(boxed, broken):
    boxed.box("add", boxed.notes)
    boxed.account.commons("down", program=boxed.plugin / "bin/commons")
    for ref in broken:
        (boxed.state / "box/git" / ref).write_bytes(b"")
    (boxed.notes / "diary.md").write_text("after the power cut\n")
    assert "yes: 2 of 2" in boxed.save()
    assert "set back from your own locked files" in boxed.box()
    boxed.box("back", "smith--one", boxed.tmp / "back")
    assert (boxed.tmp / "back/notes/diary.md").read_text() == "after the power cut\n"


@pytest.mark.parametrize("what", ["link", "file"])
def test_what_is_no_folder_in_the_boxs_place_is_refused(boxed, what):
    boxed.place.parent.mkdir()
    (boxed.tmp / "elsewhere").mkdir()
    boxed.place.symlink_to(boxed.tmp / "elsewhere") if what == "link" else boxed.place.write_text("x")
    assert f"{boxed.place} is no folder" in boxed.box("add", boxed.notes, code=1)
    assert not list((boxed.tmp / "elsewhere").iterdir())


@pytest.mark.skipif(sys.platform == "darwin", reason="its file system takes no such name")
def test_a_name_that_cannot_be_printed_is_printed_with_replacement(boxed):
    with open(os.fsencode(boxed.notes) + b"/\xff.key", "w") as file:
        file.write("x")
    assert "?.key is named like a key" in boxed.box("add", boxed.notes, PYTHONIOENCODING="utf-8:strict")


@pytest.mark.parametrize("before", [True, False])
def test_an_interrupted_back_can_be_done_again(boxed, before):
    boxed.box("add", boxed.notes)
    boxed.spare(("keeper-a", "keeper-b"))
    boxed.lose_the_state()
    halves = boxed.halves()
    program = boxed.plugin / "bin/commons"
    whole, step = program.read_text(), "os.replace(repository, box.git)"
    assert step in whole
    program.write_text(whole.replace(step, f"os._exit(9); {step}" if before else f"{step}; os._exit(9)"))
    boxed.box("back", "smith--one", *halves, boxed.tmp / "back", code=9)
    program.write_text(whole)
    boxed.box("back", "smith--one", boxed.tmp / "again")
    assert "Not saved here: notes" in boxed.box()
    assert "first line" in (boxed.tmp / "again/notes/diary.md").read_text()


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
