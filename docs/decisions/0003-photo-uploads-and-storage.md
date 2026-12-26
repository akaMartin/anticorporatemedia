# 0003: Photo uploads and storage from Phase 1

- **Date:** 2026-12-26
- **Status:** Accepted by Martin
- **Implemented in:** _(link the PR that builds photo posts)_

## Decision

### Storage: DigitalOcean Spaces from Phase 1

Photos are never stored on a laptop or on local disk, in development or production. Phase 1 uses real Spaces storage from the start.

- **Two private buckets:** one for development, one for production (created in Phase 3). Neither allows public reads.
- **Separate access keys per bucket.** Development keys can reach only the development bucket, so a leaked laptop `.env` never exposes production photos. If Spaces can't limit a key to one bucket, use a separate DigitalOcean project or account for development instead.
- **Code path is the same everywhere:** django-storages talks to Spaces through the S3 API, and images are shown through short-lived signed URLs issued after the permission check (decision 0002).
- **Automated tests don't touch Spaces.** They use Django's built-in in-memory storage, so tests run offline and never leave files behind.
- **No droplet is needed for Phase 1.** Spaces is a separate service; the droplet is rebuilt in Phase 3.
- The development database stays on the laptop. It holds only test accounts and test content until launch.

### Upload rules

- **Formats accepted:** JPEG, PNG, HEIC and WebP. No animated GIFs, no RAW (DNG).
- **Limits:** 20 MB per file and 100 megapixels. Checked before the image is fully decoded.
- **Processing, in order:**
  1. Uploads are held in memory only. Django's default of writing large uploads to a temporary file is turned off, so the unstripped original is never written anywhere.
  2. Apply the orientation tag to the pixels.
  3. Convert colors to sRGB (the standard web color range), so wide-color iPhone photos don't look dull once their color profile is removed.
  4. Strip all metadata (EXIF, XMP, IPTC, color profile).
  5. Save a display version (longest side about 2048px) and a thumbnail, both JPEG.
- Only the two processed versions are uploaded to Spaces.

### New dependencies (pinned in `requirements.txt`)

- `Pillow` (MIT-CMU): image processing
- `pillow-heif` (BSD-3): HEIC support. Its prebuilt wheels bundle codec libraries with their own licenses; confirm they are AGPL-compatible before pinning.
- `django-storages` (BSD-3): Spaces storage backend
- `boto3` (Apache-2.0): S3 API client used by django-storages

## Why

Keeping photos off laptops from day one means no contributor's machine ever holds friends' photos, and the storage and signed-URL code is exercised for months before launch instead of being swapped in during deployment.

100 megapixels admits every normal iPhone photo, including 48 MP "HEIF Max" shots and panoramas, while keeping memory per upload to about 300 MB on a 2 GB server.

## Alternatives considered

- **Local disk in development, Spaces from Phase 3:** simpler setup, but photos would sit on laptops, and the storage code would be untested until deployment.
- **A self-hosted S3-compatible server (e.g. MinIO) on the laptop or droplet:** no cloud cost in development, but it's more to run and still differs from Spaces.
- **Storing originals:** best quality, but larger files, slower phone loads, higher bandwidth, and more chance of leaking data that stripping missed.

## Tradeoffs

- Development needs network access and Spaces keys to upload photos. Tests do not.
- Spaces costs about $5/month from Phase 1 instead of Phase 3.
- HDR brightness data in recent iPhone photos is dropped; photos look slightly less bright on HDR screens.
- RAW files are rejected; users are asked to export as JPEG or HEIC.
