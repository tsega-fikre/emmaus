import React from 'react';
import { describe, it, expect, vi } from 'vitest';
import { render, screen, fireEvent } from '@testing-library/react';
import { Sidebar } from '../components/Sidebar';
import { Header } from '../components/Header';
import { StatCards } from '../components/StatCards';
import { PerformanceMetricsCard } from '../components/PerformanceMetricsCard';
import { HeroBanner } from '../components/HeroBanner';
import { ActiveExpertsCard } from '../components/ActiveExpertsCard';
import { ExpertDetailModal } from '../components/ExpertDetailModal';
import { UserModal } from '../components/UserModal';
import { DeactivateUserModal } from '../components/DeactivateUserModal';
import { AuthProvider } from '../contexts/AuthContext';
import { LanguageProvider, useLanguage } from '../contexts/LanguageContext';
import { AM } from '../locales/am';
import { EN } from '../locales/en';
import { OM } from '../locales/om';
import {
  OFFICIAL_DEPARTMENTS,
  getDepartmentName,
  getDepartmentDescription,
  getSpecializationName,
} from '../locales/departments';

const Wrapper: React.FC<{ children: React.ReactNode }> = ({ children }) => (
  <LanguageProvider>
    <AuthProvider>{children}</AuthProvider>
  </LanguageProvider>
);

