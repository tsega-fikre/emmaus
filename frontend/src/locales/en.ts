import { TranslationType } from './am';

export const EN: TranslationType = {
  appName: "Expert Question Platform",
  appSubtitle: "Telegram Human Expert Q&A Platform",
  topHeaderMotto: "Church Expert Q&A Platform",
  topHeaderSub: "Ask • Learn • Build",

  // Navigation
  nav: {
    home: "Overview",
    questions: "Questions",
    experts: "Experts",
    departments: "Departments",
    reports: "Reports",
    users: "Users",
    settings: "Settings",
    bot: "Telegram Bot",
    audit: "Audit Logs",
    logout: "Sign Out",
  },

  // Hero Card
  hero: {
    title: "Welcome Back!",
    subtitle: "Welcome to the Human Expert Question Management Platform.",
    viewReports: "View Activity Reports",
    myAssignments: "My Assignments",
  },

  // Stat Cards
  stats: {
    dailyQuestions: "Today's Questions",
    experts: "Active Experts",
    answeredQuestions: "Answered Questions",
    last24Hours: "Past 24 Hours",
    questionsSuffix: "questions",
  },

  // Activity Chart
  chart: {
    title: "Activity Trends",
    filter7days: "7 Days",
    filter30days: "30 Days",
    seriesQuestions: "Incoming Questions",
    seriesAnswered: "Answered Questions",
    days: ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"],
  },

  // Recent Questions
  recentQuestions: {
    title: "Recent Questions",
    viewAll: "View All Questions",
    empty: "No recent questions found",
    statusAnswered: "Answered",
    statusInProgress: "In Progress",
    statusReview: "In Review",
    statusNew: "New",
  },

  // Active Experts
  activeExperts: {
    title: "Active Duty Experts",
    colName: "Name",
    colDepartment: "Department",
    colStatus: "Status",
    colLastActive: "Workload",
    statusWorking: "Working",
    statusAvailable: "Available",
    statusBusy: "Busy",
    statusAway: "Away",
    viewAll: "View All Experts",
  },

  // Performance Metrics
  performance: {
    title: "Operational Metrics",
    responseRate: "Response Rate",
    avgResponseTime: "Avg Response Time",
    totalUsers: "Total Users",
    avgRating: "Satisfaction Rating",
  },

  // Questions tab
  questions: {
    title: "Question Management",
    subtitle: "View, triage, assign, and manage incoming community questions",
    searchPlaceholder: "Search by ticket or keyword...",
    allDepartments: "All Departments",
    allStatuses: "All Statuses",
    ticketNumber: "Ticket #",
    sender: "Sender",
    department: "Department",
    questionContent: "Question Content",
    urgency: "Urgency",
    status: "Status",
    submittedAt: "Submitted At",
    actions: "Actions",
    viewDetails: "View Details",
    empty: "No questions match the criteria",
  },

  // Question Detail Modal
  questionModal: {
    title: "Question Details",
    unassignedDept: "Unassigned Department",
    urgent: "Urgent",
    sensitive: "Sensitive / Confidential",
    sender: "Sender",
    defaultSender: "Telegram User",
    sensitivityNotice: "Sensitivity Notice:",
    expertAssignment: "Expert Assignment",
    unassignedExpert: "No expert assigned yet",
    expertAnswer: "Prepared Answer",
    status: "Status",
    btnAssign: "Assign Expert",
    btnAnswer: "Draft / Edit Answer",
    btnReview: "Review & Approve Answer",
    btnClose: "Close",
  },

  // Assign Expert Modal
  assignModal: {
    title: "Assign Expert",
    submittedQuestion: "Question",
    selectPrompt: "Select an eligible expert:",
    assigning: "Assigning...",
    btnAssign: "Assign",
    btnCancel: "Cancel",
    errorSelect: "Please select an expert",
    errorGeneral: "An error occurred while assigning expert",
  },

  // Answer Modal
  answerModal: {
    title: "Draft Expert Answer",
    questionPrompt: "Submitted Question",
    answerLabel: "Your Expert Answer:",
    placeholder: "Type your answer here...",
    saveDraft: "Save Draft",
    submitting: "Submitting...",
    approveAndSend: "Submit for Review",
    errorMinLength: "Please provide a complete answer (at least 10 characters)",
    errorGeneral: "An error occurred while saving the answer",
  },

  // Review Modal
  reviewModal: {
    title: "Answer Review & Approval",
    questionPrompt: "Submitted Question",
    draftPrompt: "Draft Answer Prepared by Expert",
    decisionLabel: "Select Review Decision:",
    approve: "Approve",
    requestChanges: "Request Changes",
    reject: "Reject",
    commentLabel: "Review Feedback / Comments (Optional):",
    commentPlaceholder: "Feedback or explanation for the expert...",
    confirmDecision: "Confirm Decision",
    submitting: "Saving Decision...",
    errorGeneral: "An error occurred while saving review",
  },

  // Expert Detail Modal
  expertModal: {
    title: "Expert Profile & Workload",
    defaultTitle: "Specialist Expert",
    defaultDept: "General",
    status: "Status",
    verification: "Verification Level",
    verifyAction: "Verify",
    suspendAction: "Suspend",
    rejectAction: "Reject",
    workloadCapacity: "Workload Capacity",
    activeTickets: "Active Assigned Tickets",
    maxTickets: "Max Pending Limit",
    availability: "Availability Status",
    weeklySchedule: "Weekly Working Schedule",
    addSchedule: "Add Work Schedule",
    dayLabel: "Day",
    startTime: "Start Time",
    endTime: "End Time",
    days: ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"],
    specializations: "Specializations",
    addSpecialization: "Add Specialization",
    credentials: "Credentials & Experience",
    saveSuccess: "Expert updated successfully",
  },

  // Departments tab
  departmentsTab: {
    title: "Department Management",
    subtitle: "Manage the five core pastoral and counseling departments",
    expertsCount: "Experts",
    activeQuestions: "Active In-Progress Questions",
    head: "Department Head",
    deputy: "Deputy Head",
    description: "Description",
  },

  // Reports tab
  reportsTab: {
    title: "Performance & Operational Reports",
    subtitle: "Comprehensive question volume, turnaround time, and satisfaction analysis",
    exportPdf: "Export PDF",
    exportExcel: "Export Excel",
    avgResolution: "Avg Resolution Time",
    totalAnswered: "Total Resolved",
    departmentBreakdown: "Question Volume by Department",
  },

  // Settings tab
  settingsTab: {
    title: "System Settings",
    subtitle: "Configure Telegram bot and security policies",
    botStatus: "Telegram Bot Service Status",
    botRunning: "Active & Online",
    botPolling: "Intake Mode: Long Polling / Webhook",
    languagePreference: "Default Platform Language",
    saveSettings: "Save Settings",
  },

  // Audit tab
  auditTab: {
    title: "Security & Audit Trail",
    subtitle: "Immutable log of all administrative actions, logins, and workflow transitions",
    colTimestamp: "Timestamp",
    colActor: "Actor",
    colAction: "Action",
    colIp: "IP Address",
    colDetails: "Details",
    empty: "No audit records found",
  },

  // Users tab
  users: {
    title: "User Management",
    subtitle: "Manage platform administrators, department heads, and qualified experts",
    addUser: "+ Add New User",
    editUser: "Edit User",
    fullName: "Full Name",
    email: "Email Address",
    phone: "Phone Number",
    password: "Password",
    passwordHelp: "(Leave blank to keep current password)",
    role: "System Role",
    department: "Department",
    language: "Language Preference",
    accountStatus: "Account Status",
    active: "Active",
    suspended: "Suspended",
    save: "Save User",
    saving: "Saving...",
    successCreated: "User created successfully!",
    successUpdated: "User updated successfully!",
    deleteConfirm: "Are you sure you want to delete this user?",
    allRoles: "All Roles",
    searchPlaceholder: "Search by name or email...",
    subAdminNotice: "Sub Admins are authorized to create Department Heads and Experts only.",
  },

  // Status mapping
  statusLabels: {
    NEW: "New Question",
    CLASSIFYING: "Classifying",
    REVIEWING: "Under Review",
    WAITING_DEPARTMENT: "Routing to Dept",
    WAITING_EXPERT: "Awaiting Expert",
    ASSIGNED: "Assigned to Expert",
    IN_PROGRESS: "Drafting Answer",
    ANSWER_REVIEW: "Review Pending",
    APPROVED: "Answer Approved",
    COMPLETED: "Completed",
    REASSIGNED: "Reassigned",
    ESCALATED: "Escalated",
    CLOSED: "Closed",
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
    SUPER_ADMIN: "System Super Administrator",
    SUB_ADMIN: "Sub Administrator",
    DEPARTMENT_HEAD: "Department Head",
    DEPUTY_HEAD: "Deputy Head",
    EXPERT: "Department Expert",
    QUESTION_SENDER: "Question Sender",
  },

  departments: {
    d1: "Psychology & Mental Health",
    d2: "Church & Spiritual Affairs",
    d3: "Relationship & Family Affairs",
    d4: "Life Counseling & Advice",
    d5: "Other Matters",
  },

  urgencyLabels: {
    ROUTINE: "Routine",
    MEDIUM: "Medium",
    URGENT: "Urgent",
    CRITICAL: "Critical",
  },

  confidentialityLabels: {
    NORMAL: "Normal",
    CONFIDENTIAL: "Confidential",
    SENSITIVE: "Sensitive",
    HIGHLY_CONFIDENTIAL: "Highly Confidential",
  },

  footer: {
    copyright: "© 2026 Expert Question Platform | Faith and Knowledge Community",
    statusOperational: "System Operational",
    version: "v1.0.0",
  },

  common: {
    loading: "Loading data...",
    error: "An error occurred. Please try again.",
    retry: "Retry",
    save: "Save",
    cancel: "Cancel",
    submit: "Submit",
    actions: "Actions",
    details: "Details",
    assign: "Assign Expert",
    answer: "Draft Answer",
    review: "Review & Approve",
    edit: "Edit",
    delete: "Delete",
    status: "Status",
    refresh: "Refresh",
    close: "Close",
  },

  login: {
    title: "Expert Question Platform",
    subtitle: "Sign in to administrative dashboard",
    emailLabel: "Email Address",
    emailPlaceholder: "name@church.et",
    passwordLabel: "Password",
    passwordPlaceholder: "••••••••",
    submitButton: "Sign In",
    submitting: "Signing in...",
    demoAdmin: "SUPER_ADMIN",
    demoSubAdmin: "SUB_ADMIN",
    demoExpert: "EXPERT",
    demoHint: "Select a demo role for instant sign-in:",
    emptyError: "Please enter your email and password",
  },

  languages: {
    am: "አማርኛ",
    en: "English",
    om: "Afaan Oromoo",
  },

  botManagement: {
    title: "Telegram Bot Management",
    subtitle: "Manage Emmaus Bot messages, user-facing topics, secure token, and live telemetry",
    tabMonitoring: "Status & Health",
    tabMessages: "Messages & Locales",
    tabTopics: "User-Facing Topics",
    tabToken: "Secure Bot Token",
    statusConnected: "Connected (ONLINE)",
    statusMaintenance: "Maintenance (OFFLINE)",
    pollingActive: "Active (POLLING)",
    lastConnection: "Last Connection",
    registeredUsers: "Registered Telegram Users",
    totalQuestions: "Questions Received",
    deliveryFailures: "Delivery Failures",
    recentErrors: "Recent Error Logs",
    noErrors: "No error logs reported. Bot telemetry is completely healthy.",
    currentMaskedToken: "Active Bot Token (Masked)",
    tokenNeverExposed: "Token is permanently masked for security and never exposed in plaintext",
    maintenanceModeToggle: "Maintenance Mode",
    maintenanceNotice: "When maintenance mode is enabled, new questions are paused and users receive a friendly maintenance notice",
    selectLang: "Select Message Language:",
    welcomeMsg: "Welcome Greeting Message",
    mainMenuMsg: "Main Menu Prompt",
    aboutText: "About Platform Text",
    contactSupport: "Contact & Support Information",
    maintenanceMsg: "Maintenance Notice Message",
    btnSaveMessages: "Save Messages",
    successMessagesSaved: "Bot messages updated successfully across all languages!",
    topicsTitle: "User-Facing Topic Buttons",
    topicsSubtitle: "Configure display labels and descriptions for the 6 user-facing topics",
    colTopicCode: "Topic Code",
    colLabel: "Button Label",
    colDescription: "Description",
    colTargetDept: "Predefined Department",
    colActive: "Status",
    mappingLocked: "Department routing is locked",
    btnChangeMapping: "Change Department",
    btnSaveTopics: "Save Topics",
    successTopicsSaved: "User-facing topics updated successfully!",
    modalMappingTitle: "Topic-to-Department Routing Change (Protected)",
    modalMappingDesc: "This operation alters internal department routing. Explicit confirmation and a recorded reason are strictly required.",
    selectNewDept: "Select New Department:",
    reasonLabel: "Reason for Change:",
    reasonPlaceholder: "e.g. Organizational realignment or specialized redistribution...",
    confirmCheckbox: "I confirm that this routing alteration will be recorded in the immutable audit log",
    btnConfirmMapping: "Confirm Department Change",
    successMappingUpdated: "Topic-to-department routing updated successfully!",
    newTokenLabel: "New Telegram Bot Token:",
    newTokenPlaceholder: "123456789:ABCdefGHIjklMNOpqrsTUVwxyz...",
    tokenRestartNotice: "Notice: Updating the bot token requires restarting the bot container to begin polling with the new credentials.",
    btnReplaceToken: "Securely Replace Token",
    successTokenSaved: "New bot token saved securely!",
  }
};
