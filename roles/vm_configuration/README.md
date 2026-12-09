# vm_configuration role

Role to install software, configure accounts and privileges and some security aspects.

## Requirements

If you want to allow remote access via SSH using keys, generate them before launching of the role.

## Connection and bootstrap modes

`vm_configuration_bootstrap` defaults to false. The shared
`homelab_use_vault_for_authentication` setting selects the credential source:

| Bootstrap | Vault authentication | Connection |
| --- | --- | --- |
| false | true | Shared `vm_vault_authentication` role; `infra/ansible` by default |
| true | true | Initial username/password from this VM's `/auth` record |
| true | false | Initial credentials supplied through inventory, CLI or SSH agent |
| false | false | Existing credentials supplied through inventory, CLI or SSH agent |

Without a shared inventory setting, Vault authentication defaults to disabled.
This repository's `group_vars/all.yml` enables it. Manual modes leave connection
variables untouched; supply `-u`, `--private-key`, `-k` and/or `-K` as appropriate.
Use `--connection=local` and disable Vault authentication for local provisioning.
Bootstrap never invokes the shared managed-user authentication role. There is no
automatic fallback on connection failure or account switch during provisioning.

For the initial Vault connection, the role reads `initial_user_username` and
`initial_user_password`, with legacy `default_username` and
`default_username_password` fallbacks. It uses the password for sudo as well.
Normal Vault connections use `ansible_username` and `ansible_ssh_private_key`
from the shared role. The created technical account defaults to `ans1ble`;
ensure its name and authorized key match the shared credentials for future runs.
This role does not rename existing accounts or rotate the shared Vault identity.

`vm_configuration_environment` defaults to `prd` and does not depend on hostname
format. `vm_configuration_vault_auth_path` defaults to
`resources/{{ vm_configuration_environment }}/vm/{{ inventory_hostname }}/auth`.
The same path is used for bootstrap reads and generated-credential storage.
Pass `-e vm_configuration_environment=dev` for development or
`-e vm_configuration_environment=prd` for production, including on subsequent
runs for the same host. For example, `vm-dev-hlab-pmx-aicenter-01` needs `dev` to
select `resources/dev/vm/vm-dev-hlab-pmx-aicenter-01/auth`; omitting the flag
selects `resources/prd/vm/vm-dev-hlab-pmx-aicenter-01/auth` instead. Set the value
per host or inventory group if one run targets both environments. You can also
override the path explicitly. Changing this setting does not migrate existing
Vault records. Vault operations
use `vm_configuration_vault_kv_mount`, which defaults to the shared
`homelab_vault_kv_mount` setting, which must be defined unless overridden. An
explicit role setting overrides the shared mount. Replace any local
`vm_configuration_kv_mount` overrides with `vm_configuration_vault_kv_mount`.
This setting covers bootstrap, credential storage and RHEL registration. Normal
managed-user SSH reads use the separate
`vm_vault_authentication_vault_kv_mount` setting, which also defaults to the
shared mount.

`vm_configuration_store_credentials_in_vault` defaults to the authentication
setting but can be overridden independently. For example, manual SSH with this
setting true saves new default-user credentials in Vault. False saves them in
the per-host local secrets directory instead. Vault storage merges the new
`default_user_username`/`default_user_password` fields into the existing VM record,
preserving bootstrap and other fields; the record must already exist and the
Ansible AppRole must have `read` and `update` on its `/auth` data path. The role
saves the Vault password before creating the account. If the Vault save fails,
the account is not created and a retry can generate a password again. Local-file
storage keeps its existing behavior. Neither mode resets existing users. Run the
whole account-setup section (`vmc.setup-accounts-and-privileges`) rather than
selecting individual tasks when provisioning an account.
If an older run created the account but failed to save its password, use a
verified administrator login to recover it: save a replacement password in the
chosen credential store first, then set the same password on the existing account.
RHEL registration uses Vault only when Vault authentication is enabled and is
skipped under `--check`.

Examples from the repository root:

```sh
# First provisioning of the dev VM with its Vault-stored initial account:
ansible-playbook -i inventory/default.yml -i inventory/proxmox.proxmox.yml \
  -e "target_hosts=aicenter" -e "vm_configuration_bootstrap=true" \
  -e vm_configuration_environment=dev configure-vm.yml
# Subsequent provisioning of that VM using the managed account:
ANSIBLE_SSH_AGENT=auto ansible-playbook -i inventory/default.yml -i inventory/proxmox.proxmox.yml \
  -e "target_hosts=aicenter" -e vm_configuration_environment=dev configure-vm.yml
# First provisioning without Vault; password prompts are handled by Ansible:
ansible-playbook -i inventory/default.yml configure-vm.yml -e target_hosts=<new-vm> -e vm_configuration_bootstrap=true -e homelab_use_vault_for_authentication=false -u initial-user -k -K
```

