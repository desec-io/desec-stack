<template>
  <div>
  <v-card rounded="0" class="pa-md-12 pa-8 elevation-4" style="overflow: hidden">
    <div class="d-none d-md-block triangle-bg"></div>
    <v-container class="pa-0">
      <v-row class="align-center">
        <v-col cols="12" md="7" lg="6" class="py-8 triangle-fg">
          <h1 class="text-headline-large font-weight-bold">Modern DNS Hosting for Everyone</h1>
          <div class="text-body-large mt-2 pt-8 font-weight-regular">
            <p>
              deSEC is a <strong>free DNS hosting</strong> service, <strong>designed with security in mind</strong>.
            </p>
            <p>
              Running on <strong>open-source software</strong> and <strong>supported by <a href="https://systemsecurity.com/">SSE</a></strong>,
              deSEC is free for everyone to use.
            </p>
          </div>
          <div class="pa-2" style="max-width: 500px" v-if="!user.authenticated">
            <v-form @submit.prevent="signup" v-model="valid" ref="form">
              <v-row>
                <v-col class="pb-0">
                  <div class="domain-type-selector pb-2">
                    <span class="domain-type-label">Start with ...</span>
                    <v-radio-group
                            v-model="domainType"
                            class="domain-type-options"
                            hide-details
                            inline
                            @update:modelValue="$router.push({query: {domainType}})"
                    >
                      <v-radio disabled="disabled" label="dynDNS domain" value="dynDNS"></v-radio>
                      <v-radio label="Managed domain" value="custom"></v-radio>
                    </v-radio-group>
                  </div>
                </v-col>
              </v-row>
              <v-row>
                <v-col class="py-0 signup-email">
                  <v-text-field
                    variant="outlined"
                    v-model="email"
                    :prepend-inner-icon="mdiEmail"
                    type="email"
                    placeholder="Account email address"
                    :rules="email_rules"
                    validate-on="blur"
                    ></v-text-field>
                </v-col>
                <v-col style="padding-top: 2px">
                  <v-btn
                    color="primary"
                    type="submit"
                    variant="flat"
                    size="x-large"
                  >
                    Create Account
                  </v-btn>
                </v-col>
              </v-row>
            </v-form>
          </div>
        </v-col>
      </v-row>
    </v-container>
  </v-card>
  <v-container fluid>
    <v-container>
      <v-row class="py-8 justify-center">
        <v-col cols="12" sm="4" class="text-center" v-for="f in features" :key="f.title">
          <v-icon size="x-large" :icon="f.icon" />
          <h1 class="text-grey-darken-2"><span>{{ f.title }}</span></h1>
          <p v-html="f.text"></p>
        </v-col>
      </v-row>
    </v-container>
  </v-container>
  <v-container fluid class="bg-grey-lighten-4">
    <v-container class="py-8" id="supporters">
      <v-row class="align-center">
        <v-col class="text-center">
          <h2>Supporters</h2>
        </v-col>
      </v-row>
      <v-row class="py-2 align-center justify-center">
        <v-col cols="12" lg="3" class="py-4">
          <v-row class="justify-center">
            <img loading="lazy" src="../assets/non-free/icann.logo.svg" alt="ICANN Logo" class="mr-6" style="max-width: 160px; width: 100%"/>
          </v-row>
        </v-col>
        <v-col cols="12" sm="10" lg="9" class="py-4 text-center">
          In our project "Closing the DNSSEC Maturity Gap through Automation", we develop technical solutions that
          enable automatic deployment of DNSSEC, and work with DNS and domain industry players to facilitate real-world
          introduction of these automation standards. This project is supported by the
          <a href="https://www.icann.org/en/grant-program">ICANN Grant Program</a>.
        </v-col>
      </v-row>
      <v-row class="py-2 align-center justify-center">
        <v-col cols="12" lg="3" class="py-4">
          <v-row class="justify-center">
            <img loading="lazy" src="../assets/non-free/nlnet.logo.svg" alt="NLnet Foundation Logo" class="mr-6" style="max-width: 180px; width: 100%"/>
          </v-row>
        </v-col>
        <v-col cols="12" sm="10" lg="9" class="py-4 text-center">
          deSEC received funding through <a href="https://nlnet.nl/">NLnet
          Foundation</a> for its work on the automation and future viability of DNSSEC. The <strong>NGI Assure</strong>
          fund, established with financial support from the European Commission's <strong>Next Generation
          Internet</strong> programme, is dedicated to technologies providing strong assurances about the Internet's
          security and trustworthiness.
        </v-col>
      </v-row>
      <v-row class="py-2 align-center justify-center">
        <v-col cols="12" lg="3" class="py-4">
          <v-row class="justify-center">
            <img loading="lazy" src="../assets/non-free/ripe-ncc.logo.svg" alt="RIPE NCC Logo" class="mr-6" style="margin-bottom: -7%; margin-top: -7%; max-width: 240px; width: 100%"/>
          </v-row>
        </v-col>
        <v-col cols="12" sm="10" lg="9" class="py-4 text-center">
          Through their Community Projects Fund, <a href="https://ripe.net/">RIPE NCC</a>
          in 2023 supported the ongoing operation of our DNS platform and covers global Anycast network expenses in
          particular. We greatly appreciate their support.
        </v-col>
      </v-row>
      <v-row class="py-2 align-center justify-center">
        <v-col cols="12" lg="3" class="py-4">
          <v-row class="justify-center">
            <img loading="lazy" src="../assets/non-free/layershift.logo.svg" alt="EU Logo" class="mr-6" style="margin-bottom: 0; margin-top: 0; max-width: 200px; width: 100%"/>
          </v-row>
        </v-col>
        <v-col cols="12" sm="10" lg="9" class="py-4 text-center">
          <a href="https://www.layershift.com/">Layershift</a> is a Managed VPS provider with services in the UK, Singapore, and the USA.
          They created and maintain a <a href="https://ext.plesk.com/packages/953aab94-01e1-45a6-952f-bffc4a2e82fa-ls-desec-dns">deSEC Plesk extension</a>,
          and support us by adopting frontend servers in each of their service regions.
        </v-col>
      </v-row>
      <v-row class="py-2 align-center justify-center">
        <v-col cols="12" lg="3" class="py-4">
          <v-row class="justify-center">
            <img loading="lazy" src="../assets/non-free/eu.logo.svg" alt="EU Logo" class="mr-6" style="margin-bottom: 0; margin-top: 0; max-width: 200px; width: 100%"/>
          </v-row>
        </v-col>
        <v-col cols="12" sm="10" lg="9" class="py-4 text-center">
          As a <a href="https://www.joindns4.eu/">DNS4EU</a> consortium member,
          deSEC worked to ensure implementation of robust and modern DNS security and privacy features.
          This included support for state-of-the-art DNSSEC as well as encrypted DNS transport.
        </v-col>
      </v-row>
    </v-container>
  </v-container>
  <v-container fluid>
    <v-container class="py-8">
      <v-row class="align-center">
        <v-col class="text-center">
          <h2>Partners</h2>
        </v-col>
      </v-row>
      <v-row class="mt-6 align-center justify-center" style="text-align: center">
        <v-col><a href="https://nextcloud.com/"><img loading="lazy" src="../assets/non-free/nextcloud-logo-inverted.svg" alt="Nextcloud Logo" class="partner-logo"/></a></v-col>
        <v-col><a href="https://systemsecurity.com/"><img loading="lazy" src="../assets/non-free/sse.logo.png" alt="SSE Logo" class="partner-logo partner-logo--sse"/></a></v-col>
        <v-col><a href="https://sav.com/"><img loading="lazy" src="../assets/non-free/sav.logo.svg" alt="Sav Logo" class="partner-logo partner-logo--sav"/></a></v-col>
        <v-col><a href="https://www.hanssonit.se/"><img loading="lazy" src="../assets/non-free/hanssonit.logo.png" alt="Hansson IT Logo" class="partner-logo"/></a></v-col>
      </v-row>
    </v-container>
  </v-container>
  <v-container fluid class="bg-grey-lighten-4">
    <v-container>
      <v-row class="align-center justify-center">
        <v-card
          class="mx-auto w-100"
          color="grey-lighten-5"
        >
          <v-card-text
                  class="pt-6"
                  style="position: relative;"
          >
            <h3 class="text-headline-large mb-2 text-grey-darken-2 text-center">
              deSEC Global Anycast Networks
            </h3>
            <div class="font-weight-light text-title-large mb-2">
              Global distribution of our frontend servers ensures quick answers to queries, regardless of the user's
              location on the globe. You can
              <a :href="'mailto:' + contact_email + '?subject=' + encodeURIComponent(contact_subject) +
                        '&body=' + encodeURIComponent(contact_body)"
              >support deSEC</a> by adopting a frontend server to help us cover the cost or adding a frontend server
              in a corner of the world where there is no frontend yet.
            </div>
          </v-card-text>
          <v-img
            src="../assets/anycast.worldmap.svg" alt="World Map of Anycast POPs"
            class="justify-center"
            style="display: block; width: 100%; aspect-ratio: 2/1"
          >
            <v-tooltip location="bottom" v-for="f in frontends" :key="f.host">
              <template #activator="{ props }">
                <v-icon
                  v-if="!!f.adopted_by"
                  size="36"
                  style="color: gold; transform: translate(-50%, -100%); position: absolute"
                  :style="{left: f.left, top: f.top}"
                  :icon="mdiMapMarkerStarOutline"
                />
                <v-icon
                  v-bind="props"
                  size="36"
                  style="transform: translate(-50%, -100%); position: absolute"
                  :style="{color: f.adopted_by ? 'black' : 'rgba(0, 0, 0, 0.60)', left: f.left, top: f.top}"
                  :icon="f.adopted_by ? mdiMapMarkerStar : mdiMapMarker"
                />
              </template>
              <span>
                {{ f.name }}<span v-if="f.adopted_by">, sponsored by {{ f.adopted_by }}</span>
                <span v-else> has no sponsor, support it now!</span>
              </span>
            </v-tooltip>
          </v-img>
        </v-card>
      </v-row>
    </v-container>
  </v-container>
  </div>
