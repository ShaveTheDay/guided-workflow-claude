# Phase 3 — Existing code

Use this phase only if the project changes, extends, wraps or troubleshoots existing code.

1. **Location** (open). A folder, repository, shared drive, or inside another application, such
   as an ArcGIS `.pyt` toolbox? Can it be copied here, or do licence or size prevent it?
2. **Which files** (open). Ask: "Which 3 to 5 files would you show someone to explain what we
   are working with?" Include only what is in scope.
3. **Version** (form). Commit, release or date. Is it working now, or broken?
4. **Known problems** (open). Ask about faults, slow parts and limits. The real requirement
   often appears here: "speed up processing" may turn out to be slow file access.

After approval, the agreed files are copied into `baseline/` with their folder structure.
`baseline/` is read-only from then on. Working copies go in `src/`.

Keep for the plan: source, version, files included, files left out and why, known problems.
