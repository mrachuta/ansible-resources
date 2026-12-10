# vm_vault_authentication role

Role to configure an Ansible SSH connection to a VM with credentials read from
Vault.

## Role Variables

`vm_vault_authentication_use_vault`

Type: boolean

Description: enables the role when true

`vm_vault_authentication_vault_secret_path`

Type: string

Description: KV v2 path containing the connection credentials; defaults to
`infra/ansible`. The role is not run when this value is empty.

`vm_vault_authentication_vault_kv_mount`

Type: string

Description: KV v2 engine mount for SSH credential reads. Defaults to the shared
`homelab_vault_kv_mount` setting, which must be defined unless overridden. An
explicit role setting overrides the shared mount. This is independent of
`vm_configuration_vault_kv_mount`, which controls that role's own Vault operations.

`vm_vault_authentication_username_key`

Type: string

Description: key containing the SSH username

`vm_vault_authentication_ssh_private_key_key`

Type: string

Description: key containing the SSH private key. Set to an empty string for
password-based access.

`vm_vault_authentication_password_key`

Type: string; default: empty

Description: optional field containing the SSH password.

`vm_vault_authentication_become_password_key`

Type: string; default: empty

Description: optional field containing the privilege-escalation password.

Credentials are read and retained separately for each inventory host. The
credential path can therefore contain `inventory_hostname` without sharing the
first host's credentials. Existing callers using a shared record such as
`infra/ansible` keep their paths and field names; each host reads that record.
`vm_vault_authentication_gather_facts` defaults to true for existing callers.
Infrastructure playbooks set it to false and explicitly gather facts after the
role only where needed. Includes use `tags: always` and `apply.tags: always`
so selected task tags do not skip connection preparation. Keep caller-side
`homelab_use_vault_for_authentication` conditions; Vault/Certimate bootstrap
always skips this role, independently of that flag.

## Dependencies

The `community.hashi_vault` collection and a configured AppRole environment
are required when the role is enabled.

## License

Apache-2.0
