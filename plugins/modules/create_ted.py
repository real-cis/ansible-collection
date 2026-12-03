#!/usr/bin/python
# -*- coding: utf-8 -*-

# Copyright: real-cis <info@real-cis.com>
# GNU General Public License v2.0+ (see https://www.gnu.org/licenses/gpl-2.0.txt)
# SPDX-License-Identifier: GPL-2.0-or-later

from __future__ import absolute_import, division, print_function
__metaclass__ = type

DOCUMENTATION = r'''
---
module: create_ted
short_description: Create a TED
description:
  - Create a Trusted Execution Domain (TED) on the BetterEdge platform
options:
  platform_url:
    description: Base URL of the BetterEdge platform API.
    type: str
    required: true
  api_token:
    description: API token used to authenticate with the BetterEdge platform (sent as the X-Token header).
    type: str
    required: true
  project_id:
    description: UUID of the project the TED will be created in.
    type: str
    required: true
  os_name:
    description: Operating system image to use. Must be one of the values returned by the platform's config endpoint.
    type: str
    required: true
  password:
    description: Password for the default user. Required by the platform API regardless of I(include_ssh_keys).
    type: str
    required: true
  description:
    description: Free-text description for the created TED.
    type: str
    required: true
  vcpu:
    description: Number of vCPUs. Must be one of the values returned by the platform's config endpoint.
    type: int
    required: true
  memory_gb:
    description: Memory size in GB. Must be one of the values returned by the platform's config endpoint.
    type: int
    required: true
  storage_gb:
    description: Storage size in GB. Must be one of the values returned by the platform's config endpoint.
    type: int
    required: true
  include_ssh_keys:
    description: Whether to also grant SSH access via I(public_ssh_keys), in addition to the password.
    type: bool
    default: false
  public_ssh_keys:
    description: List of SSH public keys to authorize. Required when I(include_ssh_keys) is C(true).
    type: list
    elements: str
    default: []
  module_id:
    description: >-
      UUID of the module to place the TED on. If omitted, the platform
      chooses placement automatically.
    type: str
  server_id:
    description: >-
      UUID of the server to place the TED on. If omitted, the platform
      chooses placement automatically.
    type: str
  job_wait:
    description: Whether to wait for the provisioning job to complete before returning.
    type: bool
    default: true
author:
  - real-cis (@real-cis)
'''

EXAMPLES = r'''
- name: Create a new Trusted Execution Domain (TED)
  realcis.betteredge.create_ted:
    platform_url: "https://platform.betteredge.eu:4000"
    api_token: "{{ lookup('env', 'BETTEREDGE_API_TOKEN') }}"
    project_id: "cc8882e2-baf0-4493-aec6-15f79fc5eb6b"
    os_name: "Ubuntu-26"
    vcpu: 2
    memory_gb: 2
    storage_gb: 50
    description: "Create TED"
    include_ssh_keys: false
    password: "{{ vm_password }}"
    job_wait: true
  register: vm_result

- name: Create a new TED on a specific module and server
  realcis.betteredge.create_ted:
    platform_url: "https://platform.betteredge.eu:4000"
    api_token: "{{ lookup('env', 'BETTEREDGE_API_TOKEN') }}"
    project_id: "cc8882e2-baf0-4493-aec6-15f79fc5eb6b"
    os_name: "Ubuntu-26"
    vcpu: 2
    memory_gb: 2
    storage_gb: 50
    description: "Create TED"
    include_ssh_keys: false
    password: "{{ vm_password }}"
    module_id: "5caca8dd-f263-434d-8413-2e5f538fb491"
    server_id: "ba066822-ab7b-47e3-b1fd-7332762bc901"
    job_wait: true
  register: vm_result
'''

RETURN = r'''
vm_details:
  description: Details of the created VM as returned by the BetterEdge platform.
  returned: success
  type: dict
'''

from ansible.module_utils.basic import AnsibleModule
from ansible_collections.realcis.betteredge.plugins.module_utils.betteredge_api import call_betteredge_api, poll_job


def run_module():
    module_args = dict(
        platform_url=dict(type='str', required=True),
        api_token=dict(type='str', no_log=True, required=True),
        project_id=dict(type='str', required=True),
        os_name=dict(type='str', required=True),
        password=dict(type='str', no_log=True, required=True),
        description=dict(type='str', required=True),
        vcpu=dict(type='int', required=True),
        memory_gb=dict(type='int', required=True),
        storage_gb=dict(type='int', required=True),
        include_ssh_keys=dict(type='bool', default=False),
        public_ssh_keys=dict(type='list', elements='str', default=[], no_log=False),
        module_id=dict(type='str'),
        server_id=dict(type='str'),
        job_wait=dict(type='bool', default=True)
    )
    module = AnsibleModule(argument_spec=module_args)

    if module.params['include_ssh_keys'] and not module.params['public_ssh_keys']:
        module.fail_json(msg="SSH key list is empty.")

    data = {
        "projectId": module.params['project_id'],
        "osName": module.params['os_name'],
        "description": module.params['description'],
        "vcpu": module.params['vcpu'],
        "memoryMb": module.params['memory_gb'] * 1024,
        "storageMb": module.params['storage_gb'] * 1024,
        "includeSshKeys": module.params['include_ssh_keys'],
        "publicSshKeys": module.params['public_ssh_keys'],
        "password": module.params['password']
    }

    if module.params['module_id']:
        data["moduleId"] = module.params['module_id']

    if module.params['server_id']:
        data["serverId"] = module.params['server_id']

    config = call_betteredge_api(module, '/api/vms/config', 'GET')

    if module.params['vcpu'] not in config.get('cpuOptions', []):
        module.fail_json(msg=f"Invalid vCPU. Please choose from: {config.get('cpuOptions')}")

    if module.params['memory_gb'] not in config.get('memorySizeOptionsGB', []):
        module.fail_json(msg=f"Invalid memory size. Please choose from: {config.get('memorySizeOptionsGB')}")

    if module.params['storage_gb'] not in config.get('storageSizeOptionsGB', []):
        module.fail_json(msg=f"Invalid storage size. Please choose from: {config.get('storageSizeOptionsGB')}")

    if module.params['os_name'] not in config.get('osOptions', []):
        module.fail_json(msg=f"Invalid OS. Please choose from: {config.get('osOptions')}")

    create_vm_response = call_betteredge_api(module, '/api/vms', 'POST', data=data)

    job_id = create_vm_response.get('jobId')

    if not module.params['job_wait']:
        module.exit_json(changed=True, vm_details=create_vm_response, msg="TED creation started.")

    def on_completed(journal):
        vm_id = journal.get('resourceId')
        vm_status = call_betteredge_api(module, f'/api/lookup/vms/{vm_id}', 'GET')
        module.exit_json(changed=True, vm_details=vm_status, msg="TED successfully created.")

    poll_job(module, job_id, "TED creation failed.", on_completed)


if __name__ == '__main__':
    run_module()
