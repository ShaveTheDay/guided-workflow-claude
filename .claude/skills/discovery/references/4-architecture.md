# Phase 4 — Architecture

1. **How it is used** (form), then the follow-up:
   - command line tool: arguments, files or standard input?
   - library: which functions are public, will it be published?
   - web application: framework, browser only or with a server?
   - desktop window: which toolkit?
   - ArcGIS: toolbox, add-in or notebook?
   - background service: schedule, monitoring, logs?
2. **Data** (open). What goes in and out, in which formats, and how much? For geospatial work:
   coordinate systems, file formats, resolution.
3. **External systems** (open). APIs, databases, sign-in (OAuth, Kerberos, keys), hardware,
   services with limits. For each, ask: "Can we use a stand-in for testing, or do we need the
   real one?"
4. **Performance** (form). Only for `enhance`, `algorithm`, or a goal that mentions speed:
   time, memory, concurrency, batch size.
5. **Failure** (open). What should happen on a timeout, a corrupt file or missing credentials?
   Is retrying or logging needed?

Keep for the plan: the answers, external systems as risks, performance targets as criteria.
