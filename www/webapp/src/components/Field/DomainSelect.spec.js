import { flushPromises } from '@vue/test-utils';
import { createPinia, setActivePinia } from 'pinia';
import { afterEach, beforeEach, describe, expect, it } from 'vitest';

import { mountWithVuetify } from '@/test/vuetify';
import DomainSelect from './DomainSelect.vue';

function mount(props) {
  return mountWithVuetify(DomainSelect, {props});
}

describe('DomainSelect', () => {
  beforeEach(() => {
    setActivePinia(createPinia());
  });

  afterEach(() => {
    document.body.innerHTML = '';
  });

  it('offers an entry for no domain, plus the domains of the account', async () => {
    const wrapper = mount({
      label: 'Domain',
      domains: ['example.com', 'example.net'],
      nullLabel: 'Any domain',
      modelValue: null,
    });
    await flushPromises();

    expect(wrapper.findComponent({name: 'VSelect'}).exists()).toBe(true);
    expect(wrapper.vm.selectItems).toEqual([
      {title: 'Any domain', value: null},
      {title: 'example.com', value: 'example.com'},
      {title: 'example.net', value: 'example.net'},
    ]);
  });

  it('lets the user type the name when the domain list is incomplete', async () => {
    const wrapper = mount({
      label: 'Domain',
      domains: ['example.com'],
      domainsComplete: false,
      modelValue: null,
    });
    await flushPromises();

    expect(wrapper.findComponent({name: 'VSelect'}).exists()).toBe(false);
    expect(wrapper.findComponent({name: 'VCombobox'}).exists()).toBe(true);
  });

  it('leaves the meaning of an empty selection to the caller', async () => {
    const plain = mount({label: 'Domain', domains: ['example.com'], modelValue: null});
    expect(plain.vm.selectItems[0]).toEqual({title: 'No domain', value: null});
    expect(plain.findComponent({name: 'VSelect'}).props('hint')).toBeUndefined();
    expect(plain.vm.typingHint).toBe('Enter a domain name.');

    const hinted = mount({
      label: 'Domain',
      domains: ['example.com'],
      hint: 'Leave empty for any domain.',
      modelValue: null,
    });
    expect(hinted.findComponent({name: 'VSelect'}).props('hint')).toBe('Leave empty for any domain.');
    expect(hinted.vm.typingHint).toBe('Enter a domain name. Leave empty for any domain.');
  });

  it('emits the selected domain', async () => {
    const wrapper = mount({label: 'Domain', domains: ['example.com'], modelValue: null});
    wrapper.vm.input('example.com');
    expect(wrapper.emitted('update:modelValue')).toEqual([['example.com']]);
  });
});
