#!/usr/bin/python
# -*- coding: utf-8 -*-

# Copyright: real-cis <info@real-cis.com>
# GNU General Public License v2.0+ (see https://www.gnu.org/licenses/gpl-2.0.txt)
# SPDX-License-Identifier: GPL-2.0-or-later

from __future__ import absolute_import, division, print_function
__metaclass__ = type

DOCUMENTATION = r'''
---
module: delete_ted
short_description: Delete a TED
description:
  - Delete a Trusted Execution Domain (TED) on the BetterEdge platform
  - Idempotent - if the VM no longer exists, returns C(changed=false) instead of failing.
options:
  platform_url:
    description: Base URL of the BetterEdge platform API.
    type: str
    required: true
  api_token:
    description: API token used to authenticate with the BetterEdge platform (sent as the X-Token header).
    type: str
    required: true
  vm_id:
    description: UUID of the TED to delete.
    type: str
    required: true
  job_wait:
    description: Whether to wait for the deletion job to complete before returning.
    type: bool
    default: true
author:
  - real-cis (@real-cis)
'''

EXAMPLES = r'''
- name: Delete a Trusted Execution Domain (TED)
  realcis.betteredge.delete_ted:
    platform_url: "https://platform.betteredge.eu:4000"
    api_token: "{{ lookup('env', 'BETTEREDGE_API_TOKEN') }}"
    vm_id: "9bf980e3-f691-4edf-b43a-eefc25f8c9f5"
    job_wait: true
  register: vm_result
'''

RETURN = r'''
vm_id:
  description: UUID of the deleted TED.
  returned: success
  type: str
'''

from ansible.module_utils.basic import AnsibleModule
from ansible_collections.realcis.betteredge.plugins.module_utils.betteredge_api import call_betteredge_api, vm_still_exists, poll_job


def run_module():
    module_args = dict(
        platform_url=dict(type='str', required=True),
        api_token=dict(type='str', no_log=True, required=True),
        vm_id=dict(type='str', required=True),
        job_wait=dict(type='bool', default=True)
    )
    module = AnsibleModule(argument_spec=module_args)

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
