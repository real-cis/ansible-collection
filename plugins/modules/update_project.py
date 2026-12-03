#!/usr/bin/python
# -*- coding: utf-8 -*-

# Copyright: real-cis <info@real-cis.com>
# GNU General Public License v2.0+ (see https://www.gnu.org/licenses/gpl-2.0.txt)
# SPDX-License-Identifier: GPL-2.0-or-later

from __future__ import absolute_import, division, print_function
__metaclass__ = type

DOCUMENTATION = r'''
---
module: update_project
short_description: Update a BetterEdge project
description:
  - Changes the name and/or description of an existing project on the BetterEdge platform.
  - Options that are omitted keep their current value. Returns C(changed=false) when the project
    already has the requested values.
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
    description: UUID of the project to update. It identifies the project and can't be changed.
    type: str
    required: true
  name:
    description: New name of the project. Must be 4-32 characters long.
    type: str
  description:
    description: New free-text description for the project.
    type: str
author:
  - real-cis (@real-cis)
'''

EXAMPLES = r'''
- name: Rename a project
  realcis.betteredge.update_project:
    platform_url: "{{ lookup('env', 'BETTEREDGE_PLATFORM_URL') }}"
    api_token: "{{ lookup('env', 'BETTEREDGE_API_TOKEN') }}"
    project_id: "be77443e-b600-499a-a4d4-2349bc15cddc"
    name: "terraform-managed"

- name: Change only the description of a project
  realcis.betteredge.update_project:
    platform_url: "{{ lookup('env', 'BETTEREDGE_PLATFORM_URL') }}"
    api_token: "{{ lookup('env', 'BETTEREDGE_API_TOKEN') }}"
    project_id: "be77443e-b600-499a-a4d4-2349bc15cddc"
    description: "Managed by Ansible"
'''

RETURN = r'''
project:
  description: The project after the update.
  returned: success
  type: dict
  contains:
    project_id:
      description: UUID of the project.
      type: str
    name:
      description: Name of the project.
      type: str
    description:
      description: Description of the project.
      type: str
'''

from ansible.module_utils.basic import AnsibleModule
from ansible_collections.realcis.betteredge.plugins.module_utils.betteredge_api import call_betteredge_api


def run_module():
    module_args = dict(
        platform_url=dict(type='str', required=True),
        api_token=dict(type='str', no_log=True, required=True),
        project_id=dict(type='str', required=True),
        name=dict(type='str'),
        description=dict(type='str'),
    )
    module = AnsibleModule(
        argument_spec=module_args,
        required_one_of=[('name', 'description')]
    )

    project_id = module.params['project_id']
    current = call_betteredge_api(module, f"/api/lookup/projects/{project_id}", 'GET') or {}

    name = module.params['name'] if module.params['name'] is not None else current.get('name')
    description = module.params['description'] if module.params['description'] is not None else current.get('description')

    if not 4 <= len(name or '') <= 32:
        module.fail_json(msg="name must be 4-32 characters long.")

    project = {"project_id": project_id, "name": name, "description": description}

    if name == current.get('name') and description == current.get('description'):
        module.exit_json(changed=False, project=project, msg="Project already up to date.")

    data = {"projectId": project_id, "name": name, "description": description}
    call_betteredge_api(module, "/api/project", 'PATCH', data=data)

    module.exit_json(changed=True, project=project, msg="Project successfully updated.")


if __name__ == '__main__':
    run_module()
