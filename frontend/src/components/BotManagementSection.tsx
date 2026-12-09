import React, { useState, useEffect } from 'react';
import {
  Bot,
  Activity,
  MessageSquare,
  Tag,
  Key,
  RefreshCw,
  AlertTriangle,
  ShieldCheck,
  CheckCircle2,
  Lock,
  Save,
  ToggleLeft,
  ToggleRight,
  Info,
} from 'lucide-react';
import { api } from '../api/client';
import { BotConfig, BotTopicItem, BotMonitoringStatus, Department } from '../types';
import { useLanguage } from '../contexts/LanguageContext';
import { getDepartmentName } from '../locales';

interface BotManagementSectionProps {
  departments: Department[];
}

export const BotManagementSection: React.FC<BotManagementSectionProps> = ({ departments }) => {
  const { t, language } = useLanguage();

  const [activeSubTab, setActiveSubTab] = useState<'monitoring' | 'messages' | 'topics' | 'token'>('monitoring');
  const [selectedLang, setSelectedLang] = useState<'am' | 'en' | 'om'>('am');

  const [status, setStatus] = useState<BotMonitoringStatus | null>(null);
  const [config, setConfig] = useState<BotConfig | null>(null);
  const [topics, setTopics] = useState<BotTopicItem[]>([]);

  const [loading, setLoading] = useState<boolean>(true);
  const [saving, setSaving] = useState<boolean>(false);
  const [successMsg, setSuccessMsg] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  // Form State for Messages
  const [welcomeMsgs, setWelcomeMsgs] = useState<Record<string, string>>({});
  const [mainMenuMsgs, setMainMenuMsgs] = useState<Record<string, string>>({});
  const [aboutTexts, setAboutTexts] = useState<Record<string, string>>({});
  const [contactTexts, setContactTexts] = useState<Record<string, string>>({});
  const [maintenanceMsgs, setMaintenanceMsgs] = useState<Record<string, string>>({});
  const [maintenanceMode, setMaintenanceMode] = useState<boolean>(false);

  // Form State for Token Replacement
  const [newToken, setNewToken] = useState<string>('');
  const [tokenNotice, setTokenNotice] = useState<string | null>(null);

  // State for Protected Topic Mapping Modal
  const [mappingModalTopic, setMappingModalTopic] = useState<BotTopicItem | null>(null);
  const [newTargetDept, setNewTargetDept] = useState<string>('');
  const [mappingReason, setMappingReason] = useState<string>('');
  const [mappingConfirmed, setMappingConfirmed] = useState<boolean>(false);
  const [mappingLoading, setMappingLoading] = useState<boolean>(false);

  const fetchBotData = async () => {
    setLoading(true);
    setErrorMsg(null);
    try {
      const [st, cfg, top] = await Promise.all([
        api.getBotStatus().catch(() => null),
        api.getBotConfig().catch(() => null),
        api.getBotTopics().catch(() => ({ topics: [] })),
      ]);
      setStatus(st);
      if (cfg) {
        setConfig(cfg);
        setWelcomeMsgs(cfg.welcome_message || {});
        setMainMenuMsgs(cfg.main_menu_message || {});
        setAboutTexts(cfg.about_text || {});
        setContactTexts(cfg.contact_support_text || {});
        setMaintenanceMsgs(cfg.maintenance_message || {});
        setMaintenanceMode(cfg.maintenance_mode || false);
      }
      if (top && top.topics) {
        setTopics(top.topics);
      }
    } catch (err: any) {
      setErrorMsg(err.message || t.common.error);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchBotData();
  }, []);

  const showToast = (msg: string) => {
    setSuccessMsg(msg);
    setTimeout(() => setSuccessMsg(null), 5000);
  };

  // Toggle Maintenance Mode
  const handleToggleMaintenance = async () => {
    try {
      const updated = await api.updateBotConfig({ maintenance_mode: !maintenanceMode });
      setMaintenanceMode(updated.maintenance_mode);
      if (status) {
        setStatus({
          ...status,
          connection_status: updated.maintenance_mode ? 'MAINTENANCE' : 'CONNECTED',
        });
      }
      showToast(t.botManagement.successMessagesSaved);
    } catch (err: any) {
      setErrorMsg(err.message || t.common.error);
    }
  };

  // Save Messages
  const handleSaveMessages = async () => {
    setSaving(true);
    setErrorMsg(null);
    try {
      await api.updateBotConfig({
        welcome_message: welcomeMsgs,
        main_menu_message: mainMenuMsgs,
        about_text: aboutTexts,
        contact_support_text: contactTexts,
        maintenance_message: maintenanceMsgs,
        maintenance_mode: maintenanceMode,
      });
      showToast(t.botManagement.successMessagesSaved);
    } catch (err: any) {
      setErrorMsg(err.message || t.common.error);
    } finally {
      setSaving(false);
    }
  };

  // Save Topics
  const handleSaveTopics = async () => {
    setSaving(true);
    setErrorMsg(null);
    try {
      const res = await api.updateBotTopics(topics);
      setTopics(res.topics);
      showToast(t.botManagement.successTopicsSaved);
    } catch (err: any) {
      setErrorMsg(err.message || t.common.error);
    } finally {
      setSaving(false);
    }
  };

  // Execute Protected Topic Mapping Change
  const handleConfirmMappingChange = async () => {
    if (!mappingModalTopic || !newTargetDept || !mappingReason.trim() || !mappingConfirmed) {
      return;
    }
    setMappingLoading(true);
    setErrorMsg(null);
    try {
      const res = await api.updateBotTopicMapping({
        topic_code: mappingModalTopic.code,
        new_target_department_name: newTargetDept,
        confirm_mapping_change: true,
        reason: mappingReason.trim(),
      });
      setTopics(res.topics);
      setMappingModalTopic(null);
      setMappingReason('');
      setMappingConfirmed(false);
      showToast(t.botManagement.successMappingUpdated);
    } catch (err: any) {
      setErrorMsg(err.message || t.common.error);
    } finally {
      setMappingLoading(false);
    }
  };

  // Replace Bot Token
  const handleReplaceToken = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newToken.trim()) return;
    setSaving(true);
    setErrorMsg(null);
    setTokenNotice(null);
    try {
      const res = await api.updateBotToken(newToken.trim());
      setTokenNotice(res.message);
      setNewToken('');
      if (status && res.masked_token) {
        setStatus({
          ...status,
          bot_info: { ...status.bot_info, masked_token: res.masked_token },
        });
      }
      showToast(t.botManagement.successTokenSaved);
    } catch (err: any) {
      setErrorMsg(err.message || t.common.error);
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="max-w-7xl mx-auto space-y-6">
      {/* Header Banner */}
      <div className="bg-white p-6 rounded-2xl shadow-sm border border-slate-200 flex flex-wrap items-center justify-between gap-4">
        <div className="flex items-center gap-3">
          <div className="w-12 h-12 rounded-2xl bg-[#112A4D] flex items-center justify-center text-[#F3E900] shadow-sm">
            <Bot className="w-6 h-6" />
          </div>
          <div>
            <h2 className="text-lg font-bold text-[#183B68]">{t.botManagement.title}</h2>
            <p className="text-xs text-slate-500">{t.botManagement.subtitle}</p>
          </div>
        </div>

        <button
          onClick={fetchBotData}
          disabled={loading}
          className="flex items-center gap-2 px-3.5 py-2 bg-slate-100 hover:bg-slate-200 text-slate-700 rounded-xl text-xs font-bold transition-colors"
        >
          <RefreshCw className={`w-3.5 h-3.5 ${loading ? 'animate-spin' : ''}`} />
          <span>{t.common.refresh}</span>
        </button>
      </div>

      {/* Notifications / Alerts */}
      {successMsg && (
        <div className="p-4 bg-emerald-50 text-emerald-800 border border-emerald-200 rounded-xl text-xs font-bold flex items-center gap-2">
          <CheckCircle2 className="w-4 h-4 text-emerald-600 shrink-0" />
          <span>{successMsg}</span>
        </div>
      )}
      {errorMsg && (
        <div className="p-4 bg-red-50 text-red-700 border border-red-200 rounded-xl text-xs font-bold flex items-center gap-2">
          <AlertTriangle className="w-4 h-4 text-red-600 shrink-0" />
          <span>{errorMsg}</span>
        </div>
      )}

      {/* Sub-Tab Navigation Bar */}
      <div className="flex flex-wrap items-center gap-2 border-b border-slate-200 pb-2">
        <button
          onClick={() => setActiveSubTab('monitoring')}
          className={`flex items-center gap-2 px-4 py-2.5 rounded-xl text-xs font-bold transition-all ${
            activeSubTab === 'monitoring'
              ? 'bg-[#183B68] text-white shadow-sm'
              : 'bg-white text-slate-600 hover:bg-slate-50 border border-slate-200'
          }`}
        >
          <Activity className="w-4 h-4" />
          <span>{t.botManagement.tabMonitoring}</span>
        </button>

        <button
          onClick={() => setActiveSubTab('messages')}
          className={`flex items-center gap-2 px-4 py-2.5 rounded-xl text-xs font-bold transition-all ${
            activeSubTab === 'messages'
              ? 'bg-[#183B68] text-white shadow-sm'
              : 'bg-white text-slate-600 hover:bg-slate-50 border border-slate-200'
          }`}
        >
          <MessageSquare className="w-4 h-4" />
          <span>{t.botManagement.tabMessages}</span>
        </button>

        <button
          onClick={() => setActiveSubTab('topics')}
          className={`flex items-center gap-2 px-4 py-2.5 rounded-xl text-xs font-bold transition-all ${
            activeSubTab === 'topics'
              ? 'bg-[#183B68] text-white shadow-sm'
              : 'bg-white text-slate-600 hover:bg-slate-50 border border-slate-200'
          }`}
        >
          <Tag className="w-4 h-4" />
          <span>{t.botManagement.tabTopics}</span>
        </button>

        <button
          onClick={() => setActiveSubTab('token')}
          className={`flex items-center gap-2 px-4 py-2.5 rounded-xl text-xs font-bold transition-all ${
            activeSubTab === 'token'
              ? 'bg-[#183B68] text-white shadow-sm'
              : 'bg-white text-slate-600 hover:bg-slate-50 border border-slate-200'
          }`}
        >
          <Key className="w-4 h-4" />
          <span>{t.botManagement.tabToken}</span>
        </button>
      </div>

      {/* SUB-TAB 1: TELEMETRY & HEALTH MONITORING */}
      {activeSubTab === 'monitoring' && (
        <div className="space-y-6">
          {/* Quick Metrics Grid */}
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
            {/* Status Card */}
            <div className="bg-white p-5 rounded-2xl shadow-sm border border-slate-200 flex flex-col justify-between">
              <div>
                <span className="text-[11px] font-bold text-slate-500 uppercase tracking-wider">{t.common.status}</span>
                <div className="mt-2 flex items-center gap-2">
                  <span className={`w-3 h-3 rounded-full ${maintenanceMode ? 'bg-amber-500' : 'bg-emerald-500 animate-pulse'}`} />
                  <span className="text-sm font-extrabold text-[#183B68]">
                    {maintenanceMode ? t.botManagement.statusMaintenance : t.botManagement.statusConnected}
                  </span>
                </div>
              </div>
              <p className="text-[11px] text-slate-400 mt-2">{t.botManagement.pollingActive}</p>
            </div>

            {/* Registered Users */}
            <div className="bg-white p-5 rounded-2xl shadow-sm border border-slate-200">
              <span className="text-[11px] font-bold text-slate-500 uppercase tracking-wider">{t.botManagement.registeredUsers}</span>
              <p className="text-2xl font-black text-[#183B68] mt-2 font-mono">{status?.registered_users ?? 0}</p>
              <p className="text-[11px] text-emerald-600 font-semibold mt-1">Telegram Senders</p>
            </div>

            {/* Questions Received */}
            <div className="bg-white p-5 rounded-2xl shadow-sm border border-slate-200">
              <span className="text-[11px] font-bold text-slate-500 uppercase tracking-wider">{t.botManagement.totalQuestions}</span>
              <p className="text-2xl font-black text-[#183B68] mt-2 font-mono">{status?.total_questions_received ?? 0}</p>
              <p className="text-[11px] text-blue-600 font-semibold mt-1">All Channels</p>
            </div>

            {/* Delivery Failures */}
            <div className="bg-white p-5 rounded-2xl shadow-sm border border-slate-200">
              <span className="text-[11px] font-bold text-slate-500 uppercase tracking-wider">{t.botManagement.deliveryFailures}</span>
              <p className="text-2xl font-black text-red-600 mt-2 font-mono">{status?.delivery_failures ?? 0}</p>
              <p className="text-[11px] text-slate-400 mt-1">Failed Bot Dispatches</p>
            </div>
          </div>

          {/* Maintenance Mode & Token Quick Info Row */}
          <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
            {/* Maintenance Toggle */}
            <div className="bg-white p-5 rounded-2xl shadow-sm border border-slate-200 flex flex-col justify-between">
              <div>
                <h4 className="text-sm font-bold text-[#183B68] flex items-center gap-2">
                  <ShieldCheck className="w-4 h-4 text-[#183B68]" />
                  <span>{t.botManagement.maintenanceModeToggle}</span>
                </h4>
                <p className="text-xs text-slate-500 mt-1 leading-relaxed">
                  {t.botManagement.maintenanceNotice}
                </p>
              </div>

              <div className="mt-4 pt-4 border-t border-slate-100 flex items-center justify-between">
                <span className="text-xs font-bold text-slate-700">
                  {maintenanceMode ? t.botManagement.statusMaintenance : t.botManagement.statusConnected}
                </span>
                <button
                  onClick={handleToggleMaintenance}
                  className="flex items-center gap-1 text-[#183B68] hover:text-[#112A4D] font-bold text-xs"
                >
                  {maintenanceMode ? (
                    <ToggleRight className="w-8 h-8 text-amber-500" />
                  ) : (
                    <ToggleLeft className="w-8 h-8 text-slate-400" />
                  )}
                </button>
              </div>
            </div>

            {/* Masked Token & Username */}
            <div className="bg-white p-5 rounded-2xl shadow-sm border border-slate-200 flex flex-col justify-between">
              <div>
                <h4 className="text-sm font-bold text-[#183B68] flex items-center gap-2">
                  <Lock className="w-4 h-4 text-[#183B68]" />
                  <span>{t.botManagement.currentMaskedToken}</span>
                </h4>
                <div className="mt-2 p-2.5 bg-slate-50 rounded-xl border border-slate-200 font-mono text-xs text-slate-700 truncate">
                  {status?.bot_info?.masked_token || config?.masked_token || '929124****:********************'}
                </div>
                <p className="text-[11px] text-slate-400 mt-1 flex items-center gap-1">
                  <Info className="w-3.5 h-3.5" />
                  <span>{t.botManagement.tokenNeverExposed}</span>
                </p>
              </div>

              <div className="mt-3 text-xs text-slate-600 flex items-center justify-between">
                <span>{config?.bot_username || '@jit_gibi_gubae_EmmausBot'}</span>
                <span className="text-[11px] text-slate-400">{status?.last_connection ? new Date(status.last_connection).toLocaleString() : 'Live'}</span>
              </div>
            </div>
          </div>

          {/* Recent Errors Log Card */}
          <div className="bg-white p-6 rounded-2xl shadow-sm border border-slate-200 space-y-4">
            <h4 className="text-sm font-bold text-[#183B68]">{t.botManagement.recentErrors}</h4>
            {status?.recent_errors && status.recent_errors.length > 0 ? (
              <div className="divide-y divide-slate-100 text-xs">
                {status.recent_errors.map((err) => (
                  <div key={err.id} className="py-2.5 flex items-center justify-between gap-4">
                    <div className="flex items-center gap-2">
                      <AlertTriangle className="w-4 h-4 text-red-500 shrink-0" />
                      <div>
                        <p className="font-bold text-slate-800">{err.message}</p>
                        <p className="text-[10px] text-slate-400 font-mono">Type: {err.type}</p>
                      </div>
                    </div>
                    <span className="text-[10px] text-slate-400 shrink-0">
                      {err.created_at ? new Date(err.created_at).toLocaleString() : '—'}
                    </span>
                  </div>
                ))}
              </div>
            ) : (
              <div className="py-6 text-center text-slate-400 text-xs bg-slate-50 rounded-xl border border-slate-100">
                <CheckCircle2 className="w-6 h-6 text-emerald-500 mx-auto mb-1.5" />
                <p>{t.botManagement.noErrors}</p>
              </div>
            )}
          </div>
        </div>
      )}

      {/* SUB-TAB 2: MESSAGES & MULTILINGUAL CUSTOMIZATION */}
      {activeSubTab === 'messages' && (
        <div className="bg-white p-6 rounded-2xl shadow-sm border border-slate-200 space-y-6">
          {/* Language Selector Pills */}
          <div className="flex items-center gap-2 border-b border-slate-100 pb-4">
            <span className="text-xs font-bold text-slate-700 mr-2">{t.botManagement.selectLang}</span>
            <button
              type="button"
              onClick={() => setSelectedLang('am')}
              className={`px-3 py-1.5 rounded-xl text-xs font-bold transition-all ${
                selectedLang === 'am'
                  ? 'bg-[#183B68] text-white shadow-sm'
                  : 'bg-slate-100 text-slate-600 hover:bg-slate-200'
              }`}
            >
              🇪🇹 አማርኛ (Amharic)
            </button>
            <button
              type="button"
              onClick={() => setSelectedLang('en')}
              className={`px-3 py-1.5 rounded-xl text-xs font-bold transition-all ${
                selectedLang === 'en'
                  ? 'bg-[#183B68] text-white shadow-sm'
                  : 'bg-slate-100 text-slate-600 hover:bg-slate-200'
              }`}
            >
              🇬🇧 English
            </button>
            <button
              type="button"
              onClick={() => setSelectedLang('om')}
              className={`px-3 py-1.5 rounded-xl text-xs font-bold transition-all ${
                selectedLang === 'om'
                  ? 'bg-[#183B68] text-white shadow-sm'
                  : 'bg-slate-100 text-slate-600 hover:bg-slate-200'
              }`}
            >
              🌳 Afaan Oromoo
            </button>
          </div>

          {/* Form Fields for Selected Language */}
          <div className="space-y-4">
            <div>
              <label className="block text-xs font-bold text-slate-700 mb-1.5">
                {t.botManagement.welcomeMsg} ({selectedLang.toUpperCase()})
              </label>
              <textarea
                rows={3}
                value={welcomeMsgs[selectedLang] || ''}
                onChange={(e) => setWelcomeMsgs({ ...welcomeMsgs, [selectedLang]: e.target.value })}
                className="w-full text-xs p-3 bg-slate-50 border border-slate-200 rounded-xl focus:bg-white focus:outline-none focus:ring-2 focus:ring-[#183B68]"
              />
            </div>

            <div>
              <label className="block text-xs font-bold text-slate-700 mb-1.5">
                {t.botManagement.mainMenuMsg} ({selectedLang.toUpperCase()})
              </label>
              <input
                type="text"
                value={mainMenuMsgs[selectedLang] || ''}
                onChange={(e) => setMainMenuMsgs({ ...mainMenuMsgs, [selectedLang]: e.target.value })}
                className="w-full text-xs p-3 bg-slate-50 border border-slate-200 rounded-xl focus:bg-white focus:outline-none focus:ring-2 focus:ring-[#183B68]"
              />
            </div>

            <div>
              <label className="block text-xs font-bold text-slate-700 mb-1.5">
                {t.botManagement.aboutText} ({selectedLang.toUpperCase()})
              </label>
              <textarea
                rows={3}
                value={aboutTexts[selectedLang] || ''}
                onChange={(e) => setAboutTexts({ ...aboutTexts, [selectedLang]: e.target.value })}
                className="w-full text-xs p-3 bg-slate-50 border border-slate-200 rounded-xl focus:bg-white focus:outline-none focus:ring-2 focus:ring-[#183B68]"
              />
            </div>

            <div>
              <label className="block text-xs font-bold text-slate-700 mb-1.5">
                {t.botManagement.contactSupport} ({selectedLang.toUpperCase()})
              </label>
              <input
                type="text"
                value={contactTexts[selectedLang] || ''}
                onChange={(e) => setContactTexts({ ...contactTexts, [selectedLang]: e.target.value })}
                className="w-full text-xs p-3 bg-slate-50 border border-slate-200 rounded-xl focus:bg-white focus:outline-none focus:ring-2 focus:ring-[#183B68]"
              />
            </div>

            <div>
              <label className="block text-xs font-bold text-slate-700 mb-1.5">
                {t.botManagement.maintenanceMsg} ({selectedLang.toUpperCase()})
              </label>
              <textarea
                rows={2}
                value={maintenanceMsgs[selectedLang] || ''}
                onChange={(e) => setMaintenanceMsgs({ ...maintenanceMsgs, [selectedLang]: e.target.value })}
                className="w-full text-xs p-3 bg-slate-50 border border-slate-200 rounded-xl focus:bg-white focus:outline-none focus:ring-2 focus:ring-[#183B68]"
              />
            </div>
          </div>

          <div className="pt-3 border-t border-slate-100 flex items-center justify-end">
            <button
              onClick={handleSaveMessages}
              disabled={saving}
              className="flex items-center gap-2 px-5 py-2.5 bg-[#F3E900] text-[#112A4D] font-black rounded-xl text-xs hover:bg-[#E2D900] shadow-sm transition-colors"
            >
              <Save className="w-4 h-4" />
              <span>{saving ? t.common.loading : t.botManagement.btnSaveMessages}</span>
            </button>
          </div>
        </div>
      )}

      {/* SUB-TAB 3: USER-FACING TOPICS */}
      {activeSubTab === 'topics' && (
        <div className="bg-white p-6 rounded-2xl shadow-sm border border-slate-200 space-y-6">
          <div className="flex flex-wrap items-center justify-between gap-4">
            <div>
              <h3 className="text-base font-bold text-[#183B68]">{t.botManagement.topicsTitle}</h3>
              <p className="text-xs text-slate-500">{t.botManagement.topicsSubtitle}</p>
            </div>

            <button
              onClick={handleSaveTopics}
              disabled={saving}
              className="flex items-center gap-2 px-4 py-2 bg-[#F3E900] text-[#112A4D] font-black rounded-xl text-xs hover:bg-[#E2D900] shadow-sm transition-colors"
            >
              <Save className="w-4 h-4" />
              <span>{saving ? t.common.loading : t.botManagement.btnSaveTopics}</span>
            </button>
          </div>

          <div className="space-y-4">
            {topics.map((top, idx) => (
              <div key={top.code} className="p-4 bg-slate-50 rounded-2xl border border-slate-200 space-y-3">
                <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-200 pb-2.5">
                  <div className="flex items-center gap-2">
                    <span className="w-6 h-6 rounded-lg bg-[#183B68] text-white flex items-center justify-center font-bold text-xs">
                      {idx + 1}
                    </span>
                    <span className="font-mono text-xs font-bold text-slate-700">{top.code}</span>
                  </div>

                  <div className="flex items-center gap-3">
                    <div className="flex items-center gap-1.5 px-3 py-1 bg-white border border-slate-200 rounded-lg text-xs font-semibold text-[#183B68]">
                      <Lock className="w-3.5 h-3.5 text-amber-600" />
                      <span>{top.target_department_name}</span>
                    </div>

                    <button
                      type="button"
                      onClick={() => {
                        setMappingModalTopic(top);
                        setNewTargetDept(top.target_department_name);
                        setMappingReason('');
                        setMappingConfirmed(false);
                      }}
                      className="text-xs text-amber-700 hover:text-amber-800 font-bold underline"
                    >
                      {t.botManagement.btnChangeMapping}
                    </button>
                  </div>
                </div>

                {/* Multilingual Labels Grid */}
                <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
                  <div>
                    <label className="block text-[11px] font-bold text-slate-600 mb-1">Label (Amharic)</label>
                    <input
                      type="text"
                      value={top.labels?.am || ''}
                      onChange={(e) => {
                        const copy = [...topics];
                        copy[idx].labels = { ...copy[idx].labels, am: e.target.value };
                        setTopics(copy);
                      }}
                      className="w-full text-xs p-2.5 bg-white border border-slate-200 rounded-xl focus:outline-none focus:ring-1 focus:ring-[#183B68]"
                    />
                  </div>

                  <div>
                    <label className="block text-[11px] font-bold text-slate-600 mb-1">Label (English)</label>
                    <input
                      type="text"
                      value={top.labels?.en || ''}
                      onChange={(e) => {
                        const copy = [...topics];
                        copy[idx].labels = { ...copy[idx].labels, en: e.target.value };
                        setTopics(copy);
                      }}
                      className="w-full text-xs p-2.5 bg-white border border-slate-200 rounded-xl focus:outline-none focus:ring-1 focus:ring-[#183B68]"
                    />
                  </div>

                  <div>
                    <label className="block text-[11px] font-bold text-slate-600 mb-1">Label (Afaan Oromoo)</label>
                    <input
                      type="text"
                      value={top.labels?.om || ''}
                      onChange={(e) => {
                        const copy = [...topics];
                        copy[idx].labels = { ...copy[idx].labels, om: e.target.value };
                        setTopics(copy);
                      }}
                      className="w-full text-xs p-2.5 bg-white border border-slate-200 rounded-xl focus:outline-none focus:ring-1 focus:ring-[#183B68]"
                    />
                  </div>
                </div>

                {/* Multilingual Descriptions Grid */}
                <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
                  <div>
                    <label className="block text-[11px] font-semibold text-slate-500 mb-1">Description (Amharic)</label>
                    <input
                      type="text"
                      value={top.descriptions?.am || ''}
                      onChange={(e) => {
                        const copy = [...topics];
                        copy[idx].descriptions = { ...copy[idx].descriptions, am: e.target.value };
                        setTopics(copy);
                      }}
                      className="w-full text-xs p-2 bg-white border border-slate-200 rounded-xl focus:outline-none focus:ring-1 focus:ring-[#183B68]"
                    />
                  </div>

                  <div>
                    <label className="block text-[11px] font-semibold text-slate-500 mb-1">Description (English)</label>
                    <input
                      type="text"
                      value={top.descriptions?.en || ''}
                      onChange={(e) => {
                        const copy = [...topics];
                        copy[idx].descriptions = { ...copy[idx].descriptions, en: e.target.value };
                        setTopics(copy);
                      }}
                      className="w-full text-xs p-2 bg-white border border-slate-200 rounded-xl focus:outline-none focus:ring-1 focus:ring-[#183B68]"
                    />
                  </div>

                  <div>
                    <label className="block text-[11px] font-semibold text-slate-500 mb-1">Description (Afaan Oromoo)</label>
                    <input
                      type="text"
                      value={top.descriptions?.om || ''}
                      onChange={(e) => {
                        const copy = [...topics];
                        copy[idx].descriptions = { ...copy[idx].descriptions, om: e.target.value };
                        setTopics(copy);
                      }}
                      className="w-full text-xs p-2 bg-white border border-slate-200 rounded-xl focus:outline-none focus:ring-1 focus:ring-[#183B68]"
                    />
                  </div>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* SUB-TAB 4: SECURE BOT TOKEN MANAGEMENT */}
      {activeSubTab === 'token' && (
        <div className="bg-white p-6 rounded-2xl shadow-sm border border-slate-200 space-y-6">
          <div>
            <h3 className="text-base font-bold text-[#183B68]">{t.botManagement.tabToken}</h3>
            <p className="text-xs text-slate-500">{t.botManagement.tokenNeverExposed}</p>
          </div>

          <div className="p-4 bg-slate-50 rounded-2xl border border-slate-200 space-y-2">
            <span className="text-xs font-bold text-slate-600">{t.botManagement.currentMaskedToken}</span>
            <p className="text-sm font-mono text-[#183B68] font-bold">
              {status?.bot_info?.masked_token || config?.masked_token || '929124****:********************'}
            </p>
          </div>

          <form onSubmit={handleReplaceToken} className="space-y-4 max-w-xl">
            <div>
              <label className="block text-xs font-bold text-slate-700 mb-1.5">
                {t.botManagement.newTokenLabel}
              </label>
              <input
                type="text"
                value={newToken}
                onChange={(e) => setNewToken(e.target.value)}
                placeholder={t.botManagement.newTokenPlaceholder}
                className="w-full text-xs p-3 bg-slate-50 border border-slate-200 rounded-xl font-mono focus:bg-white focus:outline-none focus:ring-2 focus:ring-[#183B68]"
              />
            </div>

            <div className="p-3 bg-amber-50 border border-amber-200 rounded-xl flex items-start gap-2 text-xs text-amber-800">
              <Info className="w-4 h-4 text-amber-600 shrink-0 mt-0.5" />
              <span>{t.botManagement.tokenRestartNotice}</span>
            </div>

            {tokenNotice && (
              <div className="p-3 bg-emerald-50 border border-emerald-200 rounded-xl text-xs font-bold text-emerald-800">
                {tokenNotice}
              </div>
            )}

            <button
              type="submit"
              disabled={saving || !newToken.trim()}
              className="px-5 py-2.5 bg-[#183B68] hover:bg-[#112A4D] text-white font-bold rounded-xl text-xs shadow-sm transition-colors disabled:opacity-50"
            >
              {saving ? t.common.loading : t.botManagement.btnReplaceToken}
            </button>
          </form>
        </div>
      )}

      {/* PROTECTED MODAL: CHANGE TOPIC-TO-DEPARTMENT MAPPING */}
      {mappingModalTopic && (
        <div className="fixed inset-0 z-50 bg-black/60 backdrop-blur-sm flex items-center justify-center p-4">
          <div className="bg-white rounded-2xl shadow-2xl max-w-lg w-full border border-slate-200 overflow-hidden">
            <div className="bg-[#183B68] text-white p-4 flex items-center justify-between">
              <div className="flex items-center gap-2">
                <Lock className="w-5 h-5 text-[#F3E900]" />
                <h3 className="font-bold text-sm">{t.botManagement.modalMappingTitle}</h3>
              </div>
              <button
                onClick={() => setMappingModalTopic(null)}
                className="text-white hover:bg-white/10 p-1 rounded-lg"
              >
                ✕
              </button>
            </div>

            <div className="p-6 space-y-4">
              <p className="text-xs text-slate-600 leading-relaxed">
                {t.botManagement.modalMappingDesc}
              </p>

              <div>
                <span className="text-xs font-bold text-slate-700">{t.botManagement.colTopicCode}፦</span>
                <span className="text-xs font-mono font-bold text-[#183B68] ml-2">{mappingModalTopic.code}</span>
              </div>

              <div>
                <label className="block text-xs font-bold text-slate-700 mb-1.5">
                  {t.botManagement.selectNewDept}
                </label>
                <select
                  value={newTargetDept}
                  onChange={(e) => setNewTargetDept(e.target.value)}
                  className="w-full text-xs p-2.5 bg-slate-50 border border-slate-200 rounded-xl focus:outline-none focus:ring-1 focus:ring-[#183B68]"
                >
                  {departments.map((d) => (
                    <option key={d.id} value={d.name_am}>
                      {getDepartmentName(d, language)} ({d.name_am})
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <label className="block text-xs font-bold text-slate-700 mb-1.5">
                  {t.botManagement.reasonLabel}
                </label>
                <input
                  type="text"
                  value={mappingReason}
                  onChange={(e) => setMappingReason(e.target.value)}
                  placeholder={t.botManagement.reasonPlaceholder}
                  className="w-full text-xs p-2.5 bg-slate-50 border border-slate-200 rounded-xl focus:outline-none focus:ring-1 focus:ring-[#183B68]"
                />
              </div>

              <div className="p-3 bg-amber-50 rounded-xl border border-amber-200 flex items-start gap-2">
                <input
                  type="checkbox"
                  id="confirm_mapping"
                  checked={mappingConfirmed}
                  onChange={(e) => setMappingConfirmed(e.target.checked)}
                  className="mt-0.5 rounded text-[#183B68] focus:ring-[#183B68]"
                />
                <label htmlFor="confirm_mapping" className="text-xs text-amber-900 font-medium select-none">
                  {t.botManagement.confirmCheckbox}
                </label>
              </div>

              <div className="flex items-center justify-end gap-2 pt-2 border-t border-slate-100">
                <button
                  type="button"
                  onClick={() => setMappingModalTopic(null)}
                  className="px-4 py-2 text-xs font-bold text-slate-600 hover:bg-slate-100 rounded-xl"
                >
                  {t.assignModal.btnCancel}
                </button>
                <button
                  type="button"
                  onClick={handleConfirmMappingChange}
                  disabled={mappingLoading || !mappingConfirmed || !mappingReason.trim()}
                  className="px-4 py-2 text-xs font-bold bg-[#183B68] text-white rounded-xl hover:bg-[#112A4D] disabled:opacity-50"
                >
                  {mappingLoading ? t.common.loading : t.botManagement.btnConfirmMapping}
                </button>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};

