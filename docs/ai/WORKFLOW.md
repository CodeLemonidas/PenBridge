# PenBridge agent workflow

## Architecture

- src/bridge.py provides the local HTTP server, pairing, session management and Windows synthetic pen input.
- src/pad.html provides the Safari pairing and drawing interface. Input and optional JPEG preview use separate requests.
- src/screen.py provides optional primary-monitor capture.
- src/PenBridge.ps1 provides the Windows UI. src/PenBridgeLauncher.cs starts it and supports the single-file distribution.
- desktop-assets/ and web-assets/ contain runtime assets. Preserve their provenance in docs/THIRD-PARTY-NOTICES.md.

## Invariants

- Apple Pencil uses Windows PT_PEN, including pressure and tilt. Keep pen input independent of image capture.
- Keep the pen-only mode, pairing code, client-bound session, timeout and server-side release on disconnect.
- Select only active physical adapters with private IPv4 addresses. Keep loopback dry-run separate.
- PenBridge 1.0 uses HTTP in a trusted home LAN. Preserve bind scope, origin and host checks. Do not expose it directly to the internet or log secrets or frames.
- Change as little as needed, and keep source, docs and release content in sync.

## Verification

Run the following inside the project with the runtime prepared as described in docs/BUILD.md:

    .\runtime\python.exe -B -X utf8 -m unittest discover -s tests
    node tests/test_pad.js
    node tests/test_preview.js

Use tools/build_release.py to rebuild both Windows distributions and checksums. Distinguish automated tests, Windows GUI checks, and behavior still to verify on a physical iPad. A failed or skipped check does not establish compatibility.

Follow docs/BUILD.md for the tracked paths and release checklist. Keep backups, attachments, cache, runtime dependencies and built executables out of Git. Publish to a remote or change repository visibility only when the user requests it.