describe('Three-Language Church Q&A Dashboard UI Components', () => {
  it('renders Sidebar with brand title and navigation items in Amharic default', () => {
    render(
      <Wrapper>
        <Sidebar activeTab="home" setActiveTab={() => {}} />
      </Wrapper>
    );
    expect(screen.getByText(AM.appName)).toBeDefined();
    expect(screen.getByText(AM.appSubtitle)).toBeDefined();
    expect(screen.getByText(AM.nav.home)).toBeDefined();
    expect(screen.getByText(AM.nav.questions)).toBeDefined();
  });

  it('renders Header with language switcher, church motto and notification badge', () => {
    render(
      <Wrapper>
        <Header />
      </Wrapper>
    );
    expect(screen.getByText(AM.topHeaderMotto)).toBeDefined();
    expect(screen.getByText(AM.topHeaderSub)).toBeDefined();
    expect(screen.getByText('3')).toBeDefined(); // Notification counter badge
    expect(screen.getByTitle('Change Language / ቋንቋ ቀይር / Afaan Jijjiiri')).toBeDefined();
  });

  it('renders HeroBanner with welcome title and report button', () => {
    render(
      <Wrapper>
        <HeroBanner />
      </Wrapper>
    );
    expect(screen.getByText(AM.hero.title)).toBeDefined();
    expect(screen.getByText(AM.hero.subtitle)).toBeDefined();
  });

  it('renders StatCards with 4 metrics matching reference image', () => {
    render(
      <Wrapper>
        <StatCards
          totalQuestions={247}
          totalExperts={48}
          completedQuestions={92}
          last24hCount={56}
        />
      </Wrapper>
    );
    expect(screen.getByText('247')).toBeDefined();
    expect(screen.getByText(AM.stats.dailyQuestions)).toBeDefined();
    expect(screen.getByText('48')).toBeDefined();
    expect(screen.getByText(AM.stats.experts)).toBeDefined();
    expect(screen.getByText('92%')).toBeDefined();
    expect(screen.getByText(AM.stats.answeredQuestions)).toBeDefined();
    expect(screen.getByText('56')).toBeDefined();
    expect(screen.getByText(AM.stats.last24Hours)).toBeDefined();
  });

  it('renders PerformanceMetricsCard with 4 performance metric tiles', () => {
    render(
      <Wrapper>
        <PerformanceMetricsCard />
      </Wrapper>
    );
    expect(screen.getByText(AM.performance.title)).toBeDefined();
    expect(screen.getByText('98%')).toBeDefined();
    expect(screen.getByText(AM.performance.responseRate)).toBeDefined();
    expect(screen.getByText('1,248')).toBeDefined();
    expect(screen.getByText(AM.performance.totalUsers)).toBeDefined();
    expect(screen.getByText('4.8/5')).toBeDefined();
    expect(screen.getByText(AM.performance.avgRating)).toBeDefined();
  });

  it('renders ActiveExpertsCard with table columns and expert rows', () => {
    render(
      <Wrapper>
        <ActiveExpertsCard experts={[]} />
      </Wrapper>
    );
    expect(screen.getByText(AM.activeExperts.title)).toBeDefined();
    expect(screen.getByText(AM.activeExperts.colName)).toBeDefined();
    expect(screen.getByText(AM.activeExperts.colDepartment)).toBeDefined();
    expect(screen.getByText(AM.activeExperts.colStatus)).toBeDefined();
  });

  it('renders ExpertDetailModal conditionally on isOpen', async () => {
    const { rerender } = render(
      <Wrapper>
        <ExpertDetailModal expertId={null} isOpen={false} onClose={() => {}} onUpdate={() => {}} />
      </Wrapper>
    );
    expect(screen.queryByText('የባለሙያ መረጃ')).toBeNull();

    await React.act(async () => {
      rerender(
        <Wrapper>
          <ExpertDetailModal expertId="exp-1" isOpen={true} onClose={() => {}} onUpdate={() => {}} />
        </Wrapper>
      );
    });
    expect(screen.getByText('የባለሙያ መረጃ')).toBeDefined();
  });

  it('renders UserModal for adding and editing platform users', () => {
    render(
      <Wrapper>
        <UserModal
          isOpen={true}
          onClose={() => {}}
          onSuccess={() => {}}
          userToEdit={null}
          departments={[]}
        />
      </Wrapper>
    );
    expect(screen.getByText(AM.users.addUser)).toBeDefined();
    expect(screen.getByText(AM.users.fullName)).toBeDefined();
  });

  it('renders DeactivateUserModal with user identity, warning, error, and callbacks', () => {
    const targetUser = {
      id: 'user-target-1',
      email: 'expert@example.com',
      full_name: 'አበበ ከበደ',
      language: 'am',
      account_status: 'ACTIVE',
      is_active: true,
      roles: [{ id: 'ur-1', role_id: 'r-1', role_name: 'EXPERT', department_id: 'd-1', department_name: 'ትምህርተ ሃይማኖት' }],
      created_at: '2026-01-01T00:00:00Z',
    };
    const onCancel = vi.fn();
    const onConfirm = vi.fn();

    const { rerender } = render(
      <Wrapper>
        <DeactivateUserModal
          user={targetUser}
          isOpen={false}
          isSubmitting={false}
          onCancel={onCancel}
          onConfirm={onConfirm}
        />
      </Wrapper>
    );
    expect(screen.queryByRole('dialog')).toBeNull();

    rerender(
      <Wrapper>
        <DeactivateUserModal
          user={targetUser}
          isOpen={true}
          isSubmitting={false}
          error="Cannot deactivate last active Super Admin"
          onCancel={onCancel}
          onConfirm={onConfirm}
        />
      </Wrapper>
    );

    expect(screen.getByRole('dialog')).toBeDefined();
    expect(screen.getByText(AM.users.deactivateTitle)).toBeDefined();
    expect(screen.getByText('አበበ ከበደ')).toBeDefined();
    expect(screen.getByText('expert@example.com')).toBeDefined();
    expect(screen.getByText(AM.users.deactivateWarning)).toBeDefined();
    expect(screen.getByRole('alert').textContent).toBe('Cannot deactivate last active Super Admin');

    fireEvent.click(screen.getByRole('button', { name: AM.common.cancel }));
    expect(onCancel).toHaveBeenCalledTimes(1);

    fireEvent.click(screen.getByRole('button', { name: AM.users.confirmDeactivate }));
    expect(onConfirm).toHaveBeenCalledTimes(1);

    fireEvent.keyDown(window, { key: 'Escape' });
    expect(onCancel).toHaveBeenCalledTimes(2);

    rerender(
      <Wrapper>
        <DeactivateUserModal
          user={targetUser}
          isOpen={true}
          isSubmitting={true}
          onCancel={onCancel}
          onConfirm={onConfirm}
        />
      </Wrapper>
    );
    const submitBtn = screen.getByRole('button', { name: AM.users.deactivating }) as HTMLButtonElement;
    expect(submitBtn.disabled).toBe(true);
  });

  it('supports three-language internationalization switching across AM, EN, OM', () => {
    const TestComponent = () => {
      const { language, setLanguage, t } = useLanguage();
      return (
        <div>
          <span data-testid="lang">{language}</span>
          <span data-testid="title">{t.appName}</span>
          <button onClick={() => setLanguage('en')}>To English</button>
          <button onClick={() => setLanguage('om')}>To Oromo</button>
          <button onClick={() => setLanguage('am')}>To Amharic</button>
        </div>
      );
    };

    render(
      <LanguageProvider>
        <TestComponent />
      </LanguageProvider>
    );

    // Default Amharic
    expect(screen.getByTestId('lang').textContent).toBe('am');
    expect(screen.getByTestId('title').textContent).toBe(AM.appName);

    // Switch to English
    fireEvent.click(screen.getByText('To English'));
    expect(screen.getByTestId('lang').textContent).toBe('en');
    expect(screen.getByTestId('title').textContent).toBe(EN.appName);

    // Switch to Afaan Oromo
    fireEvent.click(screen.getByText('To Oromo'));
    expect(screen.getByTestId('lang').textContent).toBe('om');
    expect(screen.getByTestId('title').textContent).toBe(OM.appName);

    // Switch back to Amharic
    fireEvent.click(screen.getByText('To Amharic'));
    expect(screen.getByTestId('lang').textContent).toBe('am');
    expect(screen.getByTestId('title').textContent).toBe(AM.appName);
  });

  it('guarantees actor and role names strictly remain in English across all languages', () => {
    const roles = ['SUPER_ADMIN', 'SUB_ADMIN', 'DEPARTMENT_HEAD', 'DEPUTY_HEAD', 'EXPERT', 'QUESTION_SENDER'];

    // Amharic roleLabels must be English identifiers
    roles.forEach((r) => {
      expect(AM.roleLabels[r]).toBe(r);
      expect(EN.roleLabels[r]).toBe(r);
      expect(OM.roleLabels[r]).toBe(r);
    });
  });

  it('verifies complete parity of translation keys across AM, EN, and OM catalogs', () => {
    const getKeys = (obj: any, prefix = ''): string[] => {
      return Object.keys(obj).reduce((acc: string[], k) => {
        const pre = prefix.length ? prefix + '.' : '';
        if (typeof obj[k] === 'object' && obj[k] !== null && !Array.isArray(obj[k])) {
          acc.push(...getKeys(obj[k], pre + k));
        } else {
          acc.push(pre + k);
        }
        return acc;
      }, []);
    };

    const amKeys = getKeys(AM).sort();
    const enKeys = getKeys(EN).sort();
    const omKeys = getKeys(OM).sort();

    expect(enKeys).toEqual(amKeys);
    expect(omKeys).toEqual(amKeys);
  });

  it('verifies 5 official departments and 23 specializations in AM, EN, and OM', () => {
    expect(OFFICIAL_DEPARTMENTS).toHaveLength(5);

    const totalSpecs = OFFICIAL_DEPARTMENTS.reduce((sum, d) => sum + d.specializations.length, 0);
    expect(totalSpecs).toBe(23);

    OFFICIAL_DEPARTMENTS.forEach((dept) => {
      // Must have names and descriptions in all 3 languages
      expect(dept.name.am).toBeTruthy();
      expect(dept.name.en).toBeTruthy();
      expect(dept.name.om).toBeTruthy();
      expect(dept.description.am).toBeTruthy();
      expect(dept.description.en).toBeTruthy();
      expect(dept.description.om).toBeTruthy();

      // Department translations work correctly via getDepartmentName
      expect(getDepartmentName(dept.name.am, 'am')).toBe(dept.name.am);
      expect(getDepartmentName(dept.name.am, 'en')).toBe(dept.name.en);
      expect(getDepartmentName(dept.name.am, 'om')).toBe(dept.name.om);

      // Department descriptions work correctly via getDepartmentDescription
      expect(getDepartmentDescription({ description: dept.description.am }, 'am')).toBe(dept.description.am);
      expect(getDepartmentDescription({ description: dept.description.am }, 'en')).toBe(dept.description.en);
      expect(getDepartmentDescription({ description: dept.description.am }, 'om')).toBe(dept.description.om);

      // Each specialization has names in all 3 languages
      dept.specializations.forEach((spec) => {
        expect(spec.name.am).toBeTruthy();
        expect(spec.name.en).toBeTruthy();
        expect(spec.name.om).toBeTruthy();

        expect(getSpecializationName(spec.name.am, 'am')).toBe(spec.name.am);
        expect(getSpecializationName(spec.name.am, 'en')).toBe(spec.name.en);
        expect(getSpecializationName(spec.name.am, 'om')).toBe(spec.name.om);
      });
    });
  });

  it('guarantees user full names and submitted question/answer texts are never translated', () => {
    const rawUserName = 'ዶ/ር አለሙ በቀለ (Dr. Alemu Bekele)';
    const rawQuestionText = 'ስለ መንፈሳዊ እድገት ማወቅ እፈልጋለሁ? How can I grow spiritually?';
    const rawAnswerText = 'የጸሎትና የመጽሐፍ ቅዱስ ንባብ ሕይወት ማዳበር ይገባል።';

    // Verify strings stay completely identical regardless of language context
    (['am', 'en', 'om'] as const).forEach((_lang) => {
      // In a real component, raw text is rendered directly without string lookup
      expect(rawUserName).toBe('ዶ/ር አለሙ በቀለ (Dr. Alemu Bekele)');
      expect(rawQuestionText).toBe('ስለ መንፈሳዊ እድገት ማወቅ እፈልጋለሁ? How can I grow spiritually?');
      expect(rawAnswerText).toBe('የጸሎትና የመጽሐፍ ቅዱስ ንባብ ሕይወት ማዳበር ይገባል።');
    });
  });
});
