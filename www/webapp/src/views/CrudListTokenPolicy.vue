<script>
import { HTTP, withWorking } from '@/utils';
import CrudList from './CrudList.vue';
import DomainSelect from '@/components/Field/DomainSelect.vue';
import GenericSwitchbox from '@/components/Field/GenericSwitchbox.vue';
import GenericText from '@/components/Field/GenericText.vue';
import RRSetType from '@/components/Field/RRSetType.vue';

// A policy with an empty scope; it applies to all record sets that are not
// covered by a more specific policy (priority 8).
const isDefaultPolicy = (p) => p.domain == null && p.subname == null && p.type == null;

export default {
  name: 'CrudListTokenPolicy',
  extends: CrudList,
  components: {
    DomainSelect,
  },
  data() {
    const self = this;
    const describeScope = (p) => isDefaultPolicy(p)
        ? 'the default policy (applies to all record sets not covered by more specific policies)'
        : `the policy for ${p.type || 'any type'} records at ${p.subname || 'any subname'} of ${p.domain || 'any domain'}`;
    // The API does not delete the default policy in these cases. The reason is
    // shown in the destroy dialog, whose delete button is then disabled.
    const undeletableReason = (p) => {
      if (!isDefaultPolicy(p)) {
        return false;
      }
      if (self.rows.length > 1) {
        return 'Other policies exist. The default policy is their fallback — delete those first.';
      }
      if (self.token?.auto_policy) {
        return 'This policy cannot be deleted while automatic policies are enabled for this token.';
      }
      return false;
    };
    const permissionColumn = (field, text) => ({
      name: `item.${field}`,
      text,
      align: 'left',
      sortable: true,
      value: field,
      readonly: false,
      datatype: GenericSwitchbox.name,
      searchable: false,
      // While automatic policies are in effect, the default policy must stay restrictive.
      disabled: item => isDefaultPolicy(item) && self.token?.auto_policy,
    });
    const docs = '<a href="https://desec.readthedocs.io/en/latest/auth/tokens.html#token-scoping-policies" target="_blank">documentation</a>';
    return {
      creatable: true,
      updatable: true,
      destroyable: true,
      // The token whose policies these are, fetched in created().
      token: null,
      // The account's domain names, for the domain dropdown. `null` while
      // they are being loaded; `domainsComplete` is false if the account has
      // more domains than the first page (a name can be typed instead).
      domains: null,
      domainsComplete: true,
      headlines: {
        table: 'Token Scoping Policies',
        create: 'Create New Policy',
        destroy: 'Delete Policy',
      },
      texts: {
        banner: () => {
          const name = self.token
              ? (self.token.name || `token ${self.token.id.slice(0, 8)}`)
              : 'this token';
          let text = `Scoping policies decide which record sets the token <code>${name}</code> may create, update, and delete. `
              + `If several policies match a record set, the most specific one applies: a matching domain outweighs `
              + `a matching subname, which outweighs a matching type. The <b>default policy</b> (empty scope) applies `
              + `to all record sets not covered by more specific policies. `
              + `See the ${docs}.`;
          if (self.token?.auto_policy) {
            text += '<br /><b>Automatic policies are enabled for this token:</b> when it creates a domain, '
                + 'a permissive policy for that domain is added automatically. '
                + 'The default policy must remain restrictive.';
          }
          if (self.token && self.itemIsReadOnly()) {
            text += '<br />This is a log-in token; its policies are shown for reference only.';
          }
          return text;
        },
        create: () => ('A policy applies to the record sets given by its domain, subname, and type. Empty fields mean <i>any</i>.'),
        createWarning: () => self.hasDefaultPolicy ? false : (
            'The first policy must be the <b>default policy</b> with an empty scope: '
            + 'it is the fallback for all record sets not covered by more specific policies. '
            + 'The scope fields are therefore fixed until it exists.'
        ),
        destroy: p => (`Delete ${describeScope(p)}?`),
        destroyInfo: () => 'This operation is permanent.',
        destroyWarning: undeletableReason,
        empty: () => (
            'This token can currently write all record sets in your account. '
            + 'To restrict it, first create the <b>default policy</b>: it applies to all record sets '
            + 'not covered by more specific policies.'
        ),
      },
      columns: {
        is_default: {
          name: 'item.is_default',
          text: 'Policy',
          align: 'left',
          sortable: true,
          value: 'is_default',
          readonly: true,
          datatype: GenericText.name,
          searchable: false,
          fieldProps: item => ({value_override: isDefaultPolicy(item) ? 'Default policy' : '—'}),
          width: '140px',
        },
        domain: {
          name: 'item.domain',
          text: 'Domain',
          textCreate: 'Domain',
          align: 'left',
          sortable: true,
          value: 'domain',
          readonly: true,
          writeOnCreate: true,
          datatype: DomainSelect.name,
          searchable: true,
          hint: 'Leave empty for any domain.',
          disabled: () => !self.hasDefaultPolicy,  // the first policy must be the default policy
          fieldProps: () => ({
            domains: self.domains,
            domainsComplete: self.domainsComplete,
            nullLabel: 'Any domain',
            placeholder: 'any domain',
          }),
        },
        subname: {
          name: 'item.subname',
          text: 'Subname',
          align: 'left',
          sortable: true,
          value: 'subname',
          readonly: true,
          writeOnCreate: true,
          datatype: GenericText.name,
          searchable: true,
          hint: 'The part in front of the domain, e.g. "www". Leave empty for any subname.',
          disabled: () => !self.hasDefaultPolicy,  // the first policy must be the default policy
          fieldProps: () => ({
            placeholder: 'any subname',
            rules: [
              v => !v || !(v.startsWith('.') || v.endsWith('.') || v.includes('..'))
                  || 'Dots must be surrounded by other characters.',
              v => !v || !!v.match(/^([*]|(([*][.])?([a-z0-9_-]{1,63}[.])*[a-z0-9_-]{1,63}))?$/)
                  || 'Allowed characters: a-z, 0-9, and -_. May start with "*." or just be "*".',
            ],
          }),
        },
        type: {
          name: 'item.type',
          text: 'Type',
          textCreate: 'Record Set Type',
          align: 'left',
          sortable: true,
          value: 'type',
          readonly: true,
          writeOnCreate: true,
          datatype: RRSetType.name,
          searchable: true,
          hint: 'Leave empty for any type.',
          disabled: () => !self.hasDefaultPolicy,  // the first policy must be the default policy
          fieldProps: () => ({placeholder: 'any type'}),
        },
        perm_create: permissionColumn('perm_create', 'Can create'),
        perm_update: permissionColumn('perm_update', 'Can update'),
        perm_delete: permissionColumn('perm_delete', 'Can delete'),
      },
      paths: {
        list: 'auth/tokens/::{token_id}/policies/rrsets/',
        create: 'auth/tokens/::{token_id}/policies/rrsets/',
        delete: 'auth/tokens/::{token_id}/policies/rrsets/:{id}/',
        update: 'auth/tokens/::{token_id}/policies/rrsets/:{id}/',
      },
      itemDefaults: () => ({domain: null, subname: null, type: null, perm_create: false, perm_update: false, perm_delete: false}),
      // Default policy on top (descending: is_default is true there)
      sortBy: [{key: 'is_default', order: 'desc'}],
      itemIsReadOnly: () => (
          self.token === null  // unknown yet; better read-only than too permissive
          || self.token.mfa != null  // log-in tokens (incl. this session's own)
          || self.token.id == self.user.token?.id
      ),
      destroyInhibited: p => !!undeletableReason(p),
      postcreate(item) {
        if (item) {
          item.is_default = isDefaultPolicy(item);
        }
        this.close();
      },
      precreate() {
        // The first policy must be the default policy (empty scope).
        if (!self.hasDefaultPolicy) {
          self.createDialogItem.domain = null;
          self.createDialogItem.subname = null;
          self.createDialogItem.type = null;
        }
        // The API requires the scope keys to be present; null means "any".
        for (const key of ['domain', 'subname', 'type']) {
          if (self.createDialogItem[key] == null || self.createDialogItem[key] === '') {
            self.createDialogItem[key] = null;
          }
        }
      },
      preupdate(item) {
        // Scope fields are readonly, but map empty input back to null anyway.
        for (const key of ['domain', 'subname', 'type']) {
          if (item[key] === '') {
            item[key] = null;
          }
        }
        delete item.is_default;  // derived, not part of the API
        delete item.perm_write;  // shorthand for all permissions; would conflict with changes to specific ones
      },
    }
  },
  watch: {
    // The list is fetched by CrudList.created(); once it arrives, derive the
    // sort key that keeps the default policy on top. Rows added later get
    // theirs in postcreate(). Explicitly shallow: the source is a reactive
    // array (which Vue would watch deeply), so that the watcher does not
    // re-run on every row edit and re-attach the derived field.
    rows: {
      handler() {
        this.rows.forEach(p => { p.is_default = isDefaultPolicy(p); });
      },
      deep: false,
    },
  },
  computed: {
    hasDefaultPolicy() {
      return this.rows.some(p => isDefaultPolicy(p));
    },
    createInhibited() {
      return this.token === null || this.itemIsReadOnly();
    },
  },
  async created() {
    const self = this;
    const url = self.resourcePath('auth/tokens/::{token_id}/', self.$route.params, '::');
    await withWorking(this.error, () => Promise.all([
      HTTP.get(url).then(r => { self.token = r.data; }),
      HTTP.get('domains/').then(r => {
        self.domains = r.data.map(d => d.name).sort();
        // A Link header means there are more pages: the list is incomplete.
        self.domainsComplete = !Object.keys(r.headers || {}).some(h => h.toLowerCase() === 'link');
      }),
    ]));
  },
};
</script>
