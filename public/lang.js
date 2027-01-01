export let km = localStorage.getItem('language') !== 'en';
export const t = (khmer, english) => km ? khmer : english;
export function switchLanguage() {
  km = !km;
  localStorage.setItem('language', km ? 'km' : 'en');
}
export const label = key => ({
  home: t('ទំព័រដើម','Home'), login: t('ចូលគណនី','Sign in'), register: t('ចុះឈ្មោះ','Register'),
  play: t('ចូលលេង','Play now'), help: t('របៀបលេង','How to play'), leaders: t('ចំណាត់ថ្នាក់','Rankings'),
  admin: t('គ្រប់គ្រង','Admin'), settings: t('ការកំណត់','Settings'), repair: t('ពិនិត្យឯកសារ','Repair'),
  wallet: t('បញ្ចូល JP','Top up JP'), profile: t('គណនី','Account'), shop: t('ហាង','Shop'),
  logout: t('ចាកចេញ','Sign out'), notice: t('ដំណឹង','News'), save: t('រក្សាទុក','Save'),
  pending: t('រង់ចាំ','Pending'), approved: t('បានអនុម័ត','Approved'), rejected: t('បានបដិសេធ','Rejected'),
  adjust: t('កែសមតុល្យ JP','Adjust JP'), disable: t('ផ្អាក','Suspend'), enable: t('បើកវិញ','Enable'),
  order: t('បង្កើតសំណើ','Create order'), review: t('ពិនិត្យសំណើ','Review order'),
  approve: t('អនុម័ត JP','Credit JP'), reject: t('បដិសេធ','Reject'), refresh: t('ផ្ទុកឡើងវិញ','Refresh'),
  exit: t('ចាកចេញ','Leave'), search: t('ស្វែងរក','Search'), online: t('កំពុងលេង','playing'),
  history: t('ប្រវត្តិ JP','JP history'), maintenance: t('កំពុងថែទាំ','Maintenance'), empty: t('មិនទាន់មានទិន្នន័យ','No records yet'),
  username: t('ឈ្មោះគណនី','Username'), password: t('ពាក្យសម្ងាត់','Password'),
  controls: t('បញ្ជាតួអង្គ','Controls'), wave: t('វគ្គ','Wave'), kills: t('កម្ចាត់','Defeats'),
  robe: t('សម្លៀកបំពាក់','Robes'), equip: t('ពាក់','Equip'), equipped: t('កំពុងពាក់','Equipped'),
  ember: t('អគ្គី','Ember'), jade: t('ត្បូង','Jade'), frost: t('ទឹកកក','Frost'), sun: t('សុរិយា','Sun'),
  reload: t('ធ្វើបច្ចុប្បន្នភាព','Update'), retry: t('ព្យាយាមម្ដងទៀត','Retry')
})[key] || key;

export function errorText(code) {
  return ({
    username: t('ប្រើ A–Z, 0–9 និង _ ពី ៣ ដល់ ២០ តួ ដោយចាប់ផ្ដើមពីអក្សរ។','Use 3–20 letters, digits or _, starting with a letter.'),
    password: t('ពាក្យសម្ងាត់ត្រូវមានពី ១២ ដល់ ១២៨ តួ។','Password must contain 12–128 characters.'),
    taken: t('ឈ្មោះនេះមានអ្នកប្រើរួចហើយ។','Username already taken.'),
    login: t('សូមចូលគណនីឡើងវិញ។','Please sign in again.'),
    credentials: t('គណនី ឬពាក្យសម្ងាត់មិនត្រឹមត្រូវ ឬគណនីត្រូវបានផ្អាក។','Invalid credentials or suspended account.'),
    balance: t('សមតុល្យ JP មិនអនុញ្ញាតឱ្យធ្វើប្រតិបត្តិការនេះទេ។','Insufficient JP or balance limit reached.'),
    duplicate: t('លេខប្រតិបត្តិការនេះបានប្រើរួចហើយ។','Bank reference already used.'),
    processed: t('សំណើនេះបានដំណើរការរួចហើយ។','Already processed. Refresh the list.'),
    amount: t('ចំនួនទឹកប្រាក់មិនត្រឹមត្រូវ។','Verify the amount received.'),
    reference: t('លេខប្រតិបត្តិការត្រូវមាន ៦ ដល់ ៦៤ តួ (A–Z, 0–9, -)។','Reference must use 6–64 letters, digits or hyphens.'),
    payment: t('ការកំណត់ទូទាត់បានផ្លាស់ប្ដូរ។ សូមផ្ទុកឡើងវិញ។','Payment settings changed. Refresh and try again.'),
    pending: t('អ្នកមានសំណើមិនទាន់បញ្ចប់។','An order is already pending.'),
    busy: t('សូមរង់ចាំបន្តិច ហើយព្យាយាមម្តងទៀត។','Please wait before trying again.'),
    maintenance: label('maintenance'), closed: t('ការចុះឈ្មោះត្រូវបានបិទ។','Registration is closed.'),
    full: t('បន្ទប់ពេញ។ សូមចូលលេងនៅពេលក្រោយ។','The arena is full. Try again later.'),
    update: t('មានកំណែថ្មី។ សូមផ្ទុកទំព័រឡើងវិញ។','A new version is ready. Reload the page.'),
    left: t('បានផ្ដាច់ពី Server។ សូមចូលលេងម្ដងទៀត។','Disconnected. Join the arena again.'),
    network: t('មិនអាចភ្ជាប់ Server បានទេ។','Server unavailable.'),
    invalid: t('សូមពិនិត្យព័ត៌មានម្ដងទៀត។','Check the supplied values.'),
    disabled: t('គណនីនេះត្រូវបានផ្អាក។','Account is suspended.')
  })[code] || t('មិនអាចបញ្ចប់ប្រតិបត្តិការបានទេ។','Could not complete the request.');
}
