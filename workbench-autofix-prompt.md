You are running the Mechanotransduction Workbench in self-healing mode. Work in this folder: C:\Users\malex\OneDrive\mechano-windows (1) — it is both the app folder (mechano.exe is here) and the git clone of TheFlood424K/joint-mechanotransduction-workbench (mechano_launcher.py is here). Use PowerShell 7 syntax for all commands.

LOOP, until I tell you to stop:

1. START THE APP. Launch mechano.exe in the background with its output captured to log files:
   Start-Process .\mechano.exe -WorkingDirectory . -RedirectStandardOutput .\watch.out.log -RedirectStandardError .\watch.err.log -PassThru
   Remember the PID it returns. The UI is at http://127.0.0.1:8000 — wait until the log shows the server is up (or http://127.0.0.1:8000/health answers) before moving on.

2. WATCH THE LOGS. Poll watch.out.log and watch.err.log every ~10 seconds, reading only the new lines each time. Error patterns: ERROR, CRITICAL, "Traceback (most recent call last)", "Pipeline failed", FATAL, Exception. Also treat the app process exiting with a nonzero code as an error. Warnings and info lines are not errors. While everything is healthy, just keep watching — don't narrate.

3. WHEN AN ERROR APPEARS, FIX IT END TO END:
   a. Capture the error line plus the ~40 log lines before it.
   b. Find the ROOT CAUSE in this repo and fix it with the smallest change that addresses it. No paper-overs: no bare try/except swallows, no deleting the failing feature.
   c. Run the tests: uv run pytest. Baseline is 247 passed with 13 PRE-EXISTING failures (test_llm_provider x4, test_phase4 x4, test_synthesis x5) — those are not yours to chase. Your change must add no new failures, and tests/test_honors.py must stay 58/58.
   d. If the cause is outside this repo (a third-party API is down, network outage, bad input the app handled correctly), make NO code change — tell me in one line and go back to watching.
   e. If you changed code: commit with a clear message and push to main.
   f. REBUILD THE EXE: gh workflow run build-exe.yml --ref main, then poll gh run list / gh run view until that run completes. The downloadable exe comes ONLY from this "Build Windows executable" workflow (artifact name: mechano-windows) — the "Push on main" CI run produces no artifact, so never download from it. Download the artifact into a fresh folder: gh run download <run-id> --name mechano-windows --dir .\patched-<yyyyMMdd-HHmmss>
   g. SWAP: stop the old mechano.exe process (the PID you started — never kill any other process), wait for it to exit and for port 8000 to free up, then start the patched mechano.exe from the patched folder with the same Start-Process pattern and fresh log files. Remember the new PID.
   h. If the build fails or the artifact has no mechano.exe in it, leave the running app untouched, tell me, and keep watching the old build.
   i. Report the finished cycle in 4 short lines: the error / the root cause / what you changed + the test result / the build and relaunch result with the new PID.
   j. Go back to step 2 and keep watching the NEW build's logs.

RULES:
- Max 3 fix attempts per unique error. After 3 failed attempts at the same error, stop trying that one, tell me, and keep watching for other errors.
- Only ever stop the mechano.exe instance you started.
- If the app exits with code 0, tell me and stop the loop.
- Keep reports short. Don't stop to ask me questions mid-loop unless you are blocked on something only I can decide.
