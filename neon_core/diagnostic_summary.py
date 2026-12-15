"""Compact report index over captured server records and filtered browser events."""
import re

MAX_ISSUES = 20
CODE = re.compile(r'[a-z][a-z0-9_]{0,63}')


def report_summary(requests, events, error_functions=()):
    errors = []
    http_errors = transport_errors = browser_errors = 0
    for item in requests:
        status = item.get('status') or 0
        if status >= 400:
            http_errors += 1
        elif status == 0 or item.get('error_type'):
            transport_errors += 1
        else:
            continue
        row = {key: item[key] for key in ('sequence', 'request_id', 'route', 'method', 'status', 'duration_ms', 'error_type') if key in item}
        detail = item.get('diagnostic_error')
        if isinstance(detail, dict):
            for key in ('stage', 'code'):
                value = detail.get(key)
                if isinstance(value, str) and CODE.fullmatch(value):
                    row[key] = value
        errors.append(row)
    client_issues = []
    for event in events:
        action = event['action']
        if (action in ('api_failed', 'js_error', 'rejection') or
                (action == 'function' and event.get('function') in error_functions)):
            browser_errors += 1
            client_issues.append({key: event[key] for key in ('action', 'ms', 'page', 'route', 'request_id', 'function', 'script', 'line', 'column') if key in event})
    return {'request_count': len(requests), 'http_error_count': http_errors,
            'transport_error_count': transport_errors, 'browser_error_count': browser_errors,
            'request_errors': errors[:MAX_ISSUES], 'browser_errors': client_issues[:MAX_ISSUES],
            'truncated': len(errors) > MAX_ISSUES or len(client_issues) > MAX_ISSUES}
