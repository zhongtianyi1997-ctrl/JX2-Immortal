# JX2 Immortal · ឧបករណ៍តេស្ត Desktop

ឧបករណ៍នេះសម្រាប់ពិនិត្យកញ្ចប់ Client និងសាកល្បងផ្នែក Update នៅលើម៉ាស៊ីនខ្លួនឯង។ វាមិនបើក EXE មិនភ្ជាប់ CDN ភាគីទីបី ហើយមិនផ្ញើឯកសារទៅ GitHub។ វាមិនមាន Game Server, login, JP ឬកម្មវិធីហ្គេមទេ។ Website នៅដាច់ពីការតេស្តនេះ។

## ពិនិត្យពី Mac ឬ Windows

ប្រើ Python 3.11 ឬថ្មីជាងនេះ។ បើក `Check-Desktop.command` លើ Mac ឬ `Check-Desktop.cmd` លើ Windows។ ថតឯកជនសម្រាប់ Client គឺ `JX2-Desktop/Client/`។ កញ្ចប់ Game Server ដាច់ដោយឡែកនៅ `JX2-Desktop/GameServer/`។ ការរកឃើញឈ្មោះឯកសារក៏នៅតែត្រូវការផ្ទៀងផ្ទាត់កំណែ និងការអនុញ្ញាតពីអ្នកផ្ដល់ហ្គេម។

ពីថតគម្រោង អាចពិនិត្យឈ្មោះឯកសារក្នុង ZIP ដែលមានពាក្យសម្ងាត់ដោយមិនពន្លា ឬដំណើរការវា។

```sh
python3 -B desktop/patch.py inspect "$HOME/Downloads/jx2-return.zip"
python3 -B -m unittest discover -s desktop -v
```

The Windows check looks for the three files referenced by this launcher version, all under the same installation root. The macOS check detects a potential app bundle or installer by name. These checks cannot certify compatibility, publisher identity or game availability.

## Operator update preview

For an authorized client distribution only, put an explicit `release.json` next to a `files/` directory, outside the repository. The descriptor must come from a trusted build or provider. The preview checks consistency with this list. It does not verify who produced it.

- `version` is a release label. Set `platform` to `windows` or `macos`. Use separate folders for each platform.
- `files` is an array of records. Each has a relative `path` below `files/` using forward slashes, a byte count `size` and a lowercase `sha256` value.
- A Windows preview requires `bin/so2game.exe`, `bin/jxbi.exe` and `bin/msvcm80.dll` for the inspected launcher. A macOS preview requires a supplied nonempty `.pkg` or `.dmg`. Supply only clean redistribution files. Keep server packages, configuration secrets, logs, saves and player data outside the release folder.

```sh
python3 -B desktop/patch.py preview "/path/to/authorized/release"
```

Only after checking every declared file, the tool opens a temporary HTTP preview on 127.0.0.1 with a random port. The manifest and approved file copies are accessible to local processes until Ctrl+C. A temporary directory needs space for one copy. The preview supports GET, HEAD, and single byte ranges. It does not update the original launcher settings or act as a public server. The manifest is a preview format. Integration with any specific launcher requires vendor support and testing.

GitHub Actions runs local HTTP tests on Windows, macOS and Linux with generated text fixtures. These tests validate update delivery only. They never use the operator’s ZIP or run a game executable.
