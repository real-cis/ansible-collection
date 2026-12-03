# -*- coding: utf-8 -*-

# Copyright: real-cis <info@real-cis.com>
# GNU General Public License v2.0+ (see https://www.gnu.org/licenses/gpl-2.0.txt)
# SPDX-License-Identifier: GPL-2.0-or-later

from __future__ import absolute_import, division, print_function
__metaclass__ = type

import json
import time
from ansible.module_utils.urls import fetch_url


def call_betteredge_api(module, endpoint, method, data=None):
    if data:
        data = json.dumps(data)
    headers = {
        "Content-Type": "application/json",
        "X-Token": module.params['api_token']
    }
    full_url = module.params['platform_url'] + endpoint
    response, info = fetch_url(module, full_url, data=data, headers=headers, method=method, timeout=module.params.get('timeout') or 10)
    if info['status'] == -1 or info['status'] >= 400:
        body = info.get('body')
        module.fail_json(
            msg=body.decode('utf-8', errors='replace') if body else info.get('msg', 'Error'),
            status=info['status'],
            endpoint=f"{method} {endpoint}"
        )
    body = response.read()
    return json.loads(body) if body else None


def vm_still_exists(module, vm_id):
    endpoint = f'/api/lookup/vms/{vm_id}'
    headers = {"X-Token": module.params['api_token']}
    full_url = module.params['platform_url'] + endpoint
    response, info = fetch_url(module, full_url, headers=headers, method='GET')
    if info['status'] == 404:
        return False
    if info['status'] == -1 or info['status'] >= 400:
        body = info.get('body')
        module.fail_json(
            msg=body.decode('utf-8', errors='replace') if body else info.get('msg', 'Error'),
            status=info['status'],
            endpoint=f"GET {endpoint}"
        )
    return True


def project_still_exists(module, project_id):
    endpoint = f'/api/lookup/projects/{project_id}'
    headers = {"X-Token": module.params['api_token']}
    full_url = module.params['platform_url'] + endpoint
    response, info = fetch_url(module, full_url, headers=headers, method='GET')
    if info['status'] == 404:
        return False
    if info['status'] == -1 or info['status'] >= 400:
        body = info.get('body')
        module.fail_json(
            msg=body.decode('utf-8', errors='replace') if body else info.get('msg', 'Error'),
            status=info['status'],
            endpoint=f"GET {endpoint}"
        )
    return True


def format_lb_rule(rule):
    return {
        "id": rule.get("id"),
        "type": rule.get("type"),
        "frontend_port": rule.get("frontendPort"),
        "backend_port": rule.get("backendPort"),
        "sni_key": rule.get("sniKey"),
        "proxy_protocol": rule.get("proxyProtocol"),
        "status": rule.get("status"),
        "backends": [
            {"vm_id": b.get("vmId"), "ipv6_address": b.get("ipv6Address")}
            for b in rule.get("backends") or []
        ],
        "load_balancer_ipv4": rule.get("loadBalancerIpv4"),
        "load_balancer_ipv6": rule.get("loadBalancerIpv6"),
        "created_at": rule.get("createdAt"),
        "created_by": rule.get("createdBy"),
        "updated_at": rule.get("updatedAt"),
    }


def fail_on_lb_vm_port_conflict(module, rules, backend_port, vm_ids, exclude_rule_id=None):
    for rule in rules:
        if rule.get('id') == exclude_rule_id or rule.get('backendPort') != backend_port:
            continue
        overlapping = set(vm_ids) & set(b.get('vmId') for b in rule.get('backends') or [])
        if overlapping:
            module.fail_json(
                msg=f"TED(s) {', '.join(sorted(overlapping))} already use backend port {backend_port} in rule {rule.get('id')}.",
                conflicting_rule_id=rule.get('id')
            )


def poll_job(module, job_id, failed_msg, on_completed, success_check=None, max_attempts=60, interval=10):
    status = None
    for attempt in range(max_attempts):
        time.sleep(interval)

        journal = call_betteredge_api(module, f'/api/journal/job/{job_id}', 'GET')
        status = journal.get('jobStatus')

        if status == 'COMPLETED':
            on_completed(journal)

        if status == 'FAILED':
            module.fail_json(msg=failed_msg, job_status=journal)

        if success_check:
            success_check()

    module.fail_json(msg="Timeout.", job_id=job_id, last_status=status)
