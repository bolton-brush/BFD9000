# Changelog

## [Unreleased]

- Show the preview of an uncompressed grayscale TIFF on Create Record without uploading
  it first. The browser decodes the TIFF, so the file is uploaded once, on submit;
  previously it was uploaded twice, and the preview of a 14 MB scan took about 100
  seconds over the VPN. Other TIFFs still use the server preview (#130).
- Re-importing the Bolton spreadsheets updates the encounters created the first time
  instead of adding duplicates, also when a date was corrected. Encounters now have
  identifiers, like subjects and records; each Bolton encounter records its TIMEPOINT
  row as one. The new `link_bolton_timepoints` command links encounters imported earlier
  to their rows (#121).
- Box folder listings read every page instead of only the first 100 items.

## [0.3.0] - 2026-12-07

- Make the subject's digital record API read-only (#29)
- Add a Settings link to Django admin for active staff users (#74)
- Encrypt endpoint credentials entered in Django admin without displaying saved values
  (#47)
- Add a physical record detail page with links to the subject and encounter API (#83)
- Clarify that both record lists search by the start of the record identifier (#111)
- Fix subject selection in Create Record and subject and record links when BFD9000 is
  served under `/bfd9000/`. Inserting an ID into a URL now leaves the deployment prefix
  unchanged (#115).
- Run tests before image publishing and fix fetching annotated release tags (#108,
  #119). The local login page fix from 0.2.3 is included; 0.2.3's own image was never
  published.
- Fix uploads that take longer than 30 seconds failing with a 502 error. Gunicorn now
  runs threaded workers with a 300-second timeout, so a slow upload no longer blocks
  other requests (#128). `GUNICORN_WORKERS`, `GUNICORN_THREADS` and `GUNICORN_TIMEOUT`
  override the defaults of 2, 4 and 300.
- Show the record's thumbnail on the record page. The page loaded the original file,
  which browsers cannot display for TIFF records (#131).

## [0.2.3] - 2026-11-29

- Fix the local login page (`./login/local`) returning a server error because a template
  tag was split across two lines (#113)

## [0.2.2] - 2026-09-16

- Fix subjects view not working due to a JavaScript syntax error (extra parenthesis)
- Fix infinite scroll tables not filling tall viewports: keep loading pages until the
  table fills its scroll container, top up on window resize, and stop when a page
  returns no items
- Serve the app at the `/bfd9000` subpath in the Caddy development reverse proxy,
  redirecting `/` to `/bfd9000/`
- Enable `DJANGO_FORCE_SCRIPT_NAME=/bfd9000` subpath emulation by default in
  docker-compose
- Use fully-qualified `docker.io` image names in docker-compose and the mock BFD9010
  Dockerfile

## [0.2.1] - 2026-08-17

- Implement storage layer abstraction
- Implement Box storage backend support
- Add local, URI, and fallback storage backends implementing the Django file storage API
- Add `generate_synthetic_data` management command for synthetic test data generation
- Added Apereo CAS login support for CWRU SSO
- Make CaseID (CAS) the default login method; local username/password login remains
  available at `./login/local`
- Add Caddy as a development reverse proxy for HTTPS
- Add strict type checking and strict linting/code style checks, enforced in CI
- Migrate Python package management to uv and production builds to uv/nix
- Move AI image classification queries behind the Django backend via authenticated proxy
  endpoints under `/api/scan/`
- Integrate the BFD9020 AI service flake into the build and fix CI builds
- Rename Django templates to the `.dj.html` extension

## [0.2.0] - 2026-03-12

- add device information handling in digital record uploads and enforce unique
  constraints on device identifiers
- implement PostgreSQL support with Docker, entrypoint script, and database
  configuration
- restructure digital and physical record models and admin, clarify field ownership,
  align migrations
- implement FHIR ValueSet import functionality and update initialization command

## [0.1.3] - 2026-03-01

- add download button for original image with filename generation

## [0.1.2] - 2026-03-01

- add CSRF_TRUSTED_ORIGINS setting for enhanced security in Django

## [0.1.1] - 2026-03-01

- update API version in SPECTACULAR_SETTINGS to use APP_VERSION
- implement script name handling for subpath hosting and update navigation links to use
  URL template tags
- add script name prefix handling and update STATIC_URL and MEDIA_URL for prefix-aware
  hosting
- update application port from 8000 to 9000 in Docker configuration and documentation

## [0.1.0] - Initial 2026-02-28

- prepend 'v' to app version display in header
- add app version context processor and display in base template
- add GitHub Actions workflow for publishing Docker images to GHCR
- add GitHub Actions workflow for publishing Docker images to GHCR
- replace paginated tables with infinite scroll + total count badge
- complete backend setup (DRF, OpenAPI, Docker/Env)
- implement Docker setup with Dockerfile and docker-compose for backend service
- initialize DRF API with basic CRUD endpoints
