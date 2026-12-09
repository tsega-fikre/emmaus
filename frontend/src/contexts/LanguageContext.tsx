import React, { createContext, useContext, useState, useEffect } from 'react';
import { Language, translations, TranslationType } from '../locales';
import { api } from '../api/client';

interface LanguageContextType {
  language: Language;
  setLanguage: (lang: Language) => void;
  t: TranslationType;
}

const LanguageContext = createContext<LanguageContextType | undefined>(undefined);

const STORAGE_KEY = 'expert_platform_lang';

export const LanguageProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [language, setLanguageState] = useState<Language>(() => {
    const saved = localStorage.getItem(STORAGE_KEY) as Language;
    if (saved && (saved === 'am' || saved === 'en' || saved === 'om')) {
      return saved;
    }
    return 'am'; // Amharic is the default
  });

  const setLanguage = (newLang: Language) => {
    setLanguageState(newLang);
    localStorage.setItem(STORAGE_KEY, newLang);

    // If user is logged in, optionally sync language preference to backend profile
    const storedUser = localStorage.getItem('auth_user');
    if (storedUser) {
      try {
        const userObj = JSON.parse(storedUser);
        if (userObj?.id) {
          api.updateUser(userObj.id, { language: newLang }).catch(() => {
            // Silently ignore if not reachable
          });
        }
      } catch (e) {
        // Ignore parse error
      }
    }
  };

  // Sync document font family / html lang attribute
  useEffect(() => {
    document.documentElement.lang = language;
  }, [language]);

  const value: LanguageContextType = {
    language,
    setLanguage,
    t: translations[language],
  };

  return <LanguageContext.Provider value={value}>{children}</LanguageContext.Provider>;
};

export const useLanguage = (): LanguageContextType => {
  const context = useContext(LanguageContext);
  if (!context) {
    throw new Error('useLanguage must be used within a LanguageProvider');
  }
  return context;
};

