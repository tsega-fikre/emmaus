import { TranslationType } from './am';

export const OM: TranslationType = {
  appName: "Waltajjii Gaaffii Ogeessotaa",
  appSubtitle: "Waltajjii Gaaffii fi Deebii Telegram Ogeessa Namaa",
  topHeaderMotto: "Waltajjii Gaaffii fi Deebii Waldaa",
  topHeaderSub: "Gaafachuu • Barachuu • Ijaaruu",

  // Navigation
  nav: {
    home: "Fuula Duraa",
    questions: "Gaaffilee",
    experts: "Ogeeyyii",
    departments: "Bulchiinsa Kutaalee",
    reports: "Gabaasawwan",
    users: "Fayyadamtoota",
    settings: "Qindaa'ina",
    bot: "Boottii Teeleegraamaa",
    audit: "Galmee Nageenyaa",
    logout: "Ba'i",
  },

  // Hero Card
  hero: {
    title: "Baga Nagaan Dhuftan!",
    subtitle: "Gara Waltajjii Bulchiinsa Gaaffilee Ogeessota Namaatti Baga Nagaan Dhuftan.",
    viewReports: "Gabaasa Hojii Ilaali",
    myAssignments: "Qooda Hojii Koo",
  },

  // Stat Cards
  stats: {
    dailyQuestions: "Gaaffilee Har'aa",
    experts: "Ogeeyyii Hojii Irra Jiran",
    answeredQuestions: "Gaaffilee Deebi'an",
    last24Hours: "Sa'aatii 24 Darban",
    questionsSuffix: "gaaffilee",
  },

  // Activity Chart
  chart: {
    title: "Istaatistiksii Sochii",
    filter7days: "Guyyaa 7",
    filter30days: "Guyyaa 30",
    seriesQuestions: "Gaaffilee Dhiyaatan",
    seriesAnswered: "Gaaffilee Deebi'an",
    days: ["Wiixata", "Kibxata", "Roobii", "Kamisa", "Jimaata", "Sanbata", "Dilbata"],
  },

  // Recent Questions
  recentQuestions: {
    title: "Gaaffilee Dhiheenya Dhiyaatan",
    viewAll: "Gaaffilee Hundumaa Ilaali",
    empty: "Gaaffiin dhiheenya dhiyaate hin jiru",
    statusAnswered: "Deebi'eera",
    statusInProgress: "Hojjetamaa Jira",
    statusReview: "Gamaaggama Irra",
    statusNew: "Haaraa",
  },

  // Active Experts
  activeExperts: {
    title: "Ogeeyyii Hojii Irra Jiran",
    colName: "Maqaa",
    colDepartment: "Kutaa",
    colStatus: "Haala",
    colLastActive: "Ba'aa Hojii",
    statusWorking: "Hojii Irra",
    statusAvailable: "Qophii",
    statusBusy: "Hojiin Qabameera",
    statusAway: "Boqonnaa Irra",
    viewAll: "Ogeeyyii Hundumaa Ilaali",
  },

  // Performance Metrics
  performance: {
    title: "Raawwii Hojii",
    responseRate: "Reeshoo Deebii",
    avgResponseTime: "Giddu-galeessa Yeroo Deebii",
    totalUsers: "Waliigala Fayyadamtootaa",
    avgRating: "Giddu-galeessa Itti Quufiinsaa",
  },

  // Questions tab
  questions: {
    title: "Bulchiinsa Gaaffilee",
    subtitle: "Gaaffilee hawaasa irraa dhiyaatan hunda ilaalaa, ramadaa fi to'adhaa",
    searchPlaceholder: "Lakkoofsaan ykn barreeffamaan barbaadaa...",
    allDepartments: "Kutaalee Hundumaa",
    allStatuses: "Haalawwan Hundumaa",
    ticketNumber: "Lakkoofsa Gaaffii",
    sender: "Gaafataa",
    department: "Kutaa",
    questionContent: "Qabiyyee Gaaffii",
    urgency: "Ariifachiisummaa",
    status: "Haala",
    submittedAt: "Guyyaa Dhiyaate",
    actions: "Tarkaanfiiwwan",
    viewDetails: "Bal'ina Ilaali",
    empty: "Gaaffiin ulaagaa kanaan walgitu hin argamne",
  },

  // Question Detail Modal
  questionModal: {
    title: "Bal'ina Guutuu Gaaffii",
    unassignedDept: "Kutaan Hin Ramadamne",
    urgent: "Ariifachiisaa",
    sensitive: "Iccitii / Miira-qabeessa",
    sender: "Gaafataa",
    defaultSender: "Fayyadamaa Telegram",
    sensitivityNotice: "Hubachiisa Icciitii:",
    expertAssignment: "Ramaddii Ogeessaa",
    unassignedExpert: "Hamma ammaatti ogeessi hin ramadamne",
    expertAnswer: "Deebii Qophaa'e",
    status: "Haala",
    btnAssign: "Ogeessa Ramadi",
    btnAnswer: "Deebii Barreessi / Fooyyessi",
    btnReview: "Deebii Qoradhuu Raggaasi",
    btnClose: "Cufi",
  },

  // Assign Expert Modal
  assignModal: {
    title: "Ogeessa Ramaduu",
    submittedQuestion: "Gaaffii",
    selectPrompt: "Ogeessa ga'umsa qabu filadhaa:",
    assigning: "Ramadaa jira...",
    btnAssign: "Ramadi",
    btnCancel: "Dhiisi",
    errorSelect: "Mee ogeessa filadhaa",
    errorGeneral: "Ogeessa ramaduu irratti dogoggorri uumameera",
  },

  // Answer Modal
  answerModal: {
    title: "Deebii Ogeessaa Qopheessuu",
    questionPrompt: "Gaaffii Dhiyaate",
    answerLabel: "Deebii Ogeessaa Keessan:",
    placeholder: "Deebii keessan asitti barreessaa...",
    saveDraft: "Wixinee Olkaawi",
    submitting: "Ergaa jira...",
    approveAndSend: "Sakatta'amiinsaaf Galchi",
    errorMinLength: "Mee deebii guutuu barreessaa (yoo xiqqaate qubee 10)",
    errorGeneral: "Deebii olkaawuu irratti dogoggorri uumameera",
  },

  // Review Modal
  reviewModal: {
    title: "Gamaaggama fi Mirkaneessa Deebii",
    questionPrompt: "Gaaffii Dhiyaate",
    draftPrompt: "Wixinee Deebii Ogeessaan Qophaa'e",
    decisionLabel: "Gosa Murtoo Filadhaa:",
    approve: "Mirkaneessi",
    requestChanges: "Sirreeffama Gaafadhu",
    reject: "Kufaa Taasisi",
    commentLabel: "Yaada Gamaaggamaa (Dirqama Miti):",
    commentPlaceholder: "Yaada ykn ibsa ogeessaaf kennamu...",
    confirmDecision: "Murtoo Mirkaneessi",
    submitting: "Murtoo Olkaawaa Jira...",
    errorGeneral: "Gamaaggama olkaawuu irratti dogoggorri uumameera",
  },

  // Expert Detail Modal
  expertModal: {
    title: "Odeeffannoo Guutuu Ogeessaa",
    defaultTitle: "Ogeessa Kutaa",
    defaultDept: "Waliigala",
    status: "Haala",
    verification: "Sadarkaa Mirkaneessaa",
    verifyAction: "Mirkaneessi",
    suspendAction: "Dhoorki",
    rejectAction: "Kufaa Taasisi",
    workloadCapacity: "Dandeettii Ba'aa Hojii",
    activeTickets: "Gaaffilee Harkaa Qaban",
    maxTickets: "Daangaa Gaaffii Ol'aanaa",
    availability: "Haala Qophiinsaa",
    weeklySchedule: "Sagantaa Hojii Torbee",
    addSchedule: "Sagantaa Hojii Galmeessi",
    dayLabel: "Guyyaa",
    startTime: "Yeroo Jalqabaa",
    endTime: "Yeroo Xumuraa",
    days: ["Wiixata", "Kibxata", "Roobii", "Kamisa", "Jimaata", "Sanbata", "Dilbata"],
    specializations: "Ogummaawwan Addaa",
    addSpecialization: "Ogummaa Addaa Dabaladhu",
    credentials: "Ragaa Barnootaa fi Hojii",
    saveSuccess: "Odeeffannoon ogeessaa milkaa'inaan fooyya'eera",
  },

  // Departments tab
  departmentsTab: {
    title: "Bulchiinsa Kutaalee",
    subtitle: "Kutaalee gurguddoo shanan waldaa fi gorsaa bulchaa",
    expertsCount: "Ogeeyyii",
    activeQuestions: "Gaaffilee Hojii Irra Jiran",
    head: "Itti Gaafatamaa Kutaa",
    deputy: "Itti Aanaa Kutaa",
    description: "Ibsa",
  },

  // Reports tab
  reportsTab: {
    title: "Gabaasa Raawwii fi Hojii",
    subtitle: "Xiinxala baay'ina gaaffii, saffisa deebii fi itti quufiinsa tajaajilaa",
    exportPdf: "PDF Baasi",
    exportExcel: "Excel Baasi",
    avgResolution: "Giddu-galeessa Yeroo Deebii",
    totalAnswered: "Waliigala Kan Deebi'an",
    departmentBreakdown: "Raabsa Gaaffilee Kutaadhaan",
  },

  // Settings tab
  settingsTab: {
    title: "Qindaa'ina Sirnichaa",
    subtitle: "Qindaa'ina bootii Telegram fi nageenya sirnichaa",
    botStatus: "Haala Tajaajila Bootii Telegram",
    botRunning: "Hojjechaa Jira (Online)",
    botPolling: "Haala Gaaffii Fudhannaa: Polling / Webhook",
    languagePreference: "Afaan Idilee Sirnichaa",
    saveSettings: "Qindaa'ina Olkaawi",
  },

  // Audit tab
  auditTab: {
    title: "Galmee Nageenyaa fi Ooditii",
    subtitle: "Galmee hin jijjiiramne kan tarkaanfiiwwan bulchiinsaa fi nageenyaa",
    colTimestamp: "Guyyaa fi Sa'aatii",
    colActor: "Qaama Raawwate",
    colAction: "Tarkaanfii",
    colIp: "Teessoo IP",
    colDetails: "Bal'ina",
    empty: "Galmeen ooditii hin argamne",
  },

  // Users tab
  users: {
    title: "Bulchiinsa Fayyadamtootaa",
    subtitle: "Bulchitoota, itti gaafatamtoota kutaalee fi ogeessota bulchaa",
    addUser: "+ Fayyadamaa Haaraa Dabali",
    editUser: "Fayyadamaa Fooyyessi",
    fullName: "Maqaa Guutuu",
    email: "Teessoo Imeelii",
    phone: "Lakkoofsa Bilbilaa",
    password: "Jechama Darbiinsaa",
    passwordHelp: "(Yoo hin jijjiiramne duwwaa dhiisaa)",
    role: "Gahee Sirnichaa",
    department: "Kutaa",
    language: "Filannoo Afaanii",
    accountStatus: "Haala Herregaa",
    active: "Hojii Irra (Active)",
    suspended: "Kan Daangeffame (Suspended)",
    save: "Odeeffannoo Olkaawi",
    saving: "Olkaawaa Jira...",
    successCreated: "Fayyadamaan milkaa’inaan uumameera!",
    successUpdated: "Odeeffannoon fayyadamaa milkaa’inaan fooyya’eera!",
    deleteConfirm: "Dhuguma fayyadamaa kana haquu barbaadduu?",
    allRoles: "Gaheewwan Hundumaa",
    searchPlaceholder: "Maqaan ykn imeliin barbaadaa...",
    subAdminNotice: "Itti aanaan bulchaa itti gaafatamtoota kutaalee fi ogeessota qofa uumuu danda’a.",
  },

  // Status mapping
  statusLabels: {
    NEW: "Gaaffii Haaraa",
    CLASSIFYING: "Ramaddii Irra",
    REVIEWING: "Gamaaggama Irra",
    WAITING_DEPARTMENT: "Gara Kutaatti Erguu",
    WAITING_EXPERT: "Ogeessa Eegaa Jira",
    ASSIGNED: "Ogeessatti Ramadameera",
    IN_PROGRESS: "Deebiin Qophaa’aa Jira",
    ANSWER_REVIEW: "Gamaaggama Eegaa Jira",
    APPROVED: "Deebiin Raggaasifameera",
    COMPLETED: "Xumurameera",
    REASSIGNED: "Irra Deebiin Ramadameera",
    ESCALATED: "Gara Ol’aanootti Darbeera",
    CLOSED: "Cufameera",
  },

  // Actor / Role names MUST remain in English in every language
  roleLabels: {
    SUPER_ADMIN: "SUPER_ADMIN",
    SUB_ADMIN: "SUB_ADMIN",
    DEPARTMENT_HEAD: "DEPARTMENT_HEAD",
    DEPUTY_HEAD: "DEPUTY_HEAD",
    EXPERT: "EXPERT",
    QUESTION_SENDER: "QUESTION_SENDER",
  },

  roleDescriptions: {
    SUPER_ADMIN: "Bulchaa Ol’aanaa Sirnichaa",
    SUB_ADMIN: "Itti Aanaa Bulchaa",
    DEPARTMENT_HEAD: "Itti Gaafatamaa Kutaa",
    DEPUTY_HEAD: "Itti Aanaa Kutaa",
    EXPERT: "Ogeessa Kutaa",
    QUESTION_SENDER: "Gaafataa",
  },

  departments: {
    d1: "Dhimmoota Xiinsammuu fi Qalbii",
    d2: "Dhimmoota Waldaa fi Hafuuraa",
    d3: "Dhimmoota Walitti Dhufeenyaa fi Maatii",
    d4: "Gorsa Jireenyaa",
    d5: "Dhimmoota Biroo",
  },

  urgencyLabels: {
    ROUTINE: "Idilee",
    MEDIUM: "Giddu-galeessa",
    URGENT: "Ariifachiisaa",
    CRITICAL: "Murteessaa / Ulfaataa",
  },

  confidentialityLabels: {
    NORMAL: "Idilee",
    CONFIDENTIAL: "Iccitii",
    SENSITIVE: "Baay’ee Iccitii",
    HIGHLY_CONFIDENTIAL: "Eegumsa Addaa Barbaada",
  },

  footer: {
    copyright: "© 2026 Waltajjii Gaaffii Ogeessotaa | Hawaasa Amantii fi Beekumsaa",
    statusOperational: "Sirnichi Hojii Irra Jira...",
    version: "v1.0.0",
  },

  common: {
    loading: "Odeeffannoon fe’amaa jira...",
    error: "Dogoggorri uumameera; mee irra deebi’aa yaalaa",
    retry: "Irra Deebi’i Yaali",
    save: "Olkaawi",
    cancel: "Dhiisi",
    submit: "Dhiyeessi",
    actions: "Tarkaanfiiwwan",
    details: "Bal’ina",
    assign: "Ogeessa Ramadi",
    answer: "Deebii Barreessi",
    review: "Qoradhuu Raggaasi",
    edit: "Fooyyessi",
    delete: "Haqi",
    status: "Haala",
    refresh: "Haaromsi",
    close: "Cufi",
  },

  login: {
    title: "Waltajjii Gaaffii Ogeessotaa",
    subtitle: "Gara Daashboordii Bulchiinsaatti Seenaa",
    emailLabel: "Teessoo Imeelii",
    emailPlaceholder: "name@church.et",
    passwordLabel: "Jechama Darbiinsaa",
    passwordPlaceholder: "••••••••",
    submitButton: "Seeni",
    submitting: "Mirkaneessaa Jira...",
    demoAdmin: "SUPER_ADMIN",
    demoSubAdmin: "SUB_ADMIN",
    demoExpert: "EXPERT",
    demoHint: "Odeeffannoo seensaa saffisaa guutuuf isa armaan gadii filadhaa:",
    emptyError: "Mee imeelii fi jechama darbiinsaa galchaa",
  },

  languages: {
    am: "አማርኛ",
    en: "English",
    om: "Afaan Oromoo",
  },

  botManagement: {
    title: "Bulchiinsa Boottii Teeleegraamaa",
    subtitle: "Ergaawwan Boottii Emmaahuus, mata-dureewwan, fi qindaa'ina nageenyaa bulchaa",
    tabMonitoring: "Hordoffii fi Haala",
    tabMessages: "Ergaawwan fi Afaanota",
    tabTopics: "Mata-dureewwan",
    tabToken: "Tookanii Nageenyaa",
    statusConnected: "Walqabateera (ONLINE)",
    statusMaintenance: "Suphaa Irra (MAINTENANCE)",
    pollingActive: "Hojjechaa Jira (POLLING)",
    lastConnection: "Walqunnamtii Dhumaa",
    registeredUsers: "Fayyadamtoota Galmaa'an",
    totalQuestions: "Gaaffilee Fudhataman",
    deliveryFailures: "Ergaawwan Hin Geenyee",
    recentErrors: "Galmee Dogoggora Dhiyoo",
    noErrors: "Galmeen dogoggoraa hin jiru. Boottiin sirriitti hojjechaa jira.",
    currentMaskedToken: "Tookanii Ammaa (Dhokfame)",
    tokenNeverExposed: "Tookaniin nageenyaaf jecha guutummaatti hin agarsiifamu",
    maintenanceModeToggle: "Haala Suphaa (Maintenance Mode)",
    maintenanceNotice: "Haalli suphaa yoo banamu, gaaffiin haaraan hin fudhatamu; ergaan suphaa fayyadamtootaaf ergama",
    selectLang: "Afaan Ergaa Filadhaa:",
    welcomeMsg: "Ergaa Baga Nagaan Dhuftanii",
    mainMenuMsg: "Ergaa Baafata Duraa",
    aboutText: "Waa'ee Waltajjichaa (About)",
    contactSupport: "Teessoo Gargaarsaa fi Deeggarsaa",
    maintenanceMsg: "Ergaa Yeroo Suphaa",
    btnSaveMessages: "Ergaawwan Olkaawi",
    successMessagesSaved: "Ergaawwan boottii afaanota hundaaniyyuu milkaa'inaan haaromfameera!",
    topicsTitle: "Mata-dureewwan Fayyadamtootaa",
    topicsSubtitle: "Mata-dureewwan 6n fayyadamaaf mul'atan maqaa fi ibsa isaanii sirreessaa",
    colTopicCode: "Koodii Mata-duree",
    colLabel: "Maqaa Qabduu",
    colDescription: "Ibsa",
    colTargetDept: "Kutaa Ramadame (Predefined Department)",
    colActive: "Haala",
    mappingLocked: "Ramaddiin kutaa cufameera",
    btnChangeMapping: "Kutaa Ramadame Jijjiiri",
    btnSaveTopics: "Mata-dureewwan Olkaawi",
    successTopicsSaved: "Mata-dureewwan milkaa'inaan haaromfamaniiru!",
    modalMappingTitle: "Jijjiirraa Ramaddii Mata-duree (Eegumsa Qabu)",
    modalMappingDesc: "Tarkaanfiin kun ramaddii kutaa keessoo jijjiira. Mirkaneessi fi sababni galchuun dirqama.",
    selectNewDept: "Kutaa Haaraa Filadhaa:",
    reasonLabel: "Sababa Jijjiirraa:",
    reasonPlaceholder: "Fkn: Sirreeffama qabiyyee ykn ramaddii kutaalee...",
    confirmCheckbox: "Jijjiirraan ramaddii kun galmee nageenyaa (Audit Log) irratti akka galmaa'u nan mirkaneessa",
    btnConfirmMapping: "Ramaddii Mirkaneessi",
    successMappingUpdated: "Ramaddiin mata-duree milkaa'inaan jijjiirameera!",
    newTokenLabel: "Tookanii Boottii Haaraa:",
    newTokenPlaceholder: "123456789:ABCdefGHIjklMNOpqrsTUVwxyz...",
    tokenRestartNotice: "Hubachiisa: Tookaniin haaraan akka hojjetuuf koontaineriin boottii deebi'ee ka'uu (restart) qaba.",
    btnReplaceToken: "Tookanii Jijjiiri",
    successTokenSaved: "Tookaniin boottii haaraan milkaa'inaan olkaa'ameera!",
  }
};
