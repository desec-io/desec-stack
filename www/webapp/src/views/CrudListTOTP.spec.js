import { flushPromises } from '@vue/test-utils';
import { createPinia, setActivePinia } from 'pinia';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import { mountWithVuetify } from '@/test/vuetify';
import { HTTP } from '@/utils';
import CrudListTOTP from './CrudListTOTP.vue';

function factor(name, last_used) {
  return {id: name, name, last_used, created: '2026-01-01T00:00:00Z'};
}

describe('CrudListTOTP', () => {
  let wrapper;

  beforeEach(() => {
    setActivePinia(createPinia());
  });

  afterEach(() => {
    wrapper.unmount();
    vi.restoreAllMocks();
  });

  it('tells activated factors from those that do not protect the account', async () => {
    vi.spyOn(HTTP, 'get').mockResolvedValue({
      status: 200,
      data: [factor('phone', '2026-01-02T00:00:00Z'), factor('tablet', null)],
    });
    wrapper = mountWithVuetify(CrudListTOTP, {
      global: {mocks: {$route: {params: {}, fullPath: '/totp'}, $router: {push: vi.fn()}}},
      attachTo: document.body,
    });
    await flushPromises();

    const [phone, tablet] = wrapper.findAll('tr.crud-item').map(tr => tr.text());
    expect(phone).toContain('Active');
    expect(phone).not.toContain('Inactive');
    expect(tablet).toContain('Inactive: does not protect your account.');
  });
});
