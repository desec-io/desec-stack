FROM ubuntu:resolute

COPY ./entrypoint.sh /root/
CMD ["/root/entrypoint.sh"]

RUN apt-get update && apt-get install -y \
    dnsutils \
    iptables \
    net-tools \
    dirmngr gnupg \
    # credentials management via envsubst
    && apt-get -y install gettext-base \
    --no-install-recommends && apt-get clean && rm -rf /var/lib/apt/lists/*

RUN set -ex \
    && export GNUPGHOME="$(mktemp -d)" \
    && gpg --keyserver keyserver.ubuntu.com --recv-keys 9FAAA5577E8FCF62093D036C1B0C6205FD380FBB \
    && install -d /etc/apt/keyrings \
    && gpg --export 9FAAA5577E8FCF62093D036C1B0C6205FD380FBB > /etc/apt/keyrings/pdns.gpg \
    && gpgconf --kill all \
    && rm -rf "$GNUPGHOME" \
    && echo 'deb [arch=amd64 signed-by=/etc/apt/keyrings/pdns.gpg] http://repo.powerdns.com/ubuntu resolute-auth-51 main' \
        > /etc/apt/sources.list.d/pdns.list \
    && echo 'Package: pdns-*' > /etc/apt/preferences.d/pdns \
    && echo 'Pin: origin repo.powerdns.com' >> /etc/apt/preferences.d/pdns \
    && echo 'Pin-Priority: 600' >> /etc/apt/preferences.d/pdns

RUN apt-get update \
    && apt-get install -y pdns-server pdns-backend-pgsql postgresql-client iproute2 libjemalloc2 \
    && apt-get clean \
    && rm -rf /var/lib/apt/lists/* \
    && rm -rf /etc/powerdns/

COPY conf/ /etc/powerdns/
