# Ansible Collection - realcis.betteredge

Ansible collection to create and delete Trusted Execution Domains (TEDs) on the BetterEdge platform.

## Requirements

- A BetterEdge API token, available via the BetterEdge platform. Export it as an
  environment variable before running any playbook.


## Installation

Build and install the collection locally:

```bash
ansible-galaxy collection build --force
ansible-galaxy collection install realcis-betteredge-1.0.0.tar.gz --force
```

## Modules

### `realcis.betteredge.ted_vm_creation`

Creates a new TED.

| Parameter | Required | Description |
|---|---|---|
| `platform_url` | yes | Base URL of the BetterEdge API. |
| `api_token` | yes | API token (`X-Token` header). |
| `project_id` | yes | UUID of the target project. |
| `os_name` | yes | OS image. Must match one of the platform's valid options. |
| `vcpu` | yes | Number of vCPUs. Must match one of the platform's valid options. |
| `memory_gb` | yes | Memory in GB. Must match one of the platform's valid options. |
| `storage_gb` | yes | Storage in GB. Must match one of the platform's valid options. |
| `description` | yes | Free-text description for the VM. |
| `password` | yes | Password for the default user. Required regardless of `include_ssh_keys`. |
| `include_ssh_keys` | no (default `false`) | Also grant SSH access via `public_ssh_keys`. |
| `public_ssh_keys` | no (default `[]`) | List of SSH public keys. Required when `include_ssh_keys` is `true`. |
| `job_wait` | no (default `true`) | Wait for the provisioning job to complete before returning. |

### `realcis.betteredge.ted_vm_delete`

Deletes an existing TED.

| Parameter | Required | Description |
|---|---|---|
| `platform_url` | yes | Base URL of the BetterEdge API. |
| `api_token` | yes | API token (`X-Token` header). |
| `vm_id` | yes | UUID of the VM to delete. |
| `job_wait` | no (default `true`) | Wait for the deletion job to complete before returning. |

## Usage

### Create a TED

```bash
ansible-playbook playbooks/create_ted.yml \
  -e "os_name=<os_nameOptions>" \
  -e "vcpu=<vcpu_Options>" \
  -e "memory_gb=<memory_gb_Options>" \
  -e "storage_gb=<storage_gb_Options>" \
  -e "description='TED description'" \
  -e "include_ssh_keys=true" \
  -e "public_ssh_keys=['ssh-ed25519...']" \
  -e "password=<password>"
```

### Delete a TED

```bash
ansible-playbook playbooks/delete_ted.yml -e "vm_id=<uuid-of-the-vm>"
```
