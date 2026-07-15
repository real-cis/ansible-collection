#!/usr/bin/python
# -*- coding: utf-8 -*-

# Copyright: real-cis <info@real-cis.com>

from __future__ import absolute_import, division, print_function
__metaclass__ = type

import time
from ansible.module_utils.basic import AnsibleModule
from ansible_collections.realcis.betteredge.plugins.module_utils.betteredge_api import call_betteredge_api

def run_module():
    module_args=dict(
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
            public_ssh_keys=dict(type='list', elements='str', default=[]),
            job_wait=dict(type='bool', default=True)
    )
    module=AnsibleModule(argument_spec=module_args)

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

    max_attempts = 30
    for attempt in range(max_attempts):
        time.sleep(10)

        journal = call_betteredge_api(module, f'/api/journal/job/{job_id}', 'GET')

        status = journal.get('jobStatus')

        if status == 'COMPLETED':
            vm_id = journal.get('resourceId')
            vm_status = call_betteredge_api(module, f'/api/lookup/vms/{vm_id}', 'GET')
            module.exit_json(changed=True, vm_details=vm_status, msg="TED successfully created.")

        if status == 'FAILED':
            module.fail_json(msg="TED creation failed.", job_status=journal)

    module.fail_json(msg="Timeout.", job_id=job_id, last_status=status)

if __name__ == '__main__':
    run_module()