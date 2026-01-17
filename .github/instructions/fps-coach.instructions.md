---
applyTo: "**"
---

Context: We are building a Python desktop app to visualize Valorant A/D strafing timing.
Tech: Python 3.11+, PySide6 (Qt), QPainter-based rendering, QTimer at ~60fps.
Key goals:

- Capture A and D keydown/keyup with high precision timestamps (time.perf_counter).
- Build hold segments (bars) per key, plus keydown dot markers.
- Render infinite-scrolling timeline with two lanes (A orange, D blue), dark theme, grid, second ticks.
- Maintain performance: prune data older than 20–30s.
  Constraints:
- No web tech. No heavy UI frameworks besides PySide6.
- Prefer single-file prototype first, then refactor to modules.
- Avoid DOM-like per-item widgets; draw with QPainter.
- Handle key repeat, focus loss, missing keyup.
  Defaults (editable constants):
- CLEAN_OVERLAP_MS = 5
- CLEAN_GAP_MS = 25
  Deliverable expectation:
- Working runnable app from VS Code with clear run steps and requirements.
  When you write code:
- Always include imports, a main guard, and minimal comments.
- Keep state in dataclasses where appropriate.
- Provide incremental steps: “Add input capture” → “Add segment builder” → “Add renderer” → “Polish + prune”.
  If something is OS-dependent, mention it and implement a safe fallback.
