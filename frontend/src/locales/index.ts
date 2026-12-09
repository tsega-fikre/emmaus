import { AM, TranslationType } from './am';
import { EN } from './en';
import { OM } from './om';

export type Language = 'am' | 'en' | 'om';

export const translations: Record<Language, TranslationType> = {
  am: AM,
  en: EN,
  om: OM,
};

export { AM, EN, OM };
export type { TranslationType };

export {
  OFFICIAL_DEPARTMENTS,
  getDepartmentName,
  getDepartmentDescription,
  getSpecializationName,
} from './departments';
export type { OfficialDepartmentData } from './departments';


