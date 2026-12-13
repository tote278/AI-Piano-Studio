FROM caddy:2.10.2-alpine@sha256:d8c17a862962def15cde69863a3a463f25a2664942eafd7bdbf050e9c3116b83
# Copy without file capabilities. The isolated listener binds unprivileged port 8443.
RUN cp /usr/bin/caddy /usr/local/bin/caddy && chmod 0555 /usr/local/bin/caddy
