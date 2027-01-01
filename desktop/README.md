# JX2 Immortal · ឧបករណ៍តេស្ត Desktop

ឧបករណ៍នេះសម្រាប់ពិនិត្យកញ្ចប់ Client និងសាកល្បងផ្នែក Update នៅលើម៉ាស៊ីនខ្លួនឯង។ វាមិនបើក EXE មិនភ្ជាប់ CDN ភាគីទីបី ហើយមិនផ្ញើឯកសារទៅ GitHub។ វាមិនមាន Game Server, login, JP ឬកម្មវិធីហ្គេមទេ។ Website នៅដាច់ពីការតេស្តនេះ។

## បើកផ្ទាំងគ្រប់គ្រង

ត្រូវមាន Python 3.11 ឬថ្មីជាងនេះដែលរួមបញ្ចូល Tkinter។ ពន្លា ZIP ឧបករណ៍ទៅថតដាច់ដោយឡែកដែលអាចសរសេរបាន។ ចុចពីរដងលើ **Manage-Desktop.command** សម្រាប់ Mac ឬ **Manage-Desktop.cmd** សម្រាប់ Windows។ ផ្ទាំងនេះពិនិត្យថត Client និង GameServer នៅពេលបើក។ ចុច **ពិនិត្យ ZIP** ដើម្បីអានបញ្ជីឯកសារដោយមិនពន្លា ឬចុច **ពិនិត្យថត Client** ដើម្បីជ្រើសថតផ្សេង។

### សាកល្បង Update និង Repair

1. រៀបចំថតថ្មីមួយសម្រាប់កំណែនីមួយៗ និងប្រព័ន្ធនីមួយៗ។ ដាក់តែឯកសារដែលអ្នកគ្រប់គ្រង និងមានសិទ្ធិចែកចាយក្នុងថតរង `files/`។ ដាក់ `include.txt` នៅក្បែរ `files/`។ សរសេរផ្លូវឯកសារក្នុងទម្រង់ UTF-8 មួយក្នុងមួយបន្ទាត់ ដូចជា `bin/so2game.exe` ដោយគ្មាន `files/` នៅខាងមុខ។ កុំបញ្ចូលឯកសារ Server, ពាក្យសម្ងាត់ ឬទិន្នន័យអ្នកលេង។
2. ជ្រើស Windows ឬ macOS ហើយចុច **រៀបចំកញ្ចប់**។ ជ្រើសថតដែលផ្ទុក `include.txt` រួចបញ្ចូលលេខកំណែ។ កម្មវិធីបង្កើត `release.json` ដែលមានទំហំ និង SHA-256 របស់ឯកសារដែលបានជ្រើស។ វាមិនសរសេរជាន់បញ្ជីកំណែចាស់ទេ។
3. ចុច **Update / Repair** រួចជ្រើស `release.json` ពីប្រភពដែលអ្នកទុកចិត្ត។ ដើម្បីសាកល្បងការទាញលើម៉ាស៊ីនខ្លួនឯង ចុច **សាកល្បង HTTP** មុន រួចជ្រើសបញ្ជីដដែលពេលចុច **Update / Repair**។ ចុច **បិទ HTTP** ក្រោយពេលតេស្ត។
4. ច្បាប់ចម្លងថ្មីនៅក្នុង `JX2-Desktop/Managed/windows/` ឬ `JX2-Desktop/Managed/macos/`។ កម្មវិធីផ្លាស់ប្ដូរកំណែដែលប្រើក្នុងថតនេះក្រោយផ្ទៀងផ្ទាត់គ្រប់ឯកសាររួច។ ពេលមានឯកសារបាត់ ឬខូច ជ្រើសបញ្ជីដដែលម្ដងទៀតដើម្បីជួសជុល។ ចុច **ត្រឡប់កំណែមុន** ដើម្បីផ្ទៀងផ្ទាត់ និងប្រើច្បាប់ចម្លងពីមុនវិញ។ កំណែចាស់នៅតែប្រើទំហំថាស។

ការចម្លងកញ្ចប់មិនដំឡើងកម្មវិធី ឬប្ដូរអាសយដ្ឋាន Game Server ទេ។ ការសាកល្បង HTTP អនុញ្ញាតឱ្យកម្មវិធីផ្សេងលើម៉ាស៊ីនដដែលអានឯកសារដែលបានជ្រើសរហូតដល់អ្នកបិទ។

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

Only after checking every declared file, the tool opens a temporary HTTP preview on 127.0.0.1 with a random port. The manifest and approved file copies are accessible to local processes until Ctrl+C. A temporary directory needs space for one copy. The preview supports GET, HEAD, and single byte ranges. It does not update the original launcher settings or act as a public server. The manifest is specific to this tool. Compatibility with the original launcher has not been established.

## Managed copies from the command line

Run these commands from the project directory. On Windows, use `py -3` instead of `python3`. Rollback requires a previously activated release.

```sh
python3 -B desktop/update.py prepare windows 1.0 "/path/to/release"
python3 -B desktop/update.py sync "/path/to/release"
python3 -B desktop/update.py rollback windows
```

To fetch the listed files from your own HTTPS server, add `--origin https://updates.example.org` to `sync`, replacing the example origin with your own. Keep a trusted local copy of `release.json` inside the selected directory. Serve the approved payloads under `/files/` with an accurate Content-Length. The client rejects redirects, checks size and SHA-256, and keeps the active copy if the update fails. No HTTPS service is provisioned by these tools.

GitHub Actions exercises HTTP transfers on Windows, macOS and Linux and checks the Tk controls on Windows and macOS. The tests use temporary text fixtures and never run game code.
