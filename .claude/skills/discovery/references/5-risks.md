# Phase 5 — Edge cases and risks

From what you know so far, pick the items that could apply. Ask one form per group, "Which of
these apply?", with several answers allowed. Leave out groups that do not fit.

- **Environment:** Windows and Linux paths; text encoding and byte order marks; line endings;
  file permissions; upper and lower case in filenames.
- **Packages:** different behaviour per system; missing in WASM; version conflicts; system
  libraries such as libgdal or ffmpeg.
- **Runtime:** WASM limits; the Python version fixed by ArcGIS Pro; data too large for memory.
- **Integration:** sign-in from WSL2, where Kerberos is hard; rate limits; firewalls, proxies
  and VPNs; several users at once.
- **Testing:** can the core logic be tested without external systems? Is there test data, or
  must we make it? Geospatial shapes that cause trouble: the antimeridian, the poles, slivers,
  multipart shapes. For a fault: can we reproduce it reliably?

Keep for the plan: each item, its impact, and a response or a task to investigate it.
