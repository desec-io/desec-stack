<script>
import { enclosingNetwork, ipAddressOrSubnet, noHostBits } from './ipAddressValidators';
import RecordItem from './RecordItem.vue';

export default {
  name: 'RecordSubnet',
  extends: RecordItem,
  setup: RecordItem.setup,
  data: () => ({
    errors: {
      ipAddressOrSubnet: 'This field must contain an IP address or subnet.',
      noHostBits: ({ $model }) => (
        `Did you mean ${enclosingNetwork($model)} (network) or ${$model.split('/')[0]} (single address)?`
      ),
    },
    fields: [
      { label: 'Subnet (IPv4 / IPv6)', validations: { ipAddressOrSubnet, noHostBits } },
    ],
  }),
};
</script>
