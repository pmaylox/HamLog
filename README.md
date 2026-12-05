# 8N HamLog

Amateur Radio & GMRS Communications Management software by Rose Rock Technologies, a planned 8N Ventures LLC company.

## Development status
v0.3 dual-service desktop prototype; not a production release.

## Core requirements
- Python desktop application with local SQLite storage.
- Manual QSO logging, search, ADIF exchange and backups.
- Read-only CAT integration via Hamlib initially.
- TX/RX audio recording with explicit operator controls and compatible audio routing.
- Essential offline speech-to-text, timestamped editable transcripts, phonetic callsign recognition and reviewable field extraction.
- Preserve original audio locally; never commit personal logs or recordings.
- Separate amateur and GMRS station profiles.

The independent SQL/Python educational project is not part of this repository.

## Run
Python 3.10+ with Tkinter: `python hamlog.py`.

Hardware integration and transcription are planned, not implemented in the initial foundation.

## Dual-service architecture
One application and SQLite database, separate Amateur Radio and GMRS station callsign profiles, service-tagged contacts and service filters. Existing contacts migrate as Unclassified until manually assigned. Shared recording and essential offline transcription are planned. GMRS channel/repeater/tone tools and amateur CAT/digital-mode integrations remain pending. No transmit automation is enabled. Runtime and hardware testing remain pending.
