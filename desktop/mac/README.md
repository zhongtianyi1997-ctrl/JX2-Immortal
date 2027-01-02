# JX2 Immortal on an Intel Mac

កម្មវិធី Mac នេះប្រើ Wine ដើម្បីបើក Launcher របស់អ្នកក្នុងថត Windows ដាច់ដោយឡែក។ សេវា Update និង Login របស់ Launcher នៅតែជា JX2 Return។ កម្មវិធីនេះមិនបង្កើត Game Server ឬផ្លាស់ប្ដូរគណនីទេ។

1. រក្សា **JX2 Immortal.app** នៅជាប់ថត **JX2-Desktop**។ ចុចពីរដងលើកម្មវិធី រួចចុច **តេស្ត Wine**។ លទ្ធផលត្រូវរក្សាទុកក្នុង `JX2-Desktop/Mac/Mac-check.txt`។ ការតេស្តនេះបើកតែ Windows command interpreter ទាំង ៦៤ និង ៣២ ប៊ីតដែលមានក្នុង Wine។
2. បើជឿទុកចិត្ត Launcher និងសេវាដើម ចុច **បើក Launcher ដើម** រួច **បន្ត**។ ឯកសារ Update អាចមានទំហំប្រហែល 3.35 GB។ ទុកឱ្យ Launcher បញ្ចប់ Update ហើយចុច **Play** នៅលើផ្ទាំងដើម។ ការតេស្ត Wine ជាប់មិនអាចធានាថា Update, ក្រាហ្វិក, Login និងហ្គេមអាចដំណើរការបានទេ។
3. បើមានបញ្ហា សូមពិនិត្យ `Mac-check.txt` និងសារនៅក្នុង Launcher។ កុំចែករំលែកទិន្នន័យគណនី។ កុំបិទប្រព័ន្ធសុវត្ថិភាព macOS។ Wine អាចអានឯកសារក្រោមសិទ្ធិគណនីអ្នក។ វាមិនមែនជាម៉ាស៊ីននិម្មិតឡើយ។

## ការពិនិត្យក្រោយដំឡើង

កម្មវិធី Mac ពិនិត្យទាំងថត `Launcher/bin` និង `Client/bin` ក្នុង Wine។ កំណែដែលបានសាកល្បងដាក់ឯកសារក្រោម `Launcher/bin`។ បើផ្ទាំងបង្ហាញថា Update ចប់ មិនចាំបាច់ពន្លា ZIP ឬដំឡើង Wine សាជាថ្មីទេ។ ប្រើផ្ទាំង Play របស់ Launcher ដើម។

បន្ទាប់ពីចុច Play, Launcher អាចសរសេរ `bin/data/serverlist_override.pak` ឡើងវិញ។ ការផ្ទៀងផ្ទាត់ SHA-256 អាចបង្ហាញថាឯកសារនេះខុសនឹងបញ្ជី Update។ ផ្ទៀងផ្ទាត់ម្ដងទៀតក្រោយ Update ចប់ មុនចុច Play។ កុំលុបឯកសារ Server ឬកែ DLL ដោយផ្អែកលើលទ្ធផលនេះ។

## Rebuild locally

The target is an Intel Mac with macOS 12 or later. Building requires Xcode Command Line Tools and Python 3.11+. The app is signed locally and has no Apple notarization. It depends on the sibling `JX2-Desktop/Mac` directory. Keep this directory private, including the Wine prefix and any player settings. The GitHub repository contains only the bridge and tests.

From a fresh checkout with your original extracted Windows launcher beside the project scripts, run the following commands once.

```sh
sh desktop/mac/runtime.sh
python3 -B desktop/mac/prepare.py
sh desktop/mac/build.sh
"./JX2 Immortal.app/Contents/MacOS/JX2Mac" --check
"./JX2 Immortal.app/Contents/MacOS/JX2Mac" --self-test
```

The runtime script fetches only the [Wine 11.23 macOS x64 release](https://github.com/Gcenx/macOS_Wine_builds/releases/tag/11.23) and verifies its published SHA-256. It can also accept an absolute path to that archive. The staging script checks the original launcher 1.0.86 package, copies its files into `JX2-Desktop/Mac/Prefix/drive_c/JX2Immortal/Launcher` and sets only the copy's game folder to `C:\JX2Immortal\Launcher`. It refuses an existing installation. Edits to the operator preview configuration do not change the service used by this app.

CI uses Wine's bundled Windows programs and opens the Mac UI with the game unavailable. CI never receives the Windows launcher or game client. No game is published by this workflow.
