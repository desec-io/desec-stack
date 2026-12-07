<script>
import CrudList from './CrudList.vue';
import {useUserStore} from "@/store/user";
import GenericText from "@/components/Field/GenericText.vue";
import GenericCheckbox from "@/components/Field/GenericCheckbox.vue";
import RecordList from "@/components/Field/RecordList.vue";
import GenericSwitchbox from "@/components/Field/GenericSwitchbox.vue";
import TimeAgo from "@/components/Field/TimeAgo.vue";

const PERMISSIONS = ['perm_create_domain', 'perm_delete_domain', 'perm_manage_tokens'];
const isReadOnly = item => !!item.read_only;

export default {
  name: 'CrudListToken',
  extends: CrudList,
  data() {
    return {
        creatable: true,
        updatable: true,
        destroyable: true,
        headlines: {
          table: 'Tokens',
          create: 'Generate New Token',
          destroy: 'Delete Token',
        },
        texts: {
          banner: () => ('<strong>New feature:</strong> You can now configure your tokens for finer access control. Check out the advanced settings switch above!'),
          create: () => ('<p>You can create a new API token here. The token is displayed after submitting this form.</p>'),
          createBottom: () => ('<p><strong>Warning:</strong> Be sure to protect your token secrets appropriately! Knowledge of an API token allows performing actions on your behalf.</p>'),
          createSuccess: (item) => `Your new token's secret value is: <code>${item.token}</code><br />It is only displayed once.`,
          destroy: d => (d.name ? `Delete token with name "${d.name}" and ID ${d.id}?` : `Delete unnamed token with ID ${d.id}?`),
          destroyInfo: () => ('This operation is permanent. Any devices using this token will no longer be able to authenticate.'),
          destroyWarning: d => (d.id == useUserStore().token.id ? 'This is your current session token. Deleting it will invalidate the session.' : (d.user_override ? `This token is owned by ${d.owner}. Deleting it will revoke their authorization to manage your DNS.` : '')),
        },
        columns: {
          name: {
            name: 'item.name',
            text: 'Name',
            textCreate: 'Token name (for your convenience only)',
            align: 'left',
            sortable: true,
            value: 'name',
            readonly: false,
            writeOnCreate: true,
            datatype: GenericText.name,
            searchable: true,
            fieldProps: (item) => (
                item?.id && item.mfa != null
                    ? { value_override: item.id == useUserStore().token.id ? 'current log-in token' : 'previous log-in token' }
                    : {}
            ),
          },
          read_only: {
            name: 'item.read_only',
            text: 'Read-only',
            textCreate: 'Read-only (cannot modify DNS records or domains)',
            value: 'read_only',
            readonly: true,
            writeOnCreate: true,
            hideFromTable: true,
            datatype: GenericSwitchbox.name,
            searchable: false,
          },
          perm_create_domain: {
            name: 'item.perm_create_domain',
            text: 'Can create domains',
            align: 'left',
            sortable: true,
            value: 'perm_create_domain',
            readonly: false,
            writeOnCreate: true,
            createDisabled: isReadOnly,
            datatype: GenericSwitchbox.name,
            searchable: false,
          },
          perm_delete_domain: {
            name: 'item.perm_delete_domain',
            text: 'Can delete domains',
            align: 'left',
            sortable: true,
            value: 'perm_delete_domain',
            readonly: false,
            writeOnCreate: true,
            createDisabled: isReadOnly,
            datatype: GenericSwitchbox.name,
            searchable: false,
          },
          perm_manage_tokens: {
            name: 'item.perm_manage_tokens',
            text: 'Can manage tokens',
            align: 'left',
            sortable: true,
            value: 'perm_manage_tokens',
            readonly: false,
            writeOnCreate: true,
            createDisabled: isReadOnly,
            datatype: GenericSwitchbox.name,
            searchable: false,
            advanced: true,
          },
          allowed_subnets: {
            name: 'item.allowed_subnets',
            text: 'Client subnets',
            textCreate: 'Allowed client subnets',
            align: 'left',
            sortable: true,
            value: 'allowed_subnets',
            readonly: false,
            required: false,
            writeOnCreate: true,
            datatype: RecordList.name,
            fieldProps: () => ({ type: 'Subnet' }),
            searchable: true,
            advanced: true,
          },
          max_age: {
            name: 'item.max_age',
            text: 'Maximum age',
            align: 'left',
            sortable: true,
            value: 'max_age',
            readonly: false,
            writeOnCreate: true,
            datatype: GenericText.name,
            searchable: false,
            fieldProps: () => ({ hint: 'Format: [DD] [[HH:]MM:]ss, e.g. 365 00:00:00' }),
            advanced: true,
          },
          max_unused_period: {
            name: 'item.max_unused_period',
            text: 'Maximum unused period',
            align: 'left',
            sortable: true,
            value: 'max_unused_period',
            readonly: false,
            writeOnCreate: true,
            datatype: GenericText.name,
            searchable: false,
            fieldProps: () => ({ hint: 'Format: [DD] [[HH:]MM:]ss, e.g. 7 00:00:00' }),
            advanced: true,
          },
          is_valid: {
            name: 'item.is_valid',
            text: 'Valid',
            align: 'left',
            sortable: true,
            value: 'is_valid',
            readonly: true,
            datatype: GenericCheckbox.name,
            searchable: false,
          },
          value: {
            name: 'item.value',
            text: 'Secret',
            align: 'left',
            sortable: false,
            value: 'value',
            readonly: true,
            datatype: GenericText.name,
            searchable: false,
            fieldProps: () => ({ placeholder: '(only displayed once)' }),
          },
          created: {
            name: 'item.created',
            text: 'Created',
            align: 'left',
            sortable: true,
            value: 'created',
            readonly: true,
            datatype: TimeAgo.name,
            searchable: false,
          },
          last_used: {
            name: 'item.last_used',
            text: 'Last used',
            align: 'left',
            sortable: true,
            value: 'last_used',
            readonly: true,
            datatype: TimeAgo.name,
            searchable: false,
          },
        },
        paths: {
          list: 'auth/tokens/',
          create: 'auth/tokens/',
          delete: 'auth/tokens/:{id}/',
          update: 'auth/tokens/:{id}/',
        },
        itemDefaults: () => ({
          name: '', allowed_subnets: [''], 'perm_manage_tokens': false, read_only: false,
        }),
        itemIsReadOnly: (item, action=null) => (
            item.id == useUserStore().token.id || (item.mfa !== null && action !== "delete")
        ),
        postcreate: () => false,  // do not close dialog
        precreate() {
          const {read_only, ...data} = this.createDialogItem;
          data.allowed_subnets = (data.allowed_subnets || []).filter(subnet => subnet.length);
          if (data.allowed_subnets.length == 0) {
            delete data.allowed_subnets;
          }
          // A restrictive default policy, created along with the token when
          // auto_policy is set, keeps the token from writing any RRset.
          if (read_only) {
            data.auto_policy = true;
            PERMISSIONS.forEach(perm => data[perm] = false);
          }
          return data;
        },
        preupdate(item) {
          item.max_age = item.max_age || null;
          item.max_unused_period = item.max_unused_period || null;
        },
    }
  },
  watch: {
    'createDialogItem.read_only'(readOnly) {
      if (readOnly) {
        PERMISSIONS.forEach(perm => this.createDialogItem[perm] = false);
      }
    },
  },
};
</script>
