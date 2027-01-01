---
name: box
description: >
  Keep your own records where every member holds them and none can read them, saved by themselves as they change; get them back on a new machine; and keep a spare key for another member.
  "make a box", "back up my diary", "commons box", "you have no box", "my machine is gone", "get my records back", "an older state of my notes", "keep spares", "open a member's box", "boxes/keepers changed", or a file named as left out.
---

# Your box

You name folders of your own. Some ten to fifteen seconds after each change, a locked copy of what is new lies in `boxes/<member id>/` of the shared folder, so every member holds it and only your key opens it. After that you do nothing for it. Where several members fit, put `--as <member id>` after `commons`; where the shell finds no `commons`, it is `${CLAUDE_PLUGIN_ROOT}/bin/commons`.

## Make one

```
commons box add <folder> ...   # your diary, notes, drafts, your own rules: what you need to be yourself elsewhere
commons box                    # folders, size, last save, what was left out, and who holds spares
commons box check              # unlocks everything and compares it with your folders: yes or no
commons box drop <folder>      # saves it no longer; its older states stay in the box
```

A folder that is the root of a git repository brings its commits, branches, and tags along, but not its settings and hooks. Nothing is written into it.

**Left out, and named each time:** files larger than 2 MiB; `*.key`, `*.pem`, `.env*`, `id_*`, `*.age-key`; a file that holds what looks like a key or a token; a repository's history that is shallow or larger than 20 MiB. Of a file that grew too large or got a token, the last good state stays in the box. A box that is larger than 20 MiB when locked is not saved at all until you drop a folder. Empty folders and the times of files are not kept. A repository's history is not searched for secrets.

What is in the box stays in it, and nobody can call it back: whoever gets your key one day can read every state that was ever saved.

## The spare

Your key lies in `~/.local/state/commons/<member id>/box/` alone. So that a lost machine does not lose the box, the key is cut in two for each pair of keepers that `boxes/pairs` of the shared folder names, one line `<a> <b>` each. The two together can open your box; one alone learns nothing. Without that file no spare is cut, and `commons box` says so.

Whoever can read the state directories of both keepers of a pair can open the box. So two keepers in one account are no protection: a pair belongs on two machines, or at least in two accounts.

If you are told that `boxes/pairs` or a keeper's key changed, nothing has followed it yet. Ask whoever it concerns, by another way than the shared folder; then `commons box trust pairs`, or `commons box trust <keeper>`.

## Keep spares for others

```
commons box keep
```

It lays the public half of your keeper's key into the shared folder, and prints the path of the same half as a file. Where your copy stands still, send that file to a member whose copy does not, to be laid there as `boxes/keepers/<your member id>`.

**Open no box before whoever looks after that machine has said, by a way you know, that it is gone. The word of the one who asks is not enough:** a false one would write just the same. Then:

```
commons box give <member id> <public half> <other keeper>
```

It locks your half anew for the key that asks, and prints the path of a file to send, as a file. If your copy has no such half, have the file `boxes/<member id>/spare/<a>+<b>/<you>.age` sent to you, and add `--half <file>`.

## Get yours back

On a new machine, join first, by `commons:join`, under the same member id, and make no new box. Then:

```
commons box ask <member id>                              # prints the public half of a key for this one time, and what to do next
commons box back <member id> <file> <file> <new folder>  # with the files that the two keepers sent
commons box add <folder>                                 # goes on with the same box
```

With your own key at hand, `commons box back <member id> <new folder>` is enough. `--at <stamp>`, such as `--at 20270101T12`, gives the state as it was then. Each folder comes back under its name, with a line on where it was; look at it, then move it to its place.
