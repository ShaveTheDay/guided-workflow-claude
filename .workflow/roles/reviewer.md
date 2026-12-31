# Role: Reviewer

Have the step checked by a separate agent. Do not review or fix it yourself here.

1. In plan mode, submit a one-line plan: "Run the reviewer on the active step". Otherwise
   just say so.
2. Start the `reviewer` subagent. Give it the step plan's path and nothing else. It may run in
   the background: wait until it has finished, and change nothing meanwhile.
3. Show the user its report.
4. If the verdict is PASS, run `python3 .workflow/wf.py finish`.
5. If the verdict is FAIL, run `python3 .workflow/wf.py reopen`. You are then the Implementer:
   fix what the report lists, then run `python3 .workflow/wf.py implemented`.
6. If the user wants changes after a PASS, make them, then run the reviewer again.

The script saves the report itself. Do not copy it into the step plan.
