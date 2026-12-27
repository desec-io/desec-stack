import { flushPromises } from '@vue/test-utils';
import { createPinia, setActivePinia } from 'pinia';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import { mountWithVuetify } from '@/test/vuetify';
import { HTTP } from '@/utils';
import CrudListTokenPolicy from './CrudListTokenPolicy.vue';

const TOKEN = {id: 'e1e1e1e1-0000-0000-0000-000000000001', name: 'acme', mfa: null, auto_policy: false};
const SESSION_TOKEN = {...TOKEN, id: 'e1e1e1e1-0000-0000-0000-000000000002', mfa: false};
const DEFAULT_POLICY = {id: 'p0', domain: null, subname: null, type: null, perm_create: false, perm_update: false, perm_delete: false, perm_write: false};
const DOMAIN_POLICY = {id: 'p1', domain: 'example.com', subname: 'www', type: 'A', perm_create: true, perm_update: true, perm_delete: true, perm_write: true};

async function mount({
  token = TOKEN,
  policies = [DEFAULT_POLICY, DOMAIN_POLICY],
  domains = ['example.com', 'example.net'],
  domainHeaders = {},
} = {}) {
  const token_id = token.id;
  // Clone the policies: the component derives `is_default` on its rows, and
  // the mocks must not leak that back into these constants.
  const get = vi.spyOn(HTTP, 'get').mockImplementation(async url => {
    if (url === `auth/tokens/${token_id}/policies/rrsets/`) return {status: 200, data: policies.map(p => ({...p}))};
    if (url === `auth/tokens/${token_id}/`) return {status: 200, data: token};
    if (url === 'domains/') return {status: 200, data: domains.map(name => ({name})), headers: domainHeaders};
    throw new Error(`unexpected GET ${url}`);
  });
  const wrapper = mountWithVuetify(CrudListTokenPolicy, {
    global: {
      mocks: {
        $route: {params: {token_id}, fullPath: `/tokens/${token_id}/policies`},
        $router: {push: vi.fn()},
      },
    },
    attachTo: document.body,
  });
  await flushPromises();
  return {wrapper, get};
}

function rows(wrapper) {
  return wrapper.findAll('tr.crud-item');
}