</template>

<style scoped>
  #supporters a {
    color: #333 !important;
  }
  div.triangle-bg {
    border: 80em solid transparent;
    border-right: 60em solid #FFC107;
    position: absolute;
    /* In narrower windows, the triangle moves out to the right, which keeps
       it clear of the text. */
    right: min(0px, 100vw - 1200px);
    bottom: -20em;
    width: 0;
    z-index: 1;
  }
  .triangle-fg {
    z-index: 2;
  }
  .domain-type-selector {
    align-items: center;
    column-gap: 20px;
    display: flex;
    flex-wrap: wrap;
    row-gap: 8px;
  }
  .domain-type-label {
    line-height: 40px;
    white-space: nowrap;
  }
  .domain-type-options {
    /* Room for both options side by side; with less, they go below the label. */
    flex: 1 1 340px;
  }
  .domain-type-options :deep(.v-selection-control-group) {
    align-items: center;
    column-gap: 16px;
    row-gap: 8px;
  }
  .domain-type-options :deep(.v-selection-control) {
    min-height: 40px;
  }
  .signup-email {
    /* The button moves below the field where the placeholder would not fit. */
    min-width: 210px;
  }
  .partner-logo {
    max-height: 113px;
    min-width: 50px;
    vertical-align: middle;
  }
  .partner-logo--sse {
    max-width: 160px;
  }
  .partner-logo--sav {
    max-height: 80px;
  }