Replace the angle-bracket host placeholders before running. Add `--check --diff`
for a preview. Check mode does not save generated credentials locally or in Vault,
and skips installing authorized keys: it cannot prepare a new account for login.

The retired `vm_configuration_use_vault` and
`vm_configuration_use_vault_default_user` settings now fail with a migration
message instead of silently selecting the wrong identity. Update command lines
and ignored inventory/group-variable files in every controller checkout.

## Role Variables

### User-provided variables:

`vm_configuration_remove_root_password`

Type: boolean

Description: Remove password from root account to prevent direct login


`vm_configuration_create_technical_user`

Type: boolean

Description: Switch to create or not technical user account


`vm_configuration_technical_user`

Type: string

Description: Name of technical user (to be used for example as ansible user in future)

`vm_configuration_technical_user_ssh_key_path`

Type: string

Description: Full path to public ssh key to be added to technical user account

`vm_configuration_create_default_user`

Type: boolean

Description: Switch to create or not defalt user account

`vm_configuration_default_user`

Type: string

Description: Name of your user to be used on server

`vm_configuration_default_user_ssh_keys_paths`

Type: list of strings, or null

Description: Paths to public SSH keys to add to your user account; null skips key installation.

`vm_configuration_default_user_password_download_path`

Type: string

Description: Full path to save the generated password locally when `vm_configuration_store_credentials_in_vault` is false

`vm_configuration_store_credentials_in_vault`

Type: boolean

Description: When true, save newly generated default-user credentials in `secret/resources/<environment>/vm/<vm-name>/auth` under `default_user_username` and `default_user_password`; when false, save the password locally

`vm_configuration_add_default_user_to_sudo`

Type: boolean

Description: Add user to sudo or wheel group

`vm_configuration_passwordless_sudo`

Type: boolean

Description: Allow to use sudo without password

`vm_configuration_set_selinux_permissive`

Type: boolean

Description: Disable SELinux

`vm_configuration_disable_system_firewall`

Type: boolean

Description: Disable system firewall

`vm_configuration_disable_oci_firewall`

Type: boolean

Description: Disable system firewall on Oracle Cloud instance (Ubuntu)

`vm_configuration_ufw_rules`

Type: dict

Description: Rules to be added to ufw; see *defaults/main.yml* for more details

### Other variables:

* see *vars/main.yml* file.

* devsec ssh_hardening role variables available at https://github.com/dev-sec/ansible-collection-hardening/tree/master/roles/ssh_hardening  
  **remember to prefix these variables with `vm_configuration_` prefix!**
## Dependencies

`vm_configuration_remote_user` should be able to perfom commands with root privileges.

Role requires following collections to be installed before launching the role:
  - *community.general*
  - *ansible.posix*
  - *community.hashi_vault*
  - *devsec.hardening*

## Additional information

### Provisioning on WSL (RHEL 9 example)

  1. Prepare environment by running following commands (ensure that you are root)
      ```
      cd ansible-resources
      dnf install glibc-langpack-en python3-pip sudo
      dnf install curl --allowerasing
      pip3 install virtualenvwrapper
      export WORKON_HOME=~/venvs
      source /usr/local/bin/virtualenvwrapper.sh
      pip install ansible-core==2.16.*
      ansible-galaxy install -r roles/vm_configuration/meta/requirements.yml
      mkdir -p host_vars
      touch host_vars/localhost.yml
      ```
  2. Fill in variables in host_vars/localhost.yml
  3. Run ansible-playbook with following parameters
      ```
      ansible-playbook configure-vm.yml \
      -e "target_hosts=localhost" \
      -e "homelab_use_vault_for_authentication=false" \
      --connection=local \
      --skip-tags vmc.03.04 \
      --skip-tags vmc.03.05 \
      --skip-tags vmc.03.06 \
      --skip-tags vmc.03.07 \
      --skip-tags vmc.configure-sshd
      ```

## Example Playbook

```
- name: "Run role"
  hosts: servers
  become: true
  roles:
    - role: vm_configuration
```

## License

Apache-2.0
