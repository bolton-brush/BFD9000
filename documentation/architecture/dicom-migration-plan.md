# Plan: from TIFF/PNG files in Box to a DICOM archive

This plan describes how the digital images of the Bolton-Brush collection (the
longitudinal growth-study radiographs and models held at Case Western Reserve
University, CWRU) move from TIFF/PNG files in Box (CWRU's cloud file storage) to DICOM
(the medical-imaging file format and network protocol) in a DICOM server. In the end
state, BFD9000 (the Django operator application in this repository) works with DICOM
only, and Box holds backups only.

The plan has five phases. Phase 0 is the current state and Phase 4 is the goal. Each
phase has a diagram; the [legend](#reading-the-diagrams) explains the colours. Issue
numbers such as #109 refer to BFD9000 issues unless another repository is named.

| Phase                                                  | Starts when                                                                          | Finished when                                                                               |
| ------------------------------------------------------ | ------------------------------------------------------------------------------------ | ------------------------------------------------------------------------------------------- |
| [0: Now](#phase-0-now)                                 | –                                                                                    | –                                                                                           |
| [1: Import and RGWizard](#phase-1-import-and-rgwizard) | the import job and review inbox are deployed                                         | every existing scan is a BFD9000 record and box.BBGSC is read-only                          |
| [2: Add a DICOM server](#phase-2-add-a-dicom-server)   | phase 1 is finished and the DICOM server is chosen and deployed on its final storage | records confirmed since phase 2 started get verified DICOM copies, tested with real records |
| [3: Convert the backlog](#phase-3-convert-the-backlog) | phase 2 is finished                                                                  | every confirmed record has a verified DICOM copy                                            |
| [4: DICOM only](#phase-4-dicom-only)                   | phase 3 is finished and the review inbox is empty                                    | backups to Box run on a schedule and a restore has been tested                              |

Phase 2 can start while operators are still reviewing doubtful records from phase 1.
Which software runs the DICOM server is not decided; see
[DICOM server options](#dicom-server-options). The [open questions](#open-questions) and
[follow-up issues](#follow-up-issues) are at the end.

## Components and terms

| Name                        | What it is                                                                                                                                                                                                                                                                                |
| --------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| BFD9000                     | This repository: the Django web application operators use to browse, scan and correct records, with its PostgreSQL database.                                                                                                                                                              |
| Collection                  | A group of subjects from one study, such as Bolton or Lancaster.                                                                                                                                                                                                                          |
| Subject, encounter, record  | BFD9000's data model: a subject is a study participant, an encounter is one visit at a given age, and a record is one digital radiograph, photograph or model file from that visit. BFD9000 also tracks the physical films and models separately; this plan concerns the digital records. |
| Confirmed record (proposed) | A record whose type, orientation and subject an operator has checked, or that the import accepted without doubt. BFD9000 has no review status yet; this plan adds one.                                                                                                                    |
| BFD9010                     | Scanner control. A Windows program on each scanning workstation that drives the Vidar 2D film scanner and offers a local web API. The scan page in the operator's browser calls it directly.                                                                                              |
| BFD9020                     | The AI service. Given a radiograph, it returns the body region it shows (lateral, frontal, hand and wrist, and several other regions), and for lateral and frontal radiographs the rotation/flip needed, each with a confidence score.                                                    |
| BFD9030                     | A planned component written in Rust: either a complete DICOM server or an access layer in front of one. See [DICOM server options](#dicom-server-options).                                                                                                                                |
| Orthanc                     | An existing open-source DICOM server, used in two of the three options.                                                                                                                                                                                                                   |
| dicom4ortho                 | A Python library (`open-ortho/dicom4ortho`) that builds DICOM files with the attributes orthodontic images need. It is a library, not a service.                                                                                                                                          |
| DICOMweb                    | The web (HTTP) version of the DICOM protocol: STOW-RS stores files, QIDO-RS searches, WADO-RS retrieves.                                                                                                                                                                                  |
| RGWizard                    | A desktop application for viewing radiographs and adjusting their contrast in batches. Its tools are moving into the BFD9000 web portal (#109).                                                                                                                                           |
| box.BBGSC                   | The Box account people use today. Its `Bolton Brush Growth Study Center` folder holds the existing TIFF/PNG scans.                                                                                                                                                                        |
| box.BFD9k                   | A second Box account used only by BFD9000, through the Box API, under the Box service account `AutomationUser_2451329_EdPKOMKB4r@boxdevedition.com`.                                                                                                                                      |
| Review inbox                | A planned BFD9000 page listing records an operator must check. See [doubtful records](#doubtful-records).                                                                                                                                                                                 |
| wingate.docker-configs      | The repository with the production deployment (Docker Compose) for the `wingate.case.edu` server.                                                                                                                                                                                         |

## Reading the diagrams

Each phase diagram shows the system at the end of that phase. Colours show what changed
compared with the previous phase; a component's lasting state, such as read-only, is
written in its label.

```mermaid
flowchart LR
  U["Unchanged from the previous phase"]:::same
  N["Added in this phase"]:::new
  C["Changes role in this phase"]:::changed
  R["Stops receiving new data in this phase<br/>(becomes read-only or backup only)"]:::retired
  T["Note explaining the diagram"]:::note
  U ~~~ N ~~~ C ~~~ R ~~~ T
  classDef same fill:#eeeeee,stroke:#777777,color:#000000
  classDef new fill:#d4f4d4,stroke:#2e7d32,stroke-width:2px,color:#000000
  classDef changed fill:#ffe9b3,stroke:#b7791f,stroke-width:2px,color:#000000
  classDef retired fill:#fde2e1,stroke:#c0392b,stroke-dasharray:5 3,color:#000000
  classDef note fill:#fffbe6,stroke:#999999,stroke-dasharray:3 3,color:#000000
```

Arrows are data flows. Green arrows are added in that phase, grey arrows existed before,
and red dashed arrows are flows removed in that phase. Dotted lines only attach notes.

## Phase 0: Now

New scans are made on the BFD9000 scan page in the operator's browser:

1. BFD9010 scans the film and returns the image to the browser.
1. The browser uploads the image to the BFD9000 server, which asks BFD9020 for the type
   and orientation.
1. The operator checks the proposals and saves the record.
1. BFD9000 stores the original file, unchanged, in box.BFD9k through the Box API. The
   rotation/flip is stored with the record and applied only when the image is shown.

box.BFD9k holds only scans made through BFD9000; at the time of planning it was still
empty. The existing scans are in box.BBGSC, which BFD9000 cannot read.

wingate.docker-configs deploys BFD9000, BFD9020 and an Orthanc server on
`wingate.case.edu`. That Orthanc server is not used by BFD9000 today. Later diagrams
leave the deployment out.

```mermaid
flowchart LR
  subgraph Box["Box (cloud file storage)"]
    BBGSC["box.BBGSC<br/>existing TIFF/PNG scans<br/>managed by people"]:::same
    B9K["box.BFD9k<br/>scans made through BFD9000<br/>managed by BFD9000"]:::same
  end
  WEB["BFD9000 web portal<br/>(operator's browser)<br/>browse records · scan"]:::same
  APP["BFD9000 server<br/>application + database"]:::same
  AI["BFD9020<br/>AI classification"]:::same
  SCAN["BFD9010<br/>on the scanning workstation<br/>Vidar 2D film scanner"]:::same
  ORTH["Orthanc<br/>deployed, not used by BFD9000"]:::same
  DEPLOY["wingate.docker-configs<br/>production deployment"]:::same
  WEB -->|"scan requests"| SCAN
  SCAN -->|"scanned image"| WEB
  WEB -->|"upload scan, browse"| APP
  APP -->|"new scan files"| B9K
  APP -->|"classify image"| AI
  DEPLOY -->|"deploys"| APP
  DEPLOY -->|"deploys"| AI
  DEPLOY -->|"deploys"| ORTH
  N0["Nothing connects box.BBGSC to BFD9000:<br/>the existing scans are invisible to it."]:::note
  N0 -.- BBGSC
  classDef same fill:#eeeeee,stroke:#777777,color:#000000
  classDef note fill:#fffbe6,stroke:#999999,stroke-dasharray:3 3,color:#000000
```

## Phase 1: Import and RGWizard

Phase 1 has two independent steps that can be built in parallel:

- **Step 1A, import:** BFD9000 copies every existing scan from box.BBGSC into box.BFD9k
  and creates a record for it.
- **Step 1B, RGWizard:** RGWizard's contrast tools move into the BFD9000 web portal and
  work on records from both the import and new scans (#109). Whether contrast changes
  are saved as new files or only as display settings is decided in #109.

Step 1B can be built and deployed without step 1A, but it is of little use until the
import has brought the existing images in. Phase 1 is finished when the import is
complete and box.BBGSC is read-only; reviewing doubtful records continues into later
phases.

```mermaid
flowchart LR
  subgraph Box["Box (cloud file storage)"]
    BBGSC["box.BBGSC<br/>read-only after the import"]:::retired
    B9K["box.BFD9k<br/>TIFF/PNG files<br/>+ one JSON sidecar per file"]:::changed
  end
  subgraph WEB["BFD9000 web portal (operator's browser)"]
    SCANUI["browse records · scan"]:::same
    RGW["RGWizard tools<br/>(step 1B)"]:::new
    INBOX["Review inbox"]:::new
  end
  APP["BFD9000 server<br/>application + database<br/>+ import job (step 1A)"]:::changed
  AI["BFD9020<br/>AI classification"]:::same
  SCAN["BFD9010"]:::same
  SCANUI -->|"scan requests"| SCAN
  SCAN -->|"scanned image"| SCANUI
  WEB -->|"upload scan, browse, review"| APP
  APP -->|"files + sidecars"| B9K
  APP -->|"classify image"| AI
  BBGSC -->|"Box copies every file<br/>(import runs, step 1A)"| B9K
  BBGSC -->|"download once<br/>for classification"| APP
  N1["The import treats each file like a fresh scan:<br/>BFD9020 proposes type and orientation."]:::note
  N1 -.- APP
  classDef same fill:#eeeeee,stroke:#777777,color:#000000
  classDef new fill:#d4f4d4,stroke:#2e7d32,stroke-width:2px,color:#000000
  classDef changed fill:#ffe9b3,stroke:#b7791f,stroke-width:2px,color:#000000
  classDef retired fill:#fde2e1,stroke:#c0392b,stroke-dasharray:5 3,color:#000000
  classDef note fill:#fffbe6,stroke:#999999,stroke-dasharray:3 3,color:#000000
  linkStyle 2,3,5,6 stroke:#2e7d32,stroke-width:2px
```

The arrows from the browser to the server and from the server to box.BFD9k are green
because they carry new data in phase 1: review decisions, and sidecars.

### Step 1A: the import

Who does what, in order:

1. **Box administrator of box.BBGSC:** shares the `Bolton Brush Growth Study Center`
   folder with the BFD9000 Box service account (see
   [Components and terms](#components-and-terms)). Viewer access is preferred, so the
   import cannot change the source. If Box does not allow copying with Viewer access,
   Editor access is granted to the service account only, kept until the last import run
   in step 6, and removed afterwards.
1. **BFD9000 administrator:** runs the import job in trial mode on a sample of files.
   Trial mode writes nothing to Box or the database; it produces a report listing each
   sample file with the AI's answers. Operators enter the correct type and orientation
   in that report, and the [doubt limits](#doubt-limits) are measured from it.
1. **BFD9000 administrator:** runs the full import job. For each file in the source
   folder, the job:
   - creates a record, which assigns its identifier;
   - copies the file into box.BFD9k under that identifier, using Box's copy operation,
     and downloads it once for classification;
   - parses the filename for the subject identifier, age and a record-type hint;
   - links the record to the subject (subjects are already in BFD9000) and to the
     encounter at that age, creating the encounter if it does not exist. If the subject
     cannot be identified, the record has no subject and needs review;
   - asks BFD9020 for the type and rotation/flip, exactly as for a fresh scan, because
     imported files can be in any orientation and of the wrong type;
   - marks the record `confirmed` or `needs review`;
   - writes the record's [JSON sidecar](#json-sidecars) next to the copied file.
1. **BFD9000 administrator:** runs the import again until it reports no new files. A
   re-run skips files already imported, recognised by their original box.BBGSC path.
1. **Box administrator of box.BBGSC:** removes write access to box.BBGSC for all people.
   The service account keeps its access until step 6. Its files stay where they are.
1. **BFD9000 administrator:** runs the import one last time, to pick up files added
   before write access was removed. If the service account had Editor access, the Box
   administrator then reduces it to Viewer or removes the share.
1. **Operators:** work through the review inbox, during phase 1 and later phases.

In this flowchart every step is new in phase 1, so all arrows are green.

```mermaid
flowchart TD
  SRC["box.BBGSC folder<br/>shared with the BFD9000 service account"]:::changed
  COPY["Import job inside BFD9000:<br/>create record, copy file to box.BFD9k"]:::new
  FN["Filename parser<br/>subject, age, type hint"]:::new
  AI["BFD9020<br/>type + rotation/flip<br/>with confidence scores"]:::same
  DEC{"Any reason<br/>for doubt?"}:::new
  OK["Record: confirmed"]:::new
  REV["Record: needs review<br/>AI proposals stored"]:::new
  SIDE["JSON sidecar written<br/>next to the file in box.BFD9k"]:::new
  INBOX["Review inbox"]:::new
  BROWSE["Normal browsing, record<br/>marked as needing review<br/>(subject known)"]:::new
  FIX["Post-scan screen:<br/>operator confirms or corrects"]:::new
  SRC -->|"each file"| COPY
  COPY --> FN
  COPY --> AI
  FN --> DEC
  AI --> DEC
  DEC -->|"no"| OK
  DEC -->|"yes"| REV
  OK --> SIDE
  REV --> SIDE
  REV --> INBOX
  REV --> BROWSE
  INBOX --> FIX
  BROWSE --> FIX
  FIX -->|"database and sidecar updated;<br/>the file is not moved or copied again"| OK
  ND["Doubtful when any of:<br/>• type confidence below the limit<br/>• rotation/flip confidence below the limit<br/>• filename type differs from the AI type<br/>• a type BFD9020 does not cover<br/>or is known to get wrong<br/>• the filename cannot be parsed"]:::note
  ND -.- DEC
  classDef same fill:#eeeeee,stroke:#777777,color:#000000
  classDef new fill:#d4f4d4,stroke:#2e7d32,stroke-width:2px,color:#000000
  classDef changed fill:#ffe9b3,stroke:#b7791f,stroke-width:2px,color:#000000
  classDef note fill:#fffbe6,stroke:#999999,stroke-dasharray:3 3,color:#000000
  linkStyle 0,1,2,3,4,5,6,7,8,9,10,11,12,13 stroke:#2e7d32,stroke-width:2px
```

When the filename and the AI disagree, the record goes to review with the AI's answer
proposed, because the filenames were typed by people and are often wrong (#16).

BFD9020 currently classifies radiographs by body region and gives rotation/flip only for
lateral and frontal radiographs. Files it does not cover, such as occlusal films,
photographs and study-model files, are doubtful by the rule above unless BFD9020 is
extended first (see [follow-up issues](#follow-up-issues)).

#### Doubt limits

The confidence limits are measured, not guessed. The trial run compares the AI's answers
with the operator-confirmed sample. The limits are then chosen from how often the AI is
wrong at each confidence level and how many files each limit would send to review. The
same measurement lists the types the AI gets wrong too often to trust; occlusal films
are already known to be one (#92).

### Doubtful records

Every imported file becomes a normal BFD9000 record. A doubtful one is marked
`needs review` and stores the AI's proposed values; a confident one is marked
`confirmed`.

- **Review inbox.** A page in the web portal lists every record that needs review.
  Operators can open it at any time and work through it. This is the only way to reach a
  doubtful record whose subject could not be identified.
- **Fix on open.** A doubtful record with a known subject also appears in normal
  browsing, marked as needing review. Opening it shows the correction screen.
- **One screen.** Both paths open the same screen operators use right after a scan,
  where they check the AI's proposals and confirm.
- Records that need review are not converted to DICOM until an operator confirms them.
- A file that cannot be confirmed, for example because it is not a collection image or
  its subject cannot be identified, is marked `excluded` by an operator with a reason.
  Excluded records leave the inbox, keep their file in box.BFD9k, and are not converted.

Correcting a record changes only the database and the sidecar. A file in box.BFD9k is
never moved or renamed after it is stored, so new files are stored under the record's
identifier rather than a name encoding the record type or review status. As today, the
rotation/flip is recorded, not applied to the stored file; it is applied when the image
is displayed and when the DICOM file is generated.

### JSON sidecars

Each file in box.BFD9k gets a JSON file next to it, named after the stored file with
`.json` appended. The sidecar holds what is needed to generate the record's DICOM file.
If the files are ever separated from the BFD9000 database, the sidecars are enough to
rebuild the records and to generate DICOM.

- The database stays the authoritative copy. BFD9000 rewrites the sidecar whenever the
  record changes, so a rebuild during phases 1 to 3 never restores outdated values.
- Sidecars are written for imported files, for new scans, and once for the files already
  in box.BFD9k when sidecar writing is deployed. They stop being written or updated in
  phase 4, when the DICOM files and the database backup take over their role.
- DICOM files were considered instead of sidecars for this phase. Sidecars were chosen
  because working out the exact DICOM encoding would delay the import.

Proposed contents (the final field list is set when the DICOM mapping in dicom4ortho is
written):

- review status, and who confirmed the record and when (`import` when the import job
  confirmed it without doubt)
- collection, subject identifier and sex
- age at the encounter, as years and months (`08y06m`), the age format BFD9000 uses
- record type, as the code BFD9000 stores (for example `L` for lateral cephalogram)
- patient orientation, the DICOM attribute giving the anatomical direction of the image
  rows and columns (for example `A\F`: anterior, foot), for the image after the
  rotation/flip is applied, and the rotation/flip itself
- acquisition date and the scanning device, when known
- the DICOM identifiers BFD9000 already assigns when it creates a record: Study, Series
  and SOP Instance UIDs (unique identifiers of the visit's study, the series and this
  one image)
- the original box.BBGSC path, for imported files
- a format version number

An illustrative sidecar with made-up values:

```json
{
  "sidecar_version": 1,
  "review_status": "confirmed",
  "confirmed_by": "operator1",
  "confirmed_at": "2026-12-01T10:15:00Z",
  "collection": "Bolton",
  "subject_identifier": "B0001",
  "sex": "F",
  "age_at_encounter": "08y06m",
  "record_type": {"code": "L", "display": "Lateral cephalogram"},
  "patient_orientation": "A\\F",
  "transform_ops": ["rotate_90"],
  "study_instance_uid": "2.25.1111111111",
  "series_instance_uid": "2.25.2222222222",
  "sop_instance_uid": "2.25.3333333333",
  "source_path": "Bolton Brush Growth Study Center/B0001/Lateral/B0001LF08y06m.tif"
}
```

## Phase 2: Add a DICOM server

Phase 2 starts when phase 1 is finished and the DICOM server is chosen and deployed on
its final storage, a server with paid disk storage attached to the machine that runs the
DICOM server. That machine can be the BFD9000 server or a separate one; BFD9000 reaches
the DICOM server over DICOMweb either way. Orthanc options can reuse the Orthanc
deployment that already exists, moved to that storage.

From then on, every record that becomes confirmed, whether a new scan or a reviewed
import, is stored twice: as TIFF/PNG with its sidecar in box.BFD9k, as before, and as
DICOM in the DICOM server. BFD9000:

1. builds the DICOM file with dicom4ortho, applying the recorded rotation/flip;
1. stores it with DICOMweb STOW-RS;
1. reads it back with WADO-RS to verify it, and marks the DICOM copy `verified`; a
   failed store or read-back marks it `failed`, and failed copies are retried.

The same retrieval serves record downloads as DICOM. The download endpoint
`/api/records/{id}/dicom/` exists today but returns an HTTP 404 error with the message
"DICOM download not implemented".

```mermaid
flowchart LR
  subgraph Box["Box (cloud file storage)"]
    BBGSC["box.BBGSC<br/>read-only"]:::same
    B9K["box.BFD9k<br/>TIFF/PNG + JSON sidecars"]:::same
  end
  WEB["BFD9000 web portal<br/>browse records · scan<br/>RGWizard · review inbox"]:::same
  APP["BFD9000 server<br/>application + database"]:::same
  CONV["DICOM conversion<br/>inside BFD9000<br/>uses dicom4ortho"]:::new
  DCM["DICOM server<br/>option A, B or C<br/>on paid disk storage"]:::new
  AI["BFD9020"]:::same
  SCAN["BFD9010"]:::same
  WEB -->|"scan requests"| SCAN
  SCAN -->|"scanned image"| WEB
  WEB -->|"upload scan, browse, review"| APP
  APP -->|"files + sidecars"| B9K
  APP -->|"classify image"| AI
  APP -->|"newly confirmed records"| CONV
  CONV -->|"store (STOW-RS)"| DCM
  DCM -->|"verify, download (WADO-RS)"| APP
  N2["Records confirmed before phase 2<br/>are converted in phase 3."]:::note
  N2 -.- CONV
  classDef same fill:#eeeeee,stroke:#777777,color:#000000
  classDef new fill:#d4f4d4,stroke:#2e7d32,stroke-width:2px,color:#000000
  classDef note fill:#fffbe6,stroke:#999999,stroke-dasharray:3 3,color:#000000
  linkStyle 5,6,7 stroke:#2e7d32,stroke-width:2px
```

BFD9000's data model already defines what is needed to track a record stored in several
places, though no code uses it yet: each digital record can have several archived
copies, each at a configured destination with its own status (`pending`, `archived`,
`failed`, `verified`). Destination types include DICOMweb storage (`dicom-stow-rs`) and
the classic DICOM network protocol (`dicom-dimse`).

## Phase 3: Convert the backlog

A background job inside BFD9000 converts every confirmed record that has no verified
DICOM copy yet, including copies marked `failed`, with no operator involved. For each
record it reads the file from box.BFD9k and the metadata from the BFD9000 database, then
builds, stores and verifies the DICOM file exactly as in phase 2. The copy statuses show
progress and failures. Records that operators confirm later are converted by the phase 2
path.

This diagram shows only the parts involved; the rest of the system is as in phase 2.

```mermaid
flowchart LR
  B9K["box.BFD9k<br/>TIFF/PNG files"]:::same
  APP["BFD9000 server<br/>database: record metadata<br/>+ DICOM copy status"]:::same
  JOB["Background converter<br/>inside BFD9000"]:::new
  DCM["DICOM server"]:::same
  B9K -->|"read file"| JOB
  APP -->|"read metadata"| JOB
  JOB -->|"store (STOW-RS)"| DCM
  DCM -->|"verify (WADO-RS)"| JOB
  JOB -->|"update DICOM copy status"| APP
  N3["Only confirmed records are converted."]:::note
  N3 -.- JOB
  classDef same fill:#eeeeee,stroke:#777777,color:#000000
  classDef new fill:#d4f4d4,stroke:#2e7d32,stroke-width:2px,color:#000000
  classDef note fill:#fffbe6,stroke:#999999,stroke-dasharray:3 3,color:#000000
  linkStyle 0,1,2,3,4 stroke:#2e7d32,stroke-width:2px
```

## Phase 4: DICOM only

Phase 4 starts when phase 3 is finished and the review inbox is empty, so every record
is either excluded or has a verified DICOM copy.

New scans are converted and stored as DICOM only; no TIFF/PNG files or sidecars are
written or updated. A scheduled backup job in BFD9000 reads the DICOM files from the
DICOM server and copies them, together with a BFD9000 database backup, to a backup
folder in box.BFD9k. The TIFF/PNG files in box.BFD9k become legacy and remain only as a
backup. box.BBGSC stays read-only. Phase 4 is finished once a restore from these backups
has been tested.

```mermaid
flowchart LR
  subgraph Box["Box: backups only"]
    BBGSC["box.BBGSC<br/>read-only"]:::same
    B9K["box.BFD9k<br/>legacy TIFF/PNG + sidecars<br/>backup only"]:::retired
    BAK["backup folder in box.BFD9k<br/>DICOM files + BFD9000 database"]:::new
  end
  WEB["BFD9000 web portal"]:::same
  APP["BFD9000 server<br/>application + database<br/>no longer writes TIFF/PNG"]:::changed
  CONV["DICOM conversion<br/>inside BFD9000"]:::same
  DCM["DICOM server<br/>main storage"]:::changed
  AI["BFD9020"]:::same
  SCAN["BFD9010"]:::same
  WEB -->|"scan requests"| SCAN
  SCAN -->|"scanned image"| WEB
  WEB -->|"upload scan, browse"| APP
  APP -->|"classify image"| AI
  APP -->|"newly confirmed records"| CONV
  CONV -->|"store (STOW-RS)"| DCM
  DCM -->|"verify, download (WADO-RS)"| APP
  APP -->|"backup DICOM + database"| BAK
  APP -.->|"TIFF/PNG files + sidecars"| B9K
  classDef same fill:#eeeeee,stroke:#777777,color:#000000
  classDef new fill:#d4f4d4,stroke:#2e7d32,stroke-width:2px,color:#000000
  classDef changed fill:#ffe9b3,stroke:#b7791f,stroke-width:2px,color:#000000
  classDef retired fill:#fde2e1,stroke:#c0392b,stroke-dasharray:5 3,color:#000000
  linkStyle 7 stroke:#2e7d32,stroke-width:2px
  linkStyle 8 stroke:#c0392b,stroke-dasharray:5 3
```

The database backup matters even though each DICOM file describes its own image: only
the database holds BFD9000-specific state such as review status and, later, access
rights.

## DICOM server options

The DICOM server needs to provide:

- DICOMweb, so BFD9000 and other tools can store, search and retrieve images over HTTP
- 3D objects such as STL, OBJ and MTL files, as well as radiographs and photographs
- per-user access rights with usage logging, so that access to the images can be
  licensed to paying users and monitored
- optionally, slow, high-latency storage such as Box as its backend

Three ways to build it are under consideration; the choice is open. This diagram
compares options and does not use the phase colours.

```mermaid
flowchart LR
  subgraph A["A: BFD9030 as a full DICOM server"]
    A1["BFD9000, other tools"] --> A2["BFD9030<br/>Rust DICOM server<br/>DICOMweb, access rights,<br/>storage backends"] --> A3["Storage<br/>local disk or Box"]
  end
  subgraph B["B: Orthanc with BFD9030 in front"]
    B1["BFD9000, other tools"] --> B2["BFD9030<br/>Rust access layer<br/>DICOMweb proxy, access rights"] --> B3["Orthanc<br/>DICOM server"]
  end
  subgraph C["C: Orthanc with the access layer inside BFD9000"]
    C0["other tools"] --> C1["BFD9000<br/>+ DICOMweb proxy<br/>with access rights"] --> C3["Orthanc<br/>DICOM server"]
  end
```

|                                          | A: BFD9030 server    | B: Orthanc + BFD9030 layer                                                                              | C: Orthanc + BFD9000 module                  |
| ---------------------------------------- | -------------------- | ------------------------------------------------------------------------------------------------------- | -------------------------------------------- |
| DICOM implementation                     | written from scratch | Orthanc                                                                                                 | Orthanc                                      |
| DICOMweb for other tools                 | BFD9030              | BFD9030, passing allowed requests to Orthanc                                                            | BFD9000, passing allowed requests to Orthanc |
| Slow storage such as Box                 | designed in          | needs a custom Orthanc storage plugin (an Orthanc extension that stores files elsewhere), or local disk | same as B                                    |
| 3D objects                               | written from scratch | stored as DICOM encapsulated objects (a DICOM file wrapping another file)                               | same as B                                    |
| Per-user access rights and usage logging | BFD9030              | BFD9030                                                                                                 | BFD9000                                      |
| Services to run besides BFD9000          | BFD9030              | BFD9030 and Orthanc                                                                                     | Orthanc                                      |
| Code to maintain                         | most                 | medium                                                                                                  | least                                        |

In options B and C, Orthanc itself must not be reachable directly by other tools, or the
access rights could be bypassed.

The Orthanc entries are not yet checked against the current Orthanc release, in
particular which storage plugins exist and whether its authorization plugin (an Orthanc
extension that asks an outside service whether each request is allowed) could replace
the proxy.

Two considerations affect the choice:

- The plan assumes paid disk storage for the DICOM files, with Box as backup only. That
  makes the slow-storage requirement, the strongest reason for writing a full server,
  much less important. If option A is chosen, storing BFD9030's files in Box could
  replace the paid storage; see the open questions.
- Keeping metadata only in BFD9000's database could leave the files unusable if the two
  were separated. With DICOM files, or sidecars before conversion, every file describes
  itself, so that risk does not decide between the options.

Issue #101 assigns DICOM conversion code to BFD9030. This plan instead keeps conversion
inside BFD9000, using dicom4ortho, and gives BFD9030 the DICOM server or access-layer
role; #101 needs updating to match.

## Scanner control

BFD9010 controls the Vidar 2D film scanner today. A 3D scanner controller is proposed as
a second scanner driver inside BFD9010, not as a new BFD component. BFD9010 already
plans for this: it would move to a shared driver interface, with one project per scanner
type, while its command-line tool, GUI and web API stay shared (BFD9010 #13 and
`documentation/MULTI_SCANNER_ARCHITECTURE.md` in BFD9010). BFD9000 then talks to one
kind of scanner service.

A separate component would be needed only if the 3D scanner's software cannot fit that
driver interface, for example because it needs a different operating system. That is
unknown until a 3D scanner model is chosen. This work is independent of the phases.

BFD9010 depends on the Vidar's 32-bit Windows driver library. An open BFD9010 pull
request (#26) builds the program on Linux with Nix and runs it under WINE (a Windows
compatibility layer); it has not been tested with a real scanner yet.

## Open questions

- **DICOM server:** option A, B or C ([DICOM server options](#dicom-server-options)).
  Needed before phase 2 starts.
- **Paid storage or Box backend:** if option A is chosen, should BFD9030 store its files
  in Box directly instead of on paid disk storage?
- **Paid storage server:** which machine, how much storage, and whether the DICOM server
  shares a machine with BFD9000.
- **Viewer access:** can the BFD9000 service account copy files out of a folder shared
  with Viewer access?
- **AI coverage:** extend BFD9020 to occlusal films, photographs and study models before
  the import, or review those files by hand?
- **Corrections after conversion:** when a confirmed record is corrected after its DICOM
  copy exists, is the DICOM file replaced, or a new version stored?
- **Sidecar fields:** the final list, once the dicom4ortho mapping is written.
- **RGWizard results:** saved as new files or as display settings (#109).
- **3D scanner:** which model, and whether its software fits a BFD9010 driver.

## Follow-up issues

Existing issues this plan relies on, by phase:

| Phase | Issue                                                                                                                |
| ----- | -------------------------------------------------------------------------------------------------------------------- |
| 1     | #109 Incorporate full RG Wizard Functionality (step 1B)                                                              |
| 1     | #16 Extract data from file names (filename parser)                                                                   |
| 1     | #92 Classify AI doesn't select the correct record type with plain occlusal record type as well as does not rotate it |
| 1     | #99 Files from remote sources are not cached in any way (the import and RGWizard read many Box files)                |
| 1     | #39 Box integration (closed; box.BFD9k access)                                                                       |
| 2     | #44 Implement DICOM storage layer                                                                                    |
| 2     | #14 Add missing capabilities for proper DICOMization to backend api                                                  |
| 2     | #15 Populate DateOfSecondaryCapture TimeOfSecondaryCapture from TIFF files                                           |
| 2     | #101 Clean up repository structure and retire legacy tools (DICOM code ownership, see above)                         |
| any   | BFD9010 #13 Refactor to allow modular scanner support (3D driver)                                                    |
| any   | BFD9010 pull request #26 Build/CI: Add base nix build for cross compiles from linux                                  |

New issues to open:

| Phase | Proposed issue                                                        | Repository               |
| ----- | --------------------------------------------------------------------- | ------------------------ |
| 1     | Import box.BBGSC into box.BFD9k with AI classification, re-runnable   | BFD9000                  |
| 1     | Trial mode for the import and measurement of the doubt limits         | BFD9000                  |
| 1     | Review status on records and a review inbox                           | BFD9000                  |
| 1     | Write and maintain a JSON sidecar for every file in box.BFD9k         | BFD9000                  |
| 1     | Classify occlusal films, photographs and study models                 | BFD9020                  |
| 1     | Bulk classification throughput for the import                         | BFD9020                  |
| 2     | Decide the DICOM server (option A, B or C)                            | BFD9000, affects BFD9030 |
| 2     | Paid storage server for the DICOM server                              | wingate.docker-configs   |
| 2     | Convert, store and verify confirmed records as DICOM with dicom4ortho | BFD9000                  |
| 2     | Implement the DICOM download endpoint                                 | BFD9000                  |
| 2     | Per-user access rights and usage logging for images                   | BFD9030 or BFD9000       |
| 2     | Update #101 for the DICOM code ownership in this plan                 | BFD9000                  |
| 3     | Background conversion of the backlog                                  | BFD9000                  |
| 4     | Back up DICOM files and the database to Box, with a tested restore    | BFD9000                  |

## Whiteboard originals

The plan started as two whiteboard drawings. The diagrams above replace them; they are
kept for reference.

- [Phase 0 and Phase 1 steps](images/whiteboard-phase0-and-step1.jpg)
- [Phases 1 to 4](images/whiteboard-phases1-to-4.jpg). Phase 1 is this drawing without
  the red parts. Later revisions changed three things: an import job inside BFD9000
  replaces the separate import script, the DICOM server is one of three options instead
  of Orthanc, and the 3D-scanner controller (`9011` on the drawing) becomes a BFD9010
  driver. `nix-configs` on the drawing is the planned NixOS deployment; production is
  deployed from wingate.docker-configs today.
