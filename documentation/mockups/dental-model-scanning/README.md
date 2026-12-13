# Dental study model scanning — focused wizard prototype

A static design for a possible BFD9010-driven 3D scanning workflow in BFD9000. It is
intended to be understandable without prior software training: one task at a time, large
instructions and one obvious main action. That is a design goal, **not a verified
usability or safe-handling claim**.

This mockup is an **illustrative example, not an authoritative specification**. It helps
communicate and discuss the operator workflow; implementation need not copy it. It may
contain design issues or omissions. In particular, the progress display, timing and
relationship to backend status may not be ideal and still need evaluation. Use the
agreed workflow goals and milestone scope to judge delivery, not exact visual or
behavioral conformity to this example.

Manual one-at-a-time STL/PLY uploads through Add Record remain sufficient for
[Milestone 1](../../architecture/milestone-1.md). This prototype does not make a working
driver an additional completion requirement. See
[data acquisition](../../architecture/data-acquisition.md).

## Open the prototype

Open [index.html](index.html) from a full checkout; it uses the application's existing
stylesheet elsewhere in the repository. No server, login or scanner is needed. If
local-file restrictions interfere, run from the repository root:

```sh
python3 -m http.server 8765 --bind 127.0.0.1
```

Open <http://127.0.0.1:8765/documentation/mockups/dental-model-scanning/> on that
machine. Stop the optional server with Ctrl+C; it serves checkout files on loopback.

All inventory is fictional. Scanning and saving are simulated; no scan file or archive
record is created. Progress is browser-local `localStorage`, not backend durability.
Storage may be unavailable or cleared, and local-file/HTTP origins need not share it.

## Focus and action hierarchy

- **Inside the wizard:** show only the current scanning task. Hide archive navigation,
  collection tables, location-changing controls and demo controls. Other work requires
  **Exit scanning** first.
- **Two operator steps:** **1 Prepare** includes placement, door closure and the Scan
  click; **2 Return** includes removal, returning the cast and the next/finish click.
  Scanning and Saving are smaller, unnumbered automatic stops between them, not extra
  operator tasks or places where the user can navigate away.
- **Progress along the line:** the moving dot can follow separate scan and save
  percentages when the relevant backend reports them. The demo uses explicitly labeled
  simulated percentages; outside-wizard demo controls can turn those off to show
  **Progress unknown**. Real progress must come from the backend, not elapsed-time
  guesses. A percentage is per operation, not a time estimate or whole-workflow score.
  Return is reached only after save confirmation, never merely a reported 100%.
- **Failures keep context:** Missing/Broken marks Prepare; save failure marks the small
  Saving stop. Exit, retry and resume retain the outstanding task or automatic phase.
  Stops are indicators, not buttons; completed/current/pending/attention states have
  word labels as well as color.
- **One obvious main action:** choose a location, scan the prepared model, wait for the
  job, or confirm return and move to the next model. Do not scatter equivalent routes
  around the screen.
- **Large essentials:** subject, encounter age, upper/lower jaw and Box/Layer stay
  together; instructions are short, numbered and paired with the positioning figure.
- **Problems are secondary:** a quiet “There's a problem” action opens Missing/Broken
  reporting. Those outcomes are not successful scans.
- **Upcoming models appear while waiting:** the timetable helps staff prepare while
  scanning, without competing with preparation/removal instructions in other steps.
- **Outside the wizard:** resume, choose another location when safe, or use separate
  demo controls. Entry-point placement in the real application is still undecided.

## Review flow

The names below are design labels, not promised routes or implementation identifiers.
[flow.mmd](flow.mmd) is the single Mermaid 11 flowchart source.

