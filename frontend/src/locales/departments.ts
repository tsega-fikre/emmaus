import { Language } from './index';
import { Department, Specialization } from '../types';

export interface OfficialDepartmentData {
  id: string;
  name: Record<Language, string>;
  description: Record<Language, string>;
  specializations: {
    id: string;
    name: Record<Language, string>;
  }[];
}

export const OFFICIAL_DEPARTMENTS: OfficialDepartmentData[] = [
  {
    id: 'dept-1-psychology',
    name: {
      am: 'የሥነ-ልቦና ጉዳዮች',
      en: 'Psychology Department',
      om: 'Kutaa Xiinsammuu',
    },
    description: {
      am: 'የአእምሮ ጤና፣ የስሜት ድጋፍ፣ የማማከርና ተያያዥ የስነ-ልቦና ጉዳዮች',
      en: 'Mental health, emotional support, counseling, and related psychological matters.',
      om: 'Fayyaa sammuu, deeggarsa miiraa, tajaajila gorsaa fi dhimmoota xiinsammuu walqabatan.',
    },
    specializations: [
      {
        id: 'spec-1-1',
        name: {
          am: 'የአእምሮ ጤና',
          en: 'Mental Health',
          om: 'Fayyaa Sammuu',
        },
      },
      {
        id: 'spec-1-2',
        name: {
          am: 'የምክር አገልግሎት',
          en: 'Counseling Services',
          om: 'Tajaajila Gorsaa',
        },
      },
      {
        id: 'spec-1-3',
        name: {
          am: 'የስሜት ድጋፍ',
          en: 'Emotional Support',
          om: 'Deeggarsa Miiraa',
        },
      },
      {
        id: 'spec-1-4',
        name: {
          am: 'የውጥረት አያያዝ',
          en: 'Stress Management',
          om: "To'annaa Dhiphinaa",
        },
      },
      {
        id: 'spec-1-5',
        name: {
          am: 'የባህሪ ጤና',
          en: 'Behavioral Health',
          om: 'Fayyaa Amalaa',
        },
      },
    ],
  },
  {
    id: 'dept-2-church',
    name: {
      am: 'የቤተክርስቲያንና መንፈሳዊ ጉዳዮች',
      en: 'Church and Spiritual Department',
      om: 'Kutaa Waldaa fi Dhimmoota Hafuuraa',
    },
    description: {
      am: 'መጽሐፍ ቅዱሳዊ፣ ዶግማ፣ ቀኖና፣ ትውፊትና መንፈሳዊ ሕይወት ጥያቄዎች',
      en: 'Questions concerning the Bible, doctrine, canon, church tradition, and spiritual life.',
      om: 'Gaaffilee macaafa qulqulluu, doogmaa, qanoonaa, aadaa waldaa fi jireenya hafuuraa ilaalchisee.',
    },
    specializations: [
      {
        id: 'spec-2-1',
        name: {
          am: 'የመጽሐፍ ቅዱስ ጥናት',
          en: 'Biblical Studies',
          om: 'Qo\'annaa Macaafa Qulqulluu',
        },
      },
      {
        id: 'spec-2-2',
        name: {
          am: 'ሥነ-መለኮት',
          en: 'Theology',
          om: 'Tiwooloojii',
        },
      },
      {
        id: 'spec-2-3',
        name: {
          am: 'የቤተክርስቲያን ትምህርት',
          en: 'Church Teachings',
          om: 'Barumsa Waldaa',
        },
      },
      {
        id: 'spec-2-4',
        name: {
          am: 'መንፈሳዊ ምሪት',
          en: 'Spiritual Guidance',
          om: 'Qajeelcha Hafuuraa',
        },
      },
      {
        id: 'spec-2-5',
        name: {
          am: 'ሃይማኖታዊ ትምህርት',
          en: 'Religious Education',
          om: 'Barnoota Amantii',
        },
      },
    ],
  },
  {
    id: 'dept-3-family',
    name: {
      am: 'የግንኙነትና ቤተሰብ ጉዳዮች',
      en: 'Relationship and Family Department',
      om: 'Kutaa Walitti Dhufeenyaa fi Maatii',
    },
    description: {
      am: 'የጋብቻ፣ የፍቅር ግንኙነት፣ የልጆች አስተዳደግና የቤተሰብ ሰላም ጉዳዮች',
      en: 'Marriage, romantic relationships, child upbringing, and family harmony matters.',
      om: "Dhimmoota gaa'elaa, jaalalaa, guddisa daa'immanii fi nagaa maatii.",
    },
    specializations: [
      {
        id: 'spec-3-1',
        name: {
          am: 'የጋብቻ ምክር',
          en: 'Marriage Counseling',
          om: "Gorsa Gaa'elaa",
        },
      },
      {
        id: 'spec-3-2',
        name: {
          am: 'የቤተሰብ ግንኙነት',
          en: 'Family Relationships',
          om: 'Walitti Dhufeenya Maatii',
        },
      },
      {
        id: 'spec-3-3',
        name: {
          am: 'የልጆች አስተዳደግ',
          en: 'Child Rearing',
          om: "Guddisa Daa'immanii",
        },
      },
      {
        id: 'spec-3-4',
        name: {
          am: 'የግንኙነት ተግባቦት',
          en: 'Relationship Communication',
          om: 'Wal-qunnamtii Walitti Dhufeenyaa',
        },
      },
      {
        id: 'spec-3-5',
        name: {
          am: 'የቤተሰብ ግጭት አፈታት',
          en: 'Family Conflict Resolution',
          om: 'Furmaata Waldhabdee Maatii',
        },
      },
    ],
  },
  {
    id: 'dept-4-life',
    name: {
      am: 'የሕይወት ምክር',
      en: 'Life Advice Department',
      om: 'Kutaa Gorsa Jireenyaa',
    },
    description: {
      am: 'የግል እድገት፣ የትምህርትና ሙያ መመሪያ፣ የውሳኔ አሰጣጥና የህይወት ክህሎት',
      en: 'Personal development, educational and career guidance, decision-making, and life skills.',
      om: 'Guddina dhuunfaa, qajeelcha barnootaa fi ogummaa, murtoo kennuu fi dandeettii jireenyaa.',
    },
    specializations: [
      {
        id: 'spec-4-1',
        name: {
          am: 'ራስን ማብቃት',
          en: 'Personal Development',
          om: 'Guddina Dhuunfaa',
        },
      },
      {
        id: 'spec-4-2',
        name: {
          am: 'የሙያ መመሪያ',
          en: 'Career Guidance',
          om: 'Qajeelcha Ogummaa',
        },
      },
      {
        id: 'spec-4-3',
        name: {
          am: 'ውሳኔ አሰጣጥ',
          en: 'Decision Making',
          om: 'Murtoo Kennuu',
        },
      },
      {
        id: 'spec-4-4',
        name: {
          am: 'የሕይወት ግቦች',
          en: 'Life Goals',
          om: 'Kaayyoo Jireenyaa',
        },
      },
      {
        id: 'spec-4-5',
        name: {
          am: 'የሕይወት ክህሎት',
          en: 'Life Skills',
          om: 'Dandeettii Jireenyaa',
        },
      },
    ],
  },
  {
    id: 'dept-5-other',
    name: {
      am: 'ሌሎች ጉዳዮች',
      en: 'Other Questions Department',
      om: 'Kutaa Gaaffilee Biroo',
    },
    description: {
      am: 'ከላይ በተጠቀሱት ዘርፎች ያልተካተቱ አጠቃላይና ልዩ ጉዳዮች',
      en: 'General and specialized questions that do not fall under the other four departments.',
      om: 'Gaaffilee waliigalaa fi addaa kutaalee afran armaan olii keessatti hin hammatamne.',
    },
    specializations: [
      {
        id: 'spec-5-1',
        name: {
          am: 'አጠቃላይ ምክክር',
          en: 'General Consultation',
          om: 'Maree Waliigalaa',
        },
      },
      {
        id: 'spec-5-2',
        name: {
          am: 'ልዩ ሪፈራል',
          en: 'Specialized Referral',
          om: 'Dabarsa Addaa',
        },
      },
      {
        id: 'spec-5-3',
        name: {
          am: 'የዘርፎች ቅንጅት',
          en: 'Interdepartmental Coordination',
          om: 'Qindeessaa Kutaalee',
        },
      },
    ],
  },
];