describe('CrudListTokenPolicy', () => {
  beforeEach(() => {
    setActivePinia(createPinia());
  });

  afterEach(() => {
    vi.restoreAllMocks();
    document.body.innerHTML = '';
  });

  it('lists policies with the default policy first and marked', async () => {
    const {wrapper} = await mount();
    const all = rows(wrapper);
    expect(all).toHaveLength(2);
    expect(all[0].text()).toContain('Default policy');
    expect(all[0].text()).toContain('any domain');
    expect(all[0].text()).toContain('any type');
    expect(all[1].text()).toContain('example.com');
    expect(all[1].text()).toContain('www');
    expect(all[1].text()).toContain('A');
  });

  it('explains the empty state and the concept of a default policy', async () => {
    const {wrapper} = await mount({policies: []});
    expect(rows(wrapper)).toHaveLength(0);
    expect(wrapper.text()).toContain('first create the default policy');
    expect(wrapper.vm.hasDefaultPolicy).toBe(false);
  });

  it('guides towards creating the default policy first', async () => {
    const {wrapper} = await mount({policies: []});

    // Scope fields are locked until the default policy exists ...
    expect(wrapper.vm.columns.domain.disabled()).toBe(true);
    expect(wrapper.vm.columns.subname.disabled()).toBe(true);
    expect(wrapper.vm.columns.type.disabled()).toBe(true);
    expect(wrapper.vm.texts.createWarning()).toContain('must be the <b>default policy</b>');

    // ... and empty input is sent as explicit nulls.
    wrapper.vm.createDialogItem = {domain: 'example.com', subname: 'www', type: 'A', perm_write: true};
    wrapper.vm.precreate();
    expect(wrapper.vm.createDialogItem).toEqual({domain: null, subname: null, type: null, perm_write: true});
  });

  it('keeps the scope fields available once a default policy exists', async () => {
    const {wrapper} = await mount();
    expect(wrapper.vm.columns.domain.disabled()).toBe(false);
    expect(wrapper.vm.columns.subname.disabled()).toBe(false);
    expect(wrapper.vm.columns.type.disabled()).toBe(false);

    // Empty fields mean "any"; the API requires the keys to be present.
    wrapper.vm.createDialogItem = {domain: null, subname: '', type: undefined, perm_write: false};
    wrapper.vm.precreate();
    expect(wrapper.vm.createDialogItem).toEqual({domain: null, subname: null, type: null, perm_write: false});
  });

  it('updates specific permissions through a PATCH, without derived fields', async () => {
    const {wrapper} = await mount();
    const item = wrapper.vm.rows.find(p => p.id === 'p1');
    expect(item.is_default).toBe(false);  // derived for sorting
    item.perm_delete = false;
    // Record a copy of the payload, as the row is updated from the response later.
    const patch = vi.fn();
    vi.spyOn(HTTP, 'patch').mockImplementation(async (url, payload) => {
      patch(url, {...payload});
      return {status: 200, data: {...DOMAIN_POLICY, perm_delete: false, perm_write: false}};
    });

    await wrapper.vm.save(item);
    await flushPromises();

    expect(patch).toHaveBeenCalledWith(
        `auth/tokens/${TOKEN.id}/policies/rrsets/p1/`,
        {id: 'p1', domain: 'example.com', subname: 'www', type: 'A', perm_create: true, perm_update: true, perm_delete: false},
    );
  });

  it('keeps the default policy restrictive while automatic policies are enabled', async () => {
    const {wrapper} = await mount({token: {...TOKEN, auto_policy: true}});
    for (const field of ['perm_create', 'perm_update', 'perm_delete']) {
      expect(wrapper.vm.columns[field].disabled(DEFAULT_POLICY)).toBe(true);
      expect(wrapper.vm.columns[field].disabled(DOMAIN_POLICY)).toBe(false);
    }

    // With other policies present, the default one cannot be deleted; the others can.
    expect(wrapper.vm.texts.destroyWarning(DEFAULT_POLICY)).toContain('delete those first');
    expect(wrapper.vm.destroyInhibited(DEFAULT_POLICY)).toBe(true);
    expect(wrapper.vm.destroyInhibited(DOMAIN_POLICY)).toBe(false);
    // As the only policy of a token without automatic policies, it can go.
    const {wrapper: bare} = await mount({policies: [DEFAULT_POLICY]});
    expect(bare.vm.texts.destroyWarning(DEFAULT_POLICY)).toBe(false);
    expect(bare.vm.destroyInhibited(DEFAULT_POLICY)).toBe(false);
    const {wrapper: auto} = await mount({token: {...TOKEN, auto_policy: true}, policies: [DEFAULT_POLICY]});
    expect(auto.vm.texts.destroyWarning(DEFAULT_POLICY)).toContain('cannot be deleted while automatic policies');
    expect(auto.vm.destroyInhibited(DEFAULT_POLICY)).toBe(true);
  });

  it('does not send a delete request for a policy that cannot be deleted', async () => {
    const del = vi.spyOn(HTTP, 'delete').mockResolvedValue({status: 204});
    const {wrapper} = await mount();
    const [defaultPolicy, domainPolicy] = [null, 'example.com'].map(d => wrapper.vm.rows.find(p => p.domain === d));

    wrapper.vm.destroyAsk(defaultPolicy);
    await flushPromises();
    const button = () => [...document.querySelectorAll('.v-dialog button[type=submit]')].find(b => b.textContent.includes('Delete'));
    expect(button().disabled).toBe(true);
    await wrapper.vm.destroy(defaultPolicy);
    expect(del).not.toHaveBeenCalled();
    wrapper.vm.destroyClose();

    wrapper.vm.destroyAsk(domainPolicy);
    await flushPromises();
    expect(button().disabled).toBe(false);
    await wrapper.vm.destroy(domainPolicy);
    expect(del).toHaveBeenCalledWith(`auth/tokens/${TOKEN.id}/policies/rrsets/p1/`);
  });

  it('shows the policies of log-in tokens read-only', async () => {
    const {wrapper} = await mount({token: SESSION_TOKEN});
    expect(wrapper.vm.itemIsReadOnly()).toBe(true);
    expect(wrapper.vm.createInhibited).toBe(true);
    expect(wrapper.text()).toContain('shown for reference only');
    // API tokens remain editable.
    const {wrapper: api} = await mount();
    expect(api.vm.itemIsReadOnly()).toBe(false);
    expect(api.vm.createInhibited).toBe(false);
  });

  it('falls back to typing a domain name when the domain list is incomplete', async () => {
    const {wrapper} = await mount({domainHeaders: {link: '<https://desec.io/api/v1/domains/?cursor=x>; rel="next"'}});
    expect(wrapper.vm.domains).toEqual(['example.com', 'example.net']);
    expect(wrapper.vm.domainsComplete).toBe(false);
    const {wrapper: complete} = await mount();
    expect(complete.vm.domainsComplete).toBe(true);
  });
});
