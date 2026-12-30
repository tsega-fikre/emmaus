import { describe, it, expect, vi, afterEach } from 'vitest';
import { api, ApiError, resolveApiBase } from '../api/client';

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

describe('api.deleteUser and response handling', () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it('resolves cleanly on HTTP 204 No Content empty response', async () => {
    const fetchSpy = vi.spyOn(globalThis, 'fetch').mockResolvedValueOnce(
      new Response(null, { status: 204, statusText: 'No Content' })
    );

    const result = await api.deleteUser('user-123');
    expect(result).toBeUndefined();
    expect(fetchSpy).toHaveBeenCalledWith(
      '/api/v1/users/user-123',
      expect.objectContaining({ method: 'DELETE' })
    );
  });

  it('resolves cleanly on HTTP 200 empty response body', async () => {
    vi.spyOn(globalThis, 'fetch').mockResolvedValueOnce(
      new Response('', { status: 200, headers: { 'content-length': '0' } })
    );

    await expect(api.deleteUser('user-456')).resolves.toBeUndefined();
  });

  it('parses JSON body on successful non-empty responses', async () => {
    const mockUsers = [{ id: 'u1', full_name: 'Test User' }];
    vi.spyOn(globalThis, 'fetch').mockResolvedValueOnce(
      new Response(JSON.stringify(mockUsers), {
        status: 200,
        headers: { 'Content-Type': 'application/json' },
      })
    );

    const users = await api.getUsers();
    expect(users).toEqual(mockUsers);
  });

  it('throws ApiError with backend detail on HTTP 400 validation error', async () => {
    const detail = 'ብቸኛውን የበላይ አስተዳዳሪ መሰረዝ አይቻልም';
    vi.spyOn(globalThis, 'fetch').mockResolvedValueOnce(
      new Response(JSON.stringify({ detail }), {
        status: 400,
        headers: { 'Content-Type': 'application/json' },
      })
    );

    try {
      await api.deleteUser('last-super-admin');
      throw new Error('Expected api.deleteUser to reject');
    } catch (err) {
      expect(err).toBeInstanceOf(ApiError);
      expect((err as ApiError).status).toBe(400);
      expect((err as ApiError).message).toBe(detail);
    }
  });

  it('calls DELETE /users/{id}/permanent for permanent deletion and returns result', async () => {
    const payload = {
      user_id: 'user-perm-1',
      outcome: 'PURGED',
      historical_records_preserved: 0,
      detail: 'Deleted',
    };
    const fetchSpy = vi.spyOn(globalThis, 'fetch').mockResolvedValueOnce(
      new Response(JSON.stringify(payload), {
        status: 200,
        headers: { 'Content-Type': 'application/json' },
      })
    );

    const res = await api.permanentlyDeleteUser('user-perm-1');
    expect(res).toEqual(payload);
    expect(fetchSpy).toHaveBeenCalledWith(
      '/api/v1/users/user-perm-1/permanent',
      expect.objectContaining({ method: 'DELETE' })
    );
  });

  it('throws ApiError with fallback message on non-JSON error response', async () => {
    vi.spyOn(globalThis, 'fetch').mockResolvedValueOnce(
      new Response('Internal Server Error', { status: 500 })
    );

    await expect(api.deleteUser('user-err')).rejects.toMatchObject({
      status: 500,
      message: 'የኔትወርክ ወይም የአገልግሎት ስህተት አጋጥሟል',
    });
  });
});