// Lookup dictionaries for fast translation
const DEPT_NAME_MAP: Record<string, Record<Language, string>> = {};
const DEPT_DESC_MAP: Record<string, Record<Language, string>> = {};
const SPEC_NAME_MAP: Record<string, Record<Language, string>> = {};

OFFICIAL_DEPARTMENTS.forEach((dept) => {
  // Map by every language variant as key
  (['am', 'en', 'om'] as Language[]).forEach((lang) => {
    const val = dept.name[lang];
    if (val) {
      DEPT_NAME_MAP[val.toLowerCase()] = dept.name;
    }
    const desc = dept.description[lang];
    if (desc) {
      DEPT_DESC_MAP[desc.toLowerCase()] = dept.description;
    }
  });

  dept.specializations.forEach((spec) => {
    (['am', 'en', 'om'] as Language[]).forEach((lang) => {
      const val = spec.name[lang];
      if (val) {
        SPEC_NAME_MAP[val.toLowerCase()] = spec.name;
      }
    });
  });
});

/**
 * Returns the localized name of a department object or string name.
 */
export function getDepartmentName(
  deptOrName: Department | { name_am?: string; name_en?: string; name_om?: string } | string | null | undefined,
  lang: Language = 'am'
): string {
  if (!deptOrName) {
    return lang === 'am' ? 'ዘርፍ አልተመደበም' : lang === 'om' ? 'Kutaan Hin Ramadamne' : 'Unassigned';
  }

  // If object with explicit localized properties
  if (typeof deptOrName === 'object') {
    if (lang === 'om' && deptOrName.name_om) return deptOrName.name_om;
    if (lang === 'en' && deptOrName.name_en) return deptOrName.name_en;
    if (lang === 'am' && deptOrName.name_am) return deptOrName.name_am;

    const baseName = deptOrName.name_am || deptOrName.name_en || deptOrName.name_om || '';
    const match = DEPT_NAME_MAP[baseName.toLowerCase()];
    if (match && match[lang]) return match[lang];
    return baseName;
  }

  // If string name
  const match = DEPT_NAME_MAP[deptOrName.toLowerCase()];
  if (match && match[lang]) {
    return match[lang];
  }
  return deptOrName;
}

