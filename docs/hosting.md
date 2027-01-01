# JX2 Immortal • Server និង Backup

សម្រាប់សាកល្បងលើកុំព្យូទ័រផ្ទាល់ ប្រើ [ការណែនាំក្នុង README](../README.md)។ សម្រាប់ដាក់ឱ្យអ្នកលេងផ្សេងទៀតចូលតាម URL តែមួយ ការកំណត់ខាងក្រោមប្រើម៉ាស៊ីន Linux មួយដែលអ្នកគ្រប់គ្រង មាន Docker Compose និង Domain ភ្ជាប់ទៅម៉ាស៊ីននោះ។

## បើក Server ជាសាធារណៈនៅពេលអ្នករួចរាល់

1. ភ្ជាប់ DNS ទៅ IP ម៉ាស៊ីន។ អនុញ្ញាតឱ្យចូល HTTP និង HTTPS លើ TCP 80 និង 443។ កុំបើកច្រក 3000 ទៅអ៊ីនធឺណិត។
2. ត្រៀមកូដលើម៉ាស៊ីននោះ។

```sh
git clone https://github.com/zhongtianyi1997-ctrl/JX2-Immortal.git
cd JX2-Immortal
cp .env.example .env
```

3. កែ `.env` ឱ្យ `DOMAIN` មានឈ្មោះ Domain ពិត ដោយគ្មាន `https://` និងគ្មាន slash។ ជំនួស `YourOwnerName` ខាងក្រោមដោយឈ្មោះដែលអ្នកចង់បាន។ បង្កើតម្ចាស់នៅក្នុង volume មុនបើកឱ្យអ្នកលេងចូលបាន។

```sh
docker compose config --quiet
docker compose build game
docker compose run --rm --no-deps game node server/owner.js YourOwnerName
docker compose up -d
docker compose ps
docker compose logs --tail=60 game web
```

4. ពិនិត្យ `https://YOUR-DOMAIN/health` ហើយចូលលេងតាម `https://YOUR-DOMAIN` នៅលើ Windows ឬ Mac។ បើកការទូទាត់តែក្រោយបានផ្ទៀងផ្ទាត់ការចូលគណនី ការបម្រុងទុក និងការស្ដារទិន្នន័យ។ ការផ្ញើប្រាក់ប្រើការត្រួតពិនិត្យដោយមនុស្ស។ វាមិនមាន bank gateway, OTP ឬ MFA សម្រាប់ Admin ទេ។

Caddy គ្រប់គ្រង HTTPS និងបញ្ជូនសំណើទៅ Node.js ក្នុង Docker network ឯកជន។ `TRUST_PROXY=1` ប្រើនៅពីក្រោយ proxy ដែលជំនួស `X-Real-IP` ដោយខ្លួនឯង។ `PUBLIC_ORIGIN` ត្រូវតែដូចអាសយដ្ឋាននៅក្នុង browser។ ប្រើតែ game process មួយ។ បន្ទប់ប្រយុទ្ធនៅក្នុង memory។ SQLite នៅក្នុង volume `accounts`។ លើកុំព្យូទ័រផ្ទាល់ Database នៅ `data/immortal.sqlite`។ ការដំឡើងលើ VPS បង្កើតទិន្នន័យដាច់ដោយឡែក លើកលែងតែអ្នកបានផ្ទេរ backup។

## ថែទាំ និងរក្សាទិន្នន័យ

- លើម៉ាស៊ីនផ្ទាល់ ប្រើ `npm run backup`។ កូដប្រើ SQLite online backup បង្កើតឯកសារក្នុង `backups/`។
- លើ Docker ប្រើ `docker compose exec game node server/backup.js` ហើយចម្លងឯកសារចេញពី volume ឧទាហរណ៍ `docker compose cp game:/app/backups/immortal-123.sqlite ./backups/` ក្រោយបង្កើតថត `backups`។ ជំនួសឈ្មោះឯកសារតាមលទ្ធផលជាក់ស្ដែង។
- ឯកសារចម្លងមានព័ត៌មានគណនី session និងប្រតិបត្តិការ។ រក្សាវាក្នុងទីតាំងការពារដាច់ដោយឡែកពីម៉ាស៊ីន និង GitHub។ កុំប្រើ `docker compose down -v` លើទិន្នន័យដែលចង់រក្សា។
- សម្រាប់ស្ដារទិន្នន័យ បិទ Server ជាមុន។ រក្សាឯកសារចាស់ទាំងមូល រួមទាំង `-wal` និង `-shm` ប្រសិនបើមាន។ ស្ដារពី backup ចូលថតទិន្នន័យទទេជាឈ្មោះ `immortal.sqlite` ដែល user របស់ game អាចសរសេរបាន។ ផ្ទៀងផ្ទាត់គណនី សមតុល្យ និងប្រាក់ចូលចាប់ពីពេល backup មុនបើកវិញ។ ចៀសវាងការបញ្ចូលប្រតិបត្តិការដដែលម្ដងទៀត។
- កំណត់ពាក្យសម្ងាត់ម្ចាស់ថ្មីនៅលើម៉ាស៊ីនផ្ទាល់ដោយប្រើ `npm run owner -- YourOwnerName --reset` ឬលើ VPS `docker compose exec game node server/owner.js YourOwnerName --reset`។ ត្រូវប្រើឈ្មោះម្ចាស់ដដែល។ វាបិទ session របស់ម្ចាស់។
- មុន update ត្រូវ backup រួច `git pull --ff-only` និង `docker compose up -d --build`។ បើ browser ចាស់កំពុងបើក សូមផ្ទុកទំព័រឡើងវិញ។ មុនបើកទទួលប្រាក់ពិត សាកល្បងសំណើដដែលពីរដង ករណីបដិសេធ និងការស្ដារសមតុល្យក្នុងបរិស្ថានតេស្ត។