</style>

<script>
import {email_pattern} from '@/validation';
import {useUserStore} from "@/store/user";
import {
    mdiCertificate,
    mdiCloudCheck,
    mdiDatabaseArrowUp,
    mdiDns, mdiEmail, mdiFileCertificate, mdiFlower, mdiGift, mdiHeartBroken,
    mdiIpNetworkOutline, mdiLan,
    mdiLockOutline,
    mdiMapMarker, mdiMapMarkerStar, mdiMapMarkerStarOutline,
    mdiMonitorCellphoneStar,
    mdiRobot, mdiRunFast,
    mdiTwoFactorAuthentication
} from "@mdi/js";

export default {
  name: 'HomePage',
  components: {
  },
  methods: {
    async signup() {
      const { valid } = await this.$refs.form.validate();
      if (valid) {
        this.$router.push({name: 'signup', params: this.email ? {email: this.email} : {}, query: {domainType: this.domainType}});
      }
    },
  },
  created() {
    this.domainType = this.$route.query.domainType || 'none';
    for (let news of this.breaking_news) {
      if (new Date() >= news.start && (!news.end || new Date() < news.end)) {
        useUserStore().alert(news);
      }
    }
  },
  data: () => ({
    user: useUserStore(),
    mdiEmail,
    contact_email: import.meta.env.VITE_APP_EMAIL,
    contact_subject: 'Adopting of a Frontend Server',
    contact_body: 'Dear deSEC,\n\nI would like to adopt a frontend server in your networks!',
    domainType: null,
    email: '',
    email_rules: [
      v => !!email_pattern.test(v || '') || 'Invalid email address.'
    ],
    valid: false,
    frontends: [
      {
        name: 'Santiago de Chile (ns2.desec.org)',
        host: 'scl-1.c.desec.io',
        left: '22%',
        top: '85%',
        adopted_by: 'Klaus Alexander Seiﬆrup',
      },
      {
        name: 'London (ns2.desec.org)',
        host: 'lhr-1.c.desec.io',
        left: '45%',
        top: '20%',
        adopted_by: 'Layershift',
      },
      {
        name: 'Singapore (ns2.desec.org)',
        host: 'sin-1.c.desec.io',
        left: '81%',
        top: '57.5%',
        adopted_by: 'Layershift',
      },
      {
        name: 'Dubai (ns2.desec.org)',
        host: 'dxb-1.c.desec.io',
        left: '64%',
        top: '40.2%',
      },
      {
        name: 'Los Angeles (ns2.desec.org)',
        host: 'lax-1.c.desec.io',
        left: '6%',
        top: '32%',
        adopted_by: 'Brian Banerjee (50%)',
      },
      {
        name: 'Tokyo (ns2.desec.org)',
        host: 'tyo-1.c.desec.io',
        left: '90.4%',
        top: '32.2%',
        adopted_by: 'Klaus Alexander Seiﬆrup',
      },
      {
        name: 'Frankfurt (ns2.desec.org)',
        host: 'fra-1.c.desec.io',
        left: '49.0%',
        top: '23.0%',
        adopted_by: 'Uberspace',
      },
      {
        name: 'New York (ns2.desec.org)',
        host: 'lga-1.c.desec.io',
        left: '22%',
        top: '29%',
        adopted_by: 'Layershift',
      },

      {
        name: 'Amsterdam (ns1.desec.io)',
        host: 'ams-1.a.desec.io',
        left: '47%',
        top: '22%',
        adopted_by: 'Jason Liquorish (20%)',
      },
      {
        name: 'Frankfurt (ns1.desec.io)',
        host: 'fra-1.a.desec.io',
        left: '48.5%',
        top: '23.5%',
        adopted_by: 'Liip AG',
      },
      {
        name: 'Johannesburg (ns1.desec.io)',
        host: 'jnb-1.a.desec.io',
        left: '54%',
        top: '81%',
        adopted_by: 'Klaus Alexander Seiﬆrup',
      },
      {
        name: 'São Paulo (ns1.desec.io)',
        host: 'sao-1.a.desec.io',
        left: '29.3%',
        top: '78%',
        adopted_by: 'Diego Toledo (20%)',
      },
      {
        name: 'Sydney (ns1.desec.io)',
        host: 'syd-1.a.desec.io',
        left: '93%',
        top: '84%',
      },
      {
        name: 'Dallas, TX (ns1.desec.io)',
        host: 'dfw-1.a.desec.io',
        left: '13%',
        top: '34%',
        adopted_by: 'Hanobox e.K. (50%)',
      },
      {
        name: 'Hong Kong (ns1.desec.io)',
        host: 'hkg-1.a.desec.io',
        left: '83.5%',
        top: '42.2%',
        adopted_by: 'Christian Hase',
      },
    ].sort((a, b) => !b.adopted_by - !a.adopted_by),
    features: [
      {
        href: '#',
        icon: mdiLockOutline,
        title: 'DNSSEC',
        text: 'DNS information hosted at deSEC is <b>signed with DNSSEC, always</b>. We use state-of-the-art '
               + 'elliptic-curve cryptography. Besides following operational best practice, we adopt '
               + '<a href="https://datatracker.ietf.org/doc/draft-ietf-dnsop-dnssec-bootstrapping/" target="_blank">cutting-edge '
               + 'developments</a>.',
      },
      {
        href: '#',
        icon: mdiCloudCheck,
        title: 'Cloud Integration',
        text: 'Thanks to <a href="https://talk.desec.io/t/tools-implementing-desec/11" target="_blank">cloud '
                + 'integrations and language bindings</a>, deSEC works out of the box in automated environments. '
                + 'Examples include <b>Terraform</b> providers and <b>Go, Python, and JavaScript bindings.</b>',
      },
      {
        href: '#',
        icon: mdiDns,
        title: 'Modern Record Types',
        text: 'We support a <a href="https://desec.readthedocs.io/en/latest/dns/rrsets.html#supported-types" target="_blank">broad '
                + 'array of record types</a>, including novel types such as <code>HTTPS</code>/<code>SVCB</code> (for '
                + '<code>CNAME</code>-like behavior at the apex), <code>CDNSKEY</code>/<code>CDS</code> (RFC 8078, RFC '
                + '8901), or <code>OPENPGPKEY</code>, <code>SMIMEA</code>, and <code>TLSA</code>.',
      },
      {
        href: '#',
        icon: mdiMonitorCellphoneStar,
        title: 'Web Interface',
        text: 'We think we have the <b>coolest GUI on the market</b>. Thanks to <b>real-time record validation</b> and '
               + 'parsing, it is <b>very intuitive and fast</b> to use (even on mobile devices). Get started by '
               + 'importing your domain.',
      },
      {
        href: '#',
        icon: mdiRobot,
        title: 'REST API',
        text: 'Exert full control over your DNS via our <b>modern API</b> and benefit from advanced features such as '
               + ' bulk operations. It is <a href="https://desec.readthedocs.io/en/latest/dns/domains.html" target="_blank">well-documented</a> '
               + ' and easily integrates into your scripts, tools, or CI/CD pipeline.',
      },
      {
        href: '#',
        icon: mdiTwoFactorAuthentication,
        title: 'Multi-Factor Auth (2FA)',
        text: 'Accidentally shared your password with someone? Enable MFA to <b>keep your account safe</b>. We '
              + 'currently support <b>TOTP tokens</b> (Authenticator app), with WebAuthn in the making.',
      },
      {
        href: '#',
        icon: mdiDatabaseArrowUp,
        title: 'Scalability',
        text: 'Are you a web hoster? Start using deSEC, <b>even with thousands of domains</b>. Our global network '
                + 'ensures <b>high availability and performance everywhere</b>. <a href="mailto:support@desec.io">Talk '
                + 'to us</a> about your use case.',
      },
      {
        href: '#',
        icon: mdiIpNetworkOutline,
        title: 'IPv6',
        text: 'deSEC is <b>fully IPv6-aware</b>: administration can be done using v6, AAAA-records '
                + 'containing IPv6 addresses can be set up, our name servers are reachable via IPv6.',
      },
      {
        href: '#',
        icon: mdiRunFast,
        title: 'Fast Updates',
        text: 'Updates to your DNS information will be <b>published world-wide within a few seconds</b>. '
                + 'Minimum required TTLs are low.',
      },
      {
        href: '#',
        icon: mdiCertificate,
        title: 'DANE / TLSA',
        text: 'Secure your web service with <code>TLSA</code> records, <b>hardening it against fraudulently issued SSL '
                + 'certificates</b>. You can also use other DANE techniques, such as <code>OPENPGPKEY</code> key '
                + 'exchange.',
      },
      {
        href: '#',
        icon: mdiFileCertificate,
        title: "Let's Encrypt Integration",
        text: 'We provide <b><a href="https://pypi.org/project/certbot-dns-desec/">easy integration</a> with Let\'s '
               + 'Encrypt</b> and their certbot tool. '
               + '<a href="https://talk.desec.io/t/tools-implementing-desec/11">Further integration with other '
               + 'tools</a> like acme.sh, lego, and Terraform is available.',
      },
      {
        href: '#',
        icon: mdiLan,
        title: 'Low-latency Anycast',
        text: 'We run <b>global networks of high-performance frontend DNS servers</b>. Your query is routed to the '
              + '<b>closest server</b> via Anycast, so clients receive answers as fast as possible.',
      },
      {
        href: '#',
        icon: mdiFlower,
        title: 'Open Source',
        text: 'deSEC runs <b>100% on free and open-source</b> software. Start hacking away!',
      },
      {
        href: '#',
        icon: mdiGift,
        title: 'Non-profit',
        text: 'deSEC is organized as a <b>non-profit organization based in Berlin</b>. We make sure that privacy '
              + 'is not compromised by business interest.',
      },
    ],
    breaking_news: [
      {
        id: 'news-20201017001',
        start: new Date(Date.UTC(2020, 10 - 1, 17)),  // first day of showing
        end: new Date(Date.UTC(2020, 10 - 1, 20)),  // first day of not showing
        icon: mdiHeartBroken,
        teaser: 'deSEC API and web services have been unavailable on 17 Oct 2020 starting at 4:26 am UTC and resumed ' +
            'normal operations at 10:13 am UTC. DNS operations continued throughout.',
        button: 'deSEC Status Details',
        href: '//desec-status.net/',
      },
      {
        id: 'news-20221010001',
        start: new Date(Date.UTC(2022, 10 - 1, 10)),  // first day of showing
        end: new Date(Date.UTC(2022, 10 - 1, 12)),  // first day of not showing
        icon: mdiHeartBroken,
        teaser: "From 10 Oct 2022 11:32 am UTC until 10 Oct 2022 16:33 UTC, the deSEC web interface was unavailable " +
            "when accessed via direct links, e.g. though emails sent by deSEC. The issue has been fixed; links that " +
            "have not expired in the meantime are now working when opened. Direct login to the web interface and " +
            "deSEC DNS operations were not affected.",
      },
      {
        id: 'news-20231226001',
        start: new Date(Date.UTC(2023, 12 - 1, 26)),  // first day of showing
        end: new Date(Date.UTC(2024, 1 - 1, 8)),  // first day of not showing
        icon: mdiHeartBroken,
        teaser: "Due to a recent spike in abusive domain registrations, new accounts need manual verification before " +
            "domains can be created. Please contact support explaining your use case to enable domain creation.",
      },
      {
        id: 'news-20260921001',
        start: new Date(Date.UTC(2026, 9 - 1, 21)),  // first day of showing
        end: null,  // first day of not showing
        icon: mdiHeartBroken,
        teaser: "A recent spike with 5-digit numbers of abusive domain registrations required excessive manual " +
            "handling, which was not sustainable.<br/> " +
            "<b>.dedyn.io registration is now suspended</b> until further notice. <b>Do NOT email us for exceptions.</b>",
      },
    ],
    mdiMapMarker,
    mdiMapMarkerStar,
    mdiMapMarkerStarOutline,
  })
}
</script>
