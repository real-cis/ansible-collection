#!/usr/bin/python
# -*- coding: utf-8 -*-

# Copyright: real-cis <info@real-cis.com>

from __future__ import absolute_import, division, print_function
__metaclass__ = type

from ansible.module_utils.basic import AnsibleModule
from ansible_collections.realcis.betteredge.plugins.module_utils.betteredge_api import call_betteredge_api, vm_still_exists, poll_job

def run_module():
    module_args=dict(
            platform_url=dict(type='str', required=True),
            api_token=dict(type='str', no_log=True, required=True),
            vm_id=dict(type='str', required=True),
            job_wait=dict(type='bool', default=True)
    )
    module=AnsibleModule(argument_spec=module_args)

    if not vm_still_exists(module, module.params['vm_id']):
        module.exit_json(changed=False, vm_id=module.params['vm_id'], msg="TED was already deleted.")

    delete_vm_response = call_betteredge_api(module, f"/api/vms/{module.params['vm_id']}", 'DELETE')

    job_id = delete_vm_response.get('jobId')

    if not module.params['job_wait']:
        module.exit_json(changed=True, vm_response=delete_vm_response, msg="TED delete started.")

    def on_completed(journal):
        module.exit_json(changed=True, vm_id=module.params['vm_id'], msg="TED successfully deleted.")

    def check_deleted():
        if not vm_still_exists(module, module.params['vm_id']):
            module.exit_json(changed=True, vm_id=module.params['vm_id'], msg="TED successfully deleted.")

    poll_job(module, job_id, "TED deletion failed.", on_completed, success_check=check_deleted)

if __name__ == '__main__':
    run_module()