/**
 * Returns the localized description of a department.
 */
export function getDepartmentDescription(
  dept: Department | { description?: string | null; description_en?: string | null; description_om?: string | null } | null | undefined,
  lang: Language = 'am'
): string {
  if (!dept) return '';

  if (lang === 'om' && dept.description_om) return dept.description_om;
  if (lang === 'en' && dept.description_en) return dept.description_en;
  if (lang === 'am' && dept.description) return dept.description;

  const baseDesc = dept.description || dept.description_en || dept.description_om || '';
  const match = DEPT_DESC_MAP[baseDesc.toLowerCase()];
  if (match && match[lang]) return match[lang];

  return baseDesc;
}

/**
 * Returns the localized specialization name.
 */
export function getSpecializationName(
  specOrName: Specialization | { name_am?: string; name_en?: string; name_om?: string; specialization_name?: string } | string | null | undefined,
  lang: Language = 'am'
): string {
  if (!specOrName) return '';

  if (typeof specOrName === 'object') {
    if (lang === 'om' && specOrName.name_om) return specOrName.name_om;
    if (lang === 'en' && specOrName.name_en) return specOrName.name_en;
    if (lang === 'am' && specOrName.name_am) return specOrName.name_am;

    const base = specOrName.name_am || specOrName.name_en || (specOrName as any).specialization_name || '';
    const match = SPEC_NAME_MAP[base.toLowerCase()];
    if (match && match[lang]) return match[lang];
    return base;
  }

  const match = SPEC_NAME_MAP[specOrName.toLowerCase()];
  if (match && match[lang]) return match[lang];
  return specOrName;
}

