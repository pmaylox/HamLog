# 8N HamLog

Amateur radio logging software by Rose Rock Technologies, a planned 8N Ventures LLC company.

## Development status
v0.1 development foundation; not a production release.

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
