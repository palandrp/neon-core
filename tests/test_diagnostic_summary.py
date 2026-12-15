import json
import unittest
from neon_core.diagnostic_summary import report_summary


class DiagnosticSummaryTests(unittest.TestCase):
    def test_error_index_and_privacy(self):
        secret = 'secret-body-123'
        requests = [
            {'status': 200, 'route': '/api/state'},
            {'status': 502, 'route': '/api/explain/chat', 'request_id': 'a'*32,
             'diagnostic_error': {'stage': 'connect', 'code': 'connection_refused', 'message': secret},
             'response': {'message': secret}, 'agent_gateway': {'network': secret}},
            {'status': 0, 'route': '/api/state', 'error_type': 'BrokenPipeError'},
            {'status': 200, 'route': '/api/state', 'error_type': 'BrokenPipeError'},
        ]
        events = [{'action': 'api_end', 'status': 502},
                  {'action': 'function', 'function': 'exChatRequestFailed', 'message': secret},
                  {'action': 'js_error', 'script': 'app.js', 'line': 3}]
        summary = report_summary(requests, events, {'exChatRequestFailed'})
        self.assertEqual(summary['request_count'], 4)
        self.assertEqual(summary['http_error_count'], 1)
        self.assertEqual(summary['transport_error_count'], 2)
        self.assertEqual(summary['browser_error_count'], 2)
        self.assertEqual(summary['request_errors'][0]['code'], 'connection_refused')
        self.assertNotIn(secret, json.dumps(summary))
        self.assertFalse(summary['truncated'])

    def test_limits(self):
        result = report_summary([{'status': 500}]*25, [{'action': 'rejection'}]*30)
        self.assertEqual(result['http_error_count'], 25)
        self.assertEqual(result['browser_error_count'], 30)
        self.assertEqual(len(result['request_errors']), 20)
        self.assertEqual(len(result['browser_errors']), 20)
        self.assertTrue(result['truncated'])

    def test_empty(self):
        result = report_summary([], [])
        self.assertFalse(result['truncated'])
        self.assertEqual(result['request_errors'], [])
