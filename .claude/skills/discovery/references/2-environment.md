# Phase 2 — Environment

Check the defaults in `AGENTS.md`. Only discuss what needs to change.

1. **Development system** (form). Default: WSL2. Look for: a display server for a GUI, direct
   hardware access (USB, camera, audio), Windows-only SDKs, Docker inside WSL. If hardware is
   involved, ask whether it is needed while developing or only at runtime.
2. **Where it runs** (form). Default: Windows desktop.
   - Browser (WASM/Pyodide): no threads or subprocesses, limited files and network, many
     packages missing. Say this clearly; it affects almost everything.
   - Linux server: paths, services and permissions differ from the default.
   - Several systems: test on each, and avoid system-specific APIs.
   - ArcGIS Pro: Python version fixed by the Pro release, limited control of packages.
   - Cloud or container: different packaging and configuration.
3. **Language and version** (form). Default: Python 3.11+. Ask about fixed versions. If it is
   not Python, get the package manager, test command and lint command (for Go: `go test ./...`
   and `go vet ./...`). Record that the Python rules do not apply. Tell the user that these
   commands ask for approval each time, and that they can allow them in
   `.claude/settings.json`.
4. **Package manager** (form). Default: `uv`. Some geospatial packages (GDAL, rasterio, fiona)
   may need conda. If so, record which, and whether `uv` can handle the rest.
5. **Key packages** (open). For each: is it on PyPI, does it have compiled parts, are there
   version limits, does it work where the project runs?

Keep for the plan: changed settings with reasons, packages, test and lint commands.
