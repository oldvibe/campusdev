import unittest
from unittest.mock import patch

from campusdev import collectors


class CollectorTests(unittest.TestCase):
    def test_cpu_info_with_mocked_kernel_data(self):
        with patch('campusdev.collectors._cpu_identity', return_value=('Test CPU', 2)), \
             patch('campusdev.collectors._utilization', return_value=(25.0, [10.0, 40.0])), \
             patch('campusdev.collectors._processes', return_value=[{'pid': 1}]), \
             patch('campusdev.collectors.os.getloadavg', return_value=(1.0, 2.0, 3.0)), \
             patch('campusdev.collectors.os.cpu_count', return_value=4):
            report = collectors.cpu_info()
        self.assertEqual(report['model'], 'Test CPU')
        self.assertEqual(report['logical_cores'], 4)
        self.assertEqual(report['per_core_utilization_percent'], [10.0, 40.0])

    def test_memory_info_calculates_swap_and_used_values(self):
        values = {'MemTotal': 1000, 'MemAvailable': 250, 'SwapTotal': 100, 'SwapFree': 25}
        with patch('campusdev.collectors.parse_meminfo', return_value=values), \
             patch('campusdev.collectors._processes', return_value=[]):
            report = collectors.memory_info()
        self.assertEqual(report['used_bytes'], 750)
        self.assertEqual(report['swap_used_bytes'], 75)
        self.assertEqual(report['utilization_percent'], 75.0)

    def test_network_rate_is_a_local_counter_delta(self):
        counters = [
            {'eth0': {'received_bytes': 10, 'sent_bytes': 20}},
            {'eth0': {'received_bytes': 30, 'sent_bytes': 50}},
        ]
        with patch('campusdev.collectors._network_totals', side_effect=counters), \
             patch('campusdev.collectors._interface_addresses', return_value={'eth0': ['192.0.2.2/24']}), \
             patch('campusdev.collectors.listening_ports', return_value={'available': True}), \
             patch('campusdev.collectors.time.sleep'):
            report = collectors.network_info(sample_seconds=1)
        self.assertEqual(report['interfaces'][0]['rate']['received_bytes_per_second'], 20.0)
        self.assertEqual(report['interfaces'][0]['rate']['sent_bytes_per_second'], 30.0)

    def test_listening_ports_reports_permission_failure(self):
        response = {'ok': True, 'output': '', 'error': 'Operation not permitted', 'returncode': 0}
        with patch('campusdev.collectors.shutil.which', return_value='/usr/bin/ss'), \
             patch('campusdev.collectors.run_command', return_value=response):
            report = collectors.listening_ports()
        self.assertFalse(report['available'])
        self.assertIn('permitted', report['error'])
