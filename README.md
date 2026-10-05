# Ansible Collection - realcis.betteredge

Ansible collection to manage projects and Trusted Execution Domains (TEDs) on the BetterEdge platform.

## Requirements

- The BetterEdge platform URL, exported as an environment variable before running any playbook:

  ```bash
  export BETTEREDGE_PLATFORM_URL="<platform-url>"
  ```

- A BetterEdge API token, available via the BetterEdge platform. Export it as an
  environment variable before running any playbook:

  ```bash
  export BETTEREDGE_API_TOKEN="<your-token>"
  ```

- For `create_ted`, the TED password also has to be exported as an environment variable.

  ```bash
  export TED_PASSWORD="<ted-password>"
  ```


## Installation

### Option 1: Build and install locally

```bash
ansible-galaxy collection build --force
ansible-galaxy collection install realcis-betteredge-1.0.0.tar.gz --force
```

### Option 2: Install directly from the git repository

```bash
ansible-galaxy collection install git+https://gitlab.com/real-cis/libs/ansible-collection-realcis.git,main
```

(the part after the comma is the branch/tag/commit to install; see the
[Ansible docs](https://docs.ansible.com/projects/ansible/latest/collections_guide/collections_installing.html#installing-a-collection-from-a-git-repository)
for other refs and authentication options.)

## Modules

### `realcis.betteredge.create_project`

Creates a new project.

| Parameter | Required | Description |
|---|---|---|
| `platform_url` | yes | Base URL of the BetterEdge API. |
| `api_token` | yes | API token (`X-Token` header). |
| `name` | yes | Project name (4-32 characters). |
| `description` | no (default `''`) | Free-text description for the project. |

### `realcis.betteredge.delete_project`

Deletes an existing project.

| Parameter | Required | Description |
|---|---|---|
| `platform_url` | yes | Base URL of the BetterEdge API. |
| `api_token` | yes | API token (`X-Token` header). |
| `project_id` | yes | UUID of the project to delete. |

### `realcis.betteredge.update_project`

Changes the name and/or description of an existing project. Omitted options keep their current
value, and the project ID can't be changed. Returns `changed=false` if the project already has the
requested values.

| Parameter | Required | Description |
|---|---|---|
| `platform_url` | yes | Base URL of the BetterEdge API. |
| `api_token` | yes | API token (`X-Token` header). |
| `project_id` | yes | UUID of the project to update. |
| `name` | at least one of `name`/`description` | New project name (4-32 characters). |
| `description` | at least one of `name`/`description` | New free-text description. |

### `realcis.betteredge.create_ted`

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
| `module_id` | no | UUID of the module to place the TED on. Omit (along with `server_id`) for automatic placement. |
| `server_id` | no | UUID of the server to place the TED on. Omit (along with `module_id`) for automatic placement. |
| `job_wait` | no (default `true`) | Wait for the provisioning job to complete before returning. |

### `realcis.betteredge.delete_ted`

Deletes an existing TED.

| Parameter | Required | Description |
|---|---|---|
| `platform_url` | yes | Base URL of the BetterEdge API. |
| `api_token` | yes | API token (`X-Token` header). |
| `vm_id` | yes | UUID of the VM to delete. |
| `job_wait` | no (default `true`) | Wait for the deletion job to complete before returning. |

### `realcis.betteredge.update_ted_description`

Changes the description of an existing TED. The description is the only TED setting that can be
changed after creation. Returns `changed=false` if the TED already has that description.

| Parameter | Required | Description |
|---|---|---|
| `platform_url` | yes | Base URL of the BetterEdge API. |
| `api_token` | yes | API token (`X-Token` header). |
| `vm_id` | yes | UUID of the VM to update. |
| `description` | yes | New free-text description. |

### `realcis.betteredge.update_ted_port_forwarding`

Adds, removes, or updates a port forwarding rule on an existing TED.

| Parameter | Required | Description |
|---|---|---|
| `platform_url` | yes | Base URL of the BetterEdge API. |
| `api_token` | yes | API token (`X-Token` header). |
| `vm_id` | yes | UUID of the VM to update. |
| `action` | yes | One of `add`, `remove`, `update`. |
| `port` | yes | Port to add/remove, or the new port when `action=update`. |
| `protocol` | no (default `tcp`) | `tcp` or `udp`. |
| `old_port` | only when `action=update` | The existing port being replaced. |
| `job_wait` | no (default `true`) | Wait for the update job to complete before returning. |

### `realcis.betteredge.update_ted_ssh_proxy`

Enables or disables SSH Proxy Access on an existing TED. When enabled, the platform allocates a
load balancer endpoint that forwards to port 22 of the TED, for clients
without direct IPv6 connectivity.

| Parameter | Required | Description |
|---|---|---|
| `platform_url` | yes | Base URL of the BetterEdge API. |
| `api_token` | yes | API token (`X-Token` header). |
| `vm_id` | yes | UUID of the VM to update. |
| `state` | no (default `present`) | `present` to enable, `absent` to disable. |

### `realcis.betteredge.create_loadbalancer_rule`

Creates a load balancing rule across one or more TED backends. If an equivalent rule already
exists, it is returned with `changed=false`. A TED can only be used once per backend port. A
conflicting request fails and returns `conflicting_rule_id`. On the platform, a TED's SSH
proxy access is a TCP rule to backend port 22 with that TED as its only backend, so it can be managed
with either these modules or `update_ted_ssh_proxy`.

| Parameter | Required | Description |
|---|---|---|
| `platform_url` | yes | Base URL of the BetterEdge API. |
| `api_token` | yes | API token (`X-Token` header). |
| `project_id` | yes | UUID of the project. |
| `type` | no (default `TCP`) | `TCP` or `SNI`. |
| `frontend_port` | only when `type=SNI` | Public-exposed port. |
| `backend_port` | yes | Port on each backend TED that traffic is forwarded to. |
| `backend_vm_ids` | yes | TED UUIDs to use as backends (at least one). |
| `sni_key` | only when `type=SNI` | Domain for TLS routing. |
| `proxy_protocol` | no (default `false`) | Send a PROXY v2 header to the backends. |
| `timeout` | no (default `30`) | Timeout in seconds for each HTTP request to the BetterEdge API. |

### `realcis.betteredge.update_loadbalancer_rule_backends`

Replaces the backend TEDs of an existing load balancing rule. Some settings are fixed at
creation. In order to change them, delete and recreate the rule. A TED can only be used once per
backend port; a conflicting request fails and returns `conflicting_rule_id`.

| Parameter | Required | Description |
|---|---|---|
| `platform_url` | yes | Base URL of the BetterEdge API. |
| `api_token` | yes | API token (`X-Token` header). |
| `project_id` | yes | UUID of the project that owns the rule. |
| `rule_id` | yes | UUID of the load balancing rule to update. |
| `vm_ids` | yes | TED UUIDs that should back this rule, replacing the current list (at least one). |
| `timeout` | no (default `30`) | Timeout in seconds for each HTTP request to the BetterEdge API. |

### `realcis.betteredge.delete_loadbalancer_rule`

Deletes a load balancing rule. Returns `changed=false` if it no longer exists.

| Parameter | Required | Description |
|---|---|---|
| `platform_url` | yes | Base URL of the BetterEdge API. |
| `api_token` | yes | API token (`X-Token` header). |
| `rule_id` | yes | UUID of the load balancing rule to delete. |
| `timeout` | no (default `30`) | Timeout in seconds for each HTTP request to the BetterEdge API. |

## Usage

The playbooks below are included in this collection only as runnable examples. In practice, it's possible to call the modules directly from your own playbooks instead.

### Create a project

```bash
ansible-playbook playbooks/create_project.yml \
  -e "name='Project Name'" \
  -e "description='Project description'"
```

### Delete a project

```bash
ansible-playbook playbooks/delete_project.yml -e "project_id=<uuid-of-the-project>"
```

### Update a project

```bash
ansible-playbook playbooks/update_project.yml \
  -e "project_id=<uuid-of-the-project>" \
  -e "name='New name'" \
  -e "description='New description'"
```

Pass only `name` or only `description` to keep the other one as it is.

### Create a TED

#### Password only

```bash
ansible-playbook playbooks/create_ted.yml \
  -e "project_id=<betteredge_project_id>" \
  -e "os_name=<os_nameOptions>" \
  -e "vcpu=<vcpu_Options>" \
  -e "memory_gb=<memory_gb_Options>" \
  -e "storage_gb=<storage_gb_Options>" \
  -e "description='TED description'" \
  -e "include_ssh_keys=false"
```

#### With SSH key

`TED_PASSWORD` is still required by the platform API even when using an SSH key.

```bash
ansible-playbook playbooks/create_ted.yml \
  -e "project_id=<betteredge_project_id>" \
  -e "os_name=<os_nameOptions>" \
  -e "vcpu=<vcpu_Options>" \
  -e "memory_gb=<memory_gb_Options>" \
  -e "storage_gb=<storage_gb_Options>" \
  -e "description='TED description'" \
  -e "include_ssh_keys=true" \
  -e '{"public_ssh_keys": ["ssh-ed25519..."]}'
```

#### On a specific module/server

By default the platform picks placement automatically. To choose it manually, pass `module_id`
and `server_id`. To see the available modules/servers:

```bash
ansible-playbook playbooks/list_modules_and_servers.yml
```

```bash
ansible-playbook playbooks/create_ted.yml \
  -e "project_id=<betteredge_project_id>" \
  -e "os_name=<os_nameOptions>" \
  -e "vcpu=<vcpu_Options>" \
  -e "memory_gb=<memory_gb_Options>" \
  -e "storage_gb=<storage_gb_Options>" \
  -e "description='TED description'" \
  -e "include_ssh_keys=false" \
  -e "module_id=<uuid-of-the-module>" \
  -e "server_id=<uuid-of-the-server>"
```

### Delete a TED

```bash
ansible-playbook playbooks/delete_ted.yml -e "vm_id=<uuid-of-the-vm>"
```

### Update a TED's description

```bash
ansible-playbook playbooks/update_ted_description.yml \
  -e "vm_id=<uuid-of-the-vm>" \
  -e "description='New description'"
```

### Manage port forwarding

#### Add a rule

```bash
ansible-playbook playbooks/port_forwarding.yml \
  -e "vm_id=<uuid-of-the-vm>" \
  -e "action=add" \
  -e "port=<port>" \
  -e "protocol=<tcp|udp>"
```

#### Remove a rule

```bash
ansible-playbook playbooks/port_forwarding.yml \
  -e "vm_id=<uuid-of-the-vm>" \
  -e "action=remove" \
  -e "port=<port>"
```

#### Update a rule

```bash
ansible-playbook playbooks/port_forwarding.yml \
  -e "vm_id=<uuid-of-the-vm>" \
  -e "action=update" \
  -e "old_port=<old_port>" \
  -e "port=<port>" \
  -e "protocol=<tcp|udp>"
```

### Manage SSH proxy access

#### Enable

```bash
ansible-playbook playbooks/ssh_proxy.yml \
  -e "vm_id=<uuid-of-the-vm>" \
  -e "state=present"
```

#### Disable

```bash
ansible-playbook playbooks/ssh_proxy.yml \
  -e "vm_id=<uuid-of-the-vm>" \
  -e "state=absent"
```

### Manage load balancing rules

Add `-e "api_timeout=<seconds>"` to any of these commands to change the default 30s HTTP timeout.

#### Create a TCP rule

```bash
ansible-playbook playbooks/loadbalancer_rule.yml \
  -e "lb_action=create" \
  -e "project_id=<uuid-of-the-project>" \
  -e "type=TCP" \
  -e "backend_port=<port>" \
  -e '{"backend_vm_ids": ["<uuid-of-the-vm>", "<uuid-of-another-vm>"]}'
```

#### Create an SNI rule

```bash
ansible-playbook playbooks/loadbalancer_rule.yml \
  -e "lb_action=create" \
  -e "project_id=<uuid-of-the-project>" \
  -e "type=SNI" \
  -e "frontend_port=<port>" \
  -e "backend_port=<port>" \
  -e "sni_key=app.example.com" \
  -e '{"backend_vm_ids": ["<uuid-of-the-vm>"]}'
```

#### Update a rule's backends

```bash
ansible-playbook playbooks/loadbalancer_rule.yml \
  -e "lb_action=update_backends" \
  -e "project_id=<uuid-of-the-project>" \
  -e "rule_id=<uuid-of-the-rule>" \
  -e '{"vm_ids": ["<uuid-of-the-vm>", "<uuid-of-another-vm>"]}'
```

#### Delete a rule

```bash
ansible-playbook playbooks/loadbalancer_rule.yml \
  -e "lb_action=delete" \
  -e "rule_id=<uuid-of-the-rule>"
```

#### List rules and load balancer config

```bash
ansible-playbook playbooks/list_loadbalancer_rules.yml -e "project_id=<uuid-of-the-project>"
```
