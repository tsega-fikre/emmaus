import { describe, it, expect } from 'vitest';
import { resolveApiBase } from '../api/client';

describe('resolveApiBase', () => {
  it('uses same-origin /api/v1 when VITE_API_BASE_URL is not configured', () => {
    expect(resolveApiBase(undefined)).toBe('/api/v1');
    expect(resolveApiBase('')).toBe('/api/v1');
    expect(resolveApiBase('   ')).toBe('/api/v1');
  });

  it('uses configured backend base URL followed by /api/v1', () => {
    expect(resolveApiBase('https://emmaus.ethiodeploy.app')).toBe('https://emmaus.ethiodeploy.app/api/v1');
    expect(resolveApiBase('https://emmaus.ethiodeploy.app/')).toBe('https://emmaus.ethiodeploy.app/api/v1');
  });
});
