# Local Helper RU — Community 0.1.0-preview

An early-stage Russian-language local text assistant with explicit confirmation
for changes, persistent SQLite notes, simple text documents and reminders.
No account, mandatory cloud service or third-party Python package is required for
the basic mode. This is an independent project. [Russian guide](README.md).

## Getting started

Install Python 3.10+ (3.12 recommended). In the project folder run
`python community.py` (Windows: `py -3 community.py`). Enter `/help` for the
Russian commands. Notes and reminder databases are stored in a separate local
user data folder. Do not store secrets; the databases are not encrypted.

A local Ollama chat is optional and disabled by default. See the Russian guide
and Ollama's official documentation for local-only setup. Model responses never
execute commands. Speech recognition, text-to-speech models, OS automation,
installers and prior private data are not included. Reminders require a running
application; missed reminders appear at the next launch.

Tests: `python -m unittest discover -s tests -v`. The current preview was tested
on Linux. Real Windows/macOS and local-model integration still need testing.
There are no verified public adoption metrics yet.

The source code of this Community edition is offered under MIT; external
software and models have their own licensing terms. [LICENSE](LICENSE).
