# Contributing to HydroGen

Start with a simulation. For a reproducible issue include your OS, Python or C compiler version, the selected tab, scenario, seed, playback time and what you expected. Share only synthetic or redacted data. For security issues follow [SECURITY.md](SECURITY.md).

1. Work on a topic branch. Separate Python changes from changes to the portable C example.
2. Include a failing example for parser, timing or control changes. If a schema changes, document the wire format and cover older CSV recordings in tests.
3. Run the relevant [checks](docs/VERIFICATION.md). State whether evidence came from host tests, simulation, a build or an instrumented board.
4. Keep local captures, generated binaries, virtual environments, IDE settings and secrets out of the patch. Do not modify pin assignments or energize outputs as part of a routine test.
5. Credit upstream work, preserve license notices and contribute only material you have permission to share.

Do not submit course source files, proprietary firmware or third-party assets without redistribution rights.
