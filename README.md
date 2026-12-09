# Ansible resources

Ansible playbooks and roles used to configure and operate a small homelab.

## Table of contents

- [General info](#general-info)
- [Prerequisites and usage](#prerequisites-and-usage)
- [Configuration conventions](#configuration-conventions)
- [Playbooks](#playbooks)
  - [configure-vm](#configure-vm)
  - [customize-bash](#customize-bash)
  - [configure-proxmox-cluster](#configure-proxmox-cluster)
  - [provision-node-exporter](#provision-node-exporter)
  - [provision-wireguard](#provision-wireguard)
  - [setup-wireguard-client](#setup-wireguard-client)
  - [manage-spaceship-dns](#manage-spaceship-dns)
  - [provision-certimate](#provision-certimate)
  - [provision-hashicorp-vault](#provision-hashicorp-vault)
  - [provision-hermes](#provision-hermes)
  - [change-root-password](#change-root-password)
  - [install-updates](#install-updates)
- [Roles](#roles)
  - [vm_configuration](#vm_configuration)
  - [bash_customization](#bash_customization)
  - [vm_vault_authentication](#vm_vault_authentication)

## General info

The repository contains playbooks for virtual machines, Proxmox VE nodes,
monitoring, networking, DNS, certificate management, Vault, and Hermes. Local
inventory, group and host variables, and runtime configuration are intentionally
excluded from version control.

## Prerequisites and usage

- Use a supported Python environment and install the controller dependencies:

  ```bash
  python -m pip install -r requirements.txt
  ansible-galaxy collection install -r requirements.yml
  ```

- Create a local inventory and the required host or group variables before
  running a playbook. The controller account must be able to connect to the
  selected hosts and use privilege escalation where required.
- Use the static inventory for manually managed hosts. Add the Proxmox dynamic
  inventory only when it has been configured locally.
- Select hosts explicitly and confirm the target list before running a playbook:

  ```bash
  ansible-playbook -i inventory/default.yml <playbook>.yml --limit '<host-or-group>' --list-hosts
  ```

  `--limit` narrows the playbook's host pattern. Where supported, set
  `target_hosts` to select a different pattern, then confirm it with `--list-hosts`.
- Some playbooks can obtain connection or service credentials from a configured
  secret-management service. Keep its local authentication material outside the
  repository. Where supported, disabling Vault-backed SSH lets you use ordinary
  inventory-based connections; it does not disable separate service lookups.
- Read the variables in the relevant role defaults and local host/group
  variables before applying changes to production hosts.
- For controller-side syntax and lint checks without executing the playbooks,
  see the [local validation toolchain](helper/ansible-validation-toolchain.md).

## Configuration conventions

Service-specific settings and registered facts use these prefixes and resource
locations. `target_hosts`, Ansible built-ins, the shared authentication-role API
and common controller settings remain shared.

Variable names identify their owner, not their inventory scope. Keep the same
name when overriding a setting in `group_vars/all.yml`, a group file or a host
file; do not introduce `all_`, group-name or hostname prefixes.

| Owner | Prefix / examples | Definition and override scope |
| --- | --- | --- |
| Shared controller configuration | `homelab_`: Vault SSH flag, KV mount, local secrets directories | `group_vars/all.yml`; group/host overrides only when needed |
| Service playbooks | `vault_prov_`, `certimate_prov_`, `wireguard_prov_`, `wireguard_client_`, `node_exporter_prov_`, `proxmox_`, `spaceship_`, `hermes_backend_` | Local group variables; host-specific overrides in `host_vars/` |
| Maintenance playbooks | `root_password_`, `os_updates_` | Inline defaults where present; inventory/CLI overrides for supported inputs |
| Local roles | Exact role prefix: `vm_configuration_`, `vm_vault_authentication_`, `bash_customization_` | Role defaults, intentional fleet overrides in `all.yml`, then group/host overrides |

Prefix playbook-local variables, registered results and `set_fact` outputs too.
Keep Ansible built-ins (`ansible_host`, `ansible_connection`, `ansible_managed`),
third-party role inputs and the shared `target_hosts` interface unchanged.

Migration: replace the custom `ansible_use_vault_for_authentication`,
`ansible_vault_kv_mount`, `ansible_local_static_secrets_dir` and
`ansible_local_created_secrets_dir` settings with their `homelab_` equivalents.
Spaceship's former `domain_name` and `domain_a_record` inputs are now
`spaceship_domain_name` and `spaceship_domain_a_record`; its local variables use
`spaceship_` too. The root-password fact is now `root_password_value` instead of
`root_new_password`. No legacy aliases are provided. Update ignored group/host
variables, CLI overrides and external automation in every controller checkout;
the ignored files in this checkout have been migrated, but Git does not carry them.
Secret paths, Vault record fields and DNS API payload fields are unchanged.

The local `t490` overrides also correct `vm_confguration_ssh_*_hardening` to
`vm_configuration_ssh_*_hardening` and the singular default-user key-path setting
to `vm_configuration_default_user_ssh_keys_paths`. Its `null` value intentionally
skips key installation; a configured value must otherwise be a list of paths.
These previously ineffective overrides now take effect on the next provisioning run.

### Shared Vault and execution conventions

- Set `homelab_use_vault_for_authentication: true` once in `group_vars/all.yml`.
  Infrastructure playbooks use `vm_vault_authentication`, defaulting to the
  `infra/ansible` record, before remote work. Authentication runs for tagged
  executions too. Callers that need facts gather them explicitly after access
  is configured; the role retains its fact-gathering default for older callers.
- `homelab_vault_kv_mount: secret` is the shared KV v2 mount for playbook lookups.
  Playbooks expose dedicated mount variables: `proxmox_vault_kv_mount`, `spaceship_vault_kv_mount`,
  `certimate_prov_vault_kv_mount`, `vault_prov_vault_kv_mount`, `node_exporter_prov_vault_kv_mount`,
  `wireguard_prov_vault_kv_mount`, `wireguard_client_vault_kv_mount`. Each defaults to
  `homelab_vault_kv_mount` in inventory `group_vars/` and can be overridden in `host_vars/`.
  Roles expose prefixed settings: `vm_configuration_vault_kv_mount` for VM
  bootstrap, credential storage and RHEL registration, and
  `vm_vault_authentication_vault_kv_mount` for SSH credential reads. Both default
  to `homelab_vault_kv_mount`, which must be defined unless overridden per role;
  explicit role overrides take precedence. VM configuration's normal managed-user
  connection uses the authentication role's mount, not its own. Keep Vault endpoint
  and AppRole authentication in the existing controller configuration; no new
  token or authentication mechanism is introduced. Service lookups remain
  required when SSH uses local credentials. Spaceship runs on the controller;
  Vault/Certimate bootstrap skips distribution-Vault lookups entirely.
- Service paths use `<prefix>_vault_<purpose>_path`: `vault_prov_vault_tls_path`,
  `certimate_prov_vault_tls_path`, `proxmox_vault_tls_path`,
  `node_exporter_prov_vault_tls_path` and `spaceship_vault_credentials_path`.
  Update ignored group/host variables and CLI overrides when renaming the old
  `vault_prov_tls_vault_path`/`proxmox_tls_vault_path` settings. Playbooks now use dedicated
  `*_vault_kv_mount` variables (e.g., `proxmox_vault_kv_mount`, `certimate_prov_vault_kv_mount`)
  that map to `homelab_vault_kv_mount` in their `group_vars/`; override per playbook as needed.
  Use the prefixed settings above for role-specific overrides. Replace
  `vm_configuration_kv_mount` with `vm_configuration_vault_kv_mount`. Vault record
  locations and field names are unchanged.
- `vault_prov_rotate_tokens` and `certimate_prov_rotate_tokens` default to false.
  Initial credential installation and deliberate replacement require the
  corresponding `-e <service>_rotate_tokens=true`. Vault issues new tokens;
  Certimate only installs a supplied monitoring API token. Existing periodic
  token renewal is unaffected.
- `--check` is not an offline or network-isolated preview. Lookups and tasks
  explicitly run outside check mode can still execute. Review the selected
  playbook before using `--check`, and use `--diff` only where its output is safe
  to disclose. Fresh installations may not be fully simulatable because later
  tasks can depend on packages, directories or units created earlier.

| Playbook | Prefix | Environment selector | Managed file sources |
| --- | --- | --- | --- |
| `provision-hashicorp-vault.yml` | `vault_prov_` | `vault_prov_environment` | `resources/vault_nodes/` |
| `provision-certimate.yml` | `certimate_prov_` | `certimate_prov_environment` | `resources/certimate_nodes/` |
| `provision-wireguard.yml` | `wireguard_prov_` | `wireguard_prov_environment` | `resources/wireguard_servers/` |
| `setup-wireguard-client.yml` | `wireguard_client_` | `wireguard_client_environment` | `resources/wireguard_clients/` |

All environment selectors default to `prd` in their matching group variables.
Override one with, for example, `-e certimate_prov_environment=dev`. They select
environment-specific Vault record paths, not inventory hosts, the Vault endpoint,
bootstrap inputs or backup buckets/PAR credentials. Select the intended hosts
separately with `target_hosts`/`--limit`; shared SSH access remains `infra/ansible`.

The mode flags are `vault_prov_bootstrap` and `certimate_prov_bootstrap`, both
false by default. The old unprefixed `bootstrap` option is no longer used by
these installers. Update local overrides and command lines along with the
Git-ignored group variables. Configuration, policies, scripts and cron templates
include `{{ ansible_managed }}`; credentials, issued TLS bundles, generated
recovery material and vendor executables remain separate protected inputs/data.

## Playbooks

### configure-vm

- Applies the `vm_configuration` role to new or existing Linux virtual
  machines.
- Installs baseline packages and configures local accounts, privileges, and
  authorized SSH keys.
- Applies operating-system security settings, SSH daemon hardening, and
  distribution-specific configuration.
- Supports an initial bootstrap connection as well as subsequent management
  runs with the regular automation account.
- Selects first provisioning with `vm_configuration_bootstrap=true` (default:
  false). The shared `homelab_use_vault_for_authentication` flag selects Vault
  versus inventory/CLI credentials in either mode. Bootstrap reads the VM's
  `/auth` record; normal Vault access uses the existing shared authentication role.
- Select `vm_configuration_environment=dev` for development or
  `vm_configuration_environment=prd` for production. The default is `prd`; the
  playbook does not infer `dev` from a VM name. Use the same environment for
  later runs so reads and writes use the same Vault `/auth` path.
- Saves generated credentials according to
  `vm_configuration_store_credentials_in_vault`, defaulting to the authentication
  flag but independently overridable. The retired `vm_configuration_use_vault`
  and `vm_configuration_use_vault_default_user` flags must be removed from local
  overrides. Updated ignored `group_vars/all.yml` must reach other checkouts too.
- See [connection modes and examples](roles/vm_configuration/README.md#connection-and-bootstrap-modes).
- Requires suitable connection variables and elevated privileges; review the
  role variables before the first run on a host.

```sh
ansible-playbook -i inventory/default.yml -i inventory/proxmox.proxmox.yml \
  -e "target_hosts=aicenter" -e "vm_configuration_bootstrap=true" \
  -e vm_configuration_environment=dev configure-vm.yml
```

### customize-bash

- Applies the `bash_customization` role to a selected user account.
- Installs and configures shell-oriented tools, including Bash, Vim, and tmux
  customizations.
- Deploys aliases, prompt configuration, editor settings, and terminal
  multiplexer configuration.
- Keeps the generated hostname prompt colour stable across repeated runs.
- Requires the target user to exist and the remote connection to have
  privilege-escalation rights.

### configure-proxmox-cluster

- Configures common operating-system settings on Proxmox VE nodes.
- Manages the configured package repositories and applies locale and timezone
  settings.
- Installs the configured administrator public SSH key on the nodes.
- Can use the shared authentication role when secure controller-side
  authentication is enabled.
- Run it only against the intended Proxmox node group and review repository
  choices for the installed Proxmox version.
- Installs Certimate's Vault-published certificate using the supported
  `pvenode cert set` command. Nodes are processed one at a time; a failure stops
  the run before the next node. Only pveproxy is restarted, not guests or the
  Proxmox cluster services; generated `pve-ssl` certificates and the cluster CA
  are not changed.
- TLS settings live in the ignored `group_vars/proxmox_nodes.yml`:
  `proxmox_tls_enabled: true`,
  `proxmox_vault_tls_path: infra/proxmox/tls/proxmox.int.tkbx.us`,
  `proxmox_tls_hostname: "{{ ansible_facts.fqdn }}"`, and
  `proxmox_tls_min_validity_seconds: 86400`. Set a per-host
  `proxmox_tls_hostname` if the node's reported FQDN differs from its certificate
  DNS name. The KV v2 mount is `secret`; the record must contain `cert` (full
  chain) and `key` (unencrypted private key). TLS lookup uses the controller's
  existing Vault authentication even if Vault-backed SSH is disabled.
- Requires OpenSSL, trusted issuer roots and a running Proxmox cluster
  filesystem on each target. Before installation it checks chain trust, server
  purpose, hostname, remaining validity and private-key match. Staged files are
  protected and removed even after failures. Existing custom files are backed
  up under root-only `/var/backups/proxmox-tls-*` directories before replacement.
  Retain or remove these private-key backups according to your recovery policy.
- Unchanged custom files do not trigger installation or restart. The playbook
  verifies the served certificate over verified local TLS before advancing,
  including on unchanged runs. A failed activation is not rolled back
  automatically; review the failure, then rerun with
  `-e proxmox_tls_force_install=true` to retry installation/restart even if the
  installed files already match Vault.
- For certificate-only installation, run from this directory:

  ```sh
  ANSIBLE_SSH_AGENT=auto ansible-playbook -i inventory/default.yml configure-proxmox-cluster.yml --tags proxmox_tls
  ```

  This retains connection authentication but skips repository, locale, timezone
  and administrator-key changes. `--check` validates the bundle's validity,
  trust, hostname and key match on the controller without staging or installing
  it on the nodes. Full playbook runs include
  TLS installation unless `proxmox_tls_enabled=false`.
- The controller identity needs read access to
  `secret/data/infra/proxmox/tls/proxmox.int.tkbx.us`. Review/apply the
  `ansible-approle` grant in `terraform/vault/policies.tf` before using an
  identity without this permission. The certificate-only command can be run by
  a protected central scheduler independently of issuance; no delivery schedule
  is installed here. Certimate's monthly publication alone does not run Ansible.

### provision-node-exporter

- Installs and configures Prometheus Node Exporter on selected hosts.
- Reuses `vm_vault_authentication` with `infra/ansible` for SSH when
  `homelab_use_vault_for_authentication` is enabled.
- For hosts outside `kubernetes_nodes`, reads `cert`, `key` and `ca` from the
  KV v2 record selected by `node_exporter_prov_vault_kv_mount` and
  `node_exporter_prov_vault_tls_path`. TLS retrieval uses the controller's Vault
  authentication even when Vault-backed SSH is disabled; there is no local-file
  fallback.
- Keeps `/etc/node_exporter/<inventory_hostname>.crt` and `.key`, and installs
  the client-trust chain as `/etc/node_exporter/ca.crt`. The key is root-owned,
  group-readable by `node-exp`, mode `0640`; secret task output/diffs are hidden.
- Requires a verified client certificate with a SAN from
  `node_exporter_prov_client_allowed_sans`. Set this list in the Git-ignored
  `group_vars/all.yml` on every controller checkout that provisions the exporter.
  There is no inline default. The role's explicit mTLS settings supersede old
  per-host TLS mappings while preserving configured listener addresses and ports.
  Configure Prometheus to verify the server identity in the server certificate.
- Exporter-toolkit reloads TLS files on new connections. The collection handles
  service restarts for configuration changes; certificate copying alone does
  not restart the service before a fresh installation.
- Creates the service account and textfile-collector directories, and publishes
  pending operating-system update metrics. Kubernetes hosts retain their
  existing textfile-only behavior; their exporter is managed separately.
- Installs `/var/lib/node_exporter/node_os_updates_metrics.sh` as root:root mode
  `0750` and protects its parent directory as root:root `0755`. The exporter
  role retains ownership of its textfile subdirectory, but cannot modify the
  root-executed script, lock or unpublished temporary file.
- Uses Bash, standard system utilities (`coreutils`, `util-linux`), the installed
  APT/DNF commands and cron/crond. No Python, extra language libraries or DNF
  query plugins are needed. After refreshing repositories, APT counts the
  packages selected for upgrade by `apt-get -s --with-new-pkgs --no-remove upgrade`,
  matching `install-updates.yml` without counting deferred or held updates or
  newly installed dependencies. DNF still counts available updates from
  `dnf check-update`, deduplicated by name/architecture. Both use a fixed `C`
  locale. Collection never upgrades packages. There is one combined count,
  without separate security classification.
- Keeps the four-hour schedule (`0 */4 * * *`) in the managed
  `/etc/cron.d/node_os_updates_metrics`; removes only the old
  `Post node_os_updates metrics` root-crontab entry to prevent duplicate runs.
- The collector uses nonblocking locking, bounded refresh/query times, cleanup
  traps and journal tag `node_os_updates_metrics`. It atomically replaces
  `textfile_collector/node_updates.prom` with mode `0644`. On failure it publishes
  `node_os_updates_metrics_success=0` and
  `node_os_updates_metrics_last_run_timestamp_seconds`, omitting old pending
  counts and backlog samples instead of reporting zero. Successful runs publish
  `node_os_updates_pending{type="all"}` and
  `node_os_updates_pending_since_timestamp_seconds` (zero when none remain).
- Stores one timestamp in `/var/lib/node_exporter/.node_os_updates_pending_since`
  (root-only mode `0600`), retained across deployments/reboots. The clock starts
  when a nonempty backlog is first observed and resets only when a successful
  check observes zero pending updates. Partial upgrades and changing package
  lists do not reset it: this measures continuous backlog age, not package age.
  Failed queries and invalid state do not reset the clock. Existing backlogs
  start aging on the first successful run; old per-package JSON history is not
  imported or deleted. Prometheus emits no pending-update alert below 7 days,
  `warning` from 7 through 30 days inclusive, and `critical` above 30 days, including the count
  and backlog age in messages. The four-hour schedule limits observation speed.
- Before syncing the age-based Prometheus rules, run
  `sudo /var/lib/node_exporter/node_os_updates_metrics.sh` successfully on each
  host or wait for its first successful scheduled run. Provisioning does not
  reset existing backlog state.
- Requires `prometheus.prometheus`, `community.hashi_vault`, controller Vault
  read access to the server bundle, and monitoring access to the exporter port.
  Apply the Terraform `ansible-approle` policy update granting read on
  `secret/data/infra/monitoring/mtls/server` before running this playbook. It
  grants no access to the separate Prometheus client private key.

```bash
ansible-playbook -i inventory/default.yml -e target_hosts=mikrus provision-node-exporter.yml
```

### provision-wireguard

- Targets `wireguard_servers`; local settings are in
  `group_vars/wireguard_servers.yml`.
- Reads `resources/{{ wireguard_prov_environment }}/vm/{{ inventory_hostname }}/wireguard-server`
  from KV mount `secret`. Supply both existing fields, `params` and `wg0.conf`,
  for each target/environment before running. The old shared `infra/wireguard`
  record is no longer read; no fallback or live-secret migration is performed.

- Installs WireGuard and its required operating-system packages.
- Deploys the interface configuration and a local administration helper.
- Enables IP forwarding and ensures the WireGuard service starts at boot.
- Restarts the interface only when its rendered configuration changes.
- Requires a complete, locally configured WireGuard settings source before an
  apply; verify routing and firewall requirements for every target host.

### setup-wireguard-client

- Installs a VM-specific client configuration from its Vault `/wireguard-client`
  record, using the shared automation credentials from `infra/ansible`.
- Targets `wireguard_clients`; settings live in local
  `group_vars/wireguard_clients.yml`.
- Preserves existing client keys and restarts the interface only on changes.
- Requires reachable Vault and independent SSH access; it is not a bootstrap
  recovery playbook. See [client setup](docs/WIREGUARD-CLIENT.md).

### manage-spaceship-dns

- Builds the desired DNS A-record set from inventory and host variables.
- Reconciles those records with the configured DNS provider API.
- Runs API operations from the Ansible controller rather than target hosts.
- Prints the calculated record set before submitting changes.
- Use a narrowly scoped target group and review the planned records, because an
  apply updates live DNS.

### provision-certimate

- Installs the pinned Certimate binary, its unprivileged service and Nginx HTTPS
  proxy from `resources/certimate_nodes/` templates and shared Vault SSH authentication.
- Defaults to Vault-provided TLS; explicit bootstrap installs the shared local
  `secrets/static/default/tls.crt` and `tls.key` without Vault lookups.
- Reloads Nginx for TLS/proxy changes and restarts Certimate only for binary or
  service-unit changes. Preserves application data, credentials and workflows.
- Daily OCI backups briefly stop Certimate for a consistent data archive, then
  restart it before upload. Success and failures are recorded in the journal.
- Installs `certimate_custom_metrics.sh` for four-hourly workflow state/timing
  and API-token expiry metrics through Node Exporter's textfile collector.
  Supply its dedicated root-only API token separately; the Vault publisher token
  is monitored by Vault's collector using its accessor.
- `certimate_prov_rotate_tokens` defaults to `false` and reuses the installed
  monitoring API token. To install or replace it, set the flag to `true` and
  supply the protected controller input.
- See [Certimate provisioning](docs/CERTIMATE.md) for modes and prerequisites.
- The operator-run [private endpoint cutover](docs/PRIVATE-ENDPOINT-MIGRATION.md)
  coordinates Certimate HTTPS on port 443 with Vault, certificate publication,
  controller settings and Kubernetes clients; do not run it before its networking gate passes.

### provision-hashicorp-vault

- Installs HashiCorp Vault and configures it as a managed system service.
- Defaults to pulling listener TLS from Vault; explicit `vault_prov_bootstrap=true`
  installs a pre-generated local certificate/key pair using independent access.
- Initializes only in bootstrap mode; unseals when needed and reapplies its
  administration policy/settings in both modes using protected local recovery
  material. Persistent Raft data and the root token are retained.
- Preserves managed tokens by default; set `vault_prov_rotate_tokens: false` to
  validate and reuse existing credentials during configuration/TLS maintenance.
  Terraform replacements are saved and verified before revoking the old token.
  TLS changes reload the service;
  package, server configuration or service-unit changes require a restart.
- WireGuard client setup is a separate playbook. See
  [Vault provisioning](docs/VAULT.md) for both modes and their prerequisites.
- Uses an independent restricted backup token, renewed by the daily snapshot job,
  with journal logging for success and failures; prepare the OCI PAR separately.
- Issues and saves a fixed 180-day Certimate publisher token when rotation is enabled
  and automatically monitors its accessor. Update Certimate manually, then revoke
  the previous publisher token; provisioning retains it for that cutover.
- Enables authenticated native Prometheus metrics with an independent 180-day
  monitoring token. Installs `vault_custom_metrics.sh` under `/var/lib/node_exporter/`
  and collects token lifetimes plus journal-derived backup state every four hours
  into the existing Node Exporter textfile collector.
- Run only against a dedicated Vault host, keep recovery material offline, and
  validate backup and recovery procedures separately.

### provision-hermes

- Targets `hermes_nodes` by default and uses APT to install Podman and curl.
  Requires a Debian-family host with Podman Quadlet support.
- Runs the gateway Webapp as the system service `hermes-backend.service`.
  Set `hermes_backend_*` inputs in the Git-ignored `group_vars/hermes_nodes.yml`
  and keep credentials out of Git. The playbook installs the protected container
  environment as a root-owned `0600` file.
- Persists backend data and the workspace in separate host directories. Publishes
  the Webapp on one configured host IPv4 address and port, not on all interfaces.
- Optionally enables Antigravity and the Vault and Kubernetes MCP integrations.
  After starting the service, the playbook verifies that an unauthenticated
  request to `/api/config` returns `401` or `403`; this does not verify sign-in
  or access to the optional integrations.

### change-root-password

- Uses the shared Vault SSH flow when enabled; otherwise uses local credentials.
- Reuses `secrets/created/<inventory_hostname>/user__root__password` if present;
  creates a random password on first use. Set `root_password_rotate=true` for
  explicit replacement. This password is local recovery data, not a new Vault
  credential source or a change to the shared automation identity.
- Saves and reads back the password before changing root, with mode `0600`,
  secret/diff suppression and backups on replacement. A failed save stops before
  the account is changed. Retain backups to recover the previous value if apply fails.
- Uses a stable per-inventory-host SHA-512 salt so unchanged runs do not reset the
  hash. Controller `passlib` is required. Check mode skips password generation,
  persistence and account changes. This does not enable SSH password login or
  verify that the root password is accepted by a particular login service.
- Run against a single, explicitly selected host and ensure an independent
  recovery access path exists before rotating an administrative credential.

### install-updates

- Targets every inventory host by default, including Proxmox, Kubernetes,
  local and WSL hosts; it is not restricted to VMs or the `remote` group.
  Use `--limit <host-or-group>` to narrow the run, or the shared `target_hosts`
  override to select another pattern.
- Uses the existing Vault SSH role when enabled, otherwise inventory/local
  credentials. The first play prepares credentials and facts for every selected
  host before any upgrades, so later SSH connections do not need another Vault
  lookup if updating Vault restarts/seals it. Preparation failure stops the run.
- Supports APT, DNF and DNF5. Unsupported package managers fail before any host
  is upgraded. Python and the relevant package-manager Python bindings must be
  available on targets as required by the Ansible modules.
- Installs all available OS package updates from enabled repositories, not just
  security updates. APT uses a safe upgrade with removals prohibited; held
  packages are not overridden. DNF updates installed packages with erasing and
  autoremove disabled, respecting its configured excludes/version locks.
  It does not change distribution releases, repositories or holds, and does not
  upgrade applications installed outside the system package manager.
- Uses the native `linear` strategy, upgrades hosts one at a time and stops on
  failure. It never requests a reboot.
  Debian-family hosts report `/var/run/reboot-required`; DNF reboot requirements
  are left for operator review. Under check mode, reboot status is the current
  state, not a prediction, and package previews use the available cached metadata.
- Preview and apply from the repository root with the usual controller Vault
  authentication configured:

  ```sh
  ANSIBLE_SSH_AGENT=auto ansible-playbook -i inventory/default.yml install-updates.yml --check --diff
  ANSIBLE_SSH_AGENT=auto ansible-playbook -i inventory/default.yml install-updates.yml
  ```

  Package upgrades can restart services even without a host reboot. Use a
  maintenance window and independent recovery access. Vault may need manual
  unsealing after a restart; fetching SSH credentials first does not keep the
  Vault service unsealed. This is not cluster-aware maintenance: there is no
  Kubernetes cordon/drain, guest migration, quorum check or service-health check.
  Review platform-specific requirements and package holds before applying.

## Roles

### vm_configuration

- Provides the baseline Linux VM configuration used by `configure-vm.yml`.
- Creates optional technical and regular user accounts with configurable
  privileges and SSH keys.
- Configures baseline packages, firewall behaviour, SELinux behaviour, and SSH
  daemon hardening.
- Supports manual or Vault-backed credentials for initial bootstrap and later
  management, with independent generated-credential storage selection.
- Requires elevated privileges and the collections listed in `requirements.yml`.

### bash_customization

- Configures the interactive environment of an existing user account.
- Manages Bash aliases, prompt settings, Vim plugins and configuration, and
  tmux configuration.
- Uses idempotent downloads and Git checkouts so unchanged configuration is not
  rewritten on subsequent runs.
- Allows user-specific values such as the target user, group, aliases, and
  prompt colour to be overridden.
- Requires an existing target user and privilege escalation on the managed host.

### vm_vault_authentication

- Provides an opt-in, reusable connection-preparation role for other
  playbooks.
- Retrieves the configured automation connection data from the controller-side
  secret-management integration.
- Sets the Ansible connection variables in memory before target-host tasks run.
- Defaults to the shared `infra/ansible` credential source. Callers decide when
  to invoke it and can override the path and credential field mapping.
- Requires the HashiCorp Vault collection and locally configured authentication
  only when the role is enabled.
