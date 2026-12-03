#!/usr/bin/python
# -*- coding: utf-8 -*-

# Copyright: real-cis <info@real-cis.com>
# GNU General Public License v2.0+ (see https://www.gnu.org/licenses/gpl-2.0.txt)
# SPDX-License-Identifier: GPL-2.0-or-later

from __future__ import absolute_import, division, print_function
__metaclass__ = type

DOCUMENTATION = r'''
---
module: create_project
short_description: Create a BetterEdge project
description:
  - Create a project on the BetterEdge platform.
options:
  platform_url:
    description: Base URL of the BetterEdge platform API.
    type: str
    required: true
  api_token:
    description: API token used to authenticate with the BetterEdge platform (sent as the X-Token header).
    type: str
    required: true
  name:
    description: Name of the project. Must be 4-32 characters long.
    type: str
    required: true
  description:
    description: Free-text description for the project.
    type: str
    default: ''
author:
  - real-cis (@real-cis)
'''

EXAMPLES = r'''
- name: Create a new project
  realcis.betteredge.create_project:
    platform_url: "{{ lookup('env', 'BETTEREDGE_PLATFORM_URL') }}"
    api_token: "{{ lookup('env', 'BETTEREDGE_API_TOKEN') }}"
    name: "my-project"
    description: "Project description"
  register: project_result
'''

RETURN = r'''
project_id:
  description: UUID of the created project.
  returned: success
  type: str
'''

from ansible.module_utils.basic import AnsibleModule
from ansible_collections.realcis.betteredge.plugins.module_utils.betteredge_api import call_betteredge_api


def run_module():
    module_args = dict(
        platform_url=dict(type='str', required=True),
        api_token=dict(type='str', no_log=True, required=True),
        name=dict(type='str', required=True),
        description=dict(type='str', default='')
    )
    module = AnsibleModule(argument_spec=module_args)

    data = {
        "name": module.params['name'],
        "description": module.params['description']
    }

    project_id = call_betteredge_api(module, '/api/project', 'POST', data=data)

    module.exit_json(changed=True, project_id=project_id, msg="Project successfully created.")


if __name__ == '__main__':
    run_module()
