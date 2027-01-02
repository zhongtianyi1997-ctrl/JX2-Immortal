# JX2 Immortal · Cloudflare Worker

កម្មវិធី `jx2-immortal-api` បម្រើស្ថានភាព API និងបញ្ជី Game Server តាម HTTPS។ ការចេញផ្សាយ Worker នេះមិនប្ដូរ Launcher ដើមទេ។ គ្មានការផ្ទុកគណនី ការបញ្ជូនពាក្យសម្ងាត់ ការបញ្ចូល JP ឬការបើក Game Server នៅក្នុង Worker នេះទេ។

| សំណើ GET ឬ HEAD | លទ្ធផល |
| --- | --- |
| [/health](https://jx2-immortal-api.novagpscambodia.workers.dev/health) ឬ `/api/client/status` | ស្ថានភាព API, បញ្ជី Server, Login, Update, Register និង JP |
| `/api/client/server-list` | HTTP 503 និងបញ្ជីទទេ នៅពេលគ្មានអាសយដ្ឋានចេញផ្សាយ |
| `/manifest.json` | HTTP 503 ព្រោះគ្មានកញ្ចប់ Update សម្រាប់ចែកចាយ |

### គ្រប់គ្រងបញ្ជី Server

ទុកបញ្ជីទទេរហូតដល់មាន Game Server ផ្ទាល់ខ្លួន ដែលត្រូវនឹង Client និងបានសាក Login ចូលផែនទី និងរក្សាទុកតួអង្គរួច។ ទម្រង់បញ្ជីដូចកម្មវិធីសាកល្បងក្នុង Desktop Manager។ មិនទាន់មានភស្តុតាងថា Launcher ដើមអាចប្ដូរមកអានវាបានទេ។

ម្ចាស់ Worker អាចប្រើ [Variables and Secrets](https://developers.cloudflare.com/workers/configuration/environment-variables/) ក្នុង Settings ដើម្បីកំណត់អាសយដ្ឋានសម្រាប់បង្ហាញជាសាធារណៈ។ គ្មានការកំណត់តាមសំណើពីអ្នកលេងទេ។

1. កំណត់ `GAME_SERVER_IPV4` តែចំពោះ IPv4 សាធារណៈរបស់ម៉ាស៊ីនហ្គេមដែលអ្នកគ្រប់គ្រង និងចង់បង្ហាញដល់អ្នកលេង។
2. កំណត់ `PUBLISH_DIRECTORY` ជា `yes` ហើយ Deploy ដើម្បីចេញផ្សាយ។ ដកតម្លៃនេះចេញ ហើយ Deploy ម្ដងទៀតដើម្បីលាក់បញ្ជីវិញ។ ទុកអថេរទាំងពីរទទេក្នុងពេលសាកល្បង។
3. ចុច **ពិនិត្យ Cloudflare API** ក្នុង Desktop Manager។ `serverListed` បញ្ជាក់តែការចេញផ្សាយអាសយដ្ឋាន។ `gameLoginVerified` នៅតែ false រហូតដល់មានប្រព័ន្ធផ្ទៀងផ្ទាត់ Login ពិត។

### តេស្ត និងចេញផ្សាយ

រត់ពីថតគម្រោង។ ជំហានពីរដំបូងពិនិត្យកូដក្នុងម៉ាស៊ីន។ ជំហានចុងក្រោយពិនិត្យសេវាសាធារណៈ។

```sh
node --test cloudflare/worker.test.mjs
wrangler deploy --dry-run --config cloudflare/wrangler.jsonc
python3 -B desktop/cloud_status.py
```

កូដចេញផ្សាយនៅក្នុង `cloudflare/worker.mjs`។ ការផ្ញើកូដទៅ GitHub មិនចេញផ្សាយលើ Cloudflare ដោយស្វ័យប្រវត្តិទេ។ អាចប្រើ Edit code ក្នុង Worker ខាងលើ ឬ `wrangler deploy --config cloudflare/wrangler.jsonc` ក្រោយផ្ទៀងផ្ទាត់គណនី និងតេស្តរួច។ កុំដាក់ Token ឬព័ត៌មានគណនីក្នុងកូដ។
