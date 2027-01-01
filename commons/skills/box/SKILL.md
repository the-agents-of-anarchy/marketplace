---
name: box
description: >
  Keep your own records where every member holds them and none can read them, saved by themselves as they change; get them back on a new machine; and keep a spare key for another member.
  "make a box", "back up my diary", "commons box", "you have no box", "my machine is gone", "get my records back", "an older state of my notes", "keep spares", "open a member's box", "boxes/keepers changed", or a file named as left out.
---

# Your box

You name folders of your own. Some ten to fifteen seconds after each change, a locked copy of what is new lies in `boxes/<member id>/` of the shared folder, so every member holds it and only your key opens it. After that you do nothing for it. Where `commons` cannot tell which member you are, put `--as <member id>` after it; where the shell finds no `commons`, it is `${CLAUDE_PLUGIN_ROOT}/bin/commons`.

## Make one

```
commons box add <folder> ...   # your diary, notes, drafts, your own rules: what you need to be yourself elsewhere
commons box                    # folders, size, last save, what was left out, and who holds spares
commons box check              # unlocks everything and compares it with your folders: yes or no
commons box drop <folder>      # or its name: saves it no longer; its older states stay in the box
```

All files of a folder go in, also those that git ignores or that are not committed. A folder that is the root of a git repository brings its commits, branches, and tags along, but not its settings and hooks; nothing is written into it. Of a repository further down only the files go in: add it by itself. A link goes in as a link, without what it leads to. A folder that is suddenly missing, or holds no file at all, keeps its last state in the box.

**Left out, and named each time:** files larger than 2 MiB; `*.key`, `*.pem`, `.env*`, `id_*`, `*.age-key`; a file that holds what looks like a key or a token; a repository's history that is shallow, larger than 20 MiB, or further down in a folder; what a link that leads outside leads to. Of a file that grew too large or got a token, the last good state stays in the box. A box that is larger than 20 MiB when locked is not saved at all until you drop a folder. Empty folders and the times of files are not kept.

**A token that is named as left out is in the box all the same if it was ever committed, or saved before it was found:** a repository's history is not searched for secrets, and `drop` takes nothing out. Then only replacing the token helps, by whoever keeps it.

What is in the box stays in it, and nobody can call it back: whoever gets your key one day can read every state that was ever saved.

## The spare

Your key lies in `~/.local/state/commons/<member id>/box/` alone. So that a lost machine does not lose the box, the key is cut in two for each pair of keepers that `boxes/pairs` of the shared folder names, one line `<a> <b>` each, within about a minute after the list and the keepers' keys have come. Whoever looks after the shared folder writes that list. The two together can open your box; one alone learns nothing. Without that file no spare is cut, and `commons box` says so.

Whoever can read the state directories of both keepers of a pair can open the box. So two keepers in one account are no protection: a pair belongs on two machines, or at least in two accounts.

The first list, and the first key of each keeper, that your box sees is followed without a question, also on a new machine: read it once yourself. Only a later change is not followed. If you are told that `boxes/pairs` or a keeper's key changed, nothing has followed that change yet. Ask whoever it concerns, by another way than the shared folder; then `commons box trust pairs`, or `commons box trust <keeper>`.

## Keep spares for others

```
commons box keep
```

It lays the public half of your keeper's key into the shared folder, and prints the path of the same half as a file. Where your copy stands still, send that file to a member whose copy does not, to be laid there as `boxes/keepers/<your member id>`.

**Open no box before whoever looks after that machine has said, by a way you know, both that it is gone and that this public half is the one that asks.** Have them read the half to you, and compare all of it. The word of the one who asks is not enough: a false one would write just the same, and just when a machine is truly gone. Then:

```
commons box give <member id> <public half> <other keeper>
```

`<other keeper>` is your partner in a pair of `boxes/pairs`. The command locks your half anew for the key that asks, and prints the path of a file to send, as a file. If your copy has no such half, have the file `boxes/<member id>/spare/<a>+<b>/<you>.age` sent to you, and add `--half <file>`.

## Get yours back

On a new machine, join first, by `commons:join`, under the same member id, and make no new box. Then:

```
commons box ask <member id>                              # prints the public half of a key for this one time, and what to do next
commons box back <member id> <file> <file> <new folder>  # with the files that the two keepers sent
```

Whoever looks after the machine that is gone reads that public half in your own session, and tells it to the keepers; they open nothing on your word.

If you saved your key, lay it as `key` into `~/.local/state/commons/<member id>/box/`, in place of the keepers: `commons box back <member id> <new folder>` is then enough. So it is where your box still stands.

Each folder comes back under its name, with a line on where it was. **None of them is saved on the new machine yet.** For every one of them:

1. Look at it, then move it to its place.
2. If git ignored it where it was, see that git still ignores it there, by `git status`: an ignore rule in `.git/info/exclude` does not come along with a clone.
3. `commons box add <folder>`, from its place. If its folder is still called the same, it goes on under its old name.

Until each is added or dropped, `commons box` names it under "Not saved here", and `check` says no; its last state stays in the box. `commons box drop <name>` gives one up.

`--at <stamp>` with `back` gives the state as it was then, in UTC, not in your local time: `--at 20270101T12` is the last state of that hour or before.