| Screen            | Operator task                                                                                                                                                                             |
| ----------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Entry             | Start Scan Dental Study Models or resume the known session. Application placement is provisional.                                                                                         |
| Location          | Enter Box and Layer for a new session. Resume bypasses this when already known.                                                                                                           |
| Prepare           | Match the lower/mandibular or upper/maxillary model to the subject and age. Follow the orientation figure, place the model, close the door, then Scan.                                    |
| Scanning / saving | Wait; prepare the Next models without loading another into the active scanner. A scan is not marked saved until saving succeeds.                                                          |
| Return            | Wait for safe-to-open, remove the model and return it to its labeled Box/Layer. Confirm return to continue, or finish through the exit path.                                              |
| Problem           | Record Missing/Broken with the identity and reason; retain it separately and move to the next eligible model. Save failure offers retry of the existing capture, not another acquisition. |
| Done / unknown    | Distinguish an exhausted sample queue from a location with no demo inventory. Exit before selecting another location.                                                                     |

Exit preserves the outstanding task. Exiting a completed scan must not bypass removal
and return: resume restores that task unless return was explicitly confirmed. Exiting an
active job is not cancellation; resume reconciles the existing simulated job rather than
starting another scan.

## Fictional inventory and draft physical guidance

Sample locations are Box A / Layer 2 (R190, both arches at 11y1m and 12y1m) and Box B /
Layer 1 (R190, both arches at 13y1m). Other locations have unknown demo inventory, not
an inferred empty physical box. Queue order is illustrative.

Placement uses a **round scanner table** with its notch toward the operator. The cast
silhouette switches with the requested jaw: a rounded anterior base for the
lower/mandibular model and an angular, pointed anterior base for the upper/maxillary
model. This distinction follows the trimmed-cast reference, not a generic tooth-arch
outline.[1] The model's front faces the operator in both drawings.

The figure and all physical-handling instructions are **draft, not an approved SOP**.
Check the schematic against this collection's actual casts and scanner before use.
Scanner-specific positioning, safe-to-open behavior and handling must be validated. No
instructional GIF/video or interlock is supplied. Reducing software complexity does not
remove the need for approved physical guidance.

## Current backend progress boundary

The checked source does not yet expose scan or save percentages. BFD9010's
[`POST /Device/{id}/$scan`](https://github.com/bolton-brush/BFD9010/blob/4b851a2cecb0b4d0e22ca8df8423b4f51fbfcd5a/BFD9010/BFD9010.FhirApi/FhirServerConfiguration.cs#L254-L300)
waits for capture and returns a completed Bundle or error; internal scanner status
changes are not a percentage/job-status API. BFD9000 likewise awaits scan and record
save responses. FHIR usage alone does not provide progress telemetry.

A future driver/backend contract needs explicit phase, optional percentage and job
identity before this UI can show measured progress. Keep unknown progress honest; 100%
does not replace a successful storage response.

## Intended integration contract — not implemented here

Save sessions and job identities server-side. Bind results to the exact model and
attempt, reconcile uncertain jobs on resume, and make retries idempotent. Separate
acquisition from successful record/DICOM storage. Persist missing/broken outcomes
without erasing the model from the inventory. Navigation must not silently cancel
hardware or allow a second overlapping acquisition. Changing location requires a
resolved job and safe physical handling.

## Review questions and acceptance

- Can a new operator identify the correct model and next action without explanation? Run
  observed novice walkthroughs before claiming this is established.
- Are the primary action and identity readable at the actual scanner workstation, and is
  the main action visible without scrolling at the intended screen size?
- Where does the real entry live, how is inventory ordered, and which exceptions need a
  later revisit?
- Who validates the figure, handling text and any media for the actual scanner?
- Exercise start, resume, scan/save, return, exit while running, failure/retry,
  Missing/Broken, exhausted/unknown location and location change after exit.

Real driver, backend durability and saved-record behavior require separate integration
checks. Browser-local simulation does not establish them.

## Sources

[1]
https://www.augusta.edu/dentaltable/pdfs/patientexam/1-12-3TrimmingandMarkingStudyCasts.pdf
— Study Casts: Trimming and Marking
