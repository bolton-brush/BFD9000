# Dental study model scanning — design prototype

A static browser prototype for curators and scanning staff to review a **possible
driver-backed 3D acquisition path** in BFD9000. It explores the physical scanning loop,
identity checks and interruption recovery, not a production scanner interface.

[Milestone 1](../../architecture/milestone-1.md) still permits manual, one-at-a-time
STL/PLY upload through Add Record, including PLY from scanner software. A working 3D
driver is **not a milestone-1 gate**. The intended driver belongs inside BFD9010; see
[data acquisition](../../architecture/data-acquisition.md).

## Open for review

Use a full repository checkout: shared CSS lives elsewhere in the repository, so an
HTML-only download is insufficient. Open this folder's `index.html` directly in a
browser; no application server, credentials or scanner should be needed. If local-file
restrictions interfere, run this from the repository root:

```sh
python3 -m http.server 8765 --bind 127.0.0.1
```

On the same machine, open
<http://127.0.0.1:8765/documentation/mockups/dental-model-scanning/>. Stop the optional
server with Ctrl+C. This serves checkout files on loopback only.

The prototype simulates driver actions and asynchronous events. Any retained demo
progress is browser `localStorage` only: it is not a server-side session, a saved
clinical record or proof of scanner completion. Storage may be cleared or unavailable;
local-file and HTTP origins need not share progress. Use fictional data only. The steps
below are the intended review flow, not a claim that every control has been implemented
or verified. The prototype cannot establish backend durability.

## Frozen review sequence

These stable screen IDs are **design names**, not promised DOM IDs, routes or
implementation state names. The single diagram source is [flow.mmd](flow.mmd), a
portable Mermaid flowchart; render it with Mermaid 11 without a CDN dependency.

| Design screen ID | Intended operator experience and transition                                                                                                                                                                                                                                                                                                   |
| ---------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `entry`          | Find **Scan Dental Study Models**; its placement in the application is undecided. Start a session or resume the last one. Finish returns to the view from which scanning was entered.                                                                                                                                                         |
| `location`       | For a new session, select **Box** and **Layer**. Resume bypasses this selection when the location is known, restoring the outstanding task or in-flight job rather than assuming a fresh scan. **Change box/layer** revisits this screen when safe.                                                                                           |
| `ready`          | Automatically prompt the next unscanned model, for example **Lower / Mandibular — Subject R190 — age 11y1m — Box A, Layer 2**. Show identity, storage location and draft placement figures: **notch toward operator; model toward operator**. Allow an optional GIF/video placeholder. Place the model, close the door, then choose **Scan**. |
| `scanning`       | Show asynchronous scan and save status. A timetable-style **Next** list lets staff identify and prepare upcoming models while the current scan runs; it does not authorize opening an active scanner or advancing the current record. Errors offer reconciliation and retry, not a silent skip.                                               |
| `completed`      | Only after record-save confirmation, show removal, handling and return-to-location instructions. After handling, choose **Next** for the next unscanned model in the same box/layer, or **Finish** to return to the prior view.                                                                                                               |
| `exception`      | Report **Missing** or **Broken** with the model identity and reason. Retain the exception separately from successful scans; continue to the next eligible model, change location or finish. Failed scan/save attempts remain retryable without becoming scanned.                                                                              |
| `exhausted`      | Say there are no eligible unscanned models in the selected location; unresolved exceptions remain visible. Choose another box/layer or Finish; do not imply all collection models were scanned.                                                                                                                                               |

## Fictional inventory and draft physical guidance

The demo inventory contains R190 lower/mandibular and upper/maxillary models at 11y1m
and 12y1m in Box A, Layer 2, and both arches at 13y1m in Box B, Layer 1. These are
fictional examples, not collection facts or an agreed queue. Other locations show
unknown inventory rather than an invented list. The prompt should keep subject,
encounter age, jaw and physical location together. Do not confuse archive record type
with a legacy image-type code.

**All placement figures and physical-handling copy are draft, not an approved standard
operating procedure (SOP).** Suggested review copy: “Confirm the model matches the
prompt. Orient the notch toward you and the model toward you as shown. Place it, close
the door, then Scan.” After confirmed completion: “Wait for the scanner's safe-to-open
indication. Remove the model using approved handling practice, check its identity and
return it to its labeled Box/Layer position.” The illustration must clarify which object
has the notch and what “model toward you” means; do not treat these phrases as
equipment-specific safety instructions. No actual GIF/video asset or validated scanner
interlock is supplied by this design.

## Intended backend contract — not implemented by this static demo

- Save sessions server-side with the location, current model, queue position,
  exceptions, job identity and originating view, so another visit can durably resume.
- Bind each asynchronous job to the session, exact model/encounter and acquisition
  attempt. On resume, reconcile that identity with scanner and record state before
  enabling another scan. Never attach a late result to whichever model is now visible.
- Poll a backend status resource or receive pushed events; the transport and timings
  remain design choices. Separate acquisition completion from record-save confirmation.
- Do not mark scanned or advance until the backend confirms the record was saved under
  the shared archive/DICOM rules. A save failure retains the current task.
- Make retries idempotent: repeated requests or reconnects must not create duplicate
  jobs or records; reconcile an uncertain attempt before issuing another acquisition.
- Missing/broken exceptions are not scanned records. Persist their reason and identity;
  leave review/revisit possible rather than erasing them from the inventory.
- Leaving while a job runs must be safe: preserve the job and session, explain that
  navigation is not cancellation, and reconcile on return. Do not silently start a
  second job or promise that closing the browser stops hardware. Change location only
  after the active job is reconciled and physical handling is safe.

## Review questions and acceptance walkthrough

- Where should the entry live, and which prior view should Finish restore?
- How is inventory supplied and ordered within a Box/Layer? Which exceptions should
  remain eligible on a later visit? The example order and timetable are not
  requirements.
- Who validates orientation figures, removal/return copy, safe-to-open behavior and any
  future GIF/video against the actual scanner and collection-handling practice?
- Walk a new session, a known-location resume, a scan/save failure and retry, a
  Missing/Broken report, a location change, queue exhaustion and Finish. During a scan,
  inspect the Next list; leave and return to check how the demo represents resumption.
- In a real integration, repeat interruption cases against server-side session/job state
  and saved records. Browser persistence or a simulated success is insufficient.

The walkthrough is an acceptance proposal, not recorded test evidence or SOP approval.
