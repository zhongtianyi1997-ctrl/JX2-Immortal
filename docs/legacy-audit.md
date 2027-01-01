# ពិនិត្យឯកសារដើម និងលំដាប់ប្រើប្រាស់

បានពិនិត្យពីឯកសារលើថាស ដោយមិនបើកកម្មវិធី Windows និងមិនទាញទិន្នន័យពី Server ភាគីទីបី។ ឯកសារដើមនៅក្នុងថតដើមដដែល ហើយត្រូវបានដកចេញពី Git និង Docker build។

| ឯកសារដើម | អ្វីដែលរកឃើញ | អ្វីដែលត្រូវធ្វើ |
|---|---|---|
| `launcher.json` | JSON មាន `gameRoot`, `manifestUrl` និង `clientCount` | អាចកែបាន។ ទុកដូចដើម ព្រោះ URL នោះសម្រាប់កម្មវិធីធ្វើបច្ចុប្បន្នភាព Windows ។ |
| `jx2game.exe` | កម្មវិធី Windows PE32 | ទុកដូចដើម។ មិនមែនជា source code ។ |
| `runtime/jx2game.exe` និង `runtime/jx2game.dll` | កម្មវិធី Windows x64 និង .NET launcher មានឈ្មោះចាស់ URL របស់ CDN និង API និងឯកសាររូបភាពរបស់ launcher | ត្រូវការកូដ launcher ដើមដើម្បីប្ដូរ branding និងតេស្តការភ្ជាប់របស់ launcher នោះ។ |
| `runtime/jx2game.runtimeconfig.json` និង `runtime/jx2game.deps.json` | ការកំណត់ .NET 8.0.22 Windows Desktop និង dependencies | រក្សាទុក។ កែឯកសារទាំងនេះមិនអាចធ្វើឱ្យ .exe លេងលើ macOS បានទេ។ |
| `runtime/` | មាន 241 ឯកសារ រួមទាំង runtime និង launcher | មិនមាន source project របស់ហ្គេម ឬ server ក្នុងថតនេះ។ |
| `bin/so2game.exe`, `bin/client.exe`, `bin/jxbi.exe`, `bin/config.ini` | មានឈ្មោះត្រូវបានយោងក្នុង launcher ប៉ុន្តែរកមិនឃើញឯកសារ | ត្រូវការ client ពេញលេញសម្រាប់ការសាកល្បងដើម។ |
| Game server, account database, JP integration | រកមិនឃើញក្នុងសំណុំឯកសារ | បង្កើត backend ថ្មីសម្រាប់ Web Edition។ |

## ការរក្សាទុកលំដាប់មុខងារ

ព័ត៌មានក្នុងជួរឈរទីមួយបានមកពីឈ្មោះ និងសារខាងក្នុង launcher។ មិនបានផ្ទៀងផ្ទាត់ដំណើរការ live របស់ JX2 Return ទេ។

| មុខងារដែលឃើញ | JX2 Immortal Web Edition |
|---|---|
| Update | Browser ទាញឯកសារពេលបើកទំព័រ។ Server ពិនិត្យលេខកំណែមុនចូលលេង។ |
| Repair | ទាញឯកសារ Web ឡើងវិញ ហើយផ្ទៀងផ្ទាត់ SHA-256 តាម `/manifest.json` របស់ Web។ |
| Server list | មានបន្ទប់ Jade Summit មួយ បង្ហាញចំនួនអ្នកលេង និងរបៀបថែទាំ។ |
| Settings / Safe Graphics | ជម្រើសកាត់បន្ថយ effects រក្សាទុកក្នុង browser ។ |
| News | ម្ចាស់អាចផ្សាយដំណឹងពីផ្ទាំងគ្រប់គ្រង។ |
| Start Game | ចូលគណនី → ចូលលេង → ប្រយុទ្ធ → ត្រឡប់មកទំព័រគណនី។ |
| Install folder, ចំនួន Windows clients, ជួសជុល binary, social links ចាស់ | ទុកនៅ launcher ដើម។ Web រក្សា session មួយក្នុងគណនីនីមួយៗ។ |
| តួអង្គដើម, ផែនទី, skills, quests, guild, ទំនិញ និងសមតុល្យចាស់ | គ្មានទិន្នន័យផ្ទេរ ឬវិធីសាកល្បងសមភាពជាមួយហ្គេមដើម។ Web មាន arena និងគណនីថ្មី។ |

**កុំភ្ជាប់ `launcher.json` ដើមទៅ `/manifest.json` របស់ Web**។ ទម្រង់ទាំងពីរខុសគ្នា។ ការបើក launcher ចាស់អាចនៅតែភ្ជាប់ទៅ `jx2return.com`។ ការចូលលេង Web ប្រើតែ origin របស់អ្នក។

ដើម្បីពិនិត្យស្ថានភាពម្ដងទៀត សូមប្រើ `node tools/check-legacy.mjs` ក្នុងថតដែលមានឯកសារដើម ឬផ្ដល់ទីតាំងជាអាគុយម៉ង់។ វាប្រៀបធៀប SHA-256 របស់ឯកសារសំខាន់ ៤ ជាមួយតម្លៃពេលពិនិត្យដំបូង។ ការមាន hash ដូចគ្នាបង្ហាញតែថាឯកសារនោះមិនបានផ្លាស់ប្ដូរ។

## ប្រសិនបើទទួលបានឯកសារបន្ថែម

ត្រូវការកញ្ចប់ client និង server ដែលមានសិទ្ធិប្រើ ស្របជំនាន់គ្នា ជាមួយ source ឬឯកសារ API ផ្លូវការសម្រាប់ login, character និង JP។ ត្រូវផ្ទៀងផ្ទាត់ការតភ្ជាប់ និងការផ្ទេរទិន្នន័យលើបរិស្ថានសាកល្បងជាមុន។ គណនីរបស់ Web មិនអាចយកទៅចូល JX2 Return បានទេ។
