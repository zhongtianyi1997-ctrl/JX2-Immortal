# បើក JX2 Immortal ឱ្យអ្នកដទៃចូលលេង

Website និងហ្គេមប្រើ URL និងគណនីដូចគ្នាលើ Server មួយ។ ការបង្ហោះកូដនៅ GitHub មិនធ្វើឱ្យ Server ដំណើរការដោយស្វ័យប្រវត្តិទេ។ សូមជ្រើសរើសមួយក្នុងចំណោមវិធីខាងក្រោម។

## សាកល្បងពីម៉ាស៊ីនខ្លួនឯងដោយគ្មានគណនី Hosting

1. ត្រូវមាន Node.js 24.10 ឬថ្មីជាងនេះ។ ប្រសិនបើកម្មវិធីចាស់កំពុងដំណើរការ ចុច Ctrl+C ក្នុង Terminal ដើម្បីបិទវា។ ប្រើថតគម្រោងដដែលដើម្បីរក្សាគណនី។
2. បើក `Start-Public.command` លើ Mac ឬ `Start-Public.cmd` លើ Windows។ ជម្រើស Terminal ពីថតនេះគឺ `node server/desktop.js --public`។ ប្រសិនបើមិនទាន់មានគណនីម្ចាស់ សូមជ្រើសឈ្មោះ និងពាក្យសម្ងាត់ផ្ទាល់ខ្លួន ១២–១២៨ តួ។ ពេលវាយពាក្យសម្ងាត់មិនបង្ហាញអក្សរទេ។
3. កម្មវិធីទាញយក `cloudflared` ពី [GitHub ផ្លូវការរបស់ Cloudflare](https://github.com/cloudflare/cloudflared/releases/expanded_assets/2026.12.2) ផ្ទៀងផ្ទាត់ SHA-256 និងបើក [Quick Tunnel](https://developers.cloudflare.com/tunnel/get-started/quick-tunnels/) ទៅ port 3000 របស់ហ្គេម។ ប្រសិនបើ port នោះមានកម្មវិធីផ្សេងប្រើរួច ការបើកនឹងឈប់។
4. រង់ចាំសារ **Public test ready**។ កម្មវិធីបើក Browser បន្ទាប់ពីពិនិត្យកំណែហ្គេម, Database, ទំព័រដើម, `/register` និង `/play` ពីម៉ាស៊ីនផ្ទាល់ និងតាមតំណ HTTPS។ ការពិនិត្យខាងក្រៅអាចចំណាយពេល ៣ នាទី។ ចម្លងតំណ `https://….trycloudflare.com` ពី Terminal ឬ `data/public-url.txt` ផ្ញើទៅអ្នកលេង។ អ្នកដទៃអាចចូលគេហទំព័រ ចុះឈ្មោះនៅ `/register` និងលេងនៅ `/play` ដោយប្រើ Browser លើ Windows ឬ Mac។
5. ទុកម៉ាស៊ីនឱ្យភ្ញាក់ ភ្ជាប់អ៊ីនធឺណិត និងបើក Terminal។ ចុច Ctrl+C ដើម្បីបិទការចូលពីក្រៅ។ តំណអាចប្ដូររាល់ពេលបើក។ ដើម្បីប្រើតែឯងវិញ បើក `Start-Immortal.command` ឬ `Start-Immortal.cmd`។

បើឃើញ `Pending verification` សូមរង់ចាំការផ្ទៀងផ្ទាត់មុនផ្ញើតំណ។ `data/public-status.json` បង្ហាញលទ្ធផលពេលបើកចុងក្រោយ។ `local` សម្រាប់ Server លើម៉ាស៊ីន និង `external` សម្រាប់តំណខាងក្រៅ។ `ENOTFOUND` សម្គាល់បញ្ហាស្វែងរកឈ្មោះតាម DNS។ `HTTP 502` ឬ `HTTP 530` អាចកើតឡើងពេល Cloudflare កំពុងតភ្ជាប់។ កម្មវិធីប្រើ HTTP/2 ជាលំនាំដើមសម្រាប់ Quick Tunnel។ អាចប្រើ `TUNNEL_TRANSPORT_PROTOCOL=auto node server/desktop.js --public` ដើម្បីឱ្យ Cloudflare ជ្រើសរើសដោយស្វ័យប្រវត្តិ។

**ការចូលជាសាធារណៈ** អ្នកមានតំណអាចមើលព័ត៌មាន និងចំណាត់ថ្នាក់ ហើយអាចបង្កើតគណនីប្រសិនបើការចុះឈ្មោះបើក។ SQLite នៅ `data/immortal.sqlite` ក្នុងកុំព្យូទ័រដើម។ កុំផ្ញើថត `data/` ឬ `backups/`។ ប្រើទិន្នន័យសាកល្បង ហើយទុកការបញ្ចូលប្រាក់ពិតបិទ។ Quick Tunnel ជាតំណបណ្ដោះអាសន្នសម្រាប់សាកល្បង។

## បង្ហោះដោយមិនបាច់ទុក Mac បើក

ជម្រើសនេះប្រើ [Render Free](https://render.com/docs/free) នៅ Singapore ជាមួយ [Neon Free](https://neon.com/pricing)។ ពិនិត្យថាគម្រោងទាំងពីរបង្ហាញ Free និងថ្លៃបន្ថែមបិទមុនបញ្ជាក់។ បញ្ឈប់បើសេវាតម្រូវឱ្យបង់ប្រាក់។ គម្រោងខាងក្រោមប្រើ Database ថ្មី មិនផ្ទេរគណនី SQLite ពីម៉ាស៊ីនអ្នកឡើយ។

1. បង្កើតគម្រោងឯកជនសម្រាប់ហ្គេមនៅ [Neon Console](https://console.neon.tech/) លើ Free plan។ ជ្រើស Singapore ប្រសិនបើមាន។ ចម្លង connection string PostgreSQL សម្រាប់ Database នោះទៅប្រើផ្ទាល់ក្នុង Render។
2. ចូល [Deploy to Render](https://render.com/deploy?repo=https%3A%2F%2Fgithub.com%2Fzhongtianyi1997-ctrl%2FJX2-Immortal)។ ពិនិត្យ Blueprint ថាមានតែ Web Service មួយ ដែលមាន plan ជា `free`។
3. ក្នុងផ្ទាំងសម្ងាត់ Render កំណត់ `DATABASE_URL` ជា connection string និង `OWNER_PASSWORD` ជាពាក្យសម្ងាត់ពិសេស ១២–១២៨ តួសម្រាប់ម្ចាស់។ ឈ្មោះ Admin គឺ `ImmortalGM`។ អាចកំណត់ `OWNER_NAME` ផ្សេងមុនបើកដំបូង។ កុំដាក់ព័ត៌មានសម្ងាត់ក្នុង Chat, GitHub ឬឯកសារ `render.yaml`។
4. ក្រោយ Render បង្ហាញ Live សាកល្បង `/health`, `/register` និង `/play` លើ URL ដែល Render បានផ្ដល់។ ផ្ញើតែ URL សាធារណៈ។ នៅពេលផ្លាស់ប្ដូរ `OWNER_PASSWORD` ហើយបើកឡើងវិញ ពាក្យសម្ងាត់ម្ចាស់នឹងផ្លាស់ប្ដូរ ហើយ sessions ចាស់របស់ម្ចាស់ត្រូវបានបិទ។
5. Render Free អាចសម្រាកក្រោយគ្មានសំណើ ១៥ នាទី។ ការចូលលើកបន្ទាប់អាចយឺត ខណៈ Server ចាប់ផ្ដើម។ ប្រើ instance មួយ។ វគ្គប្រយុទ្ធចាប់ផ្ដើមឡើងវិញក្រោយ restart។ ទិន្នន័យគណនី XP និង JP នៅលើ PostgreSQL។ ប្រើឧបករណ៍បម្រុងទុក PostgreSQL សម្រាប់គម្រោងនេះ។ `npm run backup` សម្រាប់តែ SQLite នៅម៉ាស៊ីនផ្ទាល់។

កុំប្រើ Render Free ជាមួយ SQLite ក្នុងឯកសាររបស់ container។ កម្មវិធីកំណត់ឱ្យឈប់ ប្រសិនបើខ្វះ `DATABASE_URL` នៅលើ Render។ របៀបបង់ប្រាក់ និងការទូទាត់ពិតមិនទាន់បើកដោយស្វ័យប្រវត្តិទេ។
