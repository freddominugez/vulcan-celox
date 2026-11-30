# Testing

`bash scripts/validate.sh` is the single sensor: **its exit code decides**.

## What validate.sh runs

| Step | Checks |
|------|--------|
| `compileall` | Python syntax |
| Manual comparison | `docs/pt-BR/user-guide.md`, `docs/en/user-guide.md` and `docs/es/user-guide.md` equal what `scripts/manual_md.py` generates |
| `unittest` | Full suite, on the current Python and on the system's Python 3.9 |
| `--selftest` | tkinter fallback, also with a fake Lerd and the panel down |
| Bundle build | `swiftc`, `plutil`, the icon |
| Native snapshot | Real app rendering routes to PNG |
| Screens with a fake Lerd | Selectors start as errors and clear only when they appear |
| Typed text survives | Composer fields while the site list changes |
| Window confined | Window stays on the app origin |
| Hostile folder | The server does not import modules from the current folder |
| Installation | Install into temporary folders |

When `validate.sh` fails, before deleting its temporary folder it copies each `home-*`'s `logs/`, `lerd-api.err` and the captures to `${VULCAN_VALIDATE_FALHA:-$TMPDIR/vulcan-validate-falha}`, prints `logs preservados em <folder>`, the end of `servidor-erro.log` and any `vulcan_celox` processes left. The folder is replaced on each failure; on success nothing is left. The exit code does not change. On GitHub Actions the macOS job uploads that folder as an artifact when it fails. To check the path, `VULCAN_VALIDATE_FALHAR_APOS_SNAPSHOT=1` (test only) forces a failure right after the first native snapshot.

`bash scripts/test_linux.sh` runs the suite in a `python:3.9-slim` container (podman or docker). GitHub Actions also builds the Linux packages, checks the hashes and installs the `.deb` on Ubuntu 22.04.

`bash scripts/sensores_linux.sh` opens the Linux GTK shell in a real WebKit2GTK window through the hidden sensor mode of `desktop_linux.py` (`--route`, `--size`, `--wait`, `--eval`, `--snapshot`, with exits 0, 1, 2 without GTK, 3 JavaScript error and 4 outside the origin, as on macOS). It checks the main routes, a deliberate JavaScript error, the Code screen, the focus in a detached terminal (N9), the Codex composer at 900x480 (N14) and `SIGTERM` in the GTK window and in browser mode. On GitHub Actions the `gtk-sensors` job runs it on Ubuntu 24.04 under `dbus-run-session -- xvfb-run`; on a Linux desktop, just run `bash scripts/sensores_linux.sh`. Helpers shared by both sensors live in `scripts/sensores_comum.sh`.

## Principles

- **The sensor decides, not the author.** A contract item is done when its sensor is green.
- **Fail first.** A fix starts with a test that reproduces the defect and fails.
- **Do not weaken tests.**
- **Real fixtures.** `tests/fixtures/agents/` holds anonymized real sessions from Claude Code and Codex, plus synthetic cases marked as such.
- **Never touch the real world.** Tests use `VULCAN_CELOX_HOME`, `tests/tools/fake_lerd_api.py` and `tests/tools/fake-lerd`. They never read the real `~/.claude` or `~/.codex`, and they never touch the real Lerd.
- **Guard the guards.** A sensor that passes without verifying anything is a defect. Snapshot scripts carry a mark that fails if the script did not run.

## End-to-end acceptance

`tests/test_aceite_pareamento.py` walks the path tab, session, prompt with a real PTY, a real shell and a fake `claude` executable that writes a session. It does not run the real agents, since that would use quota and write to real folders.


## Writing a test

Use `unittest`, the standard library only. For anything that runs a process, use `FakeRunner`. For a screen, add a route with selectors to `validate.sh`. Server tests in `tests/` use a base class that starts a real server on a free port with a temporary data folder.
